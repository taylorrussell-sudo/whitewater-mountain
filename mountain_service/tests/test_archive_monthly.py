"""Fault and compatibility checks for real monthly SQLite segments."""

import os
import shutil
import socket
import threading
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from analysis.archive_expansion import fixtures
from mountain_service import archive, archive_backup, archive_migration, archive_segments as segments
from mountain_service.archive_writer import Writer
from mountain_service.tests.test_archive_acceptance import packet

PIN = fixtures.PIN_V2


def stamp(month, day=1):
    return int(datetime(2026, month, day, tzinfo=timezone.utc).timestamp()) * 1_000_000


class MonthlyTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.legacy = self.root / "archive.sqlite"
        archive.prepare(self.legacy)
        self.a = packet("ifs", stamp(1), expanded=False)
        self.b = packet("ifs", stamp(1, 2), expanded=True)
        with archive.connect(self.legacy, write=True) as db:
            archive.record(db, self.legacy, self.a, clock=lambda: stamp(1) * 1000)
        self.original = archive_migration.audit(self.legacy)
        self.prepared = self.root / "prepared"
        self.prepared.mkdir(mode=0o700)
        archive_migration.prepare_monthly(self.legacy, self.prepared, clock=lambda: stamp(1, 2) * 1000)
        self.path = self.prepared / segments.LAYOUT / segments.CATALOG

    def append(self, data, ingested, **options):
        active = segments.load(self.path)["active"]
        path = self.path.parent / active["name"]
        with archive.connect(path, write=True) as db:
            return archive.record(db, path, data, clock=lambda: ingested * 1000,
                                  version=2, after_id=active["after_id"], **options)

    def rotate(self, when):
        return segments.rollover(self.path, segments.load(self.path), when)

    def test_late_ties_reversions_gaps_and_parity(self):
        first = archive.as_of(self.legacy, "ifs", stamp(1))
        self.assertEqual(archive.as_of(self.path, "ifs", stamp(1)), first)
        self.append(self.b, stamp(1, 2))
        self.rotate(stamp(2))
        self.append(self.a, stamp(2))
        self.append(self.b, stamp(2))
        self.append(packet("hrdps", stamp(1), expanded=False), stamp(2))
        self.rotate(stamp(3))
        self.append(self.a, stamp(3))
        self.assertEqual(archive.as_of(self.path, "ifs", stamp(1))["ingested_us"], stamp(3))
        self.assertEqual(archive.as_of(self.path, "ifs", stamp(3))["revision"]["contract"], 2)
        changed = self.append(packet("ifs", stamp(1, 3), expanded=False), stamp(3),
                              previous_retrieved={"ifs": {"last_retrieved_us": stamp(1, 2)}})
        self.assertEqual(changed[-1], 86400)
        self.assertIsNone(archive.as_of(self.path, "ifs", stamp(1) - 1))
        audit = archive_migration.audit(self.path, prefix_id=1)
        self.assertEqual(audit["last_sighting_id"], 7)
        self.assertEqual(audit["prefix_sha256"], self.original["history_sha256"])
        self.assertEqual(audit["contracts"], {"1": 5, "2": 2})
        with segments.Reader(self.path) as reader:
            self.assertEqual(reader.select("ifs", stamp(1))[0], 6)
            self.assertEqual(reader.watermarks(), audit["sources"])

    def test_interrupted_publication_and_orphan_recovery(self):
        self.append(self.b, stamp(1, 2))
        catalog = segments.load(self.path)
        with patch.object(segments, "write_catalog", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.rotate(stamp(2))
        self.assertEqual(segments.load(self.path), catalog)
        self.assertEqual(segments.load(self.path)["active"]["name"], segments.name(1))
        segments.writer_inventory(self.path, catalog, verify=True)
        successor = self.path.parent / segments.name(2)
        inode = successor.stat().st_ino
        publish = segments.write_catalog

        def interrupt_after_publication(*args):
            publish(*args)
            raise KeyboardInterrupt

        with patch.object(segments, "write_catalog", side_effect=interrupt_after_publication):
            with self.assertRaises(KeyboardInterrupt):
                self.rotate(stamp(2))
        self.assertEqual(self.rotate(stamp(2))["active"]["name"], successor.name)
        self.assertEqual(successor.stat().st_ino, inode)
        self.append(self.a, stamp(2))
        self.assertEqual(archive_migration.audit(self.path)["last_sighting_id"], 3)

    def test_snapshot_captured_before_publication_uses_one_generation(self):
        self.append(self.b, stamp(1, 2))
        staged = self.root / "staged"
        staged.mkdir(mode=0o700)
        old = segments.load(self.path)
        load_inventory = segments.writer_inventory

        def roll_after_inventory(*args, **kwargs):
            files = load_inventory(*args, **kwargs)
            self.rotate(stamp(2))
            self.append(self.a, stamp(2))
            return files

        mode = {"version": 2, "runtime_commit": PIN}
        with patch.object(segments, "writer_inventory", side_effect=roll_after_inventory):
            manifest = archive_backup.snapshot(self.path, staged, **mode)
        self.assertEqual(manifest["active"]["name"], old["active"]["name"])
        self.assertEqual(manifest["active"]["last_id"], 2)
        for entry in manifest["sealed"]:
            target = staged / entry["name"]
            shutil.copyfile(self.path.parent / target.name, target)
            target.chmod(0o600)
        archive_backup.verify(staged, expected=manifest, layout="monthly", **mode)
        self.assertEqual(archive_migration.audit(staged / segments.CATALOG)["last_sighting_id"], 2)
        self.assertEqual(archive_migration.audit(self.path)["last_sighting_id"], 3)
        self.assertEqual(self.rotate(stamp(1))["active"]["month"], "2026-02")

    def test_held_reader_and_disk_floor_leave_catalog_intact(self):
        catalog = segments.load(self.path)
        active = self.path.parent / catalog["active"]["name"]
        with archive.connect(active, write=True) as writer, archive.connect(active) as reader:
            archive.configure_writer(writer, version=2)
            reader.execute("BEGIN")
            reader.execute("SELECT count(*) FROM sighting").fetchone()
            archive.record(writer, active, self.b, version=2, after_id=1, clock=lambda: stamp(1, 2) * 1000)
            with self.assertRaisesRegex(archive.Paused, "rollover_reader_held"):
                self.rotate(stamp(2))
            self.assertEqual(segments.load(self.path), catalog)
        with self.assertRaisesRegex(archive.Paused, "rollover_low_disk"):
            segments.rollover(self.path, catalog, stamp(2), free_floor=10**15)
        self.assertEqual(self.rotate(stamp(2))["active"]["after_id"], 2)

    def test_queued_frames_stay_on_socket_during_rollover(self):
        now = stamp(1, 2)
        stop = threading.Event()
        entered, proceed = threading.Event(), threading.Event()
        writer = Writer(self.path, version=2, pin=PIN)
        address = writer.state_directory / "ingest.sock"
        original = segments.rollover

        def block(*args, **kwargs):
            if args[2] == stamp(2):
                entered.set()
                self.assertTrue(proceed.wait(5))
            return original(*args, **kwargs)

        def wait(predicate):
            deadline = time.monotonic() + 8
            while not predicate():
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.01)

        with patch.object(time, "time_ns", side_effect=lambda: now * 1000), patch.object(segments, "rollover", block):
            worker = threading.Thread(target=writer.serve, args=(address, stop), daemon=True)
            worker.start()
            try:
                wait(lambda: writer.state == "ready")
                now = stamp(2)
                with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM | socket.SOCK_NONBLOCK) as client:
                    client.sendto(self.a, os.fspath(address))
                    self.assertTrue(entered.wait(5))
                    client.sendto(self.b, os.fspath(address))
                proceed.set()
                wait(lambda: writer.sources["ifs"]["captures"] == 3)
                self.assertFalse(writer.drops)
            finally:
                proceed.set()
                stop.set()
                worker.join(5)
        self.assertFalse(worker.is_alive())
        with segments.Reader(self.path) as reader:
            self.assertEqual(reader.identity()["last_sighting_id"], 3)
            self.assertEqual(reader.select("ifs", stamp(2))[1:3], (stamp(1, 2), stamp(2)))

    def test_missing_or_inconsistent_recovery_artifacts_fail(self):
        self.append(self.b, stamp(1, 2))
        self.rotate(stamp(2))
        staged = self.root / "saved"
        staged.mkdir(mode=0o700)
        mode = {"version": 2, "runtime_commit": PIN}
        manifest = archive_backup.snapshot(self.path, staged, **mode)
        for entry in manifest["sealed"]:
            shutil.copyfile(self.path.parent / entry["name"], staged / entry["name"])
            (staged / entry["name"]).chmod(0o600)
        self.assertEqual(archive_backup.verify(staged, layout="monthly", **mode), manifest)
        self.assertEqual(archive_migration.audit(staged / segments.CATALOG), archive_migration.audit(self.path))
        for name in (segments.CATALOG, manifest["active"]["name"], manifest["sealed"][0]["name"]):
            file = staged / name
            prior = file.read_bytes()
            file.unlink()
            with self.assertRaises((OSError, ValueError)):
                archive_backup.verify(staged, layout="monthly", **mode)
            file.write_bytes(b"!" + prior[1:])
            file.chmod(0o600)
            with self.assertRaises(ValueError):
                archive_backup.verify(staged, layout="monthly", **mode)
            file.write_bytes(prior)
        path = staged / segments.CATALOG
        catalog = segments.load(path)
        segments.write_catalog(path, {**catalog, "version": segments.VERSION + 1})
        with self.assertRaisesRegex(ValueError, "catalog checksum, identity or version"):
            archive_backup.verify(staged, layout="monthly", **mode)
        catalog["active"]["after_id"] = 0
        segments.write_catalog(path, catalog)
        with self.assertRaisesRegex(ValueError, "sequence"):
            archive_backup.verify(staged, layout="monthly", **mode)
