import json
import os
import shutil
import socket
import sqlite3
import subprocess
import unittest
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from mountain_service import archive, archive_backup, sources
from . import database, fixtures, format, handoff, qualification

PROFILE = format.PROFILE
PIN1, PIN2 = fixtures.PIN_V1, fixtures.PIN_V2
START = fixtures.START * 1_000_000


def packet(key, edition=0, *, stress=False):
    return format.packet(key, *fixtures.captures(key, edition, stress=stress))


class FormatTest(unittest.TestCase):
    def test_gfs_arrays_original_time_axis_terrain_and_crossings(self):
        request, payload, retrieved = fixtures.captures(PROFILE)
        payload["hourly"]["temperature_1000hPa"][0] = -0.0  # Below terrain remains original.
        payload["hourly"]["temperature_750hPa"][0] = None
        payload["hourly_units"]["geopotential_height_975hPa"] = "meter"
        for column in ("hourly", "hourly_units"):
            payload[column].pop("temperature_725hPa")
        revision = format.unpack(format.packet(PROFILE, request, payload, retrieved))["revision"]
        self.assertEqual(revision["response"], payload)
        self.assertEqual(revision["native_terrain_m"], 1550)
        self.assertIn("-0.0", json.dumps(revision))
        self.assertIsNone(revision["model_issued_at"])
        self.assertEqual(revision["pressure_levels_hpa"], list(sources.LEVELS))
        self.assertEqual(revision["valid_interval_seconds"], [0, 0])
        now = format.utc(retrieved)
        today = sources.FREEZING.normalize(payload, now)
        diagnostics = format.profile_diagnostics(revision)
        self.assertEqual(diagnostics, list(zip(today["crossings"], today["hourly_coverage"])))
        self.assertIn(1000, diagnostics[0][1]["below_terrain_hpa"])
        self.assertIn(750, diagnostics[0][1]["missing_hpa"])

    def test_profile_with_no_usable_crossing_is_still_retained(self):
        request, payload, retrieved = fixtures.captures(PROFILE)
        for field in sources.PROFILE_FIELDS:
            payload["hourly"][field] = [None] * sources.FREEZING.hours
        self.assertIsNone(sources.FREEZING.normalize(payload, format.utc(retrieved)))
        revision = format.unpack(format.packet(PROFILE, request, payload, retrieved))["revision"]
        self.assertTrue(all(crossing is None and evidence["state"] == "unavailable"
                            for crossing, evidence in format.profile_diagnostics(revision)))

    def test_point_optional_rejection_does_not_erase_core(self):
        for key in ("ifs", "hrdps"):
            with self.subTest(key=key):
                url, payload, retrieved = fixtures.captures(key)
                lodge, nelson = payload
                lodge["hourly"]["rain"][0] = -1
                lodge["hourly_units"]["precipitation"] = "cm"
                lodge["hourly"].pop("snowfall_water_equivalent")
                nelson["hourly"]["wet_bulb_temperature_2m"] = [None] * len(nelson["hourly"]["time"])
                nelson["hourly"]["snowfall_water_equivalent"][0] = 0
                nelson["hourly"]["snowfall_water_equivalent"][1] = None
                for group in ("hourly", "hourly_units"):
                    nelson[group].pop("rain")
                baseline, _ = format.point_response(key, payload, format.utc(retrieved))
                self.assertEqual(baseline, format.MODELS[key].normalize(payload, format.utc(retrieved)))
                record = format.unpack(format.packet(key, url, payload, retrieved))["revision"]
                l, n = (record["points"][site] for site in ("lodge", "nelson"))
                self.assertEqual(l["optional_fields"]["rain"], "rejected")
                self.assertEqual(l["optional_fields"]["precipitation"], "rejected")
                self.assertEqual(l["optional_fields"]["snowfall_water_equivalent"], "rejected")
                self.assertEqual(n["optional_fields"]["rain"], "omitted")
                self.assertEqual(n["optional_fields"]["wet_bulb_temperature_2m"], "all_null")
                self.assertEqual(n["response"]["hourly"]["snowfall_water_equivalent"][:2], [0, None])
                self.assertEqual(record["valid_intervals"]["rain"], [-3600, 0])
                self.assertEqual(record["valid_intervals"]["wet_bulb_temperature_2m"], [0, 0])
                self.assertIsNone(record["model_issued_at"])

    def test_invalid_model_core_and_profile_do_not_enter_archive(self):
        for key, field in (("hrdps", "temperature_2m"), (PROFILE, "temperature_1000hPa")):
            request, payload, retrieved = fixtures.captures(key)
            with self.assertRaisesRegex(ValueError, "request"):
                format.packet(key, request + "&models=best_match", payload, retrieved)
            row = payload if key == PROFILE else payload[0]
            row["hourly"][field][0] = "0"
            with self.assertRaises(ValueError):
                format.packet(key, request, payload, retrieved)

    def test_profile_axis_location_and_provider_units_are_checked(self):
        for field, edit in (
                ("time", lambda row: row["hourly"]["time"].__setitem__(1, row["hourly"]["time"][0])),
                ("coordinates", lambda row: row.update(latitude=0)),
                ("units", lambda row: row["hourly_units"].update(geopotential_height_1000hPa="dam"))):
            url, payload, retrieved = fixtures.captures(PROFILE)
            edit(payload)
            with self.subTest(field=field), self.assertRaises(ValueError):
                format.packet(PROFILE, url, payload, retrieved)

    def test_supported_envelopes_have_room_at_full_precision(self):
        for key in format.MODELS:
            wire = packet(key, stress=True)
            self.assertLess(len(wire), archive.MAX_ENVELOPE)
            self.assertLess(len(format.decode_zlib(wire[len(format.MAGIC):])), format.MAX_JSON)


class RecoveryTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.old = self.directory / "v1.sqlite"
        archive.prepare(self.old)
        with archive.connect(self.old, write=True) as db:
            archive.configure_writer(db)
            for key in ("ifs", "hrdps"):
                archive.record(db, self.old, fixtures.legacy_packet(key), free_floor=0)
            archive.record(db, self.old, fixtures.legacy_packet("ifs"), free_floor=0)
        self.checkpoint = self.directory / "checkpoint"
        self.checkpoint.mkdir(mode=0o700)
        self.old_receipt = archive_backup.snapshot(self.old, self.checkpoint)
        self.path = self.directory / "copy.sqlite"
        qualification.verified_copy(self.checkpoint, self.path, pin=PIN1, verified_pin=PIN1,
                                    expected=self.old_receipt)
        self.db = self.enterContext(archive.connect(self.path, write=True))
        database.open_writer(self.db)

    def compare_history(self):
        for table, order in (("revision", "hash"), ("sighting", "id"), ("archive_identity", "uuid")):
            with archive.connect(self.old) as old:
                historical = old.execute(f"SELECT * FROM {table} ORDER BY {order}").fetchall()
                expanded = self.db.execute(f"SELECT * FROM {table} ORDER BY {order}").fetchall()
                self.assertTrue(all(row in expanded for row in historical))

    def add(self, key, edition=0):
        return database.record(self.db, self.path, packet(key, edition), free_floor=0)

    def test_mixed_history_replay_duplicates_reversions_and_downgrade_collector(self):
        for key in ("ifs", "hrdps"):
            self.assertEqual(archive.as_of(self.old, key, START), database.as_of(self.path, key, START))
        self.assertIsNone(database.as_of(self.path, "ifs", START - 1))
        self.add("ifs", 1)
        self.add(PROFILE)
        first_expanded = database.as_of(self.path, "ifs", START + 10_800_000_000)
        self.add("ifs", 1)
        self.add("ifs", 2)
        self.add("ifs", 1)  # Reordered delivery. For equal retrieval, the last sighting wins.
        self.assertEqual(first_expanded["revision_sha256"],
                         database.as_of(self.path, "ifs", START + 10_800_000_000)["revision_sha256"])
        # App rollback sends v1 while writer/callout stay pinned to v2.
        database.record(self.db, self.path, fixtures.legacy_packet("ifs", 3), free_floor=0)
        self.assertEqual(database.as_of(self.path, "ifs", 10**18)["revision"]["contract"], 1)
        self.assertEqual(database.as_of(self.path, PROFILE, 10**18)["revision"]["contract"], 2)
        self.assertEqual(database.audit(self.path), {1: 4, 2: 5})
        self.assertEqual(self.db.execute("SELECT count(*) FROM revision").fetchone()[0], 6)
        self.compare_history()
        with self.assertRaisesRegex(ValueError, "schema version"):
            archive.validate(self.db)  # The v1-only gate still rejects the stamped DB.
        self.assertEqual(archive.as_of(self.path, "ifs", 10**18),
                         database.as_of(self.path, "ifs", 10**18))

    def test_same_time_changed_then_reverted(self):
        url, payload, retrieved = fixtures.captures("ifs")
        original = format.packet("ifs", url, payload, retrieved)
        payload[0]["hourly"]["rain"][0] = 19
        changed = format.packet("ifs", url, payload, retrieved)
        for message in (original, changed, original):
            database.record(self.db, self.path, message, free_floor=0)
            self.assertEqual(database.as_of(self.path, "ifs", START)["revision"],
                             format.unpack(message)["revision"])
        self.assertEqual(self.db.execute("SELECT count(*) FROM revision").fetchone()[0], 4)

    def test_malformed_compressed_and_format_messages_are_dropped(self):
        wire = packet(PROFILE)
        capture = format.unpack(wire)
        capture["revision"]["contract"] = 3
        key_mismatch = format.unpack(wire)
        key_mismatch["source"] = "ifs"
        invalid = [b"", b"x" * (archive.MAX_ENVELOPE + 1), wire[:-1], wire + b"x",
                   wire + wire[len(format.MAGIC):], b'{"source":0,"source":1}',
                   format.MAGIC + zlib.compress(b"x" * (format.MAX_JSON + 1)),
                   format.MAGIC + zlib.compress(format.canonical(capture)),
                   format.MAGIC + zlib.compress(format.canonical(key_mismatch)),
                   format.MAGIC + zlib.compress(fixtures.legacy_packet("hrdps"))]
        for message in invalid:
            with self.subTest(size=len(message)), self.assertRaises(archive.InvalidEnvelope):
                database.record(self.db, self.path, message)
        self.assertEqual(database.audit(self.path), {1: 3})
        with archive.connect(self.old, write=True) as old, self.assertRaises(archive.InvalidEnvelope):
            archive.record(old, self.old, wire)

    def test_online_snapshot_interruption_and_exact_restore(self):
        self.add("ifs", 1)
        self.add(PROFILE)
        self.db.execute("BEGIN IMMEDIATE")
        self.db.execute("UPDATE sighting SET ingested_us = 1")
        stage = self.directory / "stage"
        stage.mkdir(mode=0o700)
        receipt = qualification.snapshot(self.path, stage, PIN2)
        self.db.rollback()
        self.assertGreater(receipt["source_watermarks"][PROFILE]["last_write_us"], 1)
        restored = self.directory / "restored"
        shutil.copytree(stage, restored)
        self.assertEqual(qualification.verify(restored, pin=PIN2, verified_pin=PIN2, expected=receipt), receipt)
        bundle = restored / archive_backup.DATABASE
        self.assertEqual(database.audit(bundle), {1: 3, 2: 2})
        self.assertEqual(database.as_of(bundle, PROFILE, START), database.as_of(self.path, PROFILE, START))
        with self.assertRaises(ValueError):
            qualification.verify(restored, pin=PIN1, verified_pin=PIN1, expected=receipt)
        with self.assertRaises(ValueError):
            archive_backup.verify(restored)
        with bundle.open("ab") as output:
            output.write(b"corrupt")
        with self.assertRaisesRegex(ValueError, "checksum"):
            qualification.verify(restored, pin=PIN2, verified_pin=PIN2, expected=receipt)
        interrupted = self.directory / "interrupted"
        interrupted.mkdir(mode=0o700)
        with self.assertRaises(TimeoutError):
            qualification.snapshot(self.path, interrupted, PIN2, timeout=0)
        with self.assertRaises(FileNotFoundError):
            qualification.verify(interrupted, pin=PIN2, verified_pin=PIN2, expected=receipt)
        self.compare_history()

    def test_restored_manifest_watermark_is_checked_independently(self):
        self.add(PROFILE)
        stage = self.directory / "stage"
        stage.mkdir(mode=0o700)
        manifest = qualification.snapshot(self.path, stage, PIN2)
        manifest["source_watermarks"][PROFILE]["captures"] += 1
        archive.atomic_json(stage / archive_backup.MANIFEST, manifest)
        with self.assertRaisesRegex(ValueError, "watermarks"):
            qualification.verify(stage, pin=PIN2, verified_pin=PIN2, expected=manifest)

    def test_unknown_schema_fails_closed(self):
        with self.db:
            self.db.execute("CREATE TABLE unexpected (value INTEGER)")
        with self.assertRaisesRegex(ValueError, "schema"):
            database.open_writer(self.db)
        with self.assertRaisesRegex(ValueError, "schema"):
            database.as_of(self.path, "ifs", START)

    def test_switch_aborts_on_wrong_receipt_and_refuses_retry_over_copy(self):
        with self.assertRaisesRegex(ValueError, "receipt"):
            qualification.verified_copy(self.checkpoint, self.directory / "new",
                                        pin=PIN1, verified_pin=PIN2, expected=self.old_receipt)
        with self.assertRaises(FileExistsError):
            qualification.verified_copy(self.checkpoint, self.path, pin=PIN1, verified_pin=PIN1,
                                        expected=self.old_receipt)
        self.compare_history()

    def test_revision_corruption_detected_even_if_sqlite_integrity_passes(self):
        self.add(PROFILE)
        with self.db:
            self.db.execute("UPDATE revision SET payload=? WHERE hash=(SELECT revision_hash FROM sighting "
                            "WHERE source=?)", (zlib.compress(b"{}"), PROFILE))
        self.assertEqual(self.db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
        with self.assertRaisesRegex(ValueError, "checksum"):
            database.audit(self.path)

    def test_low_disk_capacity_sqlite_full_and_gap_resume(self):
        self.add(PROFILE)
        with self.assertRaisesRegex(archive.Paused, "low_disk"):
            database.record(self.db, self.path, packet(PROFILE, 1), free_floor=10**18)
        budget = archive.bytes_at(self.path) + archive.WAL_RESERVE
        with self.assertRaises((archive.Paused, sqlite3.OperationalError)):
            database.record(self.db, self.path, packet(PROFILE, 1, stress=True), budget=budget)
        self.assertEqual(database.audit(self.path), {1: 3, 2: 1})
        self.assertEqual(self.add(PROFILE, 2)[-1], 43_200)
        self.assertEqual(database.audit(self.path), {1: 3, 2: 2})

    def test_pinned_wal_reader_and_bounded_pause(self):
        self.add(PROFILE)
        self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        before = archive.bytes_at(self.path)
        budget = before + archive.WAL_RESERVE + 256 * 1024
        with archive.connect(self.path) as reader, reader:
            reader.execute("BEGIN")
            count, = reader.execute("SELECT count(*) FROM sighting").fetchone()
            for edition in range(1, 64):
                try:
                    database.record(self.db, self.path, packet(PROFILE, edition, stress=True),
                                    budget=budget, free_floor=0)
                except (archive.Paused, sqlite3.OperationalError):
                    break
            else:
                self.fail("Held WAL reader did not cause a capacity pause")
            self.assertLessEqual(archive.size(self.path), budget)
            self.assertEqual(reader.execute("SELECT count(*) FROM sighting").fetchone(), (count,))
        self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        self.assertIsNotNone(self.add(PROFILE, 65))

    def test_real_queue_backpressure_and_writer_restart(self):
        path = self.directory / "test.sock"
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as receiver, \
                socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as raw_sender:
            receiver.bind(str(path))
            receiver.settimeout(2)
            worker = handoff.Receiver(self.db, self.path, free_floor=0)
            sender = handoff.Sender(raw_sender)
            self.assertFalse(sender.offer(PROFILE, b"x", path.with_name("absent")))
            self.assertFalse(sender.offer(PROFILE, b"x" * (archive.MAX_ENVELOPE + 1), path))
            request, payload, retrieved = fixtures.captures(PROFILE)
            self.assertFalse(sender.offer_capture(PROFILE, "bad", payload, retrieved, path))
            with patch("mountain_service.archive_format.MAX_JSON", 100):
                self.assertFalse(sender.offer_capture(PROFILE, request, payload, retrieved, path))
            self.assertEqual(sender.drops[PROFILE, "oversized"], 2)
            self.assertEqual(sender.drops[PROFILE, "invalid_envelope"], 1)
            wire = packet(PROFILE)
            queued = sum(sender.offer(PROFILE, wire, path) for _ in range(128))
            self.assertGreater(queued, 0)
            self.assertEqual(sender.drops[PROFILE, "queue_full"], 128 - queued)
            self.assertGreater(sender.drops[PROFILE, "queue_full"], 0)
            for _ in range(queued):
                self.assertTrue(worker.receive(receiver))
            self.assertTrue(sender.offer(PROFILE, b"invalid", path))
            self.assertFalse(worker.receive(receiver))
            raw_sender.sendto(b"x" * (archive.MAX_ENVELOPE + 32), str(path))
            self.assertFalse(worker.receive(receiver))
            self.assertEqual(worker.drops["invalid_envelope"], 2)
        with archive.connect(self.path, write=True) as restarted:
            worker = handoff.Receiver(restarted, self.path, free_floor=0)
            self.assertEqual(worker.sources[PROFILE]["captures"], queued)

    def test_local_encrypted_selective_restore(self):
        restic = os.environ.get("RESTIC_PATH") or shutil.which("restic")
        if not restic:
            self.skipTest("Restic executable unavailable")
        self.add(PROFILE)
        self.add("ifs", 1)
        stage = self.directory / "bundle"
        stage.mkdir(mode=0o700)
        receipt = qualification.snapshot(self.path, stage, PIN2)
        self.add(PROFILE, 1)  # Later forecasts exist outside the selected snapshot.
        env = {"PATH": os.defpath, "RESTIC_PASSWORD": "synthetic-fixture"}
        repo = self.directory / "restic"

        def run(*args):
            return subprocess.check_output([restic, "-r", str(repo), *args], env=env,
                                           cwd=self.directory, timeout=45, stderr=subprocess.PIPE)

        run("init")
        run("backup", "--tag", "SyntheticSystem", "bundle", "checkpoint")
        selected, = json.loads(run("snapshots", "--tag", "SyntheticSystem", "--json"))
        restored = self.directory / "restore"
        run("restore", selected["id"], "--target", str(restored), "--include", "/bundle",
            "--include", "/checkpoint")
        qualification.verify(restored / "bundle", pin=PIN2, verified_pin=PIN2, expected=receipt)
        qualification.verify(restored / "checkpoint", pin=PIN1, verified_pin=PIN1,
                             expected=self.old_receipt)
        self.assertEqual(database.audit(restored / "bundle" / archive_backup.DATABASE), {1: 3, 2: 2})
        self.assertEqual(database.audit(self.path), {1: 3, 2: 3})


class CompatibilityTest(unittest.TestCase):
    def test_compatibility_matrix_and_partial_activation(self):
        base = dict(writer_pin=PIN2, backup_pin=PIN2, verified_pin=PIN2, installed_version=2,
                    writer_schema=2, backup_schema=2, accepted_contracts=(1, 2),
                    verified_version=2, collector_contract=2, verified_uuid="archive",
                    archive_uuid="archive", expansion_approved=True)
        qualification.gate(**base)
        qualification.gate(**{**base, "collector_contract": 1, "expansion_approved": False})
        qualification.gate(**{**base, **dict(writer_pin=PIN1, backup_pin=PIN1, verified_pin=PIN1,
                                            installed_version=1, verified_version=1, collector_contract=1,
                                            writer_schema=1, backup_schema=1, accepted_contracts=(1,))})
        for drift in ({"verified_version": 1}, {"backup_pin": PIN1}, {"verified_pin": PIN1},
                      {"verified_uuid": "other"}, {"expansion_approved": False},
                      {"writer_schema": 1}, {"backup_schema": 1}, {"accepted_contracts": (2,)},
                      {"collector_contract": 3}, {"installed_version": 1, "verified_version": 1}):
            with self.subTest(drift=drift), self.assertRaises(ValueError):
                qualification.gate(**{**base, **drift})
