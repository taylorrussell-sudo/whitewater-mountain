"""Targeted System callout, configuration and cross-UID recovery drills."""

import fcntl
import importlib.util
import json
import os
import pwd
import shutil
import stat
import subprocess
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from mountain_service import archive, archive_backup, archive_install, archive_system
from mountain_service.tests.test_forecast_archive import ANCHOR, MICRO, RESTIC

REPO = Path(__file__).resolve().parents[2]
PYTHON = sys.executable


class ArchiveIntegrationTest(unittest.TestCase):
    def test_child_environment_and_single_remaining_budget(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            source = path / "archive.sqlite"
            bundle = path / ".system-archive-test"
            bundle.mkdir(mode=0o700)
            with (patch.dict(os.environ, {"RESTIC_PASSWORD": "fixture", "UNRELATED_SECRET": "fixture"}),
                  patch.object(archive_system, "run_child") as child,
                  patch.object(archive_backup, "verify", return_value={})):
                archive_system.stage(source, bundle, time.monotonic() + 10)
                self.assertEqual(child.call_args.kwargs["env"], {"LANG": "C.UTF-8"})
                self.assertNotIn("pass_fds", child.call_args.kwargs)

            # Simulate stages consuming a shared monotonic clock. Lookup and
            # restore must see diminishing budgets, not independent timeouts.
            now = [100]
            observed = []

            def stage(_, directory, deadline, **options):
                self.assertEqual(deadline, 125)
                now[0] += 10
                (directory / archive_backup.DATABASE).touch()
                return os.geteuid(), os.getegid(), {}

            def restic(_, args, timeout, fd):
                observed.append((args[0], timeout))
                now[0] += 10
                if args[0] == "backup":
                    return b'{"message_type":"summary","snapshot_id":"ab"}\n'
                return json.dumps([{"id": "a" * 64, "tags": ["System"]}]).encode()

            def recover(_, snapshot_id, paths, scratch, timeout, fd):
                observed.append(("restore", timeout))
                now[0] += 10
                return scratch

            lock = path / "lock"
            with (lock.open("w") as holder,
                  patch.object(archive_system.time, "monotonic", side_effect=lambda: now[0]),
                  patch.object(archive_system, "stage", side_effect=stage),
                  patch.object(archive_system, "restic", side_effect=restic),
                  patch.object(archive_system, "recover", side_effect=recover),
                  patch.object(archive_backup, "verify", return_value={}) as verify):
                fcntl.flock(holder, fcntl.LOCK_EX)
                self.assertEqual(archive_system.backup(source, path, lock, holder.fileno(),
                                                       [], ["base"], timeout=100), 0)
                self.assertEqual(verify.call_args.kwargs["timeout"], 55)
            self.assertEqual(observed, [("backup", 85), ("snapshots", 75), ("restore", 65)])
            self.assertEqual(list(path.glob(".system-archive-*")), [bundle])

    def test_hard_deadline_covers_cleanup(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            code = """
import os, sys, time
from mountain_service import archive_system
def stuck_cleanup(*args, **kwargs):
    time.sleep(10)
archive_system.backup = stuck_cleanup
sys.argv[1:] = ["--source", sys.argv[1], "--scratch", sys.argv[1],
                "--configuration-root", sys.argv[1], "--lock", sys.argv[1],
                "--lock-fd", "7", "--timeout", "1", "--", "base"]
raise SystemExit(archive_system.main())
"""
            started = time.monotonic()
            result = subprocess.run([PYTHON, "-B", "-c", code, str(path)],
                                    capture_output=True, timeout=4)
            self.assertEqual(result.returncode, archive_system.SYSTEM_FAILED)
            self.assertIn(b"deadline exceeded", result.stderr)
            self.assertLess(time.monotonic() - started, 4)

    def test_child_timeout_kills_background_process(self):
        with TemporaryDirectory() as temp:
            marker = Path(temp) / "escaped"
            grandchild = "import pathlib, sys, time; time.sleep(0.6); pathlib.Path(sys.argv[1]).touch()"
            parent = "import subprocess, sys; subprocess.Popen([sys.executable, '-c', *sys.argv[1:]]).wait()"
            with self.assertRaises(subprocess.TimeoutExpired):
                archive_system.run_child([PYTHON, "-c", parent, grandchild, str(marker)], 0.15)
            time.sleep(0.8)
            self.assertFalse(marker.exists())

    def test_installation_record_rejects_bad_pin_and_changed_configuration(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            writer = root / "archive.service"
            job = root / "system-job"
            opt_in = root / "app.conf"
            commit = "a" * 40
            writer.write_text("[Service]\nWorkingDirectory=/wrong/runtime\n")
            job.write_text("# synthetic System script\n")
            with self.assertRaisesRegex(ValueError, "pinned to different"):
                archive_install.record(root / "bad", commit, writer, opt_in, job, False)
            pin = archive_install.runtime(commit)["path"]
            writer.write_text(f"[Service]\nWorkingDirectory={pin}\n")
            evidence = archive_install.record(root / "disabled", commit, writer, opt_in, job, False)
            self.assertIsNone(evidence["files"]["opt_in"]["file"])
            self.assertFalse(evidence["writer_at_boot"])
            (root / "disabled" / archive_install.FILES["system_job"]).write_text("# modified\n")
            with self.assertRaisesRegex(ValueError, "contents or ownership differ"):
                archive_install.verify(root / "disabled")

    @unittest.skipUnless(RESTIC and os.geteuid() == 0 and os.getenv("ARCHIVE_ROOT_DRILL") == "1",
                         "explicit isolated root drill with Restic required")
    def test_root_cross_uid_configuration_and_archive_restore(self):
        archive_uid, archive_gid = 1102, 1103
        with TemporaryDirectory() as temp:
            root = Path(temp)
            root.chmod(0o755)
            state, private, stage = (root / "state", root / "private", root / "System-randomized")
            for directory in (state, private, stage):
                directory.mkdir(mode=0o700)
            os.chown(state, archive_uid, archive_gid)
            source = state / "archive.sqlite"
            lock = private / "system.lock"
            password = private / "password"
            password.write_text("synthetic-password\n")
            password.chmod(0o600)
            env = {"RESTIC_REPOSITORY": str(private / "repository"),
                   "RESTIC_PASSWORD_FILE": str(password), "RCLONE_CONFIG": str(private / "rclone"),
                   "UNRELATED_TEST_SECRET": "fixture-secret"}
            command = [RESTIC, "--no-cache"]
            seed = """
from pathlib import Path
from mountain_service import archive
from mountain_service.tests.test_forecast_archive import capture
import sys, time
path = Path(sys.argv[1])
archive.prepare(path)
with archive.connect(path, write=True) as db:
    archive.configure_writer(db)
    archive.record(db, path, capture())
    print("READY", flush=True)
    time.sleep(60)
"""
            launcher = root / "check-snapshot"
            launcher.write_text(f"""#!{PYTHON}
import os, sys
assert (os.geteuid(), os.getegid(), os.getgroups()) == ({archive_uid}, {archive_gid}, [])
assert dict(os.environ) == {{"LANG": "C.UTF-8"}}
os.execv({PYTHON!r}, [{PYTHON!r}, *sys.argv[1:]])
""")
            launcher.chmod(0o755)

            runtime_checkout = root / "operator-checkout"
            runtime_checkout.mkdir()
            account = pwd.getpwnam("nobody")
            (runtime_checkout / "index.html").write_text("synthetic rebuild fixture")
            shutil.copytree(REPO / "mountain_service", runtime_checkout / "mountain_service",
                            ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copytree(REPO / "poc", runtime_checkout / "poc", ignore=shutil.ignore_patterns("__pycache__"))
            for path in [runtime_checkout, *runtime_checkout.rglob("*")]:
                os.chown(path, account.pw_uid, account.pw_gid)
            git_options = {"cwd": runtime_checkout, "user": account.pw_uid, "group": account.pw_gid,
                           "extra_groups": [], "env": {"PATH": os.defpath, "HOME": temp}}

            def git(*args):
                return subprocess.check_output(["git", *args], **git_options, timeout=15).decode().strip()

            git("init", "-q")
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
                "commit", "-qm", "Isolated archive recovery")
            commit = git("rev-parse", "HEAD")
            spec = importlib.util.spec_from_file_location("archive_drill_upgrade", REPO / "deploy/pi/upgrade.py")
            upgrade = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = upgrade
            self.addCleanup(sys.modules.pop, spec.name, None)
            spec.loader.exec_module(upgrade)
            pin_root = root / "archive-releases"
            pin_root.mkdir()
            pin = pin_root / commit
            git_release = upgrade.GitRelease(runtime_checkout)
            git_release.stage(commit, archive_install.runtime(commit)["version"], pin)
            (root / "current").symlink_to(root / "different-dashboard-runtime")
            writer, opt_in, system_job = (private / name for name in ("writer.service", "app.conf", "job.sh"))
            writer.write_text(f"[Service]\nWorkingDirectory={pin_root / commit}\n")
            opt_in.write_text("[Service]\nEnvironment=MOUNTAIN_FORECAST_ARCHIVE_SOCKET=/synthetic/ingest.sock\n")
            system_job.write_text(f'#!/bin/sh\ncd "{pin_root / commit}"\n')
            system_job.chmod(0o700)
            base = stage / "prior-system-file"
            base.write_text("base System contents\n")

            with (patch.object(archive_install, "RUNTIME_ROOT", pin_root), patch.dict(os.environ, env),
                  lock.open("w") as holder,
                  subprocess.Popen([PYTHON, "-B", "-c", seed, str(source)], cwd=REPO,
                                   user=archive_uid, group=archive_gid, extra_groups=[],
                                   stdout=subprocess.PIPE, text=True) as writer_process):
                try:
                    self.assertEqual(writer_process.stdout.readline().strip(), "READY")
                    fcntl.flock(holder, fcntl.LOCK_EX)
                    self.assertGreater(archive.wal_size(source), 0)
                    config = archive_install.record(stage / archive_install.BUNDLE, commit, writer,
                                                    opt_in, system_job, True)
                    subprocess.run([*command, "init"], check=True, capture_output=True, timeout=30)
                    with patch.object(archive_system.sys, "executable", str(launcher)):
                        self.assertEqual(archive_system.backup(source, private, lock, holder.fileno(),
                                                               command, ["--tag", "System", str(stage)],
                                                               configuration_root=stage, runtime_directory=pin), 0)
                    status_file = private / "backup-status.json"
                    receipt = json.loads(status_file.read_text())["last_verified"]
                    self.assertEqual((receipt["archive_uid"], receipt["archive_gid"]), (archive_uid, archive_gid))
                    with patch.object(archive_system.sys, "executable", str(launcher)):
                        self.assertEqual(archive_system.backup(
                            source, private, lock, holder.fileno(), command,
                            ["--tag", "System", "--exclude", archive_install.BUNDLE, str(stage)],
                            configuration_root=stage, runtime_directory=pin), archive_system.ARCHIVE_FAILED)
                    failure = json.loads(status_file.read_text())
                    self.assertTrue(failure["status"].startswith("verification_failed"))
                    self.assertEqual(failure["last_verified"], receipt)
                finally:
                    writer_process.terminate()
                    writer_process.wait(timeout=5)

                # Emulate the lost NVMe: recover with no live files or release directories.
                shutil.rmtree(state)
                for file in (writer, opt_in, system_job):
                    file.unlink()
                shutil.rmtree(stage)
                shutil.rmtree(pin_root)
                self.assertFalse(pin_root.exists())
                with TemporaryDirectory(dir=private) as target, TemporaryDirectory(dir=private) as configs:
                    restored = archive_system.recover(command, receipt["snapshot_id"], list(map(Path, receipt["paths"])),
                                                      Path(target), 30, holder.fileno())
                    for path in (restored, *(restored / name for name in archive_backup.ARTIFACTS)):
                        self.assertEqual((path.stat().st_uid, path.stat().st_gid), (archive_uid, archive_gid))
                    self.assertEqual(stat.S_IMODE(restored.stat().st_mode), 0o700)
                    manifest = archive_backup.verify(restored, owner=archive_uid, group=archive_gid,
                                                     expected=receipt["manifest"])
                    self.assertEqual(manifest["source_watermarks"]["ifs"]["last_retrieved_us"], ANCHOR * MICRO)
                    stage_path = Path(receipt["configuration"]["path"])
                    archive_system.restic(command, ["restore", f"{receipt['snapshot_id']}:{stage_path.parent}",
                                                    "--target", configs, "--include", f"/{stage_path.name}"],
                                          30, holder.fileno())
                    restored_config = Path(configs) / stage_path.name
                    self.assertEqual(archive_install.verify(restored_config), config)
                    self.assertEqual(archive_install.fingerprint(restored_config / archive_install.RECORD)["sha256"],
                                     receipt["configuration"]["record_sha256"])

                    pin_root.mkdir()
                    pin = pin_root / config["runtime"]["commit"]
                    git_release.stage(commit, config["runtime"]["version"], pin)
                    compatibility = json.loads(subprocess.check_output(
                        [PYTHON, "-EsB", "-m", "mountain_service.forecast_archive", "compatibility"], cwd=pin))
                    for key in ("schema_version", "handoff_contract", "application_id"):
                        self.assertEqual(compatibility[key], config["runtime"][key])
                    for key, name in archive_install.FILES.items():
                        recovered = restored_config / name
                        target_path = Path(config["files"][key]["installed_path"])
                        shutil.copy2(recovered, target_path)
                        self.assertEqual(archive_install.fingerprint(target_path), config["files"][key]["file"])
