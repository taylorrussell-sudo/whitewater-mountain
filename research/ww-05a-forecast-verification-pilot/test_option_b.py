"""Synthetic only. Run as ordinary Linux user, never sudo. See option-b.md."""
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import uuid

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
sys.path.insert(0, str(HERE))
import option_b as b
import owner
from synthetic import fixture, morning_schedule, MORNING, digest

IDS = os.getuid(), os.getgid()
RESTIC = os.environ.get("RESTIC_PATH", "/usr/bin/restic")
EXAMPLE = "--example" in sys.argv
CANARY = b"private-synthetic-password"


def files():
    return {f"{p}/{m}.py": (BASE/p/(m+".py")).read_text()
            for p, names in owner.MODULES.items() for m in names}


def stage_pin(dest, pin):
    for line in owner.git("ls-tree", "--full-tree", "-r", pin, "index.html", "mountain_service", "poc").decode().splitlines():
        mode, _, oid, name = line.split()
        p = dest/name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(owner.git("cat-file", "blob", oid))
        p.chmod(int(mode, 8) & 0o777)


def archive_digest(path):
    return {p.relative_to(path): b.digest(p.read_bytes()) for p in path.rglob("*") if p.is_file()}


class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not IDS[0]:
            raise RuntimeError("Tests require an unprivileged account")
        cls.addClassCleanup(os.umask, os.umask(0o077))
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = cls.root = Path(tmp.name).resolve()
        cls.archive = root/"namespace"
        cls.archive.mkdir()
        cls.staging = root/"russell-backup-stage.aBCD1234"
        category = cls.staging/b.TAG
        category.mkdir(parents=True)
        (category/"unrelated").write_bytes(CANARY)
        cls.folder = cls.archive/".system-archive-fake0001"
        fixture(root, morning_schedule(), through=MORNING).rename(cls.folder)
        cls.manifest = b.parse((cls.folder/b.META).read_bytes())
        cls.app = root/"app"
        cls.release = cls.app/"releases"/("v0.6.0-"+b.BASE[:12])
        stage_pin(cls.release, b.BASE)
        stage_pin(cls.app/"archive-releases"/b.PIN, b.PIN)
        (cls.app/"current").symlink_to(cls.release)
        cls.config_files = {}
        cls.j = dict(phase="active-verified", commit=b.PIN, version="0.5.1", pin_tree_sha256=b.WRITER_TREE)
        for name, (_, mode, field) in b.CONFIG.items():
            p = root/name
            data = f'STAGE="$(mktemp -d {root}/russell-backup-stage.XXXXXXXX)"\n'.encode()
            p.write_bytes(data)
            p.chmod(mode)
            cls.config_files[name] = (p, mode, field)
            cls.j[field] = b.digest(data)
        cls.wrapper = root/"wrapper"
        cls.wrapper.write_text(f'TRUSTED_UPGRADER="{root}/upgrade.py"\n'
                               f'--restic-password-file {root}/key --restic-repository-file {root}/locator '
                               f'--rclone-config {root}/conf\n')
        cls.j["wrapper_sha256"] = b.digest(cls.wrapper.read_bytes())
        (root/"upgrade.py").write_bytes(owner.git("cat-file", "blob", owner.OPERATOR+":deploy/pi/upgrade.py"))
        (root/"key").write_bytes(CANARY)
        (root/"locator").write_bytes(b"rclone:synthetic:unused")
        (root/"conf").write_bytes(b"[synthetic]\n")
        cls.final = dict(release=dict(repository="https://github.com/taylorrussell-sudo/whitewater-mountain",
                                      commit=b.BASE, version="0.6.0", target=str(cls.release)),
                         restic=dict(repository_id="a"*64, snapshot_id="b"*64))
        cls.lock = root/"system.lock"
        cls.lock.touch()
        (cls.app/".upgrade.lock").touch()
        cls.private = root/"private"
        cls.private.mkdir()
        cls.scratch = root/"scratch"
        cls.scratch.mkdir()
        (cls.scratch/"unrelated").write_text("retain")
        cls.sid = "c"*64
        cls.repository = "a"*64
        if Path(RESTIC).is_file():
            old = root/"older"
            old.mkdir()
            cls.older = cls.archive/".system-archive-fake0000"
            # Same archive generation, six fewer retrievals and an earlier capture time.
            with patch.object(uuid, "uuid4", return_value=uuid.UUID(cls.manifest["archive_uuid"])):
                fixture(old, list(morning_schedule())[:-6], through=MORNING-9*3600).rename(cls.older)
            repo = cls.repo = root/"local-only"
            def fixture_command(*args):
                return subprocess.check_output([RESTIC, "--no-cache", "-r", str(repo),
                                                "--password-file", str(root/"key"), *args],
                                               cwd=cls.staging, timeout=45, env={"HOME": str(root)})
            fixture_command("init", "--repository-version", "2")
            fixture_command("backup", "--tag", b.TAG, b.TAG, str(cls.older/b.DB), str(cls.older/b.META))
            cls.old_sid = b.parse(fixture_command("snapshots", "--json"))[0]["id"]
            fixture_command("backup", "--tag", b.TAG, b.TAG, str(cls.folder/b.DB), str(cls.folder/b.META))
            cls.sid, = [r["id"] for r in b.parse(fixture_command("snapshots", "--json")) if r["id"] != cls.old_sid]
            cls.repository = b.parse(fixture_command("cat", "config"))["id"]
            cls.baseline = archive_digest(repo)
        cls.final["restic"]["repository_id"] = cls.repository
        cls.checked = datetime.now(timezone.utc).isoformat()

    def setUp(self):
        ctx = ExitStack()
        self.addCleanup(ctx.close)
        self.ctx = ctx
        old = b.node
        def test_node(path, mode=None, directory=False, ids=b.ROOT, limit=b.MIB):
            if path in self.root.parents:
                return path.lstat()
            return old(path, mode, directory, IDS if ids == (0, 0) else ids, limit)
        units = Path(ctx.enter_context(tempfile.TemporaryDirectory(dir=self.root)))
        ctx.enter_context(patch.multiple(b, ROOT=IDS, APP=self.app, ARCHIVE=self.archive, SYSTEM_LOCK=self.lock,
                                         UNITS=units,
                                         STATE=self.private, ANALYST=IDS, CONFIG=self.config_files,
                                         WRAPPER=self.wrapper, node=test_node, RESTIC=RESTIC))
        self.journal = deepcopy(self.j)
        self.config, _, wrapper, script = b.installation(self.journal, self.final)
        self.secrets, self.stage = b.credentials(wrapper, script)
        self.receipt = dict(snapshot_id=self.sid, archive_uid=IDS[0], archive_gid=IDS[1],
                            paths=[str(self.folder/name) for name in (b.DB, b.META)],
                            manifest=deepcopy(self.manifest), configuration=deepcopy(self.config))
        self.journal.update(active_receipt=deepcopy(self.receipt), empty_receipt=dict(
            manifest=dict(archive_uuid=self.manifest["archive_uuid"], source_watermarks={})))
        self.status = dict(last_verified=self.receipt, checked_at=self.checked, status="verified")
        self.proof = self.select()
        self.snap = dict(id=self.sid, paths=self.receipt["paths"]+[str(self.staging/b.TAG)],
                         tags=[b.TAG], time=self.checked)
        self.work = b.Scratch(self.scratch)
        self.addCleanup(self.work.cleanup)

    def select(self):
        return b.select(self.status, self.journal, self.config, IDS)

    def host(self):
        # Real status, finalization and activation files. Host account and timer are synthetic.
        for path, doc in ((self.private/"adapter.json", self.journal),
                          (self.private/"backup-status.json", self.status),
                          (self.app/".last-finalized.json", self.final)):
            path.write_bytes(b.native(doc))
        account = SimpleNamespace(pw_uid=IDS[0], pw_gid=IDS[1], gr_gid=IDS[1])
        self.ctx.enter_context(patch.object(b.pwd, "getpwnam", return_value=account))
        self.ctx.enter_context(patch.object(b.grp, "getgrnam", return_value=account))
        self.ctx.enter_context(patch.object(b, "platform", return_value="russell-pi-backup.timer"))
        self.ctx.enter_context(patch.object(b.shutil, "disk_usage", return_value=SimpleNamespace(free=500*b.MIB)))

    def evolve(self, *, music=False, journal=True, unsupported=False, bindings=b""):
        # Regenerate the Mountain format-1 configuration exactly as the System stage would.
        job = self.root/"system_job"
        prior = job.read_bytes()
        self.ctx.callback(job.write_bytes, prior)
        candidate = prior + bindings + b'cp -a "$wd_root/system-export/." "$target/wd00/"\n'
        if music:
            candidate += b'restic backup --exclude-file "$patterns" music-assistant\n'
        if unsupported:
            candidate = b'RESTIC_PASSWORD_FILE="/unapproved"\n' + candidate.replace(b"STAGE=", b"OTHER=")
        job.write_bytes(candidate)
        self.current = self.receipt["configuration"]
        self.current["files"]["system_job"]["file"]["sha256"] = b.digest(candidate)
        record = {k: self.current[k] for k in ("runtime", "files", "writer_at_boot")}
        self.current["record_sha256"] = b.digest(b.native(dict(record, format=1)))

        # Fixed installed drop-in selects one private control root. Never run its script or guard.
        root = self.control = b.UNITS/"control"
        directory = root/"program"
        directory.mkdir(parents=True)
        self.dropin = b.UNITS/(b.JOB+".d")/"wd00.conf"
        self.dropin.parent.mkdir()
        self.command = f"{directory}/wd00.py --root {root} --socket /unused.sock guard backup"
        raw = f"[Service]\nExecStart=\nExecStart={self.command}\n".encode()
        self.dropin.write_bytes(raw)
        self.dropin.chmod(0o644)
        (root/"backup.conf").write_bytes(raw)
        (root/"lock").touch()
        module = directory/"wd00.py"
        module.write_bytes(b"raise AssertionError\n")
        module.chmod(0o700)
        self.program = dict(revision="a"*40, files={"wd00.py": b.digest(module.read_bytes())})
        self.wd_write("program/revision.json", self.program)
        inputs = {str(job): b.digest(candidate)}
        if music:
            for name in ("cache_excludes.py", "policy.json"):
                p = b.UNITS/name
                p.write_bytes(b"dummy")
                inputs[str(p)] = b.digest(p.read_bytes())
        self.site = dict(backup_unit=b.JOB, backup_timer="russell-pi-backup.timer",
                         dropin=str(self.dropin), shared_lock=str(self.lock), backup_argv=[str(job)],
                         backup_inputs=inputs, recovery_inputs=list(inputs))
        self.latest = dict(started=MORNING-10, ended=b.instant(self.checked).timestamp(), system="c"*64)
        self.wd_write("backup-receipt.json", self.latest)
        self.txn = dict(phase="accepted", plan=dict(run="fixture", deployment=self.site), backup=self.latest)
        if journal:
            self.wd_write("transaction.json", self.txn)
        self.system = dict(snapshot="e"*64, system="d"*64, revision=self.program["revision"],
                           transaction=["fixture", "accepted"] if journal else [None, None])
        self.publish_site()

    def wd_write(self, name, doc):
        raw = (json.dumps(doc, sort_keys=True)+"\n").encode()
        (self.control/name).write_bytes(raw)
        return b.digest(raw)

    def publish_site(self):
        self.system["site"] = self.wd_write("site.json", self.site)
        self.wd_write("system-proof.json", self.system)

    def preflight(self):
        before = archive_digest(self.root)
        with patch.object(b, "Scratch", side_effect=AssertionError), \
             patch.object(b, "restic_client", side_effect=AssertionError), \
             patch.object(subprocess, "Popen", side_effect=AssertionError):
            try:
                return b.transaction("preflight", {})
            finally:
                self.assertEqual(before, archive_digest(self.root))

    def test_wd00_enrollment_preflight(self):
        self.evolve(journal=False)
        self.host()
        self.assertIn("wd00_evidenced_change", self.preflight())

    def test_wd07_latest_under_prior_proof(self):
        self.evolve(music=True)
        self.assertNotEqual(self.journal["active_receipt"]["configuration"]["record_sha256"],
                            self.current["record_sha256"])
        self.assertNotEqual(self.system["snapshot"], self.receipt["snapshot_id"])
        self.host()
        self.assertIn("wd00_evidenced_change", self.preflight())

    def test_no_trust_from_script_or_current_receipt_alone(self):
        self.evolve(music=True)
        self.host()
        job = self.root/"system_job"
        job.write_bytes(job.read_bytes()+b"# drift\n")
        with patch.object(b, "credentials", side_effect=AssertionError):
            self.assertRaisesRegex(b.Stop, "current_configuration current_script_binding", self.preflight)
            self.dropin.unlink()
            self.assertRaisesRegex(b.Stop, "missing_deployment_evidence", self.preflight)

    def test_separate_receipt_checks(self):
        self.evolve()
        self.host()
        active = self.journal["active_receipt"]
        for obj, key, value, error in (
                (self.journal, "patched_sha256", "1"*64, "historical_fingerprint"),
                (active, "configuration", self.current, "historical_fingerprint"),
                (active["configuration"], "record_sha256", "2"*64, "historical_fingerprint"),
                (self.receipt, "configuration", active["configuration"], "current_configuration"),
                (self.current, "record_sha256", "3"*64, "current_configuration"),
                (active["manifest"], "archive_uuid", str(uuid.uuid4()), "archive_identity")):
            with self.subTest(error=error), patch.dict(obj, {key: value}):
                self.host()
                self.assertRaisesRegex(b.Stop, error, self.preflight)

    def test_deployment_cannot_relax_mountain_pins(self):
        self.evolve()
        self.host()
        for p in (self.root/"writer", self.root/"opt_in", self.wrapper,
                  self.app/"archive-releases"/b.PIN/"index.html", self.release/"index.html"):
            prior = p.read_bytes()
            try:
                p.write_bytes(prior+b"x")
                self.assertRaises(b.Stop, self.preflight)
            finally:
                p.write_bytes(prior)

    def test_stale_or_missing_proof(self):
        self.evolve()
        self.host()
        for key, value in (("site", "1"*64), ("transaction", [None, None]), ("revision", "2"*40)):
            self.wd_write("system-proof.json", dict(self.system, **{key: value}))
            self.assertRaisesRegex(b.Stop, "stale_deployment_proof", self.preflight)
        (self.control/"system-proof.json").unlink()
        self.assertRaisesRegex(b.Stop, "missing_deployment_evidence", self.preflight)

    def test_ambiguous_or_wrong_script(self):
        self.evolve()
        self.host()
        self.site["recovery_inputs"] *= 2
        self.publish_site()
        self.assertRaisesRegex(b.Stop, "current_script_binding", self.preflight)
        self.site["recovery_inputs"].pop()
        self.site["backup_inputs"][str(self.root/"system_job")] = "5"*64
        self.publish_site()
        self.assertRaisesRegex(b.Stop, "current_script_binding", self.preflight)

    def test_guarded_job_fences(self):
        self.evolve()
        self.host()
        with (self.control/"lock").open() as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertRaisesRegex(b.Stop, "deferred_busy", self.preflight)
        for state in ("system_backup_failed", "in_progress"):
            with patch.dict(self.status, status=state):
                self.host()
                self.assertRaisesRegex(b.Stop, "deferred_backup_state", self.preflight)
        self.host()
        self.wd_write("transaction.json", dict(self.txn, phase="prepared"))
        self.assertRaisesRegex(b.Stop, "deferred_transaction", self.preflight)
        self.latest["started"] = MORNING+1
        self.wd_write("transaction.json", self.txn)
        self.wd_write("backup-receipt.json", self.latest)
        self.assertRaisesRegex(b.Stop, "stale_guarded_receipt", self.preflight)

    def test_effective_guard_and_timer(self):
        self.evolve()
        self.host()
        executable = self.command.split()[0]
        active = (f"ActiveState=inactive\nTriggeredBy=russell-pi-backup.timer\nResult=success\n"
                  f"NeedDaemonReload=no\nExecStart={{ path={executable} ; argv[]={self.command} ; ignore_errors=no ; }}")
        for state in (active, active.replace("Reload=no", "Reload=yes"), active.replace("path=/", "path=/other/"),
                      active.replace("guard backup", "guard other"), active.replace("ExecStart=", "ExecStart=x ; argv[]=y ; ")):
            responses = [state.encode(), b"ActiveState=active\nUnitFileState=enabled\nSubState=waiting",
                         f"t {int((b.time.time()+600)*1e6)}".encode(), b"t 0"]
            with patch.object(b, "platform", b.schedule), patch.object(subprocess, "check_output",
                                                                     side_effect=responses) as show:
                if state == active:
                    self.assertIn("passed", self.preflight())
                else:
                    self.assertRaisesRegex(b.Stop, "unsupported_guard", self.preflight)
                for call in show.call_args_list:
                    self.assertIn(call.args[0][0], ("/usr/bin/systemctl", "/usr/bin/busctl"))

    def test_program_and_site_drift(self):
        self.evolve()
        self.host()
        program = self.control/"program"/"wd00.py"
        before = program.read_bytes()
        program.write_bytes(before+b"x")
        self.assertRaisesRegex(b.Stop, "guard_program", self.preflight)
        program.write_bytes(before)
        self.site["shared_lock"] = "/wrong"
        self.wd_write("site.json", self.site)
        self.assertRaisesRegex(b.Stop, "stale_deployment_proof", self.preflight)
        self.publish_site()
        self.assertRaisesRegex(b.Stop, "current_script_binding", self.preflight)

    def test_transaction_must_match_site_and_latest(self):
        self.evolve()
        self.host()
        for patch_value in (dict(backup={}), dict(plan=dict(run="fixture", deployment={}))):
            self.wd_write("transaction.json", dict(self.txn, **patch_value))
            self.assertRaisesRegex(b.Stop, "deployment_transaction", self.preflight)

    def test_unsupported_bindings_and_staging(self):
        self.evolve(unsupported=True)
        self.host()
        self.assertRaisesRegex(b.Stop, "local_binding_ambiguous_password_stage", self.preflight)
        self.dropin.write_bytes(self.dropin.read_bytes()*2)
        self.assertRaisesRegex(b.Stop, "unsupported_guard", self.preflight)

    def test_multiple_independent_problems_are_sanitized(self):
        self.evolve(unsupported=True)
        self.current["record_sha256"] = "1"*64
        self.host()
        with patch.object(b.shutil, "disk_usage", return_value=SimpleNamespace(free=0)):
            self.assertRaisesRegex(b.Stop, "^current_configuration local_binding_ambiguous_password_stage .* space$",
                                   self.preflight)

    def test_integrated_preflight(self):
        self.host()
        before = archive_digest(self.private)
        with patch.object(b, "restic_client") as client:
            self.assertIn("activation_match", b.transaction("preflight", {}))
            client.assert_not_called()
        self.assertEqual(before, archive_digest(self.private))
        with patch.object(b.shutil, "disk_usage", return_value=SimpleNamespace(free=0)):
            self.assertRaisesRegex(b.Stop, "space", b.local)
        status = self.private/"backup-status.json"
        status.chmod(0o644)
        try:
            self.assertRaisesRegex(b.Stop, "permissions", b.local)
        finally:
            status.chmod(0o600)

    def test_pins_and_canonical_receipt(self):
        self.assertEqual(self.proof["evidence"].splitlines()[0].decode(), digest(self.folder))
        self.assertEqual(self.proof["expected"], (self.folder/b.META).read_bytes())
        self.assertEqual(self.stage, str(self.root))
        self.assertEqual(self.secrets["password"], CANARY)
        self.journal["pin_tree_sha256"] = "f"*64
        with self.assertRaises(b.Stop):
            b.installation(self.journal, self.final)

    def test_operator_and_binding(self):
        script = (self.root/"system_job").read_text()
        for wrapper in ("", self.wrapper.read_text().replace("/upgrade.py", "/key"),
                        self.wrapper.read_text()+"RESTIC_PASSWORD_FILE=/fake\n"):
            with self.assertRaises(b.Stop):
                b.credentials(wrapper, script)

    def mixed(self):
        # Ordinary-user files with a synthetic protected prefix and one simulated root leaf.
        self.home = b.UNITS/"home"
        self.context = self.home/".config"
        self.context.mkdir(parents=True)
        self.context.chmod(0o755)
        checkout = self.home/"apps"/"work"
        checkout.mkdir(parents=True)
        checkout.parent.chmod(0o755)
        self.tools = b.UNITS/"etc"/"pin"
        self.tools.mkdir(parents=True)
        (self.tools/"upgrade.py").write_bytes((self.root/"upgrade.py").read_bytes())
        (self.tools/"utility-commit").write_bytes((owner.OPERATOR+"\n").encode())
        (self.tools/"release-template").write_bytes(b"{{version}} {{commit}}\n")
        self.key, self.conf = self.context/"key", self.context/"remote"/"client"
        self.conf.parent.mkdir(mode=0o700)
        self.key.write_bytes(CANARY)
        self.selected = b'[synthetic]\ntype = drive\ntoken = {"access_token":"synthetic-only"}\n'
        self.conf.write_bytes(self.selected+b"[irrelevant]\ntype = local\n")
        # Project ownership onto the exact inode, never onto a replacement at the same name.
        identity, self.conf_ids = self.conf.stat(), (0, IDS[1])
        def metadata(st):
            if not os.path.samestat(st, identity):
                return st
            return os.stat_result((*st[:4], *self.conf_ids, *st[6:]), {"st_ctime_ns": st.st_ctime_ns})
        real_stat, real_fstat = os.stat, os.fstat
        self.ctx.enter_context(patch.object(os, "stat", lambda *a, **kw: metadata(real_stat(*a, **kw))))
        self.ctx.enter_context(patch.object(os, "fstat", lambda fd: metadata(real_fstat(fd))))
        self.account = SimpleNamespace(pw_uid=IDS[0], pw_gid=IDS[1], pw_dir=str(self.home), pw_name="fixture")
        self.ctx.enter_context(patch.object(b.pwd, "getpwuid", return_value=self.account))
        original = b.node
        def protected_only(path, *args, **kw):
            b.need(not path.is_relative_to(self.home), "permissions")
            return original(path, *args, **kw)
        self.ctx.enter_context(patch.multiple(b, SUDO_UID=str(IDS[0]), ETC=self.tools.parent, node=protected_only))
        self.ctx.callback(self.wrapper.write_bytes, self.wrapper.read_bytes())
        self.text = (f'tools="{self.tools}"\ncheckout="{checkout}"\n'
                     f'export RESTIC_PASSWORD_FILE="{self.key}"\nexport RCLONE_CONFIG="{self.conf}"\n'
                     'export RESTIC_REPOSITORY="rclone:synthetic:unused"\n'
                     'exec /usr/bin/python3 -IB "$tools/upgrade.py" --repo "$checkout" '
                     '--release-record-template "$tools/release-template" "$@"\n')
        self.wrapper.write_text(self.text)
        self.journal["wrapper_sha256"] = b.digest(self.wrapper.read_bytes())
        self.script = (self.root/"system_job").read_text()

    def test_reproduce_rclone_owner_result(self):
        self.mixed()
        bindings = "".join(s for s in self.text.splitlines(True) if s.startswith("export "))
        self.evolve(music=True, bindings=bindings.encode())
        self.host()
        before = owner.git("cat-file", "blob", "3442162675a0743f6d22d949ddee74a6629ef8e2:"
                           +owner.PILOT+"/option_b.py")
        prior = {"__name__": "reviewed_3442162"}
        exec(compile(before, "<WW-05A.2>", "exec"), prior)
        prior.update(node=b.node, ETC=b.ETC, SUDO_UID=b.SUDO_UID)
        job = (self.root/"system_job").read_text()
        with self.assertRaises(prior["Stop"]) as failure:
            prior["credentials"](self.text, job)
        self.assertEqual(str(failure.exception),
                         "local_binding_access_rclone utility=wrapper.directory.ok "
                         "checkout=wrapper.reference.ok template=wrapper.directory repository=absent "
                         "locator=job+wrapper.literal password=job+wrapper.literal.operator.ok "
                         "rclone=job+wrapper.literal.operator.owner")
        self.assertIn("wd00_evidenced_change", self.preflight())
        values, _ = b.credentials(self.text, job)
        self.assertEqual(values, dict(self.secrets, **{"rclone.conf": self.selected}))

    def test_rclone_leaf_policy(self):
        self.mixed()
        for ids in (IDS, (IDS[0]+1, IDS[1]), (0, 0), (0, IDS[1]+1)):
            self.conf_ids = ids
            self.assertRaisesRegex(b.Stop, "rclone=.*operator.owner", b.credentials, self.text, self.script)
        self.conf_ids = (0, IDS[1])
        for mode in (0o400, 0o640, 0o602, 0o700, 0o4600):
            self.conf.chmod(mode)
            self.assertRaisesRegex(b.Stop, "rclone=.*file_mode", b.credentials, self.text, self.script)
        self.conf.chmod(0o600)
        self.assertRaisesRegex(b.Stop, "owner", b.operator_input, self.conf, self.account, role="password")
        for path in (self.home/"apps", self.context, self.conf.parent):
            old = path.stat().st_mode
            path.chmod(0o775)
            self.assertRaisesRegex(b.Stop, "directory", b.credentials, self.text, self.script)
            path.chmod(old)
        self.conf.parent.chmod(0o755)
        self.assertRaisesRegex(b.Stop, "rclone=.*directory", b.credentials, self.text, self.script)

    def test_rclone_links_and_replacement(self):
        self.mixed()
        copy = self.conf.with_name("other")
        os.link(self.conf, copy)
        self.assertRaisesRegex(b.Stop, "file_type", b.credentials, self.text, self.script)
        copy.unlink()
        self.conf.rename(copy)
        self.conf.symlink_to(copy)
        self.assertRaises(b.Stop, b.credentials, self.text, self.script)
        self.conf.unlink()
        copy.rename(self.conf)
        for during in ("open", "fdopen"):
            original = getattr(os, during)
            def swap(*args, **kw):
                if during == "fdopen" or args[0] == self.conf.name:
                    self.conf.rename(copy)
                    self.conf.write_bytes(self.selected)
                return original(*args, **kw)
            with patch.object(os, during, side_effect=swap):
                self.assertRaisesRegex(b.Stop, "substitution", b.operator_input,
                                       self.conf, self.account, role="rclone")
            copy.replace(self.conf)
        moved = self.context/"moved"
        self.conf.parent.rename(moved)
        self.conf.parent.symlink_to(moved)
        self.assertRaises(b.Stop, b.credentials, self.text, self.script)

    def test_reproduce_owner_result(self):
        self.mixed()
        before = owner.git("cat-file", "blob", "d907a6023dc8fb6c4ffa121d584e53a9f21defd8:"
                           +owner.PILOT+"/option_b.py")
        namespace = {"__name__": "reviewed_d907a60"}
        exec(compile(before, "<prior reader>", "exec"), namespace)
        namespace["node"] = b.node
        namespace["Stop"] = b.Stop
        with self.assertRaises(namespace["Stop"]) as result:
            namespace["credentials"](self.text, self.script)
        self.assertEqual(str(result.exception),
                         "local_binding_missing_operator_missing_repository_access_password_access_rclone")
        self.host()
        self.assertIn("activation_match", self.preflight())

    def test_operator_and_wd07(self):
        self.mixed()
        self.evolve(music=True)
        self.host()
        self.assertIn("wd00_evidenced_change", self.preflight())
        self.wrapper.write_text(self.text+"# drift\n")
        self.assertRaisesRegex(b.Stop, "wrapper_pin", self.preflight)

    def test_credential_copies_only_in_disposable_fixture(self):
        self.mixed()
        before = archive_digest(self.home)
        secrets, _ = b.credentials(self.text, self.script)
        with patch.object(subprocess, "Popen", side_effect=AssertionError):
            b.restic_client(self.work, secrets, -1)  # construct only, never call
        self.assertEqual((self.work.root/"password").read_bytes(), CANARY)
        self.assertEqual((self.work.root/"repository").read_bytes(), b"rclone:synthetic:unused")
        self.assertEqual((self.work.root/"rclone.conf").read_bytes(), self.selected)
        for path in self.work.root.iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(before, archive_digest(self.home))

    def test_operator_context_and_job_locator(self):
        self.mixed()
        wrapper = self.text.replace('export RESTIC_REPOSITORY="rclone:synthetic:unused"\n', '')
        script = self.script+"readonly RESTIC_REPOSITORY='rclone:synthetic:unused'\n"
        with patch.dict(os.environ, RESTIC_REPOSITORY="rclone:bad:value", RCLONE_CONFIG="unsafe",
                        RESTIC_PASSWORD_FILE="unsafe", SUDO_UID="0"):
            for name in ('"$tools/upgrade.py"', '"${tools}/upgrade.py"', '"$UPGRADE"'):
                w = ('UPGRADE="$tools/upgrade.py"\n' if "UPGRADE" in name else "") + self.text.replace(
                    '"$tools/upgrade.py"', name)
                self.assertEqual(b.credentials(w, self.script)[0]["password"], CANARY)
            values, _ = b.credentials(wrapper, script)
            self.assertEqual(values, dict(self.secrets, **{"rclone.conf": self.selected}))
            self.assertRaisesRegex(b.Stop, "missing_repository", b.credentials, wrapper, self.script)

    def test_operator_identity(self):
        self.mixed()
        for uid in ("", "0", "65534", str(IDS[0]+1)):
            with patch.object(b, "SUDO_UID", uid):
                self.assertRaisesRegex(b.Stop, "access_checkout", b.credentials, self.text, self.script)
        for name, value in (("pw_name", "whitewater-mountain"), ("pw_dir", str(self.tools))):
            with patch.object(self.account, name, value):
                self.assertRaisesRegex(b.Stop, "access_checkout", b.credentials, self.text, self.script)
        self.assertRaises(b.Stop, b.credentials, self.text.replace('--repo "$checkout"', ''), self.script)

    def test_operator_ownership_and_modes(self):
        self.mixed()
        for p, mode in ((self.context, 0o775), (self.home, 0o750), (self.key, 0o644), (self.conf, 0o660)):
            before = p.stat().st_mode
            try:
                p.chmod(mode)
                self.assertRaises(b.Stop, b.credentials, self.text, self.script)
            finally:
                p.chmod(before)
        real = os.stat
        def foreign(name, *args, **kwargs):
            st = real(name, *args, **kwargs)
            if name == self.key.name and "dir_fd" in kwargs:
                return SimpleNamespace(st_uid=IDS[0]+1)
            return st
        with patch.object(os, "stat", side_effect=foreign):
            self.assertRaisesRegex(b.Stop, "operator.owner", b.credentials, self.text, self.script)

    def test_operator_aliases_and_types(self):
        self.mixed()
        data = self.context/"original"
        self.key.rename(data)
        for make in (lambda: self.key.symlink_to(data), lambda: os.link(data, self.key),
                     lambda: os.mkfifo(self.key)):
            make()
            self.assertRaises(b.Stop, b.credentials, self.text, self.script)
            self.key.unlink()
        data.rename(self.key)
        self.context.rename(self.home/"other")
        self.context.symlink_to(self.home/"other")
        self.assertRaises(b.Stop, b.credentials, self.text, self.script)

    def test_operator_substitution_before_open_and_during_read(self):
        self.mixed()
        for during in ("open", "fdopen"):
            original = getattr(os, during)
            def swap(*args, **kw):
                if during == "fdopen" or args[0] == self.key.name:
                    tmp = self.context/"replacement"
                    tmp.write_bytes(b"changed")
                    tmp.replace(self.key)
                return original(*args, **kw)
            with patch.object(os, during, side_effect=swap):
                self.assertRaisesRegex(b.Stop, "substitution", b.operator_input,
                                       self.key, self.account, role="password")

    def test_untrusted_locator_and_ambiguity(self):
        self.mixed()
        for value in ("local:other", "rclone::local:path", "rclone:synthetic:../other",
                      "rclone:synthetic,option:dir", "$(id)", "$RESTIC_REPOSITORY", "rclone:synthetic:x;true"):
            self.assertRaises(b.Stop, b.credentials, self.text.replace("rclone:synthetic:unused", value),
                              self.script)
        for extra in ('RESTIC_REPOSITORY="rclone:synthetic:other"', "RESTIC_REPOSITORY_FILE=/dummy",
                      'RESTIC_PASSWORD_FILE="$other"', 'RESTIC_PASSWORD_FILE="/unexpected"'):
            self.assertRaises(b.Stop, b.credentials, self.text, self.script+"\n"+extra)
        self.assertRaises(b.Stop, b.credentials, self.text+'checkout="/unexpected"\n', self.script)

    def test_credential_alias_and_untrusted_locator_file(self):
        self.mixed()
        self.assertRaisesRegex(b.Stop, "aliased_inputs", b.credentials,
                               self.text.replace(str(self.key), str(self.conf)), self.script)
        file_context = self.text.replace('RESTIC_REPOSITORY="rclone:synthetic:unused"',
                                         f'RESTIC_REPOSITORY_FILE="{self.key}"')
        self.assertRaisesRegex(b.Stop, "access_repository", b.credentials, file_context, self.script)

    def test_operator_config_cannot_add_commands(self):
        self.mixed()
        for data in (self.selected*2, self.selected+b"service_account_file = other\n",
                     self.selected.replace(b"drive", b"sftp"), b"RCLONE_ENCRYPT_V0:"):
            self.conf.write_bytes(data)
            self.assertRaisesRegex(b.Stop, "duplicate_remote|drive_options|drive_profile",
                                   b.credentials, self.text, self.script)

    def test_installation_siblings(self):
        self.mixed()
        for name in ("upgrade.py", "utility-commit", "release-template"):
            p = self.tools/name
            old = p.read_bytes()
            p.write_bytes(b"unapproved")
            self.assertRaisesRegex(b.Stop, "access_utility", b.credentials, self.text, self.script)
            p.write_bytes(old)

    def test_single_redacted_shape_report(self):
        self.mixed()
        wrapper = self.text.replace("$tools/upgrade.py", "$unknown/upgrade.py").replace(
            "rclone:synthetic:unused", "$(secret_command)").replace("$checkout", "$unbound")
        with self.assertRaises(b.Stop) as rejected:
            b.credentials(wrapper, self.script+"\nsource dummy\n")
        message = str(rejected.exception)
        for expected in ("utility=", "checkout=", "password=", "rclone=", "locator=", "computed", "job_source"):
            self.assertIn(expected, message)
        self.assertLess(len(message), 640)
        for forbidden in (str(self.home), "unknown", "secret_command", "unbound", "dummy",
                          CANARY.decode(), b.digest(CANARY), "rclone:", "synthetic", "token"):
            self.assertNotIn(forbidden, message)

    def test_failed_backup_retaining_receipt(self):
        for state in ("in_progress", "system_backup_failed", "verification_failed"):
            self.status["status"] = state
            self.assertRaisesRegex(b.Stop, "deferred", self.select)

    def test_ineligible(self):
        for record, field, invalid in (
                (self.receipt, "snapshot_id", self.sid[:12]), (self.status, "last_verified", None),
                (self.receipt, "archive_gid", 33), (self.receipt, "paths", ["/tmp/a", "/tmp/b"]),
                (self.receipt["manifest"], "archive_uuid", str(uuid.uuid4())),
                (self.receipt["manifest"], "source_watermarks", {}),
                (self.receipt["configuration"], "record_sha256", "f"*64),
                (self.receipt["configuration"]["runtime"], "handoff_contract", 2),
                (self.receipt["manifest"]["source_watermarks"]["ifs"], "captures", 0)):
            with patch.dict(record, {field: invalid}), self.assertRaises(b.Stop):
                self.select()

    def test_selection(self):
        for rows in ([], [self.snap]*2, [dict(self.snap, tags=["Other"])],
                     [dict(self.snap, id="f"*64)], [dict(self.snap, paths=self.receipt["paths"])],
                     [dict(self.snap, time="2025-01-01T00:00Z")]):
            def read(cmd, *args):
                return b.native(dict(id=self.repository, version=2) if cmd == "cat" else rows)
            self.assertRaises(b.Stop, b.metadata, read, self.proof, self.repository, self.stage)
        self.assertRaises(b.Stop, b.metadata, read, self.proof, "x"*64, self.stage)

    def test_snapshot_members(self):
        nodes = [dict(path=str(p), name=p.name, type="dir" if p.is_dir() else "file",
                      permissions="drwx------" if p.is_dir() else "-rw-------", size=p.stat().st_size,
                      uid=IDS[0], gid=IDS[1]) for p in (self.folder, self.folder/b.DB, self.folder/b.META)]
        def read(cmd, *args):
            if cmd == "cat":
                return b.native(dict(id=self.repository, version=2))
            if cmd == "snapshots":
                return b.native([self.snap])
            return b.native(self.snap)+b"".join(map(b.native, nodes))
        def check():
            b.metadata(read, self.proof, self.repository, self.stage)
        check()
        for changes in (dict(type="symlink"), dict(uid=0), dict(size=65*b.MIB),
                        dict(permissions="-rw-r--r--"), dict(path="/unrelated")):
            with patch.dict(nodes[1], changes):
                self.assertRaises(b.Stop, check)
        nodes.pop()
        self.assertRaises(b.Stop, check)

    def test_failure_labels(self):
        prefix = (HERE/"option_b.py").read_text()+"""
os.getresuid = os.getresgid = lambda: (0,0,0)
def transaction(*args):
    raise OSError("synthetic-private-data")
sys.exit(main("run", {}))
"""
        result = subprocess.run(["/usr/bin/python3", "-ISB", "-c", prefix], capture_output=True)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (9, b"", b"WW05A local_input_or_io\n"))

    def test_busy_upgrade_or_backup(self):
        for lock in (self.lock, self.app/".upgrade.lock"):
            with lock.open() as fd:
                fcntl.flock(fd, fcntl.LOCK_EX)
                with self.assertRaisesRegex(b.Stop, "busy"), b.locked():
                    self.fail()
        p = self.app/".pending-upgrade.json"
        p.symlink_to("missing")
        try:
            with self.assertRaisesRegex(b.Stop, "upgrade"), b.locked():
                self.fail()
        finally:
            p.unlink()

    def test_timer_deferral(self):
        for seconds in (30, 600):
            job = self.root/"system_job"
            responses = [f"ActiveState=inactive\nTriggeredBy=russell-pi-backup.timer\nResult=success\n"
                         f"NeedDaemonReload=no\nExecStart={{ path={job} ; argv[]={job} ; ignore_errors=no ; }}\n".encode(),
                         b"ActiveState=active\nUnitFileState=enabled\nSubState=waiting\n",
                         f"t {int((b.time.time()+seconds)*1e6)}".encode(), b"t 0"]
            with patch.object(subprocess, "check_output", side_effect=responses):
                if seconds == 30:
                    self.assertRaisesRegex(b.Stop, "deferred", b.schedule)
                else:
                    b.schedule()

    def test_cleanup_refuses_substitution(self):
        for link in (False, True):
            scratch = b.Scratch(self.scratch)
            p = scratch.create(scratch.root/"handed", b"x")
            p.rename(p.with_suffix(".moved"))
            p.symlink_to(self.root/"key") if link else p.write_text("replacement")
            self.assertRaisesRegex(b.Stop, "cleanup_required", scratch.cleanup)
            self.assertTrue(p.exists())
            self.assertEqual((self.root/"key").read_bytes(), CANARY)

    def test_incomplete_or_tampered_restore(self):
        def restore(*args):
            folder = Path(args[args.index("--target")+1])/self.folder.name
            folder.mkdir()
            if fault == "interrupt":
                b.interrupt()
            for name in (b.DB, b.META):
                if fault == "partial" and name == b.META:
                    continue
                shutil.copyfile(self.folder/name, folder/name)
            if fault == "mode":
                (folder/b.DB).chmod(0o644)
            if fault == "corrupt":
                with (folder/b.DB).open("ab") as f:
                    f.write(b"x")
            if fault == "manifest":
                (folder/b.META).write_bytes(b"{}")
            if fault == "sidecar":
                (folder/(b.DB+"-wal")).touch()
            if fault == "alias":
                (folder/b.DB).unlink()
                (folder/b.DB).symlink_to(self.folder/b.DB)
        for fault in ("interrupt", "partial", "mode", "corrupt", "manifest", "sidecar", "alias"):
            work = b.Scratch(self.scratch)
            with self.subTest(fault=fault), patch.object(b, "metadata"):
                self.assertRaises(b.Stop, b.recover, restore, self.proof, self.repository, self.stage, work)
                if fault in ("sidecar", "alias"):
                    self.assertRaisesRegex(b.Stop, "cleanup_required", work.cleanup)
                else:
                    work.cleanup()
                    self.assertFalse(work.root.exists())
        self.assertEqual(digest(self.folder), self.proof["evidence"].decode().splitlines()[0])

    def test_untrusted_invocation(self):
        result = subprocess.run(["/usr/bin/python3", "-ISB", "-c",
                                 (HERE/"option_b.py").read_text()+"\nsys.exit(main('run', {}))"],
                                capture_output=True)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (9, b"", b"WW05A identity_or_mode\n"))

    def test_preflight_and_network_failure(self):
        self.proof["binding"] = "activation_match"
        with patch.object(b, "local", return_value=(self.proof, self.repository, self.secrets, self.stage)), \
             patch.object(b, "restic_client") as client, patch.object(b, "Scratch", wraps=b.Scratch) as make:
            self.assertIn("untested", b.transaction("preflight", {}))
            client.assert_not_called()
            make.assert_not_called()
            cls = make._mock_wraps
            make.side_effect = lambda p: cls(self.scratch)
            before = set(self.scratch.iterdir())
            for error in (b.Stop("repository_read"), subprocess.TimeoutExpired("synthetic", 1),
                          OSError("disk"), b.Stop("interrupted")):
                client.return_value.side_effect = error
                self.assertRaises(type(error), b.transaction, "run", {})
                self.assertEqual(before, set(self.scratch.iterdir()))

    def isolate(self):
        # The namespace maps just our own UID. Exercise real chroot, clear capabilities,
        # verify our original non-root IDs instead of attempting an unmapped 65534.
        if not os.environ.get("WW05A_NAMESPACE"):
            self.skipTest("enable disposable unshare for isolated analyst")
        boot = b.BOOT.replace("os.setgroups([])", "").replace("os.getgroups() or", "")
        boot = boot.replace("65534", str(IDS[0]))
        if IDS[0] != IDS[1]:
            self.skipTest("namespace test requires matching non-root uid/gid")
        boot = boot.replace("import diagnose", """
assert os.getuid() != 0 and not os.environ.get("RESTIC_PASSWORD")
assert set(os.listdir("/")) == {"poc","mountain_service","research","study"}
assert not os.path.exists("/run/docker.sock") and not os.path.exists("/proc")
import diagnose""")
        self.ctx.enter_context(patch.object(b, "BOOT", boot))
        original = subprocess.run
        def launch(args, **kw):
            self.assertEqual(set(kw["env"]), {"LANG", "HOME"})
            self.assertTrue(kw["close_fds"])
            self.assertEqual(kw["input"], self.proof["evidence"])
            result = original(["/usr/bin/unshare", "--user", "--map-current-user", "--keep-caps", "--",
                               *args], **kw)
            self.assertEqual(result.returncode, 0, result.stderr)
            return result
        self.ctx.enter_context(patch.object(subprocess, "run", launch))

    def test_detail(self):
        self.isolate()
        output = b.analyze(self.work, self.folder, files(), self.proof, True)
        self.assertIn("All tier crossings", output)
        self.assertIn("temperature_2m", output)

    @unittest.skipUnless(Path(RESTIC).is_file(), "needs local Restic")
    def test_older(self):
        self.receipt.update(snapshot_id=self.old_sid, manifest=b.parse((self.older/b.META).read_bytes()),
                            paths=[str(self.older/name) for name in (b.DB, b.META)])
        self.journal["active_receipt"] = deepcopy(self.receipt)
        self.proof = self.select()
        self.assertNotEqual(self.old_sid, self.sid)
        self.encrypted(195, "2026-12-28T06:29Z")

    @unittest.skipUnless(Path(RESTIC).is_file(), "needs local Restic")
    def test_encrypted_wd07(self):
        self.evolve(music=True)
        self.encrypted(198, "2026-12-28T15:29Z")

    @unittest.skipUnless(Path(RESTIC).is_file(), "needs local Restic")
    def test_encrypted(self):
        self.encrypted(198, "2026-12-28T15:29Z")

    def encrypted(self, count, cutoff):
        self.isolate()
        self.host()
        original = b.restic_client
        def disposable(keys, private, fd):
            self.assertEqual(self.secrets, private)
            return original(keys, dict(private, repository=str(self.repo).encode()), fd)
        receipts = archive_digest(self.private)
        # No real Rclone remote. Only a new local encrypted repository is reachable.
        before = set(self.scratch.iterdir())
        real = b.Scratch
        with patch.object(b, "restic_client", side_effect=disposable), \
             patch.object(b, "Scratch", side_effect=lambda p: real(self.scratch)):
            output = b.transaction("run", files())
        self.assertEqual(before, set(self.scratch.iterdir()))
        self.assertEqual(receipts, archive_digest(self.private))
        self.assertEqual(self.baseline, archive_digest(self.repo))
        self.assertEqual((self.scratch/"unrelated").read_text(), "retain")
        self.assertEqual(digest(self.proof["folder"]), b.digest(self.proof["expected"]))
        for sensitive in (self.sid, self.repository, str(self.root), self.manifest["archive_uuid"],
                          self.manifest["sha256"], CANARY.decode(), b.DB, b.TAG):
            self.assertNotIn(sensitive, output)
        self.assertEqual(output.count(f"{count} captures"), 2)
        self.assertIn("Accuracy unscored", output)
        self.assertIn(cutoff, output)
        self.assertLess(len(output), 4096)
        if EXAMPLE:
            print("# SYNTHETIC · selective encrypted recovery\n\nFabricated 396 captures. No household data.\n")
            print("~~~text\n"+output+"~~~")


if __name__ == "__main__":
    if EXAMPLE:
        sys.argv[1:] = ["Recovery.test_encrypted"]
    unittest.main()
