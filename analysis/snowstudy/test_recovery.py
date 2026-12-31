"""Non-root, no network. Integration needs the immutable WW-05A Git object."""
import hashlib
import json
import os
from pathlib import Path
from subprocess import CalledProcessError, run
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest.mock import patch

from . import pack


class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            pack.git("cat-file", "-e", pack.PILOT)
        except CalledProcessError:
            raise unittest.SkipTest("WW-05A Git object required for integration")
        cls.rev = pack.git("rev-parse", "HEAD").decode().strip()
        cls.raw = pack.build(cls.rev)
        cls.bundle = json.loads(cls.raw)
        cls.helper = ModuleType("helper")
        exec(cls.bundle["helper"], vars(cls.helper))
        cls.addClassCleanup(os.umask, os.umask(0o077))

    def setUp(self):
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        for path, text in self.bundle["files"].items():
            p = self.home/path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
        self.pair = self.home/"ww05a-detached"
        self.b = self.helper

    def test_pins(self):
        self.assertEqual(self.raw, pack.build(self.rev))
        self.assertEqual(self.b.BASE, pack.APP)
        entries = {}
        for item in pack.git("ls-tree", "-r", pack.APP, "--", "index.html", "mountain_service", "poc").splitlines():
            mode, _, oid, name = item.decode().split()
            entries[name] = (self.b.digest(pack.git("cat-file", "blob", oid)), int(mode, 8) & 511)
        self.assertEqual(self.b.APP_TREE, self.b.digest(json.dumps(entries, sort_keys=True).encode()))
        with self.assertRaises(ValueError):
            pack.detached(self.raw, "0"*64, "event", "2026-12-30")
        with self.assertRaises(self.b.Stop):
            self.b.select({"status": "pending"}, {}, {}, ())
        with self.assertRaisesRegex(self.b.Stop, "snapshot_selection"):
            self.b.metadata(lambda *args: b'{"id":"fake","version":2}' if args[0] == "cat"
                            else b'[{"id":"wrong"}]', dict(sid="wanted", folder=self.home), "fake", "")

    def test_partial_cleanup(self):
        # Simulate a restore interrupted after the first file, without privileged paths.
        b = self.b
        scratch = object.__new__(b.Scratch)
        scratch.root = self.home/"private"
        scratch.root.mkdir()
        scratch.entries = {}
        scratch.track(scratch.root, True)

        def interrupted(*args):
            self.assertIn("wanted:"+str(b.ARCHIVE), args)
            p = scratch.root/"restore"/"bundle"
            p.mkdir()
            (p/b.DB).write_bytes(b"partial")
            raise TimeoutError

        with patch.object(b, "metadata"), self.assertRaises(TimeoutError):
            b.recover(interrupted, dict(folder=Path("bundle"), sid="wanted"), "", "", scratch)
        scratch.cleanup()
        self.assertFalse(scratch.root.exists())
        scratch.root.mkdir()
        scratch.entries.clear()
        scratch.track(scratch.root, True)
        (scratch.root/"unexpected").touch()
        with self.assertRaisesRegex(b.Stop, "cleanup_required"):
            scratch.cleanup()

    def child(self, code, evidence=b""):
        return run(["/usr/bin/python3", "-ISB", "-c", code], input=evidence, cwd=self.home,
                   capture_output=True, timeout=40, env=dict(HOME=str(self.home), LANG="C.UTF-8"))

    def test_analyst(self):
        self.pair.mkdir()
        # Exercise the actual restricted import path after the pilot's standard-library preload.
        boot = self.b.BOOT
        start = boot.index('    mark("isolation")')
        end = boot.index('    import diagnose')
        boot = boot[:start]+f'    sys.path[:] = ["{self.home/pack.OLD}"]\n    sys.argv.append("--probe")\n'+boot[end:]
        child = self.child(boot.replace("/study/ww05a-detached", str(self.pair)))
        self.assertEqual(child.stderr, b"")
        self.b.analyst_result(child, True)
        self.pair.rmdir()
        synthetic = pack.git("cat-file", "blob", pack.PILOT+":"+pack.OLD+"synthetic.py").decode()
        code = synthetic[synthetic.index("BASE = "):synthetic.index("def observations(")]
        pre = f"""
import sys, json, hashlib
sys.path.insert(0, "{pack.OLD}")
from diagnose import archive, backup
from study import H, U, MODELS
from pathlib import Path
from math import sin
from datetime import datetime, timezone
from unittest.mock import patch
from mountain_service import sources
"""
        result = self.child(pre+code+"\nfixture(Path.home(), morning_schedule(), through=MORNING)")
        self.assertEqual(result.returncode, 0, result.stderr)
        raw = (self.pair/self.b.META).read_bytes()
        evidence = (hashlib.sha256(raw).hexdigest()+"\n"+json.loads(raw)["archive_uuid"]+"\n").encode()
        invoke = f"""
import sys
sys.path.insert(0, "{pack.OLD}")
import diagnose
print(diagnose.investigate(["--detached", str(diagnose.Path.home()/"ww05a-detached"), "--summary"],
                           mark=lambda x: None, save=None, probe=False))
"""
        result = self.child(invoke, evidence)
        self.assertEqual(result.returncode, 0, result.stderr)
        text = self.b.analyst_result(result, False)
        self.assertIn("2026-12 openings", text)
        self.assertNotIn("temperature_2m", text)
        self.assertNotIn(str(self.home), text)
        self.assertNotEqual(self.child(invoke, b"0"*64+evidence[64:]).returncode, 0)
        for mode in ("event", "batch"):
            cmd = f"import sys; sys.argv.extend(['{mode}', '2026-12-26'])\n"+pack.LOCAL
            output = self.child(cmd, evidence)
            self.assertEqual(output.returncode, 0, output.stderr)
            self.assertTrue(json.loads(output.stdout)["decisions"])
        (self.pair/(self.b.DB+"-wal")).touch()
        self.assertNotEqual(self.child(invoke, evidence).returncode, 0)

    def test_operator_blob(self):
        repo = self.home/"ww05a-research.git"
        run(["/usr/bin/git", "clone", "--quiet", "--local", "--no-hardlinks", "--bare", ".", str(repo)],
            env=dict(pack.ENV, GIT_ALLOW_PROTOCOL="file"), check=True, timeout=15)
        script = Path(pack.NEW+"operator.sh").read_text()
        self.assertEqual(script.count("/usr/bin/sudo -- "), 1)

        def invoke(code, mode):
            return run(["/bin/bash", "-c", code, "research", mode], env=dict(HOME=str(self.home)),
                       input=b"", capture_output=True, timeout=30)

        result = invoke(script, "verify")
        self.assertEqual((result.returncode, result.stdout), (0, b"WW10A public code verified\n"))
        for mode in ("preflight", "recover"):
            result = invoke(script.replace("/usr/bin/sudo -- ", ""), mode)
            self.assertEqual((result.returncode, result.stderr), (9, b"WW05A identity_or_mode\n"))
        self.assertEqual(invoke(script.replace("pin=", "pin=f"), "verify").returncode, 9)
        self.assertEqual(invoke(script, "other").returncode, 9)
