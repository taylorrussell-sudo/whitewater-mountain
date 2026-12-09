"""Regression checks using only a synthetic backup job and scratch Restic."""

import fcntl
import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("archive_adapter", REPO / "deploy/pi/archive_adapter.py")
adapter = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = adapter
spec.loader.exec_module(adapter)
upgrade = adapter.upgrade
RESTIC = os.getenv("RESTIC_PATH") or shutil.which("restic")
COMMIT = "a" * 40


def fixture(layout, root):
    # No production script, paths to credentials, or other configuration.
    return f'''#!/bin/bash
set -Eeuo pipefail
umask 077
LOCK_FILE="{layout.lock}"
STAGE=""
trace="{root / 'trace'}"
log() {{ printf '%s\\n' "$*" >> "$trace"; }}
finish() {{
  local code=$?
  log "fixture recovery timer preserved: $code"
  if [[ -n "$STAGE" ]]; then rm -rf -- "$STAGE"; fi
}}
trap finish EXIT
stage_system_configuration() {{
  log "Staging Raspberry Pi system configuration"

  local target="$STAGE/raspberry-pi-system"
  mkdir -p "$target/etc/whitewater-mountain" "$target/etc/systemd/system" "$target/usr/local/sbin"
  cp -p "{layout.config}/service.env" "{layout.config}/release.txt" "$target/etc/whitewater-mountain/"
  cp -pr "{layout.units}/." "$target/etc/systemd/system/"
  cp -p "{layout.script}" "$target/usr/local/sbin/russell-pi-backup"
}}
backup_to_drive() {{
  export RESTIC_REPOSITORY="$FIXTURE_REPO"
  export RESTIC_PASSWORD_FILE="$FIXTURE_PASSWORD"
  export FIXTURE_CREDENTIAL_CONTEXT="synthetic"
{adapter.LOOP}
}}
{adapter.LOCK}
STAGE="$(mktemp -d {root}/russell-backup-stage.XXXXXXXX)"
mkdir "$STAGE/music-assistant" "$STAGE/home-assistant" "$STAGE/russell-calendar"
stage_system_configuration
backup_to_drive
'''.encode()


class FakeHost:
    def __init__(self):
        self.running = False
        self.boot = False
        self.events = []
        self.captures = {}
        self.fail_start = False
        self.fail_restart = False

    def check_backup(self):
        pass

    def backup_idle(self, job):
        pass

    def environment(self, expected):
        self.events.append(("env", bool(expected)))

    def show_value(self, unit, prop):
        if prop == "LoadState":
            return "not-found"
        return "enabled" if self.boot else "disabled"

    def state(self, unit):
        return "active" if self.running else "inactive"

    def command(self, *args, timeout=None):
        self.events.append(args)
        if args[:2] == ("/bin/bash", "-n"):
            subprocess.run(args, check=True, timeout=5)
        if "enable" in args:
            self.boot = True
        if "disable" in args:
            self.boot = self.running = False
        if "restart" in args and self.fail_restart:
            raise upgrade.UpgradeError("synthetic restart interrupted")

    def start(self, unit):
        if self.fail_start:
            raise KeyboardInterrupt
        self.running = True

    def status(self, pin, db, *, wait):
        return {"sources": self.captures}

    def healthy(self, *args):
        pass


