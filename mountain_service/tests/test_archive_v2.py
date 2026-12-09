"""Production entry-point checks with synthetic forecast and private Unix sockets."""

import os
import socket
import threading
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from analysis.archive_expansion import fixtures
from mountain_service import archive, archive_backup, archive_format, archive_migration, sources, store
from mountain_service.archive_writer import Sender, Writer
from mountain_service.collect import Collector, FetchError

PIN = fixtures.PIN_V2
PROFILE = archive_format.PROFILE


def expanded_packet(key, edition=0, *, stress=False):
    return archive_format.packet(key, *fixtures.captures(key, edition, stress=stress))


class ExpandedArchiveTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.live = self.root / "archive.sqlite"
        self.prepared = self.root / "transition"
        self.prepared.mkdir(mode=0o700)
        archive.prepare(self.live)
        with archive.connect(self.live, write=True) as db:
            archive.configure_writer(db)
            archive.record(db, self.live, fixtures.legacy_packet("ifs"))
        self.checkpoint = archive_migration.prepare(self.live, self.prepared)
        self.expanded = self.prepared / "expanded.sqlite"
        self.uuid = self.checkpoint["audit"]["archive_uuid"]

    def write(self, db, packet, **kwargs):
        return archive.record(db, self.expanded, packet, version=2, **kwargs)

    def test_copy_legacy_and_new_replay_preserve_rows(self):
        stamp = fixtures.START * 1_000_000
        baseline = archive.as_of(self.live, "ifs", stamp)
        with archive.connect(self.expanded, write=True) as db:
            with self.assertRaises(ValueError):
                archive.configure_writer(db)
            archive.configure_writer(db, version=2)
            self.write(db, expanded_packet("ifs", 1, stress=True))
            self.write(db, expanded_packet(PROFILE, stress=True))
            self.write(db, fixtures.legacy_packet("ifs", 2))
        self.assertEqual(archive.as_of(self.expanded, "ifs", stamp), baseline)
        self.assertEqual(archive.as_of(self.expanded, "ifs", 10**18)["revision"]["contract"], 1)
        self.assertEqual(archive.as_of(self.expanded, PROFILE, 10**18)["revision"]["contract"], 2)

        saved = self.root / "saved"
        saved.mkdir(mode=0o700)
        with self.assertRaises(ValueError):
            archive_backup.snapshot(self.expanded, saved, version=2)
        manifest = archive_backup.snapshot(self.expanded, saved, version=2, runtime_commit=PIN)
        with self.assertRaises(ValueError):
            archive_backup.verify(saved)
        with self.assertRaises(ValueError):
            archive_backup.verify(saved, version=2, runtime_commit="1" * 40)
        self.assertEqual(archive_backup.verify(saved, version=2, runtime_commit=PIN), manifest)
        recovered = saved / archive_backup.DATABASE
        result = archive_migration.audit(recovered, prefix_id=1, expanded_since_us=stamp)
        self.assertEqual(result["prefix_sha256"], self.checkpoint["audit"]["history_sha256"])
        self.assertEqual(result["contracts"], {"1": 2, "2": 2})
        self.assertEqual(result["expanded_sources"], [PROFILE, "ifs"])
        with archive.connect(recovered, write=True) as db, db:
            db.execute("UPDATE revision SET payload = X'77' WHERE hash = (SELECT min(hash) FROM revision)")
        with self.assertRaises(ValueError):
            archive_backup.verify(saved, version=2, runtime_commit=PIN)
        with self.assertRaises(ValueError):
            archive_migration.audit(recovered)

    def test_copy_refuses_held_wal_reader(self):
        stage = self.root / "held-reader"
        stage.mkdir(mode=0o700)
        with archive.connect(self.live, write=True) as writer, archive.connect(self.live) as reader:
            archive.configure_writer(writer)
            reader.execute("BEGIN")
            reader.execute("SELECT * FROM sighting").fetchall()
            archive.record(writer, self.live, fixtures.legacy_packet("ifs", 1))
            with self.assertRaisesRegex(FileExistsError, "sidecar"):
                archive_migration.prepare(self.live, stage)
            self.assertEqual(reader.execute("SELECT count(*) FROM sighting").fetchone()[0], 1)
        self.assertEqual(archive_migration.prepare(self.live, stage)["audit"]["contracts"], {"1": 2})

    def test_capacity_and_held_reader_pause_without_dropping_rows(self):
        with archive.connect(self.expanded, write=True) as db, archive.connect(self.expanded) as reader:
            archive.configure_writer(db, version=2)
            reader.execute("BEGIN")
            self.assertEqual(reader.execute("SELECT count(*) FROM sighting").fetchone()[0], 1)
            for edition in range(1, 96):
                try:
                    self.write(db, expanded_packet(PROFILE, edition, stress=True))
                except archive.Paused as error:
                    self.assertEqual(str(error), "wal_reader_held")
                    break
            else:
                self.fail("A pinned WAL did not cause a bounded pause")
            self.assertLess(archive.wal_size(self.expanded), 2 * archive.WAL_RESERVE)
            self.assertEqual(reader.execute("SELECT count(*) FROM sighting").fetchone()[0], 1)
            reader.rollback()
            with self.assertRaisesRegex(archive.Paused, "capacity"):
                self.write(db, expanded_packet(PROFILE, 100), budget=archive.WAL_RESERVE)
            with self.assertRaisesRegex(archive.Paused, "low_disk"):
                self.write(db, expanded_packet(PROFILE, 101), free_floor=10**15)
            self.write(db, expanded_packet(PROFILE, 102))
            self.assertIsNotNone(archive.as_of(self.expanded, PROFILE, 10**18))

    def start_writer(self):
        address = self.expanded.with_name("ingest.sock")
        writer = Writer(self.expanded, version=2, pin=PIN)
        stop = threading.Event()
        worker = threading.Thread(target=writer.serve, args=(address, stop), daemon=True)
        worker.start()

        def close():
            stop.set()
            worker.join(timeout=4)
            self.assertFalse(worker.is_alive())

        self.addCleanup(close)
        sender = Sender(address, expanded_profile=True, expanded_points=True, pin=PIN, identifier=self.uuid)
        self.addCleanup(lambda: sender.socket and sender.socket.close())
        self.until(lambda: sender.expanded_ready(sources.IFS))
        return writer, sender, close

    def until(self, predicate):
        deadline = time.monotonic() + 6
        while not predicate():
            if time.monotonic() > deadline:
                self.fail("Writer did not reach the requested state")
            time.sleep(0.025)

    def test_writer_compatibility_nonblocking_and_restart(self):
        writer, sender, stop = self.start_writer()
        invalid = Sender(sender.address, expanded_points=True, pin="1" * 40, identifier=self.uuid)
        self.assertFalse(invalid.expanded_ready(sources.IFS))
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
            client.sendto(archive_format.MAGIC + b"broken", os.fspath(sender.address))
        self.until(lambda: writer.drops["invalid_envelope"] == 1)
        self.until(lambda: sender.expanded_ready(sources.IFS))
        write_record = archive.record
        with patch.object(archive, "record", wraps=write_record) as record:
            queued = threading.Event()
            release = threading.Event()

            def slow_record(*args, **kwargs):
                queued.set()
                if not release.wait(4):
                    raise RuntimeError("Test did not release blocked writer")
                return write_record(*args, **kwargs)

            record.side_effect = slow_record
            body = fixtures.legacy_packet("ifs", 1)
            try:
                self.assertTrue(sender._offer(sources.IFS, lambda: body))
                self.assertTrue(queued.wait(2))
                for _ in range(128):
                    sender._offer(sources.IFS, lambda: body)
                self.assertGreater(sender.drops["ifs", "queue_full"], 0)
            finally:
                release.set()
            self.until(lambda: writer.sources["ifs"]["captures"] > 3)
        stop()
        self.assertFalse(sender.expanded_ready(sources.IFS))
        restarted, sender, _ = self.start_writer()
        count = restarted.sources["ifs"]["captures"]
        url, payload, stamp = fixtures.captures("ifs", 4)
        self.assertTrue(sender.offer_expanded(sources.IFS, url, payload, stamp))
        self.until(lambda: restarted.sources["ifs"]["captures"] == count + 1)

    def test_collector_reuses_gfs_with_no_crossing_and_caches_core(self):
        writer, sender, _ = self.start_writer()
        clock = fixtures.START
        cache = self.root / "weather.sqlite"
        store.prepare(cache)
        calls = []
        urls = {archive_format.request_for(key, None): key for key in ("ifs", PROFILE)}

        def fetch(url):
            calls.append(url)
            key = urls[url]
            request, payload, _ = fixtures.captures(key)
            self.assertEqual(url, request)
            if key == PROFILE:
                for name in sources.PROFILE_FIELDS:
                    payload["hourly"][name] = [None] * len(payload["hourly"]["time"])
            return payload

        Collector(cache, [sources.IFS, sources.FREEZING], clock=lambda: clock, fetch=fetch,
                  archive_sender=sender).cycle()
        self.until(lambda: writer.sources.get(PROFILE, {}).get("captures") == 1)
        self.assertEqual(calls, list(urls))
        saved = archive.as_of(self.expanded, PROFILE, 10**18)["revision"]
        self.assertEqual(saved["response"]["hourly"]["temperature_1000hPa"], [None] * 72)
        with store.connect(cache) as db:
            self.assertEqual(store.state(db, PROFILE)["error"], "no_data")
            self.assertIsNone(store.state(db, "ifs")["error"])
            cached = db.execute("SELECT data FROM snapshots WHERE source='ifs'").fetchone()[0]
            self.assertNotIn("wet_bulb_temperature_2m", cached)

    def test_expanded_request_rejects_once_then_uses_baseline_after_restart(self):
        _, sender, _ = self.start_writer()
        clock = fixtures.START
        cache = self.root / "weather.sqlite"
        store.prepare(cache)
        calls = []

        def fetch(url):
            calls.append(url)
            if "wet_bulb" in url:
                raise FetchError("http_400", "interval")
            return fixtures.response("ifs", clock, 2, legacy=True)

        def cycle():
            Collector(cache, [sources.IFS], clock=lambda: clock, fetch=fetch, archive_sender=sender).cycle()

        cycle()
        self.assertEqual(len(calls), 1)
        self.assertIn("wet_bulb", calls[0])
        clock += sources.IFS.interval
        cycle()
        cycle()
        self.assertEqual(calls[1:], [sources.IFS.url(None)])
        with store.connect(cache) as db:
            self.assertIsNone(store.state(db, "ifs")["error"])
