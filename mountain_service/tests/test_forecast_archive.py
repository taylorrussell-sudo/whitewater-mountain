"""Synthetic collection, fault isolation, online backup and recovery checks."""

import fcntl
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import unittest
from collections import namedtuple
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from unittest.mock import patch
from urllib.request import urlopen

from mountain_service import archive, archive_backup, archive_system, store
from mountain_service.api import LocalAPI
from mountain_service.archive_writer import Sender, Writer
from mountain_service.collect import Collector
from mountain_service.sources import FORECAST_FIELDS, HRDPS, IFS
from mountain_service.tests.test_service import ANCHOR, forecast

RESTIC = os.environ.get("RESTIC_PATH") or shutil.which("restic")
MICRO = 1_000_000


def capture(source=IFS, at=ANCHOR, *, temperature=-4.5):
    payload = forecast(now=at, hours=source.hours - 1)
    payload[0]["hourly"]["temperature_2m"][0] = temperature
    payload[1]["hourly"]["snowfall"][-1] = None
    now = datetime.fromtimestamp(at, timezone.utc)
    return archive.envelope(source, source.url(now), source.normalize(payload, now), int(at * MICRO))


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.path = self.root / "archive.sqlite"
        self.address = self.root / "ingest.sock"

    def wait_for(self, predicate):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            value = predicate()
            if value:
                return value
            time.sleep(0.02)
        self.fail("Timed out waiting for archive state")

    def status(self):
        try:
            return json.loads((self.root / "status.json").read_text())
        except FileNotFoundError:
            return {}

    @contextmanager
    def writer(self, **options):
        stop = Event()
        worker = Thread(target=Writer(self.path, **options).serve, args=(self.address, stop), daemon=True)
        worker.start()
        try:
            self.wait_for(self.address.exists)
            yield
        finally:
            stop.set()
            worker.join(timeout=5)
            self.assertFalse(worker.is_alive())
            self.assertFalse(self.address.exists())

    def live_cycle(self, sender=None, *, now=ANCHOR, expected_requests=2):
        path = self.root / "cache.sqlite"
        store.prepare(path)
        calls = []

        def fetch(url):
            calls.append(url)
            return forecast(now, 48)

        collector = Collector(path, (IFS, HRDPS), lambda: now, fetch, archive_sender=sender)
        collector.cycle()
        self.assertEqual(len(calls), expected_requests)
        with LocalAPI(0, path, {"ifs", "hrdps"}, Event(), lambda: now, collector=collector) as api:
            worker = Thread(target=api.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
            worker.start()
            try:
                with urlopen(f"http://127.0.0.1:{api.server_port}/", timeout=3) as response:
                    self.assertEqual(response.status, 200)
                with urlopen(f"http://127.0.0.1:{api.server_port}/v1/weather", timeout=3) as response:
                    self.assertEqual(json.load(response)["sources"]["ifs"]["status"], "fresh")
            finally:
                api.shutdown()
                worker.join(timeout=3)

    def make_archive(self):
        archive.prepare(self.path)
        return archive.connect(self.path, write=True)

    def send(self, sender, *, now=ANCHOR):
        self.live_cycle(sender, now=now)

    def test_opt_out_is_independent_and_writer_unavailable_drops(self):
        self.live_cycle()
        self.assertFalse(self.path.exists())
        sender = Sender(str(self.address))
        self.addCleanup(lambda: sender.socket and sender.socket.close())
        self.send(sender, now=ANCHOR + IFS.interval)
        self.assertEqual(sender.drops, {("ifs", "writer_unavailable"): 1, ("hrdps", "writer_unavailable"): 1})
        with self.assertLogs(level="WARNING") as logs:
            sender.report_drops()
        self.assertIn("ifs/writer_unavailable", logs.output[0])
        self.assertFalse(self.path.exists())

    def test_real_socket_queue_full_keeps_live_dashboard_available(self):
        sender = Sender(str(self.address))
        self.addCleanup(lambda: sender.socket and sender.socket.close())
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as receiver:
            receiver.bind(str(self.address))
            receiver.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
            sender.socket = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM | socket.SOCK_NONBLOCK)
            for _ in range(1024):
                try:
                    sender.socket.sendto(b"fill", str(self.address))
                except BlockingIOError:
                    break
            else:
                self.fail("The Unix datagram queue did not saturate")
            self.send(sender)
            self.assertEqual(sender.drops, {("ifs", "queue_full"): 1, ("hrdps", "queue_full"): 1})

    def test_writer_records_only_successes_and_resumes_after_lock(self):
        sender = Sender(str(self.address))
        self.addCleanup(lambda: sender.socket and sender.socket.close())
        with patch("mountain_service.archive_writer.STATUS_INTERVAL", 0.01), self.writer():
            self.wait_for(lambda: self.status().get("status") == "ready")
            with archive.connect(self.path, write=True) as lock:
                lock.execute("BEGIN IMMEDIATE")
                self.send(sender)
                self.wait_for(lambda: self.status().get("writer_drops_since_start", {}).get("database_locked") == 2)
            self.send(sender, now=ANCHOR + 2 * IFS.interval)
            self.wait_for(lambda: archive.as_of(self.path, "hrdps", (ANCHOR + 2 * IFS.interval) * MICRO))
        self.assertEqual(self.status()["sources"]["ifs"]["captures"], 1)
        self.assertEqual(self.status()["writer_drops_since_start"]["database_locked"], 2)
        for path in (self.path, self.root / "writer.lock", self.root / "status.json"):
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_corrupt_archive_is_preserved_and_live_dashboard_works(self):
        self.path.write_bytes(b"malformed database")
        self.path.chmod(0o600)
        sender = Sender(str(self.address))
        self.addCleanup(lambda: sender.socket and sender.socket.close())
        with self.writer():
            self.send(sender)
            self.wait_for(lambda: self.status().get("status") == "check_database_and_permissions")
        self.assertEqual(self.status()["writer_drops_since_start"]["check_database_and_permissions"], 2)
        self.assertEqual(self.path.read_bytes(), b"malformed database")

    def test_capacity_and_low_disk_pause_without_touching_cache(self):
        sender = Sender(str(self.address))
        self.addCleanup(lambda: sender.socket and sender.socket.close())
        with self.writer(budget=archive.WAL_RESERVE + 2 * archive.PAGE_SIZE):
            self.send(sender)
            self.wait_for(lambda: self.status().get("status") == "capacity")
        self.assertLessEqual(archive.size(self.path), archive.WAL_RESERVE + 2 * archive.PAGE_SIZE)
        with archive.connect(self.path) as db:
            self.assertEqual(archive.watermarks(db), {})
        Usage = namedtuple("Usage", "total used free")
        with patch("mountain_service.archive.shutil.disk_usage", return_value=Usage(100, 99, 1)):
            with self.writer():
                self.send(sender, now=ANCHOR + IFS.interval)
                self.wait_for(lambda: self.status().get("status") == "low_disk")
        with archive.connect(self.path) as db:
            self.assertEqual(archive.watermarks(db), {})

    def test_revisions_repeats_reversions_metadata_and_as_of(self):
        first = capture()
        changed = capture(at=ANCHOR + 1, temperature=2.0)
        with self.make_archive() as db:
            archive.configure_writer(db)
            archive.record(db, self.path, first)
            for at, data in ((ANCHOR + 1, changed), (ANCHOR + 2, changed),
                             (ANCHOR + 2 * IFS.interval, first)):
                packet = json.loads(data)
                packet["retrieved_us"] = at * MICRO
                archive.record(db, self.path, store.encode(packet).encode())
            archive.record(db, self.path, capture(HRDPS))
            self.assertEqual(db.execute("SELECT count(*) FROM revision").fetchone()[0], 3)
            self.assertEqual(archive.watermarks(db)["ifs"]["captures"], 4)
            self.assertEqual(archive.watermarks(db)["ifs"]["cadence_gaps"], 0)
            archive.record(db, self.path, capture(at=ANCHOR + 4 * IFS.interval))
            self.assertEqual(archive.watermarks(db)["ifs"]["cadence_gaps"], 1)
        self.assertIsNone(archive.as_of(self.path, "ifs", ANCHOR * MICRO - 1))
        original = archive.as_of(self.path, "ifs", ANCHOR * MICRO + MICRO - 1)
        revision = original["revision"]
        self.assertEqual(revision["forecast"]["points"]["lodge"]["values"]["temperature_2m"][0], -4.5)
        self.assertIsNone(revision["forecast"]["points"]["nelson"]["values"]["snowfall"][-1])
        self.assertIsNone(revision["forecast"]["model_issued_at"])
        self.assertEqual(revision["forecast"]["units"]["snowfall"], "cm")
        self.assertEqual(revision["valid_intervals"]["snowfall"], [-3600, 0])
        self.assertIn("models=ecmwf_ifs", revision["request"])
        self.assertIn("licence", revision["provenance"])
        point = revision["forecast"]["points"]["lodge"]
        self.assertEqual(point["requested_point"]["elevation"], point["returned_point"]["elevation"])
        newer = archive.as_of(self.path, "ifs", (ANCHOR + 2) * MICRO)
        self.assertEqual(newer["retrieved_us"], (ANCHOR + 2) * MICRO)
        self.assertEqual(newer["revision"]["forecast"]["points"]["lodge"]["values"]["temperature_2m"][0], 2.0)
        reverted = archive.as_of(self.path, "ifs", (ANCHOR + 2 * IFS.interval) * MICRO)
        self.assertEqual(original["revision_sha256"], reverted["revision_sha256"])
        self.assertEqual(archive.as_of(self.path, "hrdps", ANCHOR * MICRO)["revision"]["forecast"]["model"],
                         HRDPS.model)

    def test_interrupted_writer_recovers_committed_data_and_stale_socket(self):
        command = [sys.executable, "-B", "-m", "mountain_service.forecast_archive", "writer", str(self.path)]
        proc = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            self.wait_for(self.address.exists)
            with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sender:
                sender.sendto(capture(), str(self.address))
            self.wait_for(lambda: self.path.exists() and archive.wal_size(self.path) > 32
                          and archive.as_of(self.path, "ifs", ANCHOR * MICRO))
        finally:
            proc.kill()
            proc.wait(timeout=5)
        self.assertTrue(self.address.exists())
        self.assertGreater(archive.wal_size(self.path), 32)
        stale = self.status()["report_at"]
        with self.writer():
            self.wait_for(lambda: self.status().get("report_at") != stale
                          and self.status().get("sources", {}).get("ifs", {}).get("captures") == 1)
        self.assertEqual(archive.as_of(self.path, "ifs", ANCHOR * MICRO)["retrieved_us"], ANCHOR * MICRO)

    def test_all_unavailable_forecast_is_not_handed_off(self):
        sender = Sender(str(self.address))
        cache = self.root / "cache.sqlite"
        store.prepare(cache)
        payload = forecast()
        for point in payload:
            for field in FORECAST_FIELDS:
                point["hourly"][field] = [None] * 48
        collector = Collector(cache, (IFS,), lambda: ANCHOR, lambda url: payload, archive_sender=sender)
        collector.cycle()
        self.assertIsNone(sender.socket)
        with store.connect(cache) as db:
            self.assertEqual(store.state(db, "ifs")["error"], "no_data")

    def test_online_snapshot_includes_committed_wal_excludes_open_transaction(self):
        with self.make_archive() as db:
            archive.configure_writer(db)
            archive.record(db, self.path, capture())
            self.assertGreater(archive.wal_size(self.path), 0)
            db.execute("INSERT INTO sighting(source,retrieved_us,ingested_us,revision_hash)"
                       " SELECT source,retrieved_us+1,ingested_us,revision_hash FROM sighting")
            with TemporaryDirectory() as directory:
                staged = Path(directory)
                manifest = archive_backup.snapshot(self.path, staged)
                self.assertEqual(manifest["source_watermarks"]["ifs"]["captures"], 1)
                self.assertEqual(archive_backup.verify(staged), manifest)
                path = staged / archive_backup.DATABASE
                path.chmod(0o644)
                with self.assertRaisesRegex(ValueError, "owner-only"):
                    archive_backup.verify(staged)
                path.chmod(0o600)
                with path.open("ab") as file:
                    file.write(b"changed")
                with self.assertRaisesRegex(ValueError, "checksum"):
                    archive_backup.verify(staged)

    def test_snapshot_rejects_disposable_cache_identity(self):
        store.prepare(self.path)
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "archive identity"):
                archive_backup.snapshot(self.path, Path(directory))

    def test_lock_guard_rejects_unheld_and_separately_opened_lock(self):
        lock = self.root / "system.lock"
        with lock.open("w") as holder, lock.open("r") as contender:
            with self.assertRaisesRegex(ValueError, "lock is missing"):
                archive_system.require_lock(lock, holder.fileno())
            fcntl.flock(holder, fcntl.LOCK_EX)
            archive_system.require_lock(lock, holder.fileno())
            with self.assertRaises(BlockingIOError):
                archive_system.require_lock(lock, contender.fileno())

    @unittest.skipUnless(RESTIC, "Restic binary needed for isolated repository recovery")
    def test_system_restic_selective_restore_and_archive_failure(self):
        password = self.root / "fixture-password"
        password.write_text("isolated-synthetic-repository\n")
        password.chmod(0o600)
        scratch = self.root / "scratch"
        scratch.mkdir(mode=0o700)
        config = self.root / "service.env"
        config.write_text("# synthetic System settings\n")
        other = self.root / "other"
        other.write_text("# synthetic category contents\n")
        lock = self.root / "system.lock"
        command = [RESTIC, "--no-cache", "-r", str(self.root / "restic"), "--password-file", str(password)]
        subprocess.run([*command, "init"], capture_output=True, check=True, timeout=30)
        for category in ("Calendar", "Music", "Home Assistant"):
            subprocess.run([*command, "backup", "--tag", category, str(other)],
                           capture_output=True, check=True, timeout=30)
        with lock.open("w") as holder, self.make_archive() as db:
            fcntl.flock(holder, fcntl.LOCK_EX)
            archive.configure_writer(db)
            archive.record(db, self.path, capture())
            self.assertGreater(archive.wal_size(self.path), 0)
            invocation = (self.path, scratch, lock, holder.fileno(), command)
            self.assertEqual(archive_system.backup(*invocation, ["--tag", "System", str(config)]), 0)
            status_file = scratch / "backup-status.json"
            verified = json.loads(status_file.read_text())["last_verified"]
            with TemporaryDirectory() as target:
                restored = archive_system.recover(command, verified["snapshot_id"],
                                                  list(map(Path, verified["paths"])),
                                                  Path(target), 30, holder.fileno())
                archive_backup.verify(restored, expected=verified["manifest"])
                replay = archive.as_of(restored / archive_backup.DATABASE, "ifs", ANCHOR * MICRO)
                self.assertEqual(replay["retrieved_us"], ANCHOR * MICRO)
            self.assertEqual(archive_system.backup(*invocation,
                             ["--tag", "System", "--exclude", archive_backup.MANIFEST, str(config)]),
                             archive_system.ARCHIVE_FAILED)
            self.assertTrue(json.loads(status_file.read_text())["status"].startswith("verification_failed"))
            self.assertEqual(archive_system.backup(self.path, self.root / "missing-scratch", lock,
                                                  holder.fileno(), command, ["--tag", "System", str(config)]),
                             archive_system.ARCHIVE_FAILED)
        missing = self.root / "missing.sqlite"
        with lock.open("r") as holder:
            fcntl.flock(holder, fcntl.LOCK_EX)
            # Enter through the same CLI and inherited descriptor used by the candidate job.
            run = subprocess.run([sys.executable, "-B", "-m", "mountain_service.archive_system",
                                  "--source", str(missing), "--scratch", str(scratch), "--lock", str(lock),
                                  "--timeout", "30", "--configuration-root", str(self.root),
                                  "--lock-fd", str(holder.fileno()), "--restic", RESTIC,
                                  *("--restic-arg=" + arg for arg in command[1:]),
                                  "--", "--tag", "System", str(config)], capture_output=True,
                                 timeout=30, pass_fds=(holder.fileno(),))
        self.assertEqual(run.returncode, archive_system.ARCHIVE_FAILED, run.stderr)
        self.assertIn(b"base System backup completed", run.stderr)
        failed = json.loads(status_file.read_text())
        self.assertTrue(failed["status"].startswith("staging_failed"))
        self.assertEqual(failed["last_verified"], verified)
        snapshots = json.loads(subprocess.check_output([*command, "snapshots", "--json"], timeout=30))
        self.assertCountEqual([snapshot["tags"][0] for snapshot in snapshots],
                              ["Calendar", "Music", "Home Assistant", "System", "System", "System", "System"])
        self.assertEqual(list(self.root.glob(".system-archive-*")), [])