class AdapterTest(unittest.TestCase):
    def setUp(self):
        fixture_root = TemporaryDirectory(dir=REPO)
        self.addCleanup(fixture_root.cleanup)
        self.root = Path(fixture_root.name)
        self.paths = p = adapter.Layout(*(self.root / name for name in
            ("app", "etc", "units", "script", "wrapper", "lock", "archive", "private")))
        for directory in (p.app, p.app / "releases", p.config, p.units, p.state):
            directory.mkdir(mode=0o700)
        (p.app / "releases" / "application").mkdir()
        (p.app / "current").symlink_to("releases/application")
        script = fixture(p, self.root)
        p.script.write_bytes(script)
        p.script.chmod(0o700)
        p.wrapper.write_text("# synthetic operator wrapper\n")
        p.lock.touch(mode=0o600)
        (p.config / "service.env").write_text("MOUNTAIN_API_PORT=8765\n")
        (p.config / "service.env").chmod(0o600)
        (p.config / "release.txt").write_text("synthetic reviewed app record\n")
        (p.units / adapter.APP).write_text("# synthetic app unit\n")
        upgrade.write_json(p.app / ".last-finalized.json", {"release": {
            "commit": "b" * 40, "target": str((p.app / "current").resolve())},
            "restic": {"snapshot_id": "1" * 64}})
        self.original = script
        self.pin = p.pin_parent / COMMIT
        self.host = FakeHost()
        self.git = SimpleNamespace(account=SimpleNamespace(pw_uid=os.geteuid()), stage=self.stage)
        self.utility = adapter.Adapter(p, self.host, self.git, REPO / "deploy/pi" / adapter.WRITER)
        self.plan = {"script_sha256": adapter.sha(script), "wrapper_sha256": upgrade.digest(p.wrapper),
                     "commit": COMMIT, "version": "0.5.1", "checkpoint": "1" * 64,
                     "deadline": 240, "wrapper_wait": 900, "reserve": 120}

    @staticmethod
    def stage(sha, version, runtime):
        runtime.mkdir(mode=0o755)
        (runtime / "verified-file").write_text(sha)

    def install(self):
        with (patch.object(self.utility, "compatible"),
              patch.object(upgrade, "run", return_value=b"--relative-system-root")):
            self.utility.prepare(self.plan, install=True)

    def fake_receipt(self, *, active):
        p = self.paths
        sources = {"ifs": {"captures": 1}, "hrdps": {"captures": 1}} if active else {}
        upgrade.write_json(p.private / "backup-status.json", {"status": "verified", "last_verified": {
            "snapshot_id": ("3" if active else "2") * 64,
            "manifest": {"archive_uuid": "fixture-uuid", "source_watermarks": sources},
            "configuration": {"path": "/raspberry-pi-system/mountain-archive",
                              "runtime": {"commit": COMMIT, "path": str(self.pin)},
                              "writer_at_boot": active, "files": {
                "system_job": {"file": adapter.fingerprint(p.script)},
                "writer": {"file": adapter.fingerprint(p.writer)},
                "opt_in": {"file": adapter.fingerprint(p.dropin) if active else None},
            }}}})

    def test_install_verify_activate_and_rollback(self):
        p = self.paths
        self.install()
        self.assertTrue(self.host.running)
        self.assertFalse(self.host.boot)
        self.assertFalse(p.dropin.exists())
        self.assertFalse(any("restart" in call for call in self.host.events))
        self.assertEqual(p.original.read_bytes(), self.original)
        self.assertEqual(stat.S_IMODE(p.original.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(p.script.stat().st_mode), 0o700)
        self.assertTrue(self.pin.joinpath("verified-file").exists())
        self.assertIn(os.fsencode(self.pin), p.writer.read_bytes())
        self.assertNotIn(b"/current", p.writer.read_bytes())

        with self.assertRaisesRegex(upgrade.UpgradeError, "Verify the empty"):
            self.utility.activate()
        with patch.object(self.utility, "compatible"):
            self.host.backup = lambda _, __: self.fake_receipt(active=False)
            self.utility.verify("empty")
            self.utility.activate()
            self.assertTrue(self.host.boot)
            self.assertTrue(p.dropin.exists())
            with self.assertRaisesRegex(upgrade.UpgradeError, "IFS and HRDPS"):
                self.utility.verify("active")
            self.host.captures = {"ifs": {"captures": 1}, "hrdps": {"captures": 1}}
            self.host.backup = lambda _, __: self.fake_receipt(active=True)
            self.utility.verify("active")
        self.utility.rollback()
        self.assertFalse(self.host.boot)
        self.assertFalse(self.host.running)
        self.assertFalse(p.writer.exists())
        self.assertFalse(p.dropin.exists())
        self.assertEqual(p.script.read_bytes(), self.original)
        self.assertTrue(self.pin.exists())
        self.assertEqual(self.utility.journal()["phase"], "rolled-back")
        self.assertEqual(self.host.events.count(("systemctl", "restart", adapter.APP)), 2)

    def test_preflight_and_changed_anchors_digest_and_deadline(self):
        with (patch.object(self.utility, "compatible"),
              patch.object(upgrade, "run", return_value=b"--relative-system-root")):
            self.utility.prepare(self.plan, install=False)
        self.assertEqual(self.paths.script.read_bytes(), self.original)
        self.assertFalse(self.paths.journal.exists())
        cases = (
            self.original.replace(b"set -Eeuo pipefail", b"set -euo pipefail"),
            self.original.replace(b'umask 077', b'umask 022'),
            self.original.replace(b'LOCK_FILE=', b'OTHER_LOCK='),
            self.original.replace(b'STAGE=""', b'STAGE="changed"'),
            self.original.replace(b"flock -n 9", b"flock -n 8"),
            self.original.replace(b"russell-backup-stage.XXXXXXXX", b"changed-stage.XXXXXXXX"),
            self.original.replace(b'  log "Staging Raspberry Pi system configuration"\n', b""),
            self.original.replace(b'  log "Staging Raspberry Pi system configuration"\n\n',
                                  b'  log "Staging Raspberry Pi system configuration"\n'),
            self.original.replace(b'local target="$STAGE/raspberry-pi-system"', b'local target="$STAGE/changed"'),
            self.original.replace(b"    russell-calendar", b"    changed-category"),
            self.original.replace(b'--tag "$category" "$category"', b'--tag "$category" .'),
            self.original.replace(b"stage_system_configuration\nbackup_to_drive", b"backup_to_drive\nstage_system_configuration"),
        )
        for source in cases:
            with self.subTest():
                with self.assertRaises(upgrade.UpgradeError):
                    adapter.patch_script(source, self.paths, self.pin, COMMIT, 240)
        self.paths.script.write_bytes(self.original + b"\n# undisclosed change\n")
        with self.assertRaisesRegex(upgrade.UpgradeError, "reviewed digest"):
            self.utility.prepare(self.plan, install=True)
        self.paths.script.write_bytes(self.original)
        with self.assertRaisesRegex(upgrade.UpgradeError, "fit both"):
            self.utility.prepare({**self.plan, "wrapper_wait": 300}, install=True)
        self.assertFalse(self.paths.journal.exists())

    def test_patch_preserves_all_bytes_outside_single_upload_line(self):
        for indent in ("  ", ""):
            loop = "\n".join(indent + line[2:] if line else "" for line in adapter.LOOP.split("\n"))
            upload = (indent + adapter.ORIGINAL[2:]).encode()
            source = ("# untouched café  \n".encode() +
                      self.original.replace(adapter.LOOP.encode(), loop.encode()) +
                      b"# untouched final line")
            before, after = source.split(upload, 1)
            patched = adapter.patch_script(source, self.paths, self.pin, COMMIT, 240)
            self.assertEqual(patched[:len(before)], before)
            self.assertEqual(patched[-len(after):], after)
            subprocess.run(["/bin/bash", "-n"], input=patched, check=True, timeout=5)

    def test_interrupted_start_rolls_back_without_restarting_app(self):
        self.host.fail_start = True
        with self.assertRaises(KeyboardInterrupt):
            self.install()
        self.assertEqual(self.utility.journal()["phase"], "installing")
        self.utility.rollback()
        self.assertEqual(self.paths.script.read_bytes(), self.original)
        self.assertNotIn(("systemctl", "restart", adapter.APP), self.host.events)

    def test_interrupted_activation_rolls_back_the_opt_in(self):
        self.install()
        with patch.object(self.utility, "compatible"):
            self.host.backup = lambda _, __: self.fake_receipt(active=False)
            self.utility.verify("empty")
            self.host.fail_restart = True
            with self.assertRaisesRegex(upgrade.UpgradeError, "restart interrupted"):
                self.utility.activate()
        self.assertEqual(self.utility.journal()["phase"], "activating")
        self.host.fail_restart = False
        self.utility.rollback()
        self.assertFalse(self.paths.dropin.exists())
        self.assertEqual(self.paths.script.read_bytes(), self.original)

    def test_existing_lock_rejects_overlap(self):
        with self.paths.lock.open("rb") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            with self.assertRaisesRegex(upgrade.UpgradeError, "held"):
                with self.utility.system_lock():
                    self.fail("An independent descriptor cannot take the held System lock.")
            blocked = self.run_backup(os.environ)
            self.assertEqual(blocked.returncode, 1)
            self.assertIn("Another backup is already running", (self.root / "trace").read_text())
            self.assertFalse(list(self.root.glob("russell-backup-stage.*")))

    def backup_tools(self, restic_body):
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        for name, script in {
            "systemctl": '#!/bin/bash\nprintf "%s\\n" "${FIXTURE_BOOT:-disabled}"\n',
            "restic": "#!/bin/bash\n" + restic_body,
        }.items():
            file = bin_dir / name
            file.write_text(script)
            file.chmod(0o755)
        password = self.root / "password"
        password.write_text("synthetic-fixture\n")
        password.chmod(0o600)
        return {**os.environ, "PATH": f"{bin_dir}:{os.defpath}",
                "FIXTURE_REPO": str(self.root / "restic"), "FIXTURE_PASSWORD": str(password),
                "HOME": str(self.root), "XDG_CACHE_HOME": str(self.root / "cache")}

    def run_backup(self, env):
        return subprocess.run(["/bin/bash", str(self.paths.script)], env=env, timeout=60,
                              capture_output=True, text=True)

    def test_missing_runtime_or_configuration_falls_back_once(self):
        self.install()
        env = self.backup_tools(f'''[[ "$FIXTURE_CREDENTIAL_CONTEXT" == synthetic && -e /proc/$$/fd/9 ]] || exit 7
printf '%s\\n' "$*" >> {self.root / "uploads"}
''')
        result = self.run_backup(env)
        self.assertEqual(result.returncode, 3, result.stderr)
        uploads = (self.root / "uploads").read_text().splitlines()
        self.assertEqual(uploads, [f"backup --tag {tag} {tag}" for tag in ("music-assistant",
                          "home-assistant", "russell-calendar", adapter.TAG)])
        self.assertIn("fixture recovery timer preserved: 3", (self.root / "trace").read_text())
        self.assertFalse(list(self.root.glob("russell-backup-stage.*")))

    def test_interrupted_cutover_retries_and_rollback_preserves_new_records(self):
        self.interrupted_cutover(monthly=False)

    def test_interrupted_monthly_cutover_retries_and_rollback_preserves_new_records(self):
        self.interrupted_cutover(monthly=True)

    def interrupted_cutover(self, *, monthly):
        import pwd
        import archive_migrate
        from analysis.archive_expansion import fixtures
        from mountain_service import archive, archive_format, archive_migration, archive_segments

        p = self.paths
        self.install()
        old = self.utility.journal()
        pin = p.pin_parent / ("b" * 40)
        pin.mkdir(mode=0o755)
        p.dropin.parent.mkdir()
        dropin = f"[Service]\nEnvironment=MOUNTAIN_FORECAST_ARCHIVE_SOCKET={p.state / 'ingest.sock'}\n"
        upgrade.write_private(p.dropin, dropin.encode(), mode=0o644)
        archive.prepare(p.database)
        (p.state / "writer.lock").touch(mode=0o600)
        with archive.connect(p.database, write=True) as db:
            for key in ("ifs", "hrdps"):
                archive.record(db, p.database, fixtures.legacy_packet(key))
        predecessor = archive_migration.audit(p.database)
        upgrade.write_private(p.writer, self.utility.template.read_bytes().replace(
            b"/opt/whitewater-mountain/archive-releases/@APPROVED_ARCHIVE_SHA@",
            os.fsencode(self.pin)).replace(b"/var/lib/whitewater-forecast-archive/archive.sqlite",
                                            os.fsencode(p.database)), mode=0o644)
        old["writer_sha256"] = adapter.fingerprint(p.writer)["sha256"]
        old["pin_tree_sha256"] = adapter.tree_digest(upgrade.file_tree(self.pin))
        utility = archive_migrate.Migration(self.utility, None, pwd.getpwuid(os.geteuid()))
        journal_options = {"monthly": monthly}
        database = utility.archive_path(journal_options)
        patched = adapter.patch_script(p.original.read_bytes(), p, pin, pin.name, old["deadline"],
                                       expanded=True, monthly=monthly)
        dashboard = {"version": "0.5.3"}
        utility.save({**journal_options, "old": old, "commit": pin.name, "version": "0.5.3", "dashboard": dashboard,
                      "tree": adapter.tree_digest(upgrade.file_tree(pin)),
                      "checkpoints": {"v1": {"audit": predecessor, "manifest": {
                          "captured_at": archive_migration.store.iso(archive_migration.time.time())}}},
                      "max_backup_age_hours": 1, "new_writer": utility.render_writer(self.pin, pin, monthly=monthly).decode(),
                      "old_writer": p.writer.read_text(), "new_script_sha256": adapter.sha(patched),
                      "old_script_sha256": adapter.fingerprint(p.script)["sha256"],
                      "baseline_dropin": dropin}, "prepared")

        def local_runtime(runtime_pin, module, command, database, *args, **kwargs):
            if command == "prepare-expansion":
                return archive_migration.prepare(database, args[0], prefix_id=args[2])
            if command == "prepare-monthly":
                return archive_migration.prepare_monthly(database, args[0], prefix_id=args[2])
            if command == "audit":
                return archive_migration.audit(database, prefix_id=args[1])
            if database.name == archive_segments.CATALOG:
                with archive_segments.Reader(database) as reader:
                    return reader.identity()
            with archive.connect(database) as connection:
                return {"archive_uuid": archive.validate(connection, versions=(1, 2)),
                        "schema_version": archive.schema_version(connection)}

        save = utility.save
        atomic_publish = os.rename if monthly else os.replace
        destination = database.parent if monthly else database

        def interrupt_before_database(source, target):
            if target == destination:
                raise KeyboardInterrupt
            atomic_publish(source, target)

        def interrupt_after_publish(record, phase):
            if phase == "starting":
                raise KeyboardInterrupt
            save(record, phase)

        with (patch.object(utility, "finalized", return_value={"release": dashboard}),
              patch.object(utility, "start_writer"),
              patch.object(utility.v1, "health"),
              patch.object(utility.v1, "check_installed", return_value=self.pin),
              patch.object(archive_migrate, "verify_writer"), patch.object(archive_migrate, "verify_collector"),
              patch.object(archive_migrate, "runtime", side_effect=local_runtime),
              patch.object(utility.host, "stop", create=True)):
            with patch.object(os, "rename" if monthly else "replace", side_effect=interrupt_before_database):
                with self.assertRaises(KeyboardInterrupt):
                    utility.cutover()
            self.assertEqual(utility.journal()["phase"], "publishing")
            self.assertEqual(archive_migration.audit(p.database), predecessor)
            with patch.object(utility, "save", side_effect=interrupt_after_publish):
                with self.assertRaises(KeyboardInterrupt):
                    utility.cutover()
            self.assertEqual(utility.journal()["phase"], "publishing")
            self.assertEqual(archive_migration.audit(database)["schema_version"], 2)
            self.assertFalse(p.dropin.exists())
            utility.cutover()
            transitioned = utility.journal()
            self.assertEqual(transitioned["phase"], "checkout-v2")
            self.assertEqual(transitioned["copy"]["audit"]["history_sha256"], predecessor["history_sha256"])
            file, floor = database, 0
            if monthly:
                active = archive_segments.load(database)["active"]
                file, floor = database.parent / active["name"], active["after_id"]
            with archive.connect(file, write=True) as db:
                packet = archive_format.packet(archive_format.PROFILE, *fixtures.captures(archive_format.PROFILE))
                archive.record(db, file, packet, version=2, after_id=floor)
                archive.record(db, file, fixtures.legacy_packet("ifs", 2), version=2, after_id=floor)
            mixed = archive_migration.audit(database)
            utility.rollback()
            self.assertEqual(utility.journal()["phase"], "checkout-v2")
            self.assertEqual(archive_migration.audit(database), mixed)
            self.assertEqual(adapter.fingerprint(p.script)["sha256"], adapter.sha(patched))
            self.assertFalse(p.dropin.exists())
            if monthly:
                preserved = p.state / "preserved-monthly"
                os.rename(database.parent, preserved)
                authoritative = preserved / archive_segments.CATALOG
            else:
                authoritative = p.state / "preserved-v2.sqlite"
                os.replace(p.database, authoritative)
                shutil.copyfile(Path(transitioned["stage"]) / "forecast-archive.sqlite", p.database)
                p.database.chmod(0o600)
            with self.assertRaisesRegex(upgrade.UpgradeError, "published v2 archive"):
                utility.rollback()
            self.assertEqual(archive_migration.audit(authoritative), mixed)

    @unittest.skipUnless(RESTIC, "Restic binary required for complete staged acceptance")
    def test_sequential_activation_with_exact_encrypted_stage_recovery(self):
        self.sequential_activation(monthly=False)

    @unittest.skipUnless(RESTIC, "Restic binary required for monthly staged acceptance")
    def test_monthly_sequential_activation_with_exact_encrypted_stage_recovery(self):
        self.sequential_activation(monthly=True)

    def sequential_activation(self, *, monthly):
        import pwd
        import time

        import archive_migrate
        from analysis.archive_expansion import fixtures
        from mountain_service import archive, archive_format, archive_migration, archive_segments
        from mountain_service.tests.test_archive_acceptance import packet

        p = self.paths
        self.install()
        old = self.utility.journal()
        pin = p.pin_parent / ("b" * 40)
        pin.mkdir(mode=0o755)
        for name in ("mountain_service", "poc"):
            shutil.copytree(REPO / name, pin / name, ignore=shutil.ignore_patterns("__pycache__"))
        module = pin / "mountain_service/archive_install.py"
        module.write_text(module.read_text().replace("/opt/whitewater-mountain/archive-releases", str(p.pin_parent)))
        argv = " ".join(archive_migrate.flags(pin.name))
        database = p.state / "monthly" / archive_segments.CATALOG if monthly else p.database
        writer = p.writer.read_text().replace(str(self.pin), str(pin))
        command = next(line for line in writer.splitlines() if line.startswith("ExecStart="))
        writer = writer.replace(command, f"{command.rsplit(' ', 1)[0]} {database} {argv}")
        upgrade.write_private(p.writer, writer.encode(), mode=0o644)
        script = adapter.patch_script(p.original.read_bytes(), p, pin, pin.name, 120, expanded=True, monthly=monthly)
        upgrade.write_private(p.script, script, mode=0o700)
        p.dropin.parent.mkdir(mode=0o755)
        archive.prepare(p.database)
        with archive.connect(p.database, write=True) as db:
            for key in ("ifs", "hrdps"):
                archive.record(db, p.database, fixtures.legacy_packet(key))
        staged = p.state / "migration-copy"
        staged.mkdir(mode=0o700)
        if monthly:
            final = archive_migration.prepare_monthly(p.database, staged,
                                                      clock=lambda: time.time_ns() - 45 * 86400 * 10**9)
            os.rename(staged / "monthly", database.parent)
        else:
            final = archive_migration.prepare(p.database, staged)
            os.replace(staged / "expanded.sqlite", p.database)

        env = self.backup_tools(f'''if [[ "${{FIXTURE_FAIL_MONTHLY_RESTORE:-}}" == yes && "$*" == restore*catalog.json* ]]; then
  exit 42
fi
exec {RESTIC} --no-cache "$@"
''')
        subprocess.run([RESTIC, "--repo", env["FIXTURE_REPO"], "--password-file", env["FIXTURE_PASSWORD"], "init"],
                       check=True, capture_output=True, timeout=20)
        env["FIXTURE_BOOT"] = "enabled"
        locator = self.root / "locator"
        locator.write_text(env["FIXTURE_REPO"] + "\n")
        locator.chmod(0o600)
        restic = upgrade.ResticBackup(None, None, None, None, locator, Path(env["FIXTURE_PASSWORD"]),
                                     system_tag=adapter.TAG, operator_uid=os.geteuid())
        utility = archive_migrate.Migration(self.utility, restic, pwd.getpwuid(os.geteuid()))
        utility.stage_zero({"old": old, "commit": pin.name, "tree": adapter.tree_digest(upgrade.file_tree(pin)),
                            "checkpoints": {}, "copy": final, "new_writer": writer, "monthly": monthly,
                            "new_script_sha256": adapter.sha(script),
                            "baseline_dropin": f"[Service]\nEnvironment=MOUNTAIN_FORECAST_ARCHIVE_SOCKET="
                                               f"{p.state / 'ingest.sock'}\n"})

        def backup(*args):
            run = self.run_backup(env)
            self.assertEqual(run.returncode, 0, run.stderr)
            return self.utility.receipt()["last_verified"]["snapshot_id"]

        def installed_collector(host, desired):
            self.assertEqual(p.dropin.read_text() if p.dropin.exists() else "", desired)

        def record(*keys, expanded=False):
            retrieved = time.time_ns() // 1000
            path, floor = database, 0
            if monthly:
                active = archive_segments.load(database)["active"]
                path, floor = database.parent / active["name"], active["after_id"]
            with archive.connect(path, write=True) as db:
                for key in keys:
                    archive.record(db, path, packet(key, retrieved, expanded=expanded),
                                   version=2, clock=lambda: time.time_ns(), after_id=floor)

        with (patch.object(upgrade, "RESTIC_EXECUTABLE", RESTIC),
              patch.object(utility, "finalized"), patch.object(utility, "check_writer"),
              patch.object(self.host, "backup", side_effect=backup, create=True) as run_backup,
              patch.object(archive_migrate, "verify_collector", side_effect=installed_collector),
              patch.object(archive_migrate, "compatible", return_value={"staged_acceptance": 1})):
            with self.assertRaisesRegex(upgrade.UpgradeError, "one at a time"):
                utility.intake(2)
            with self.assertRaisesRegex(upgrade.UpgradeError, "Stage 0 requires"):
                utility.intake(1)
            stage0 = utility.verify(None)
            self.assertEqual(utility.verify(stage0), stage0)
            self.assertEqual(run_backup.call_count, 1)

            self.host.fail_restart = True
            with self.assertRaisesRegex(upgrade.UpgradeError, "restart interrupted"):
                utility.intake(1)
            pending = utility.journal()["pending_activation"]
            with self.assertRaisesRegex(upgrade.UpgradeError, "pending intake"):
                utility.intake(2)
            with self.assertRaisesRegex(upgrade.UpgradeError, "Finish"):
                utility.verify(None)
            self.host.fail_restart = False
            utility.intake(1)
            first = utility.journal()["activation"]
            self.assertEqual(first["epoch"], pending["epoch"])
            events_before_retry = self.host.events.copy()
            utility.intake(1)
            self.assertEqual(self.host.events, events_before_retry)
            self.assertEqual(utility.journal()["activation"], first)
            with self.assertRaisesRegex(upgrade.UpgradeError, "Stage 1 requires"):
                utility.intake(2)
            with self.assertRaisesRegex(upgrade.UpgradeError, "activation epoch"):
                utility.verify(stage0)

            record("ifs", "hrdps")
            first_capture = backup()
            receipt_path = p.private / "backup-status.json"
            genuine = self.utility.receipt()
            for key, value in (("archive_uuid", "wrong-uuid"), ("runtime_commit", "9" * 40)):
                changed = {**genuine["last_verified"],
                           "manifest": {**genuine["last_verified"]["manifest"], key: value}}
                upgrade.write_json(receipt_path, {**genuine, "last_verified": changed})
                with self.assertRaisesRegex(upgrade.UpgradeError, "activation epoch"):
                    utility.verify(first_capture)
            changed = json.loads(json.dumps(genuine))
            changed["last_verified"]["configuration"]["files"]["opt_in"]["file"]["sha256"] = "0" * 64
            upgrade.write_json(receipt_path, changed)
            with self.assertRaisesRegex(upgrade.UpgradeError, "different intake configuration"):
                utility.verify(first_capture)
            upgrade.write_json(receipt_path, genuine)
            self.assertEqual(utility.verify(first_capture), first_capture)
            accepted = utility.journal()
            stale = json.loads(json.dumps(accepted))
            stale["checkpoints"]["stage-1"]["activation"]["epoch"] = "0" * 32
            upgrade.write_json(utility.journal_path, stale)
            with self.assertRaisesRegex(upgrade.UpgradeError, "Stage 1 recovery receipt"):
                utility.intake(2)
            upgrade.write_json(utility.journal_path, accepted)

            with self.assertRaisesRegex(upgrade.UpgradeError, "one at a time"):
                utility.intake(3)
            utility.intake(2)
            if monthly:
                archive_segments.rollover(database, archive_segments.load(database), time.time_ns() // 1000)
            record("ifs", "hrdps")
            without_profile = backup()
            record(archive_format.PROFILE, expanded=True)
            with self.assertRaisesRegex(upgrade.UpgradeError, "freezing_profile/lodge_grid/capture"):
                utility.verify(without_profile)
            with self.assertRaisesRegex(upgrade.UpgradeError, "Stage 2 requires"):
                utility.intake(3)
            stage2 = utility.verify(None)
            self.assertNotEqual(stage2, without_profile)

            utility.intake(3)
            record("ifs", "hrdps", archive_format.PROFILE, expanded=True)
            if monthly:
                prior = self.utility.receipt()["last_verified"]
                failed = self.run_backup({**env, "FIXTURE_FAIL_MONTHLY_RESTORE": "yes"})
                self.assertEqual(failed.returncode, 3, failed.stderr)
                status = self.utility.receipt()
                self.assertTrue(status["status"].startswith("verification_failed"))
                self.assertEqual(status["last_verified"], prior)
                with self.assertRaisesRegex(upgrade.UpgradeError, "did not produce a verified System receipt"):
                    utility.verify(prior["snapshot_id"])

                exact = backup()
                before = utility.journal()
                routine = self.utility.receipt()
                command = upgrade.ResticBackup.command

                def fail_archive_restore(recovery, *args, **kwargs):
                    if args[0] == "restore" and any(archive_segments.CATALOG in str(arg) for arg in args):
                        raise upgrade.UpgradeError("Independent monthly archive restore failed")
                    return command(recovery, *args, **kwargs)

                with patch.object(upgrade.ResticBackup, "command", new=fail_archive_restore):
                    with self.assertRaisesRegex(upgrade.UpgradeError, "Independent monthly archive restore failed"):
                        utility.verify(exact)
                with patch.object(archive_migrate, "exact_recovery", side_effect=KeyboardInterrupt):
                    with self.assertRaises(KeyboardInterrupt):
                        utility.verify(exact)
                self.assertEqual(utility.journal(), before)
                self.assertEqual(self.utility.receipt(), routine)
                self.assertNotIn("stage-3", before["checkpoints"])
                stage3 = utility.verify(exact)
                self.assertEqual(stage3, exact)
            else:
                stage3 = utility.verify(None)
            journal = utility.journal()
            stages = [journal["checkpoints"][f"stage-{number}"] for number in range(4)]
            self.assertEqual([entry["snapshot_id"] for entry in stages], [stage0, first_capture, stage2, stage3])
            self.assertEqual(stages[3]["previous_snapshot"], stage2)
            self.assertEqual(len({entry["activation"]["epoch"] for entry in stages}), 4)
            self.assertEqual({entry["manifest"]["runtime_commit"] for entry in stages}, {pin.name})
            self.assertEqual({entry["manifest"]["archive_uuid"] for entry in stages},
                             {final["audit"]["archive_uuid"]})
            self.assertEqual(stages[3]["coverage"]["sources"]["hrdps"]["coverage"]["lodge"]
                             ["variables"]["rain"]["zero"], 40)
            self.assertEqual(stages[3]["audit"]["last_sighting_id"], 10)
            if monthly:
                self.assertEqual(len(stages[3]["manifest"]["sealed"]), 2)
            with self.assertRaisesRegex(upgrade.UpgradeError, "different verified recovery"):
                utility.verify(stage2)
            self.assertEqual(utility.verify(None), stage3)
            with patch.object(archive_migrate, "compatible",
                              side_effect=upgrade.UpgradeError("dashboard cannot produce expanded handoffs")):
                with self.assertRaisesRegex(upgrade.UpgradeError, "dashboard cannot produce"):
                    utility.verify(None)
            self.assertEqual(utility.journal()["checkpoints"]["stage-3"]["snapshot_id"], stage3)

            with (patch.object(self.utility, "system_lock", side_effect=AssertionError("System lock busy")),
                  patch.object(utility, "check_writer", side_effect=AssertionError("writer unavailable"))):
                utility.intake(2)
                self.assertNotIn("stage-2", utility.journal()["checkpoints"])
                self.assertIn("MOUNTAIN_ARCHIVE_POINT_EXTRAS=0", p.dropin.read_text())
            record("ifs", "hrdps")
            record(archive_format.PROFILE, expanded=True)
            history = archive_migration.audit(database)
            exact_recovery = archive_migrate.exact_recovery

            def pause_during_restore(*args, **kwargs):
                proof = exact_recovery(*args, **kwargs)
                # The original System lock is held, but an operator can pause
                # before the interrupted verifier would otherwise commit.
                with self.utility.installation.lock():
                    utility.intake(0)
                return proof

            with patch.object(archive_migrate, "exact_recovery", side_effect=pause_during_restore):
                with self.assertRaisesRegex(upgrade.UpgradeError, "Intake changed during verification"):
                    utility.verify(None)
            self.assertFalse(p.dropin.exists())
            self.assertEqual(archive_migration.audit(database), history)
            self.assertEqual(set(utility.journal()["checkpoints"]), {"stage-0"})
            self.assertEqual(utility.journal()["recovery_floor"], stages[3]["audit"])
            with self.assertRaisesRegex(upgrade.UpgradeError, "one at a time"):
                utility.intake(2)
            self.assertEqual(utility.verify(None), stage0)

    @unittest.skipUnless(RESTIC, "Restic binary required for expanded encrypted recovery")
    def test_expanded_system_job_recovers_exact_pin_and_preserves_prior_verified_receipt(self):
        import pwd
        import archive_migrate
        from analysis.archive_expansion import fixtures
        from mountain_service import archive, archive_format, archive_migration

        p = self.paths
        self.install()
        for name in ("mountain_service", "poc"):
            shutil.copytree(REPO / name, self.pin / name, ignore=shutil.ignore_patterns("__pycache__"))
        module = self.pin / "mountain_service/archive_install.py"
        module.write_text(module.read_text().replace("/opt/whitewater-mountain/archive-releases", str(p.pin_parent)))
        command = archive_migrate.flags(self.pin.name)
        writer = p.writer.read_text().replace("archive.sqlite\n", f"archive.sqlite {' '.join(command)}\n")
        upgrade.write_private(p.writer, writer.encode(), mode=0o644)
        script = adapter.patch_script(p.original.read_bytes(), p, self.pin, self.pin.name, 120, expanded=True)
        upgrade.write_private(p.script, script, mode=0o700)
        archive.prepare(p.database)
        with archive.connect(p.database, write=True) as db:
            for key in ("ifs", "hrdps"):
                archive.record(db, p.database, fixtures.legacy_packet(key))
        staged = p.state / "migration-copy"
        staged.mkdir(mode=0o700)
        final = archive_migration.prepare(p.database, staged)
        os.replace(staged / "expanded.sqlite", p.database)
        with archive.connect(p.database, write=True) as db:
            archive.configure_writer(db, version=2)
            packet = archive_format.packet(archive_format.PROFILE, *fixtures.captures(archive_format.PROFILE))
            archive.record(db, p.database, packet, version=2)
        env = self.backup_tools(f'''[[ "$FIXTURE_CREDENTIAL_CONTEXT" == synthetic && -e /proc/$$/fd/9 ]] || exit 7
if [[ "${{FIXTURE_FAIL_RESTORE:-}}" == yes && "$*" == restore*forecast-archive.sqlite* ]]; then exit 42; fi
exec {RESTIC} --no-cache "$@"
''')
        subprocess.run([RESTIC, "--repo", env["FIXTURE_REPO"], "--password-file", env["FIXTURE_PASSWORD"], "init"],
                       check=True, capture_output=True, timeout=20)
        env["FIXTURE_BOOT"] = "enabled"
        backed_up = self.run_backup(env)
        self.assertEqual(backed_up.returncode, 0, backed_up.stderr)
        receipt_path = p.private / "backup-status.json"
        prior = json.loads(receipt_path.read_text())["last_verified"]
        self.assertEqual(prior["manifest"]["runtime_commit"], self.pin.name)
        locator = self.root / "locator"
        locator.write_text(env["FIXTURE_REPO"] + "\n")
        locator.chmod(0o600)
        restic = upgrade.ResticBackup(None, None, None, None, locator, Path(env["FIXTURE_PASSWORD"]),
                                     system_tag=adapter.TAG, operator_uid=os.geteuid())
        with patch.object(upgrade, "RESTIC_EXECUTABLE", RESTIC):
            exact = archive_migrate.exact_recovery(restic, prior, p, self.pin, self.pin, 2,
                                                   pwd.getpwuid(os.geteuid()), audit_flags=("--prefix-id", 2))
        self.assertEqual(exact["audit"]["prefix_sha256"], final["audit"]["history_sha256"])
        self.assertEqual(exact["audit"]["contracts"], {"1": 2, "2": 1})
        rejected = self.run_backup({**env, "FIXTURE_FAIL_RESTORE": "yes"})
        self.assertEqual(rejected.returncode, 3, rejected.stderr)
        status = json.loads(receipt_path.read_text())
        self.assertEqual(status["last_verified"], prior)
        self.assertTrue(status["status"].startswith("verification_failed"))

    @unittest.skipUnless(RESTIC, "Restic binary required for mixed-layout encrypted recovery")
    def test_real_mixed_paths_upgrader_recovery_and_no_retry_after_launch(self):
        from mountain_service import archive

        p = self.paths
        self.install()
        for name in ("mountain_service", "poc"):
            shutil.copytree(REPO / name, self.pin / name, ignore=shutil.ignore_patterns("__pycache__"))
        # Relocate the pin constant inside this synthetic runtime only.
        module = self.pin / "mountain_service/archive_install.py"
        module.write_text(module.read_text().replace("/opt/whitewater-mountain/archive-releases", str(p.pin_parent)))
        archive.prepare(p.database)
        env = self.backup_tools(f'''[[ "$FIXTURE_CREDENTIAL_CONTEXT" == synthetic && -e /proc/$$/fd/9 ]] || exit 7
printf '%s\\n' "$*" >> {self.root / "uploads"}
if [[ "$*" == "backup --tag {adapter.TAG} {adapter.TAG}" ]]; then
  [[ ! -e {adapter.TAG}/mountain-archive ]] || exit 41
fi
if [[ "${{FIXTURE_FAIL_LAUNCHED:-}}" == yes && "$*" == "backup --json --tag {adapter.TAG}"* ]]; then exit 42; fi
exec {RESTIC} --no-cache "$@"
''')
        with patch.dict(os.environ, {"RESTIC_REPOSITORY": env["FIXTURE_REPO"], "RESTIC_PASSWORD_FILE": env["FIXTURE_PASSWORD"]}):
            subprocess.run([RESTIC, "init"], check=True, capture_output=True, timeout=20)
        result = self.run_backup(env)
        self.assertEqual(result.returncode, 0, result.stderr)
        status = json.loads((p.private / "backup-status.json").read_text())
        self.assertEqual(status["status"], "verified")
        verified = status["last_verified"]
        self.assertEqual(verified["configuration"]["path"], "/raspberry-pi-system/mountain-archive")
        self.assertEqual(verified["manifest"]["source_watermarks"], {})
        self.assertEqual(len(verified["paths"]), 2)

        # Existing discovery and checked selective recovery of the Mountain app
        # use the relative System root, despite the extra absolute archive paths.
        locator = self.root / "locator"
        locator.write_text(env["FIXTURE_REPO"] + "\n")
        locator.chmod(0o600)
        restic = upgrade.ResticBackup(verified["snapshot_id"], None, None, None, locator,
                                      Path(env["FIXTURE_PASSWORD"]), None, system_tag=adapter.TAG,
                                      operator_uid=os.geteuid())
        installed = {"config/service.env": p.config / "service.env", "config/release.txt": p.config / "release.txt",
                     "units/" + adapter.APP: p.units / adapter.APP}
        files = {key: {**adapter.fingerprint(path), "size": path.stat().st_size, "group": path.stat().st_gid}
                 for key, path in installed.items()}
        with patch.object(upgrade, "RESTIC_EXECUTABLE", RESTIC):
            found = restic.discover_paths(files)
            self.assertEqual(found.config_prefix, "/raspberry-pi-system/etc/whitewater-mountain")
            self.assertEqual(found.unit_prefix, "/raspberry-pi-system/etc/systemd/system")
            selected = found.selected_files(files)
            with TemporaryDirectory() as restored:
                target = Path(restored)
                found.restore_configuration(target, selected, files)
                upgrade.Installation.verify_restored(target, selected, files)

        from mountain_service.tests.test_forecast_archive import capture
        from mountain_service.sources import IFS, HRDPS

        # Exercise the activated System snapshot with a real staged app
        # drop-in, recorded boot policy and both synthetic source revisions.
        p.dropin.parent.mkdir()
        p.dropin.write_text("[Service]\nEnvironment=MOUNTAIN_FORECAST_ARCHIVE_SOCKET=/fixture/ingest.sock\n")
        with archive.connect(p.database, write=True) as db:
            archive.configure_writer(db)
            for source in (IFS, HRDPS):
                archive.record(db, p.database, capture(source))
        active = self.run_backup({**env, "FIXTURE_BOOT": "enabled"})
        self.assertEqual(active.returncode, 0, active.stderr)
        active_receipt = json.loads((p.private / "backup-status.json").read_text())["last_verified"]
        self.assertEqual(active_receipt["manifest"]["archive_uuid"], verified["manifest"]["archive_uuid"])
        self.assertEqual(set(active_receipt["manifest"]["source_watermarks"]), {"ifs", "hrdps"})
        self.assertTrue(active_receipt["configuration"]["writer_at_boot"])
        opt_in = "units/" + p.dropin.relative_to(p.units).as_posix()
        files[opt_in] = {**adapter.fingerprint(p.dropin), "size": p.dropin.stat().st_size, "group": p.dropin.stat().st_gid}
        with patch.object(upgrade, "RESTIC_EXECUTABLE", RESTIC), TemporaryDirectory() as restored:
            found = replace(restic, snapshot=active_receipt["snapshot_id"]).discover_paths(files)
            selected = found.selected_files(files)
            found.restore_configuration(Path(restored), selected, files)
            upgrade.Installation.verify_restored(Path(restored), selected, files)

        (self.root / "uploads").unlink()
        failed = self.run_backup({**env, "FIXTURE_FAIL_LAUNCHED": "yes"})
        self.assertEqual(failed.returncode, 1, failed.stderr)
        requests = (self.root / "uploads").read_text().splitlines()
        self.assertEqual(len([line for line in requests if f"--tag {adapter.TAG}" in line]), 1)
        self.assertIn("fixture recovery timer preserved: 1", (self.root / "trace").read_text())
        (self.root / "uploads").unlink()
        # Root-side config staging fails a protected-mode check.
        p.writer.chmod(0o666)
        failed_stage = self.run_backup(env)
        self.assertEqual(failed_stage.returncode, 3, failed_stage.stderr)
        requests = (self.root / "uploads").read_text().splitlines()
        self.assertEqual([line for line in requests if f"--tag {adapter.TAG}" in line],
                         [f"backup --tag {adapter.TAG} {adapter.TAG}"])

        p.writer.chmod(0o644)
        (self.root / "uploads").unlink()
        # Readable, but its import fails before the callable can be launched.
        (self.pin / "mountain_service/archive_system.py").write_text(
            'raise ImportError("synthetic missing callout dependency")\n')
        unusable = self.run_backup(env)
        self.assertEqual(unusable.returncode, 3, unusable.stderr)
        self.assertIn("synthetic missing callout dependency", unusable.stderr)
        requests = (self.root / "uploads").read_text().splitlines()
        self.assertEqual([line for line in requests if f"--tag {adapter.TAG}" in line],
                         [f"backup --tag {adapter.TAG} {adapter.TAG}"])
