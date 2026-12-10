"""Exercise the release transaction against real scratch Git trees and simulated services."""

from contextlib import nullcontext
import hashlib
import http.server
import json
from pathlib import Path
import os
import shlex
import stat
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from dataclasses import replace
from unittest.mock import patch

from deploy.pi import upgrade
from mountain_service import __main__ as mountain_main, store


TEST_ROOT = Path(__file__).resolve().parents[3]


class SimulatedServices:
    def __init__(self, root, units):
        self.root = root
        self.config = units
        self.events = []
        self.release = self.root.resolve()
        self.unhealthy = set()
        self.failed_starts = set()
        self.interrupt = False
        self.fail_reset = False
        self.backup_action = None
        self.backup_busy = False

    def backup_idle(self, name):
        if self.backup_busy:
            raise upgrade.UpgradeError("The System backup service is still running.")

    def backup(self, name, timeout):
        self.events.append(("backup", name))
        self.backup_action()

    def units(self):
        return self.config.copy()

    def state(self, name):
        return self.config[name].active

    def stop(self, name):
        self.events.append(("stop", name))
        self.config[name] = replace(self.config[name], active="inactive")

    def start(self, name):
        self.events.append(("start", name))
        if name == upgrade.APP:
            if self.state(name) == "active":
                raise AssertionError("duplicate collector start")
            self.release = self.root.resolve()
            if self.interrupt:
                self.interrupt = False
                raise KeyboardInterrupt
        if (self.release, name) in self.failed_starts:
            self.config[name] = replace(self.config[name], active="failed")
            raise upgrade.UpgradeError("simulated start failure")
        self.config[name] = replace(self.config[name], active="active")

    def reset_failed(self, name):
        self.events.append(("reset", name))
        if self.fail_reset:
            raise upgrade.UpgradeError("simulated reset failure")
        if self.state(name) == "failed":
            self.config[name] = replace(self.config[name], active="inactive")

    def check_firewall(self, expected):
        if self.state(upgrade.FIREWALL) != expected:
            raise upgrade.UpgradeError("simulated firewall mismatch")

    def healthy(self, unit, origin, release=None):
        self.events.append(("probe", unit))
        if (self.release, unit) in self.unhealthy or self.state(unit) != "active":
            raise upgrade.UpgradeError("simulated health failure")
        if release is not None and release != self.release:
            raise AssertionError("backend serves the wrong release")
        expected = "http://127.0.0.1:8765" if unit == upgrade.APP else "http://192.168.17.2:8780"
        if origin != expected:
            raise AssertionError("wrong health origin")


class FixtureRestic(upgrade.ResticBackup):
    def repository_id(self):
        return "a" * 64

    def snapshots(self):
        parent = self.password_file.parent
        return [{"id": "2" * 64}, {"id": "1" * 64}] if (parent / "result-ready").exists() else [{"id": "1" * 64}]

    def verify_snapshot(self):
        return {"repository_id": "a" * 64, "snapshot_id": self.snapshot, "config_prefix": self.config_prefix,
                "unit_prefix": self.unit_prefix, "release_path": self.release_path}

    def restore_configuration(self, target, selected, _files):
        for name in selected.values():
            path = name.lstrip("/")
            destination = target / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            directory = "result-snapshot" if self.snapshot == "2" * 64 else "system-snapshot"
            shutil.copy2(self.password_file.parent / directory / path, destination)


