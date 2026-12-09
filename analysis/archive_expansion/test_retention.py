"""Exercise policy grouping and encrypted recovery in disposable Restic repositories."""

import fcntl
import json
import os
import shutil
import subprocess
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from mountain_service import archive, archive_backup, archive_migration, archive_system
from mountain_service import archive_segments as segments
from . import fixtures
from .monthly_qualification import MODE, stamp
from .restic_growth import bytes_under

RESTIC = os.getenv("RESTIC_PATH") or shutil.which("restic")
SYSTEM = "raspberry-pi-system"
CATEGORIES = ("music-assistant", "home-assistant", "russell-calendar", SYSTEM)
HOST = "synthetic-pi"
PROTECT = "synthetic-acceptance"


@unittest.skipUnless(RESTIC, "Restic required for encrypted retention checks")
class RetentionTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.repo = self.root / "encrypted"
        self.password = self.root / "password"
        self.password.touch(mode=0o600)
        self.password.write_text(os.urandom(32).hex())
        self.cmd = ["/usr/bin/env", "-i", "PATH=/usr/bin:/bin", "TZ=UTC", "GOMAXPROCS=2",
                    str(Path(RESTIC).resolve()), "--no-cache", "--repo", str(self.repo),
                    "--password-file", str(self.password)]
        guard = self.enterContext((self.root / "system.lock").open("wb"))
        fcntl.flock(guard, fcntl.LOCK_EX)
        self.fd = guard.fileno()
        self.state = self.root / "archive-state"
        self.state.mkdir(mode=0o700)
        legacy = self.state / "archive.sqlite"
        archive.prepare(legacy)
        with archive.connect(legacy, write=True) as db:
            archive.record(db, legacy, fixtures.legacy_packet("ifs"))
        migration = self.state / "migration"
        migration.mkdir(mode=0o700)
        archive_migration.prepare_monthly(
            legacy, migration, clock=lambda: stamp(date(2026, 1, 29)) * 1000)
        (migration / segments.LAYOUT).rename(self.state / segments.LAYOUT)
        self.catalog = self.state / segments.LAYOUT / segments.CATALOG
        self.run_restic("init", "--repository-version", "2")

    def run_restic(self, *args, cwd=None, success=True):
        result = subprocess.run(
            [*self.cmd, *map(str, args)], cwd=cwd, check=success, capture_output=True, timeout=60)
        if not success:
            self.assertNotEqual(result.returncode, 0, result.stdout)
        return result.stdout

    def backup(self, directory, path, tag, when, *extra, protected=False):
        tags = ["--tag", PROTECT] if protected else []
        output = self.run_restic("backup", "--json", "--host", HOST, "--tag", tag, *tags,
                                 "--time", when, path, *extra, cwd=directory)
        summary = next(row for line in output.splitlines()
                       if (row := json.loads(line)).get("message_type") == "summary")
        return json.loads(self.run_restic("snapshots", "--json", summary["snapshot_id"]))[0]

    def snapshots(self):
        return json.loads(self.run_restic("snapshots", "--json"))

    def dry_run(self, *args):
        groups = json.loads(self.run_restic("forget", "--json", "--dry-run", *args))
        return groups, {entry["id"] for group in groups for entry in (group["remove"] or [])}

    def recover(self, checkpoint, *, absolute=False):
        snapshot, paths, manifest, audit, when = checkpoint
        with TemporaryDirectory(dir=self.root) as scratch:
            target = Path(scratch)
            system_dir = (next(Path(path) for path in snapshot["paths"] if Path(path).name == SYSTEM)
                          if absolute else Path("/") / SYSTEM)
            self.run_restic("restore", f"{snapshot['id']}:{system_dir}", "--verify", "--target", target)
            self.assertEqual((target / "mountain-config").read_text(), when)
        with TemporaryDirectory(dir=self.root) as scratch:
            bundle = archive_system.recover(self.cmd, snapshot["id"], paths, Path(scratch), 60, self.fd)
            archive_backup.verify(bundle, expected=manifest, layout="monthly", **MODE)
            self.assertEqual(archive_migration.audit(bundle / segments.CATALOG), audit)

    def capture(self, when, *, monthly=True, absolute=False, other_categories=False, protected=False):
        with TemporaryDirectory(dir=self.root, prefix="system-stage-") as stage:
            directory = Path(stage)
            for category in CATEGORIES if other_categories else (SYSTEM,):
                path = directory / category
                path.mkdir()
                (path / "mountain-config").write_text(when)
                if category != SYSTEM:
                    self.backup(directory, category, category, when)
            if not monthly:
                return self.backup(directory, SYSTEM, SYSTEM, when)["id"]

            with TemporaryDirectory(dir=self.state, prefix=".system-archive-") as work:
                bundle = Path(work)
                manifest = archive_backup.snapshot(self.catalog, bundle, **MODE)
                names = (archive_backup.MANIFEST, segments.CATALOG, manifest["active"]["name"])
                paths = [*(bundle / name for name in names),
                         *(self.catalog.parent / entry["name"] for entry in manifest["sealed"])]
                system_path = directory / SYSTEM if absolute else SYSTEM
                snapshot = self.backup(directory, system_path,
                                       SYSTEM, when, *paths, protected=protected)
                audit = archive_migration.audit(self.catalog)
                return snapshot, paths, manifest, audit, when

    def roll(self):
        when = stamp(date(2026, 2, 1))
        catalog = segments.rollover(self.catalog, segments.load(self.catalog), when)
        active = self.catalog.parent / catalog["active"]["name"]
        with archive.connect(active, write=True) as db:
            archive.record(db, active, fixtures.legacy_packet("hrdps"), version=2,
                           after_id=catalog["active"]["after_id"], clock=lambda: when * 1000)

    def test_grouping_across_rollover_and_exact_recovery_after_prune(self):
        base = self.capture("2026-01-31 22:30:00", monthly=False)
        base_newer = self.capture("2026-01-31 23:00:00", monthly=False)
        before = self.capture("2026-01-31 23:30:00", protected=True, other_categories=True)
        self.roll()
        middle = self.capture("2026-02-01 00:00:00", other_categories=True)
        latest = self.capture("2026-02-01 00:30:00", other_categories=True)
        other_ids = {entry["id"] for entry in self.snapshots() if SYSTEM not in entry["tags"]}
        self.assertEqual(len(other_ids), 9)
        before_snapshot, middle_snapshot, latest_snapshot = (proof[0] for proof in (before, middle, latest))
        self.assertEqual(len(latest_snapshot["paths"]), len(before_snapshot["paths"]) + 1)
        stable = set(middle_snapshot["paths"]) & set(latest_snapshot["paths"])
        self.assertEqual(stable, {str(path) for path in latest[1][3:]})
        self.assertEqual(len(set(before_snapshot["paths"]) & stable), 1)

        selection = ("--host", HOST, "--tag", SYSTEM, "--keep-last", "2", "--keep-tag", PROTECT)
        default, default_removed = self.dry_run(*selection)
        self.assertEqual(len(default), 5)
        self.assertEqual(default_removed, set())
        self.assertEqual(self.dry_run("--tag", SYSTEM, "--keep-last", "1")[1], set())
        broad, broad_removed = self.dry_run("--group-by", "host", "--keep-last", "2")
        self.assertEqual(len(broad), 1)
        self.assertTrue(other_ids & broad_removed)
        category, category_removed = self.dry_run("--group-by", "host,tags", "--keep-last", "2")
        self.assertEqual(len(category), 5)  # Four categories plus the specially tagged System checkpoint.
        self.assertEqual(category_removed & {base, base_newer}, {base, base_newer})
        proposed, proposed_removed = self.dry_run(*selection, "--group-by", "host")
        self.assertEqual(len(proposed), 1)
        self.assertEqual(proposed_removed, {base, base_newer})
        # The protection tag matters for the System receipt just before rollover.
        self.assertIn(before_snapshot["id"], self.dry_run(
            "--host", HOST, "--tag", SYSTEM, "--group-by", "host", "--keep-last", "2")[1])

        keep = {entry["id"] for entry in self.snapshots()} - proposed_removed
        before_bytes = bytes_under(self.repo)
        self.run_restic("forget", *selection, "--group-by", "host")
        self.run_restic("prune", "--max-unused", "0")
        self.assertEqual({entry["id"] for entry in self.snapshots()}, keep)
        self.assertLess(bytes_under(self.repo), before_bytes)
        self.run_restic("check", "--read-data")
        for checkpoint in (before, middle, latest):
            self.recover(checkpoint)
        with TemporaryDirectory(dir=self.root) as scratch:
            self.run_restic("restore", f"{base}:/{SYSTEM}", "--target", scratch, success=False)

    def test_absolute_system_root_is_another_random_path(self):
        first = self.capture("2026-01-31 23:00:00", absolute=True)
        second = self.capture("2026-01-31 23:30:00", absolute=True)
        self.assertEqual(set(first[0]["paths"]) & set(second[0]["paths"]), {str(first[1][-1])})
        groups, removed = self.dry_run("--tag", SYSTEM, "--keep-last", "1")
        self.assertEqual(len(groups), 2)
        self.assertEqual(removed, set())
        self.recover(second, absolute=True)

    def test_sealed_ciphertext_damage_can_escape_metadata_and_active_checks(self):
        self.roll()
        checkpoint = self.capture("2026-02-01 00:30:00")
        self.recover(checkpoint)
        snapshot, paths, manifest, _, _ = checkpoint
        identifier = snapshot["id"]
        legacy = paths[3]
        tree_ref = f"{identifier}:{legacy.parent}"
        tree = json.loads(self.run_restic("cat", "tree", tree_ref))
        blob_id = next(node for node in tree["nodes"] if node["name"] == legacy.name)["content"][0]
        location = next(
            (pack["id"], blob["offset"])
            for index in self.run_restic("list", "index").decode().splitlines()
            for pack in json.loads(self.run_restic("cat", "index", index))["packs"]
            for blob in pack["blobs"] if blob["id"] == blob_id)
        pack_id, offset = location
        pack = self.repo / "data" / pack_id[:2] / pack_id
        pack.chmod(0o600)
        with pack.open("r+b") as data:
            data.seek(offset)
            first_byte = data.read(1)
            data.seek(offset)
            data.write(bytes([first_byte[0] ^ 1]))

        # All metadata and pack filenames/sizes survive a same-length corruption.
        self.run_restic("check")
        selected = {path.name for path in paths[:3]}
        with TemporaryDirectory(dir=self.root) as scratch:
            self.run_restic("restore", f"{identifier}:{paths[0].parent}", "--verify", "--target", scratch)
            self.assertEqual({path.name for path in Path(scratch).iterdir()}, selected)
            active = Path(scratch) / manifest["active"]["name"]
            with archive.connect(active) as db:
                self.assertEqual(archive.validate(db, full=True, versions=(2,)), manifest["archive_uuid"])
            self.assertEqual(archive_backup.checksum(active, float("inf")), manifest["active"]["sha256"])
        self.run_restic("check", "--read-data", success=False)
        with self.assertRaises(subprocess.CalledProcessError):
            self.recover(checkpoint)
        pack.unlink()
        self.run_restic("check", success=False)
