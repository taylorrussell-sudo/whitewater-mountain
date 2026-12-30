"""Detached faults only, including coherent stale copies and cross-UTC-boundary ties."""
from datetime import datetime, timezone
import errno
import os
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

from season import BASE, US, a, b, frame, m, q, s

MODE = dict(version=2, runtime_commit=BASE)


def stamp(value):
    return int(datetime.fromisoformat(value).replace(tzinfo=timezone.utc).timestamp()*US)


class Boundaries(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.legacy = self.root/"legacy"
        a.prepare(self.legacy)
        self.t = stamp("2026-12-31T23:59:58")
        self.msg = q.packet("ifs", self.t, expanded=False)
        with a.connect(self.legacy, write=True) as db:
            for offset in (1, 2):
                a.record(db, self.legacy, self.msg, clock=lambda: (self.t+offset)*1000)
            self.assertEqual(db.execute("SELECT count(*) FROM revision").fetchone()[0], 1)
        self.before = m.audit(self.legacy)

    def folder(self):
        return Path(self.enterContext(TemporaryDirectory(dir=self.root)))

    def convert(self):
        root = self.folder()
        m.prepare_monthly(self.legacy, root, prefix_id=2, clock=lambda: (self.t+3)*1000)
        self.path = root/s.LAYOUT/s.CATALOG

    def add(self, t, msg):
        cat = s.rollover(self.path, s.load(self.path), t)
        file = self.path.parent / cat["active"]["name"]
        previous = {}
        for seal in cat["sealed"]:
            s.summary(previous, seal["sources"])
        with a.connect(file, write=True) as db:
            a.record(db, file, msg, version=2, after_id=cat["active"]["after_id"],
                     previous_retrieved=previous, clock=lambda: t*1000)

    def test_year_leap_late_and_repeat(self):
        self.convert()
        self.add(self.t+4, self.msg)
        january = stamp("2027-01-01")
        self.add(january, self.msg)
        with s.Reader(self.path) as reader:
            self.assertEqual(reader.select("ifs", self.t)[:3], (4, self.t, january))
            self.assertIsNone(reader.select("ifs", self.t-1))
        for date in ("2028-02-28", "2028-02-29", "2028-03-01"):
            t = stamp(date)
            self.add(t+1, q.packet("ifs", t))
        cat = s.load(self.path)
        self.assertEqual([entry["month"] for entry in cat["sealed"][1:]], ["2026-12", "2027-01", "2028-02"])
        self.assertEqual(cat["active"]["month"], "2028-03")
        audit = m.audit(self.path, prefix_id=2)
        self.assertEqual(audit["prefix_sha256"], self.before["history_sha256"])
        self.assertEqual(audit["sources"]["ifs"]["captures"], 7)
        self.assertEqual(audit["sources"]["ifs"]["cadence_gaps"], 3)
        self.assertEqual(audit["contracts"], {"1": 4, "2": 3})

    def test_nelson(self):
        local = ZoneInfo("America/Vancouver")
        for value, expected in (("2025-11-02T08:30", "01:30-0700"), ("2025-11-02T09:30", "01:30-0800"),
                                ("2026-03-08T09:59", "01:59-0800"), ("2026-03-08T10:00", "03:00-0700"),
                                ("2026-11-01T09:30", "02:30-0700"), ("2027-01-01", "17:00-0700")):
            self.assertEqual(q.fmt.utc(stamp(value)).astimezone(local).strftime("%H:%M%z"), expected)

    def test_enospc_during_publish_and_too_small_stage(self):
        fake = shutil.disk_usage(self.root)._replace(free=a.FREE_FLOOR+1)
        with patch.object(shutil, "disk_usage", return_value=fake):
            with self.assertRaisesRegex(ValueError, "headroom"):
                self.convert()
            with self.assertRaisesRegex(ValueError, "Insufficient"):
                b.snapshot(self.legacy, self.folder())
        original = os.replace

        def publish(src, dst):
            if Path(dst).name == s.CATALOG:
                raise OSError(errno.ENOSPC, "synthetic disk full")
            return original(src, dst)

        with patch.object(os, "replace", publish):
            with self.assertRaises(OSError) as error:
                self.convert()
            self.assertEqual(error.exception.errno, errno.ENOSPC)
        self.assertEqual(m.audit(self.legacy), self.before)
        self.convert()
        self.assertEqual(m.audit(self.path)["history_sha256"], self.before["history_sha256"])

    def test_sqlite_full(self):
        with a.connect(self.legacy, write=True) as db:
            pages = db.execute("PRAGMA page_count").fetchone()[0]
            msg = frame("ifs", self.t//US, 8, True, False)
            with self.assertRaises(sqlite3.OperationalError) as failure:
                a.record(db, self.legacy, msg, budget=pages*a.PAGE_SIZE+a.WAL_RESERVE)
            self.assertEqual(failure.exception.sqlite_errorcode, sqlite3.SQLITE_FULL)
        self.assertEqual(m.audit(self.legacy), self.before)

    def test_preservation_rejects_lost_last_repeat(self):
        def lose_last(left, right, deadline):
            with a.connect(right, write=True) as db, db:
                db.execute("DELETE FROM sighting WHERE id=2")
            parity(left, right, deadline)

        parity = m.parity
        with patch.object(m, "parity", lose_last):
            with self.assertRaisesRegex(ValueError, "differs"):
                self.convert()
        self.assertEqual(m.audit(self.legacy), self.before)

    def bundle(self):
        stage = self.folder()
        receipt = b.snapshot(self.path, stage, **MODE)
        for sealed in receipt["sealed"]:
            shutil.copy2(self.path.parent/sealed["name"], stage/sealed["name"])
        b.verify(stage, expected=receipt, layout="monthly", **MODE)
        return stage, receipt

    def test_stale_substituted_wrong_mode_and_missing(self):
        self.convert()
        stale, _ = self.bundle()
        self.add(self.t+5, self.msg)
        self.add(stamp("2027-01-01"), self.msg)
        latest, expected = self.bundle()
        opts = dict(MODE, expected=expected, layout="monthly")
        with self.assertRaises(ValueError):
            b.verify(stale, **opts)
        for name in (s.CATALOG, s.name(0), s.name(1), s.name(2), b.MANIFEST):
            for fault in ("omit", "mode", "damage", "substitute"):
                with self.subTest(name=name, fault=fault):
                    target = self.folder()
                    shutil.copytree(latest, target, dirs_exist_ok=True)
                    item = target/name
                    if fault == "omit":
                        item.unlink()
                    elif fault == "mode":
                        item.chmod(0o644)
                    elif fault == "damage":
                        data = item.read_bytes()
                        item.write_bytes(data[:-1] + bytes([data[-1]^1]))
                    else:
                        other = stale/name if name in (s.CATALOG, b.MANIFEST) else latest/s.name(int(name==s.name(0)))
                        shutil.copy2(other, item)
                    with self.assertRaises((OSError, ValueError, sqlite3.Error)):
                        b.verify(target, **opts)

    def test_process_death_mid_copy(self):
        stage = self.folder()
        pid = os.fork()
        if not pid:
            # Terminate after the sealed v1 snapshot, during construction of the working copy.
            def abandon(src, dst):
                with Path(dst).open("xb") as f:
                    f.write(Path(src).read_bytes()[:4096])
                    f.flush()
                os._exit(81)
            with patch.object(shutil, "copyfile", abandon):
                m.prepare_monthly(self.legacy, stage, prefix_id=2)
            os._exit(99)
        self.assertEqual(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), 81)
        self.assertEqual(m.audit(self.legacy), self.before)
        self.assertEqual(m.audit(stage/b.DATABASE), self.before)
        self.assertFalse((stage/s.LAYOUT).exists())
        self.convert()
        self.assertEqual(m.audit(self.path)["history_sha256"], self.before["history_sha256"])

    def test_process_death_around_catalog_replace(self):
        self.convert()
        self.add(self.t+4, self.msg)
        real_replace = os.replace
        for day, after in (("2027-01-01", False), ("2027-02-01", True)):
            before = m.audit(self.path)
            old = s.load(self.path)
            pid = os.fork()
            if not pid:
                def crash(src, dst):
                    if Path(dst) == self.path:
                        if after:
                            real_replace(src, dst)
                        os._exit(82)
                    real_replace(src, dst)
                with patch.object(os, "replace", crash):
                    s.rollover(self.path, old, stamp(day))
                os._exit(99)
            self.assertEqual(os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), 82)
            a.sync_directory(self.path.parent)
            current = s.load(self.path)
            self.assertEqual(current == old, not after)
            s.writer_inventory(self.path, current, verify=True)
            self.assertEqual(m.audit(self.path), before)
            self.add(stamp(day)+1, self.msg)
            audit = m.audit(self.path, prefix_id=before["last_sighting_id"])
            self.assertEqual(audit["prefix_sha256"], before["history_sha256"])
            self.assertEqual(audit["last_sighting_id"], before["last_sighting_id"]+1)