@unittest.skipIf(os.geteuid() == 0, "run scratch integration tests as the unprivileged operator")
class UpgradeTests(unittest.TestCase):
    def setUp(self):
        private = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        self.addCleanup(private.cleanup)
        self.work = Path(private.name)
        self.repo = self.directory("repo")
        self.git("init", "-q")
        self.git("config", "user.email", "release-test@example.test")
        self.git("config", "user.name", "Release Test")
        self.directory("repo/mountain_service")
        self.directory("repo/poc")
        (self.repo / "poc/__init__.py").write_text("")
        (self.repo / "index.html").write_text("synthetic baseline")
        self.initial = self.new_revision("0.3.4")
        self.candidate = self.new_revision("0.4.0")
        self.release_io = upgrade.GitRelease(self.repo)
        self.app = self.directory("opt")
        self.releases = self.directory("opt/releases")
        self.old_release = self.releases / f"v0.3.4-{self.initial[:12]}"
        self.new_release = self.releases / f"v0.4.0-{self.candidate[:12]}"
        self.release_io.stage(self.initial, "0.3.4", self.old_release)
        self.current = self.app / "current"
        self.original_link = f"releases/{self.old_release.name}"
        self.current.symlink_to(self.original_link)
        self.config = self.directory("etc")
        self.unit_dir = self.directory("units")
        self.lan = "http://192.168.17.2:8780"
        self.state_dir = self.directory("state", 0o700)
        self.db = self.state_dir / "mountain.sqlite"
        store.prepare(self.db)
        with store.connect(self.db, write=True) as db:
            store.charge_manual_weather(db, 122, 6)
        self.env = self.config / "service.env"
        self.env.write_text(f"MOUNTAIN_API_PORT=8765\nMOUNTAIN_DB={self.db}\n"
                            f'MOUNTAIN_EDGE_ARGS="--allow-origin {self.lan}"\n'
                            'MOUNTAIN_COLLECT_ARGS="--collect ifs --collect drivebc_whitewater"\n')
        self.env.chmod(0o600)
        for name in ("nginx.conf", "proxy.conf", "firewall.nft"):
            (self.config / name).write_text("synthetic " + name + "\n")
        (self.config / "firewall.nft").chmod(0o644)
        self.directory("etc/ingress")
        (self.config / "ingress/lan.conf").write_text("synthetic LAN policy")
        dropin_dir = self.directory(f"units/{upgrade.EDGE}.d")
        dropin = dropin_dir / "firewall.conf"
        dropin.write_text("synthetic dependency")
        self.baseline = {}
        for unit, enabled in zip(upgrade.UNITS, ("enabled", "enabled", "static")):
            fragment = self.unit_dir / unit
            fragment.write_text("synthetic " + unit)
            self.baseline[unit] = upgrade.Unit("active", enabled, str(fragment),
                                               (str(dropin),) if unit == upgrade.EDGE else ())
        self.services = SimulatedServices(self.current, self.baseline.copy())
        self.install = upgrade.Installation(self.app, self.config, self.unit_dir, self.services)
        self.private_backup = self.directory("backup", 0o700)
        self.password_file = self.private_backup / "password"
        self.password_file.write_text("synthetic fixture only\n")
        self.password_file.chmod(0o600)
        self.receipt = self.private_backup / "verified.json"
        self.snapshot = self.directory("backup/system-snapshot", 0o700)
        self.backup = FixtureRestic("1" * 64, "/System/Mountain config", "/System/units",
                                   "/System/records/release.txt", None, self.password_file)
        template = self.private_backup / "record-template"
        template.write_bytes(b"Version {{version}}\r\nGit {{commit}}\r\nRelease {{target}}\r\n")
        template.chmod(0o600)
        self.template = upgrade.ReleaseRecordTemplate.read(template)
        identity = self.install.identity(self.initial, "0.3.4", self.old_release)
        self.old_record = self.template.render(identity)
        upgrade.write_private(self.install.metadata, self.old_record, mode=0o640)
        self.new_record = self.template.render(self.install.identity(self.candidate, "0.4.0", self.new_release))
        installed = self.install.files(self.baseline)
        self.selected = self.backup.selected_files(installed)
        for name, source in self.selected.items():
            target = self.snapshot / source.lstrip("/")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(installed[name], target)
        self.make_receipt()
        self.files_before = self.install.file_manifest(self.baseline)
        self.db_before = hashlib.sha256(self.db.read_bytes()).hexdigest()

    def directory(self, name, mode=0o755):
        path = self.work / name
        path.mkdir(mode=mode)
        path.chmod(mode)
        return path

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def new_revision(self, version):
        module = self.repo / "mountain_service/__main__.py"
        module.write_text(f"print({version!r})\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Release " + version)
        return self.git("rev-parse", "HEAD")

    def make_receipt(self, restic=None, template=None):
        with self.install.lock():
            self.install.verify_backup(self.release_io, restic or self.backup, template or self.template,
                                       self.receipt, self.initial, "0.3.4")

    def perform(self, *, preflight=False, sha=None, version="0.4.0", lan="default", restic=None, plan=None):
        with self.install.lock():
            self.install.upgrade(self.release_io, sha or self.candidate, version, restic or self.backup,
                                 self.template, self.receipt, self.lan if lan == "default" else lan, preflight, plan)

    def capture_system(self):
        for name, path in self.install.files(self.baseline).items():
            destination = self.private_backup / "result-snapshot" / self.selected[name].lstrip("/")
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
        (self.private_backup / "result-ready").touch()

    def finalize(self, **kwargs):
        with self.install.lock():
            self.install.finalize(self.release_io, self.backup, self.template, "system-backup.service",
                                  900, nullcontext, **kwargs)

    def config_plan(self, changes):
        entries = {}
        for index, (target, content) in enumerate(changes.items()):
            name = f"approved-{index}"
            upgrade.write_private(self.private_backup / name, content)
            entries[target] = {"source": name, "sha256": hashlib.sha256(content).hexdigest()}
        plan = self.private_backup / "plan.json"
        upgrade.write_json(plan, {"commit": self.candidate, "files": entries})
        return plan

    def assert_preserved(self, *, activated=False):
        installed = self.install.file_manifest(self.baseline)
        before = self.files_before.copy()
        record = installed.pop("config/release.txt")
        previous = before.pop("config/release.txt")
        self.assertEqual((record["mode"], record["group"]), (previous["mode"], previous["group"]))
        self.assertEqual(installed, before)
        self.assertEqual(self.install.metadata.read_bytes(), self.new_record if activated and not self.install.transaction() else self.old_record)
        self.assertFalse((self.config / "release.json").exists())
        self.assertEqual(self.services.units(), self.baseline)
        self.assertEqual(hashlib.sha256(self.db.read_bytes()).hexdigest(), self.db_before)
        with store.connect(self.db) as handle:
            self.assertEqual(store.manual_weather_used(handle, 122), 1)
        self.assertNotIn(("stop", upgrade.FIREWALL), self.services.events)
        self.assertNotIn(("start", upgrade.FIREWALL), self.services.events)

    def assert_not_activated(self):
        self.assertEqual(os.readlink(self.current), self.original_link)
        self.assertEqual(self.install.metadata.read_bytes(), self.old_record)
        self.assertFalse(self.new_release.exists())
        self.assertFalse(any(event[0] in ("stop", "start") for event in self.services.events))

    def test_preflight_stages_without_mutating_services_or_release_pointer(self):
        self.perform(preflight=True)
        self.assert_not_activated()
        self.assert_preserved()

    def test_upgrade_preserves_state_boot_and_previous_release(self):
        self.perform()
        self.assertTrue(self.old_release.is_dir())
        self.assertEqual(self.current.resolve(), self.new_release)
        self.assertEqual(self.install.metadata.read_bytes(), self.old_record)
        self.assertEqual(self.install.transaction()["phase"], "acceptance")
        actions = [event for event in self.services.events if event[0] in ("stop", "start")]
        self.assertEqual(actions, [("stop", upgrade.EDGE), ("stop", upgrade.APP),
                                   ("start", upgrade.APP), ("start", upgrade.EDGE)])
        self.assert_preserved(activated=True)

    def test_bad_revision_wrong_version_and_unapproved_lan_fail_before_stop(self):
        for args in ({"sha": self.candidate[:12]}, {"sha": "f" * 40}, {"version": "0.4.1"},
                     {"lan": "http://192.168.17.3:8780"}, {"lan": None}):
            with self.subTest(args=args), self.assertRaises(upgrade.UpgradeError):
                self.perform(**args)
            self.assert_not_activated()

    def test_local_replace_ref_cannot_change_approved_content(self):
        replacement = self.new_revision("0.4.1")
        self.git("replace", self.candidate, replacement)
        self.perform()
        self.assertEqual((self.new_release / "mountain_service/__main__.py").read_text(), "print('0.4.0')\n")

    def test_local_archive_attributes_cannot_omit_reviewed_files(self):
        (self.repo / ".git/info/attributes").write_text("index.html export-ignore\n")
        with self.assertRaisesRegex(upgrade.UpgradeError, "omits files"):
            self.perform()
        self.assert_not_activated()

    def test_requires_exact_restored_configuration_and_verified_snapshot(self):
        (self.snapshot / self.selected["config/service.env"].lstrip("/")).chmod(0o644)
        with self.assertRaisesRegex(upgrade.UpgradeError, "permissions"):
            self.make_receipt()
        with self.assertRaisesRegex(upgrade.UpgradeError, "does not match the receipt"):
            self.perform(restic=replace(self.backup, snapshot="4" * 64))
        with self.assertRaisesRegex(upgrade.UpgradeError, "does not match the receipt"):
            self.perform(restic=replace(self.backup, config_prefix="/System/Incorrect directory"))
        self.assert_not_activated()

    def test_unknown_release_record_format_fails_without_replacing_receipt(self):
        old_receipt = self.receipt.read_bytes()
        unsupported = upgrade.ReleaseRecordTemplate(b"{{commit}}\n")
        with self.assertRaisesRegex(upgrade.UpgradeError, "does not match the installed release.txt"):
            self.make_receipt(template=unsupported)
        self.assertEqual(self.receipt.read_bytes(), old_receipt)
        self.assert_not_activated()

    @unittest.skipUnless(os.getenv("RESTIC_PATH") or shutil.which("restic"), "set RESTIC_PATH to exercise native restore")
    @unittest.skipUnless(shutil.which("rclone"), "rclone is required for the scratch backend test")
    def test_restic_rclone_restores_only_mountain_files_from_real_mixed_snapshot(self):
        executable = os.getenv("RESTIC_PATH") or shutil.which("restic")
        rclone_config = self.private_backup / "rclone.conf"
        rclone_config.write_text("[fixture]\ntype = local\n")
        rclone_config.chmod(0o600)
        locator = "rclone:fixture:" + str(self.private_backup / "restic")
        for name in ("Music", "Home Assistant", "Calendar", "System/unrelated", "System/Mountain config/unrelated"):
            (self.snapshot / name).write_text("synthetic unrelated snapshot entry\n")
        command = [executable, "--no-cache", "--password-file", str(self.password_file)]
        environment = {"PATH": os.defpath, "RESTIC_REPOSITORY": locator, "RCLONE_CONFIG": str(rclone_config)}
        subprocess.run([*command, "init"], check=True, capture_output=True, timeout=25, env=environment)
        output = subprocess.check_output([*command, "backup", "--json", "--tag", "System", "."],
                                         cwd=self.snapshot, timeout=25, env=environment)
        snapshot = json.loads(output.splitlines()[-1])["snapshot_id"]
        restic = upgrade.ResticBackup(snapshot, self.backup.config_prefix, self.backup.unit_prefix,
                                      self.backup.release_path, None, self.password_file, rclone_config)
        with patch.object(upgrade, "RESTIC_EXECUTABLE", executable), patch.dict(
            os.environ, {"RESTIC_REPOSITORY": locator, "RCLONE_CONFIG_PASS": ""}
        ):
            self.make_receipt(restic=replace(restic, snapshot=None, config_prefix=None, unit_prefix=None,
                                             release_path=None))
            proof = upgrade.read_json(self.receipt)["restic"]
            self.assertEqual(proof["snapshot_id"], snapshot)
            self.assertRegex(proof["repository_id"], r"^[0-9a-f]{64}$")
            self.assertEqual(list(self.private_backup.glob(".restore-*")), [])

            self.perform(preflight=True, restic=restic)
            self.assert_not_activated()
            with self.assertRaisesRegex(upgrade.UpgradeError, "Restic cat snapshot.*failed"):
                self.perform(restic=replace(restic, snapshot="2" * 64))
            self.assert_not_activated()
            self.perform(restic=restic)

            lock = self.private_backup / "native-backup.lock"
            lock.touch(mode=0o600)

            def backup_lock():
                return upgrade.system_backup_lock(lock, os.geteuid())

            def run_system_job():
                with backup_lock():
                    for name, path in self.install.files(self.baseline).items():
                        shutil.copy2(path, self.snapshot / self.selected[name].lstrip("/"))
                    subprocess.check_output([*command, "backup", "--json", "--tag", "System", "."],
                                            cwd=self.snapshot, timeout=25, env=environment)

            self.services.backup_action = run_system_job
            self.install.finalize(self.release_io, restic, self.template, "system-backup.service",
                                  900, backup_lock)
            result = upgrade.read_json(self.app / ".last-finalized.json")["restic"]
            self.assertNotEqual(result["snapshot_id"], snapshot)
            self.assertEqual(result["repository_id"], proof["repository_id"])

        self.assertEqual(self.current.resolve(), self.new_release)
        self.assert_preserved(activated=True)

    def test_receipt_rejects_changed_config_boot_settings_and_release_content(self):
        original = self.env.read_bytes()
        self.env.write_bytes(original + b"# configuration changed\n")
        with self.assertRaisesRegex(upgrade.UpgradeError, "configuration changed"):
            self.perform()
        self.env.write_bytes(original)
        self.services.config[upgrade.EDGE] = replace(self.baseline[upgrade.EDGE], enabled="disabled")
        with self.assertRaisesRegex(upgrade.UpgradeError, "Boot enablement"):
            self.perform()
        self.services.config[upgrade.EDGE] = self.baseline[upgrade.EDGE]
        (self.old_release / "index.html").write_text("unexpected local edit")
        with self.assertRaisesRegex(upgrade.UpgradeError, "runtime files"):
            self.perform()
        self.assert_not_activated()

    def test_lan_probe_failure_restores_exact_link_and_allows_safe_retry(self):
        self.services.unhealthy.add((self.new_release, upgrade.EDGE))
        with self.assertRaisesRegex(upgrade.UpgradeError, "previous release was restored"):
            self.perform()
        self.assertEqual(os.readlink(self.current), self.original_link)
        self.assertEqual(self.install.metadata.read_bytes(), self.old_record)
        self.assert_preserved()
        self.services.unhealthy.clear()
        self.perform()
        self.assertEqual(self.current.resolve(), self.new_release)

    def test_failed_start_and_interrupt_roll_back_without_duplicate_start(self):
        self.services.failed_starts.add((self.new_release, upgrade.APP))
        with self.assertRaisesRegex(upgrade.UpgradeError, "previous release was restored"):
            self.perform()
        self.services.failed_starts.clear()
        self.services.interrupt = True
        with self.assertRaisesRegex(upgrade.UpgradeError, "previous release was restored"):
            self.perform()
        self.assertEqual(os.readlink(self.current), self.original_link)
        self.assert_preserved()

    def test_failure_to_restart_previous_release_reports_manual_recovery(self):
        self.services.unhealthy.add((self.new_release, upgrade.APP))
        self.services.fail_reset = True
        with self.assertRaisesRegex(upgrade.UpgradeError, "manual rollback"):
            self.perform()
        self.assertEqual(os.readlink(self.current), self.original_link)
        self.assertEqual(self.install.metadata.read_bytes(), self.old_record)

    def test_finalization_publication_failure_is_retryable_without_redeployment(self):
        self.perform()
        self.services.backup_action = self.capture_system

        def fail_after_write(path, data, **permissions):
            publish(path, data, **permissions)
            if data == self.new_record:
                raise OSError("synthetic fsync error")

        publish = upgrade.write_private
        with patch.object(upgrade, "write_private", side_effect=fail_after_write):
            with self.assertRaises(OSError):
                self.finalize()
        self.assertEqual(self.install.transaction()["phase"], "finalizing")
        self.assertEqual(self.install.metadata.read_bytes(), self.new_record)
        events = list(self.services.events)
        self.finalize()
        self.assertIsNone(self.install.transaction())
        self.assertEqual(self.current.resolve(), self.new_release)
        self.assert_preserved(activated=True)
        self.assertTrue((self.app / ".last-finalized.json").is_file())
        self.assertFalse(any(action in ("start", "stop") for action, _ in self.services.events[len(events):]))

    def test_pending_survives_new_process_and_reject_restores_config(self):
        old_env = self.env.read_bytes()
        proxy = self.config / "proxy.conf"
        old_proxy = proxy.read_bytes()
        plan = self.config_plan({"config/service.env": old_env + b"MOUNTAIN_WHITEWATER_WEBCAMS=1\n",
                                 "config/proxy.conf": old_proxy + b"# reviewed fixture\n"})
        self.perform(preflight=True, plan=plan)
        self.assert_not_activated()
        self.assertEqual(self.env.read_bytes(), old_env)
        self.perform(plan=plan)
        self.assertNotEqual(self.env.read_bytes(), old_env)
        self.assertNotEqual(proxy.read_bytes(), old_proxy)
        self.install = upgrade.Installation(self.app, self.config, self.unit_dir,
                                            SimulatedServices(self.current, self.baseline.copy()))
        self.assertEqual(self.install.transaction()["phase"], "acceptance")
        with self.assertRaisesRegex(upgrade.UpgradeError, "deployment is pending"):
            self.perform()
        self.install.reject()
        self.assertIsNone(self.install.transaction())
        self.assertEqual(self.env.read_bytes(), old_env)
        self.assertEqual(proxy.read_bytes(), old_proxy)
        self.assertEqual(os.readlink(self.current), self.original_link)
        self.assertEqual(self.install.metadata.read_bytes(), self.old_record)

    def test_config_start_failure_restores_settings_and_rejects_unsafe_plan(self):
        original = self.env.read_bytes()
        plan = self.config_plan({"config/service.env": original.replace(b"8765", b"8766")})
        with self.assertRaisesRegex(upgrade.UpgradeError, "backend port"):
            self.perform(plan=plan)
        self.assert_not_activated()
        plan = self.config_plan({"config/firewall.nft": b"unreviewed firewall"})
        with self.assertRaisesRegex(upgrade.UpgradeError, "unsupported config target"):
            self.perform(plan=plan)
        self.assert_not_activated()
        plan = self.config_plan({"config/service.env": original + b"MOUNTAIN_WHITEWATER_WEBCAMS=1\n"})
        self.services.failed_starts.add((self.new_release, upgrade.EDGE))
        with self.assertRaisesRegex(upgrade.UpgradeError, "previous release was restored"):
            self.perform(plan=plan)
        self.assertEqual(self.env.read_bytes(), original)
        self.assert_preserved()

    def test_avalanche_opt_in_config_plan_activation_and_rollback(self):
        original = self.env.read_bytes()
        flags = ("--avcan-bulletin", "--avcan-sherpa")
        for key in ("MOUNTAIN_AVCAN_BULLETIN", "MOUNTAIN_AVCAN_SHERPA"):
            with self.subTest(rejected=key):
                plan = self.config_plan({"config/service.env": original + f"{key}=1\n".encode()})
                with self.assertRaisesRegex(upgrade.UpgradeError, "other environment entries"):
                    self.perform(preflight=True, plan=plan)
                self.assert_not_activated()
                self.assertIsNone(self.install.transaction())
                self.assert_preserved()

        old_collect = 'MOUNTAIN_COLLECT_ARGS="--collect ifs --collect drivebc_whitewater"'
        new_collect = old_collect[:-1] + " " + " ".join(flags) + '"'
        approved = original.replace(old_collect.encode(), new_collect.encode())
        self.assertNotEqual(approved, original)
        plan = self.config_plan({"config/service.env": approved})
        self.perform(preflight=True, plan=plan)
        self.assert_not_activated()
        self.assert_preserved()

        self.perform(plan=plan)
        self.assertEqual(self.env.read_bytes(), approved)
        self.assertEqual(self.current.resolve(), self.new_release)
        self.assertEqual(self.install.transaction()["phase"], "acceptance")
        self.assertEqual(self.install.metadata.read_bytes(), self.old_record)
        self.assertEqual(self.services.units(), self.baseline)

        # The shipped ExecStart splits the expanded collector list into arguments.
        # Exercise the application parser with the applied list without starting collection.
        collect_args = shlex.split(shlex.split(new_collect.partition("=")[2])[0])
        baseline_args = [arg for arg in collect_args if arg not in flags]
        with tempfile.TemporaryDirectory() as directory:
            for selected in ((), flags[:1], flags[1:], flags):
                with self.subTest(flags=selected):
                    args = ["mountain", "serve", "--db", str(Path(directory) / "mountain.sqlite"),
                            *baseline_args, *selected]
                    with (patch.object(sys, "argv", args), patch.object(mountain_main, "serve") as serve,
                          patch.object(mountain_main.os, "umask")):
                        self.assertEqual(mountain_main.main(), 0)
                    self.assertEqual(serve.call_args.args[2], {"ifs", "drivebc_whitewater"})
                    self.assertEqual(serve.call_args.kwargs["avcan_bulletin"], flags[0] in selected)
                    self.assertEqual(serve.call_args.kwargs["avcan_sherpa"], flags[1] in selected)

        # Reopen the real journal with a new utility instance, then reject.
        self.install = upgrade.Installation(self.app, self.config, self.unit_dir, self.services)
        with self.install.lock():
            self.install.reject()
        self.assertIsNone(self.install.transaction())
        self.assertEqual(os.readlink(self.current), self.original_link)
        self.assertEqual(self.env.read_bytes(), original)
        self.assert_preserved()

        # A reviewed plan must also roll back if the newly started edge fails its health gate.
        receipt = self.receipt.read_bytes()
        self.services.unhealthy.add((self.new_release, upgrade.EDGE))
        with self.assertRaisesRegex(upgrade.UpgradeError, "previous release was restored"):
            self.perform(plan=plan)
        self.assertIsNone(self.install.transaction())
        self.assertEqual(os.readlink(self.current), self.original_link)
        self.assertEqual(self.env.read_bytes(), original)
        self.assertEqual(self.receipt.read_bytes(), receipt)
        self.assert_preserved()
        self.assertNotIn(("backup", "system-backup.service"), self.services.events)

    def test_interrupted_activation_stays_pending_until_explicit_rejection(self):
        class PowerLoss(BaseException):
            pass

        with patch.object(self.install, "start_release", side_effect=PowerLoss):
            with self.assertRaises(PowerLoss):
                self.perform()
        self.assertEqual(self.install.transaction()["phase"], "activating")
        with self.assertRaisesRegex(upgrade.UpgradeError, "interrupted activation"):
            self.finalize()
        self.install.reject()
        self.assertIsNone(self.install.transaction())
        self.assert_preserved()

    def test_backup_failure_keeps_pending_and_retry_uses_completed_snapshot(self):
        self.perform()

        def interrupted_backup():
            self.capture_system()
            self.services.backup_busy = True
            raise upgrade.UpgradeError("Synthetic backup timeout.")

        self.services.backup_action = interrupted_backup
        with self.assertRaisesRegex(upgrade.UpgradeError, "backup timeout"):
            self.finalize()
        self.assertEqual(self.install.transaction()["phase"], "finalizing")
        with self.assertRaisesRegex(upgrade.UpgradeError, "still running"):
            self.finalize()
        self.services.backup_busy = False
        self.finalize()
        self.assertEqual(self.services.events.count(("backup", "system-backup.service")), 1)
        self.assert_preserved(activated=True)

    def test_ambiguous_finalization_requires_exact_new_snapshot(self):
        self.perform()
        self.services.backup_action = self.capture_system
        known = FixtureRestic.snapshots

        def overlapping(backup):
            latest = known(backup)
            return [{"id": "3" * 64}, *latest] if len(latest) == 2 else latest

        with patch.object(FixtureRestic, "snapshots", overlapping):
            with self.assertRaisesRegex(upgrade.UpgradeError, "Resolve ambiguity"):
                self.finalize()
            with self.assertRaisesRegex(upgrade.UpgradeError, "outside this finalization"):
                self.finalize(result_snapshot="1" * 64)
            self.finalize(result_snapshot="2" * 64)
        self.assertEqual(self.services.events.count(("backup", "system-backup.service")), 1)
        self.assert_preserved(activated=True)

    def test_backup_lock_uses_existing_inode_and_refuses_overlap(self):
        lock = self.private_backup / "system.lock"
        with self.assertRaisesRegex(upgrade.UpgradeError, "could not open"):
            with upgrade.system_backup_lock(lock, os.geteuid()):
                self.fail("missing lock should never be created")
        lock.touch(mode=0o600)
        with upgrade.system_backup_lock(lock, os.geteuid()):
            with self.assertRaisesRegex(upgrade.UpgradeError, "lock is held"):
                with upgrade.system_backup_lock(lock, os.geteuid()):
                    self.fail("lock should be held")

    def test_scheduled_snapshot_during_acceptance_cannot_recover_prior_release(self):
        plan = self.config_plan({"config/service.env": self.env.read_bytes() + b"MOUNTAIN_WHITEWATER_WEBCAMS=1\n"})
        self.perform(plan=plan)
        self.assertEqual(self.install.metadata.read_bytes(), self.old_record)
        self.capture_system()
        self.install.reject()

        with self.assertRaisesRegex(upgrade.BackupMismatch, "config/service.env"):
            self.make_receipt(restic=replace(self.backup, snapshot="2" * 64))
        self.make_receipt(restic=replace(self.backup, snapshot=None))
        self.assertEqual(upgrade.read_json(self.receipt)["restic"]["snapshot_id"], "1" * 64)

    def test_malformed_verification_evidence_mid_activation_rolls_back(self):
        probe = self.services.healthy

        def corrupt_receipt(unit, origin, release=None):
            probe(unit, origin, release)
            if self.services.release == self.new_release:
                self.receipt.write_text("{")

        with patch.object(self.services, "healthy", side_effect=corrupt_receipt):
            with self.assertRaisesRegex(upgrade.UpgradeError, "previous release was restored"):
                self.perform()
        self.assertEqual(os.readlink(self.current), self.original_link)
        self.assertEqual(self.install.metadata.read_bytes(), self.old_record)
        self.assert_preserved()

    def test_disabled_edge_stays_stopped_and_lock_rejects_second_upgrade(self):
        self.baseline[upgrade.EDGE] = replace(self.baseline[upgrade.EDGE], active="inactive", enabled="disabled")
        self.services.config = self.baseline.copy()
        self.make_receipt()
        with self.install.lock(), self.assertRaisesRegex(upgrade.UpgradeError, "already|operation is running"):
            self.perform()
        self.perform(lan=None)
        self.assertNotIn(("start", upgrade.EDGE), self.services.events)
        self.assert_preserved(activated=True)


