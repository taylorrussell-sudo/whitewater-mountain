"""Non-root envelope and detached v1 integration. Only disposable synthetic files."""
from contextlib import nullcontext
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest.mock import patch, Mock

from . import pack


class Package(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.getuid():
            raise RuntimeError("Run as a regular user")
        try:
            pack.git("cat-file", "-e", pack.PILOT)
        except subprocess.CalledProcessError:
            raise unittest.SkipTest("Public WW-05A pilot Git object needed")
        cls.rev = pack.git("rev-parse", "HEAD").decode().strip()
        cls.raw = pack.build(cls.rev)
        cls.bundle = json.loads(cls.raw)
        cls.addClassCleanup(os.umask, os.umask(0o077))

    def setUp(self):
        self.b = ModuleType("synthetic_helper")
        exec(self.bundle["helper"], vars(self.b))
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.pair = self.home/"ww05a-detached"
        for path, text in self.bundle["files"].items():
            target = self.home/path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)

    def child(self, code, args=(), raw=b""):
        return subprocess.run(["/usr/bin/python3", "-ISB", "-c", code, *args], cwd=self.home,
                              env={"HOME": str(self.home), "LANG": "C.UTF-8"}, input=raw,
                              timeout=40, capture_output=True)

    def fixture(self, full=False):
        synthetic = pack.git("cat-file", "blob", pack.PILOT+":"+pack.OLD+"synthetic.py").decode()
        pre = f"""
from datetime import datetime, timezone
from pathlib import Path
from math import sin
from itertools import islice
from unittest.mock import patch
import sys, hashlib, json
sys.path.insert(0, "{pack.OLD}")
from diagnose import archive, backup
from mountain_service import sources
from study import MODELS, H, U
"""
        code = synthetic[synthetic.index("BASE = "):synthetic.index("def observations(")]
        records = "morning_schedule()" if full else "islice(schedule(), 20)"
        result = self.child(pre+code+f"\nfixture(Path.home(), {records}, through=MORNING)")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.manifest = (self.pair/self.b.META).read_bytes()
        self.evidence = (sha256(self.manifest).hexdigest()+"\n"+json.loads(self.manifest)["archive_uuid"]+"\n").encode()

    def reader(self, mode="--summary", evidence=None):
        # Preserve the bootstrap imports, limits, input protocol and restricted
        # module path. No privileged namespace or identity calls in development.
        b = self.b
        boot = b.BOOT
        start, end = boot.index('    mark("isolation")'), boot.index('    import diagnose')
        boot = boot[:start]+f'    sys.path[:] = ["{self.home/pack.OLD}"]\n'+boot[end:]
        boot = boot.replace("/study/ww05a-detached", str(self.pair))
        return self.child(boot, [mode], self.evidence if evidence is None else evidence)

    def test_envelope(self):
        self.assertEqual(self.raw, pack.build(self.rev))
        self.assertEqual(self.b.PIN, "6f99edd726585a3a8de4254bbc2ab0b97497cb21")
        self.assertEqual(self.b.BASE, "55bc4b5ce914e42fd554a6e4f5c9a230eef8bb65")
        self.assertLess(len(self.raw), 1048576)
        with self.assertRaises(ValueError):
            pack.build("main")
        with self.assertRaises(ValueError):
            pack.verified(self.raw+b"x", sha256(self.raw).hexdigest())

    def test_probe(self):
        self.pair.mkdir()
        self.b.analyst_result(self.reader("--probe", b""), True)
        self.assertEqual(list(self.pair.iterdir()), [])

    def test_detached_summaries(self):
        self.fixture()
        for mode in ("--summary", "--expanded"):
            output = self.b.analyst_result(self.reader(mode), False)
            self.assertEqual("Left diagnostics" in output, mode == "--expanded")
            self.assertIn("WW11D | PRIVATE", output)
            self.assertIn("IFS captures 11 reused 1", output)
            self.assertIn("HRDPS captures 9", output)
            for secret in (str(self.home), self.evidence.decode().splitlines()[1], "temperature_2m", "revision_hash"):
                self.assertNotIn(secret, output)

    def test_wrong_hash_or_uuid(self):
        self.fixture()
        for evidence in (b"a"*64+self.evidence[64:], self.evidence[:65]+b"0"*36+b"\n"):
            with self.assertRaisesRegex(self.b.Stop, "integrity"):
                self.b.analyst_result(self.reader(evidence=evidence), False)

    def test_malformed_manifest_schema(self):
        self.fixture()
        for version in (True, 2, 0):
            meta = json.loads(self.manifest)
            meta["schema_version"] = version
            raw = self.b.native(meta)
            (self.pair/self.b.META).write_bytes(raw)
            evidence = sha256(raw).hexdigest().encode()+self.evidence[64:]
            self.assertNotEqual(self.reader(evidence=evidence).returncode, 0)

    def test_corrupt_and_sidecar(self):
        self.fixture()
        wal = self.pair/(self.b.DB+"-wal")
        wal.touch()
        self.assertNotEqual(self.reader().returncode, 0)
        wal.unlink()
        with (self.pair/self.b.DB).open("r+b") as file:
            file.write(b"damaged")
        failure = self.reader()
        self.assertNotEqual(failure.returncode, 0)
        self.assertEqual(failure.stdout, b"")

    def test_bad_repository_and_snapshot(self):
        for repo, expected in (("other", "repository_identity"), ("expected", "snapshot_selection")):
            def run(*args):
                return json.dumps({"version": 2, "id": repo} if args[0] == "cat" else [{"id": "bad"}])
            with self.assertRaisesRegex(self.b.Stop, expected):
                self.b.metadata(run, dict(sid="wanted", folder=self.home), "expected", "stage")

    def scratch(self):
        obj = object.__new__(self.b.Scratch)
        obj.root = self.home/"scratch"
        obj.root.mkdir()
        obj.entries = {}
        obj.track(obj.root, True)
        return obj

    def test_partial_restore_cleanup(self):
        b, work = self.b, self.scratch()

        def interrupted(*args):
            bundle = work.root/"restore"/"bundle"
            bundle.mkdir()
            (bundle/b.DB).write_bytes(b"incomplete")
            raise TimeoutError

        with patch.object(b, "metadata"), self.assertRaises(TimeoutError):
            b.recover(interrupted, dict(folder=Path("bundle"), sid="wanted"), "", "", work)
        b.cleaned(work)
        self.assertFalse(work.root.exists())

    def test_refuse_unknown_files(self):
        work = self.scratch()
        (work.root/"foreign").touch()
        with self.assertRaisesRegex(self.b.Stop, "cleanup_required"):
            self.b.cleaned(work)
        self.assertTrue((work.root/"foreign").exists())

    def test_separate_permissions(self):
        b = self.b
        with patch.multiple(b, locked=lambda: nullcontext((0, None)), admission=Mock(), schedule=Mock(),
                            local=Mock(return_value=({"binding": "ok"}, None, None, None)),
                            probe_stage=Mock(), restic_client=Mock()):
            self.assertIn("local gates", b.transaction("preflight", {}))
            b.probe_stage.assert_not_called()
            b.local.reset_mock()
            self.assertIn("synthetic", b.transaction("selftest", {}))
            b.local.assert_not_called()
            b.probe_stage.assert_called_once()
            b.restic_client.assert_not_called()

    def test_interrupt_and_resource_refusals(self):
        b = self.b
        with patch.object(b.Path, "read_text", return_value="MemAvailable: 500 kB\nSwapFree: 900 kB"):
            with self.assertRaisesRegex(b.Stop, "deferred_memory"):
                b.admission()
        b.interrupt()
        with self.assertRaisesRegex(b.Stop, "interrupted"):
            b.transaction("run", {})

    def test_failure_withholds_output(self):
        b = self.b
        for abort in ("interrupt", "cleanup", "probe"):
            b.cancelled = False
            fake = Mock()
            def finish(scratch):
                if abort == "cleanup":
                    raise b.Stop("cleanup_required")
            def analyze(*args):
                if abort == "interrupt":
                    b.interrupt()
                return "withheld"
            with patch.multiple(b, admission=Mock(), locked=lambda: nullcontext((0, None)),
                                local=lambda _: ({}, "", {}, ""), Scratch=Mock(return_value=fake),
                                probe_stage=Mock(side_effect=b.Stop("selftest") if abort == "probe" else None),
                                cleaned=finish, recover=Mock(), analyze=analyze, restic_client=Mock()):
                with self.assertRaisesRegex(b.Stop, {"probe":"selftest","cleanup":"cleanup_required",
                                                    "interrupt":"interrupted"}[abort]):
                    b.transaction("run", {})
                if abort == "probe":
                    b.restic_client.assert_not_called()

    def test_encrypted_local_only(self):
        binary = os.environ.get("RESTIC_PATH") or shutil.which("restic")
        if not binary:
            self.skipTest("local Restic unavailable")
        self.fixture(full=True)
        b = self.b
        namespace = self.home/"synthetic"
        namespace.mkdir()
        folder = self.pair.rename(namespace/".system-archive-fake0001")
        system = self.home/"russell-backup-stage.aBCD1234"/b.TAG
        system.mkdir(parents=True)
        (system/"other").write_bytes(b"never restore this")
        repo = self.home/"test-only"
        key = self.home/"key"
        key.write_text(os.urandom(32).hex())

        def local(*args):
            return subprocess.check_output([str(Path(binary).resolve()), "--no-cache", "-r", str(repo),
                                            "--password-file", str(key), *args], timeout=45,
                                           stderr=subprocess.PIPE, cwd=self.home,
                                           env=dict(HOME=str(self.home), GOMAXPROCS="2"))
        local("init", "--repository-version", "2")
        local("backup", "--tag", b.TAG, str(system), str(folder/b.DB), str(folder/b.META))
        snap, = json.loads(local("snapshots", "--json"))
        proof = dict(folder=folder, sid=snap["id"], ids=(os.getuid(), os.getgid()), expected=self.manifest,
                     sha=json.loads(self.manifest)["sha256"], at=datetime(2026, 1, 1, tzinfo=timezone.utc),
                     checked=datetime.now(timezone.utc))
        work = self.scratch()
        try:
            with patch.object(b, "ARCHIVE", namespace):
                pair = b.recover(local, proof, json.loads(local("cat", "config"))["id"], str(self.home), work)
            self.assertEqual({p.name for p in pair.iterdir()}, {b.DB, b.META})
            shutil.copytree(pair, self.pair)
            text = b.analyst_result(self.reader("--expanded"), False)
            self.assertIn("HRDPS captures 198", text)
            self.assertIn("Left diagnostics", text)
        finally:
            b.cleaned(work)
        self.assertFalse(work.root.exists())

    def test_verified_operator_blob(self):
        repo = self.home/"ww05a-research.git"
        subprocess.run(["/usr/bin/git", "clone", "--quiet", "--bare", "--local", "--no-hardlinks",
                        ".", str(repo)], env=dict(pack.ENV, GIT_ALLOW_PROTOCOL="file"), check=True, timeout=20)
        source = Path(pack.HERE+"operator.sh").read_text()
        self.assertEqual(source.count("/usr/bin/sudo -- "), 1)
        # Never invoke sudo, including on a failed assertion or a changed mode.
        script = source.replace("/usr/bin/sudo -- ", "")
        self.assertNotIn("sudo", script)
        def invoke(*args, code=script):
            return subprocess.run(["/bin/bash", "--noprofile", "--norc", "-c", code, "test", *args],
                                  env=dict(HOME=str(self.home)), input=b"", capture_output=True, timeout=30)

        result = invoke("verify")
        self.assertEqual((result.returncode, result.stdout), (0, b"WW11D public code verified\n"))
        self.assertEqual(invoke("verify", code=script.replace("pin=", "pin=f")).returncode, 9)
        self.assertEqual(invoke("recover").returncode, 9)
        self.assertEqual(invoke("recover-analyze-clean").returncode, 9)
        for mode in ("preflight", "selftest", "recover-analyze-clean", "recover-technical-clean"):
            refusal = invoke(mode, "ww11d-monitor-approved")
            self.assertEqual((refusal.returncode, refusal.stderr), (9, b"WW05A identity_or_mode\n"))
        (repo/"objects/info/alternates").touch()
        self.assertEqual(invoke("verify").returncode, 9)

    def test_reader_resource_envelope(self):
        from time import monotonic
        self.fixture(full=True)
        # Inject a metric only into the unprivileged test stand-in. Read the
        # worker high-water mark after reseal, outside the production protocol.
        code = self.b.BOOT.replace("print(output, flush=True)",
                                  "print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)")
        start = monotonic()
        with patch.object(self.b, "BOOT", code):
            r = self.reader("--expanded")
        elapsed = monotonic()-start
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(0 < int(r.stdout) < 256*1024)
        self.assertLess(elapsed, 120)
        if os.getenv("WW11D_MEASURE") == "1":
            print(f"Synthetic detached reader elapsed={elapsed:.3f}s maxrss={int(r.stdout)} KiB")