class ProbeTests(unittest.TestCase):
    def test_root_sticky_backup_lock_parent_does_not_relax_credential_checks(self):
        with tempfile.TemporaryDirectory(dir=TEST_ROOT) as scratch:
            lock_dir = Path(scratch) / "lock"
            lock_dir.mkdir()
            lock_dir.chmod(0o1777)
            lock = lock_dir / "existing.lock"
            lock.touch(mode=0o600)
            original = lock.stat()
            # Only UID metadata is simulated. The mode checks, safe opens,
            # symlinks and contention run against real local inodes.
            operator = os.geteuid() or 1000
            owners = {lock_dir.stat().st_ino: 0, original.st_ino: 0}
            native_fstat = os.fstat

            def fstat_with_owners(fd):
                result = native_fstat(fd)
                if result.st_ino in owners:
                    values = list(result)
                    values[4] = owners[result.st_ino]
                    return os.stat_result(values)
                return result

            with patch.object(upgrade.os, "fstat", side_effect=fstat_with_owners):
                with upgrade.system_backup_lock(lock, operator):
                    with self.assertRaisesRegex(upgrade.UpgradeError, "lock is held"):
                        with upgrade.system_backup_lock(lock, operator):
                            self.fail("the existing inode should already be locked")
                self.assertEqual(lock.stat().st_ino, original.st_ino)
                self.assertEqual(stat.S_IMODE(lock.stat().st_mode), 0o600)
                with self.assertRaisesRegex(upgrade.UpgradeError, "ancestor directory is unsafe"):
                    upgrade.credential_bytes(lock, "Password file", operator, operator_owned=True)

                for dir_uid, dir_mode, file_uid, file_mode, message in (
                    (operator, 0o1777, 0, 0o600, "ancestor directory is unsafe"),
                    (0, 0o0777, 0, 0o600, "ancestor directory is unsafe"),
                    (0, 0o1777, operator, 0o600, "unsafe file owner"),
                    (0, 0o1777, 0, 0o664, "unsafe file owner"),
                    (0, 0o1777, 0, 0o644, "unsafe file owner"),
                ):
                    with self.subTest(dir_uid=dir_uid, dir_mode=oct(dir_mode),
                                      file_uid=file_uid, file_mode=oct(file_mode)):
                        owners[lock_dir.stat().st_ino] = dir_uid
                        owners[original.st_ino] = file_uid
                        lock_dir.chmod(dir_mode)
                        lock.chmod(file_mode)
                        with self.assertRaisesRegex(upgrade.UpgradeError, message):
                            with upgrade.system_backup_lock(lock, operator):
                                self.fail("an unsafe lock should not be acquired")

                lock.chmod(0o600)
                link = lock_dir / "symlink"
                link.symlink_to(lock.name)
                dir_link = lock_dir.with_name("dir-link")
                dir_link.symlink_to(lock_dir, target_is_directory=True)
                for link_path in (link, dir_link / lock.name):
                    with self.assertRaisesRegex(upgrade.UpgradeError, "could not open"):
                        with upgrade.system_backup_lock(link_path, operator):
                            self.fail("a symlink should not be followed")

    def test_restic_refuses_nonregular_or_missing_paths_before_restore(self):
        snapshot = "1" * 64
        restic = upgrade.ResticBackup(snapshot, "/snapshot/config", "/snapshot/units", None,
                                      Path("/unused/repository"), Path("/unused/password"))
        selected = {"config/release.txt": "/snapshot/config/release.txt"}
        file = {"path": selected["config/release.txt"], "type": "file", "size": 12}
        for nodes in ([], [{**file, "type": "symlink"}], [{**file, "size": 14}], [file, file]):
            with self.subTest(nodes=nodes):
                layout = b"\n".join(json.dumps(record).encode("utf-8") for record in ({"id": snapshot}, *nodes))
                with patch.object(upgrade.ResticBackup, "command", return_value=layout) as command:
                    with self.assertRaises(upgrade.UpgradeError):
                        restic.restore_configuration(Path("/unused/restore"), selected,
                                                     {"config/release.txt": {"size": 12}})
                    command.assert_called_once_with("ls", "--json", snapshot, file["path"])

    def test_restic_requires_a_full_snapshot_id_before_access(self):
        restic = upgrade.ResticBackup("latest", "/snapshot/config", "/snapshot/units", None,
                                      Path("/unused/repository"), Path("/unused/password"))
        with patch.object(upgrade.ResticBackup, "command") as command:
            with self.assertRaisesRegex(upgrade.UpgradeError, "full lowercase"):
                restic.verify_snapshot()
            command.assert_not_called()

    def test_restic_rejects_globs_and_ambiguous_snapshot_paths(self):
        restic = upgrade.ResticBackup("1" * 64, "/snapshot/config", "/snapshot/units", None,
                                      Path("/unused/repository"), Path("/unused/password"))
        for path in ("relative/path", "/snapshot/../path", "//snapshot/path", "/snapshot/**", "/snapshot/[file]"):
            with self.subTest(path=path):
                with patch.object(upgrade.ResticBackup, "command") as command:
                    with self.assertRaisesRegex(upgrade.UpgradeError, "canonical, literal"):
                        replace(restic, config_prefix=path).verify_snapshot()
                    command.assert_not_called()

    def test_restic_reuses_file_context_without_inheriting_other_environment(self):
        with tempfile.TemporaryDirectory(dir=TEST_ROOT) as scratch:
            password, repository, rclone = (Path(scratch) / file for file in ("password", "repository", "rclone"))
            for file in (password, repository, rclone):
                upgrade.write_private(file, b"test context")
            restic = upgrade.ResticBackup("1" * 64, "/snapshot/config", "/snapshot/units", None,
                                          repository, password, rclone)
            captured = {}

            def inspect(command, **kwargs):
                staged = Path(kwargs["environment"]["RCLONE_CONFIG"])
                self.assertEqual(staged.read_bytes(), b"test context")
                self.assertEqual(stat.S_IMODE(staged.stat().st_mode), 0o600)
                self.assertNotIn(str(rclone), command)
                self.assertNotIn(str(repository), command)
                captured["parent"] = staged.parent
                captured.update(kwargs)
                return b"{}"

            with patch.dict(os.environ, {"RESTIC_PASSWORD_COMMAND": "unused", "RCLONE_CONFIG_PASS": "fixture"}), patch.object(
                upgrade, "run", side_effect=inspect
            ):
                restic.command("cat", "config")
            self.assertEqual(captured["timeout"], 120)
            self.assertEqual(captured["environment"]["RCLONE_CONFIG_PASS"], "fixture")
            self.assertNotIn("RESTIC_PASSWORD_COMMAND", captured["environment"])
            self.assertFalse(captured["parent"].exists())
            self.assertEqual(rclone.read_bytes(), b"test context")

    def test_credential_owner_type_checks_use_open_descriptors(self):
        with tempfile.TemporaryDirectory(dir=TEST_ROOT) as scratch:
            path = Path(scratch) / "test-credential"
            upgrade.write_private(path, b"fixture credential")
            native_fstat = os.fstat
            uid = os.geteuid()
            operator = uid + 1
            inode = path.stat().st_ino

            def owner(file):
                result = native_fstat(file)
                if result.st_ino != inode:
                    return result
                values = list(result)
                values[4] = operator
                return os.stat_result(values)

            with patch.object(upgrade.os, "fstat", side_effect=owner):
                self.assertEqual(upgrade.credential_bytes(path, "Password file", operator, operator_owned=True),
                                 b"fixture credential")
                with self.assertRaisesRegex(upgrade.UpgradeError, "root ownership"):
                    upgrade.credential_bytes(path, "Rclone config", operator)
            link = path.with_name("link")
            link.symlink_to(path)
            with self.assertRaisesRegex(upgrade.UpgradeError, "could not open"):
                upgrade.credential_bytes(link, "Password file", uid, operator_owned=True)
            path.chmod(0o644)
            with self.assertRaisesRegex(upgrade.UpgradeError, "unsafe file"):
                upgrade.credential_bytes(path, "Password file", uid, operator_owned=True)

    def test_command_failure_and_timeout_have_distinct_redacted_diagnostics(self):
        with self.assertRaisesRegex(upgrade.UpgradeError, r"Listing timed out after 1 seconds[.]"):
            upgrade.run(["/bin/sleep", "10"], timeout=1, operation="Listing")
        with self.assertRaisesRegex(upgrade.UpgradeError, r"Listing failed [(]exit 7[)][.]") as error:
            upgrade.run(["/bin/sh", "-c", "echo private-fixture >&2; exit 7"], timeout=2, operation="Listing")
        self.assertNotIn("private-fixture", str(error.exception))

    def test_snapshot_path_discovery_fails_safely_on_missing_or_ambiguous_matches(self):
        files = {"config/service.env": {}, "config/nginx.conf": {}, "config/release.txt": {},
                 "units/whitewater-mountain.service": {}}
        restic = upgrade.ResticBackup("1" * 64, None, None, None, None, Path("/unused/password"))
        paths = ["/synthetic/config/service.env", "/synthetic/config/nginx.conf",
                 "/synthetic/records/release.txt", "/synthetic/units/whitewater-mountain.service"]

        def discover(entries):
            with patch.object(upgrade.ResticBackup, "listing",
                              return_value=[{"type": "file", "path": path} for path in entries]):
                return restic.discover_paths(files)

        found = discover(paths)
        self.assertEqual(found.config_prefix, "/synthetic/config")
        self.assertEqual(found.unit_prefix, "/synthetic/units")
        self.assertEqual(found.release_path, "/synthetic/records/release.txt")
        with self.assertRaisesRegex(upgrade.UpgradeError, "missing the Mountain config"):
            discover(paths[1:])
        with self.assertRaisesRegex(upgrade.UpgradeError, "ambiguous Mountain config"):
            discover(paths + ["/extra/service.env", "/extra/nginx.conf"])

    def test_restic_restore_uses_its_own_configurable_budget(self):
        snapshot = "1" * 64
        file = "/fixture/release.txt"
        restic = upgrade.ResticBackup(snapshot, "/fixture", "/fixture", None,
                                      None, Path("/unused/password"))
        listing = b'\n'.join(json.dumps(node).encode() for node in (
            {"id": snapshot}, {"path": file, "type": "file", "size": 12}
        ))
        for candidate, seconds in ((restic, 300), (replace(restic, restore_timeout=460), 460)):
            with patch.object(upgrade.ResticBackup, "command", side_effect=[listing, None]) as command:
                candidate.restore_configuration(Path("/unused/restore"),
                                                {"config/release.txt": file},
                                                {"config/release.txt": {"size": 12}})
                self.assertEqual(command.call_args.kwargs["timeout"], seconds)
                self.assertIn(f"--include={file}", command.call_args.args)

    @unittest.skipUnless(shutil.which("curl"), "curl required for loopback HTTP probe")
    def test_health_checks_require_200_and_expected_body_without_redirects(self):
        class Handler(http.server.BaseHTTPRequestHandler):
            response = (200, b'{"status":"ok"}')

            def do_GET(self):
                status, body = self.response
                self.send_response(status)
                self.send_header("Location", "/followed")
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            try:
                origin = f"http://127.0.0.1:{server.server_port}"
                self.assertTrue(upgrade.Services.http_ok(origin))
                for response in ((302, b'{"status":"ok"}'), (503, b'{"status":"ok"}'),
                                 (200, b'{"status":"wrong"}'), (200, b"x" * 200)):
                    Handler.response = response
                    self.assertFalse(upgrade.Services.http_ok(origin))
            finally:
                server.shutdown()
                worker.join()

    def test_health_retry_budget(self):
        services = upgrade.Services()
        with patch.object(services, "state", return_value="active"), patch.object(
                services, "http_ok", return_value=False) as probe, patch("time.sleep") as delay:
            with self.assertRaisesRegex(upgrade.UpgradeError, "retry budget"):
                services.healthy(upgrade.EDGE, "http://127.0.0.1:8765")
        self.assertEqual(probe.call_count, 10)
        self.assertEqual(delay.call_count, 9)

    def test_bad_cli_arguments_are_sanitized(self):
        marker = "synthetic-secret-marker"
        result = subprocess.run([sys.executable, "deploy/pi/upgrade.py", marker],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertNotIn(marker, result.stderr + result.stdout)


if __name__ == "__main__":
    unittest.main()
