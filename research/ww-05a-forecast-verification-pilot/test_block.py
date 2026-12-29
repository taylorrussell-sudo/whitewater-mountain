"""Exercise the published pipeline as an ordinary user, removing sudo in every test."""
from pathlib import Path
import json
import os
import subprocess
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent


class Block(unittest.TestCase):
    def run_block(self, edit=lambda cmd: cmd, *, cwd=HERE.parents[1]):
        self.assertNotEqual(os.getuid(), 0)
        command = (HERE/"option-b.md").read_text().split("```bash\n")[1].split("```")[0]
        self.assertEqual(command.count("/usr/bin/sudo -- "), 1)
        command = edit(command.replace("/usr/bin/sudo -- ", ""))
        self.assertNotIn("sudo", command)
        return subprocess.run(["/bin/bash", "--noprofile", "--norc", "-c", command],
                              cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=20, env={"PATH": "/usr/bin:/bin"})

    def test_auth_boundary(self):
        for mode in ("preflight", "run", "detail"):
            r = self.run_block(lambda s: s.replace("mode=preflight", "mode="+mode))
            self.assertEqual((r.returncode, r.stdout, r.stderr), (9, b"", b"WW05A identity_or_mode\n"))

    def test_bare_no_checkout(self):
        with TemporaryDirectory() as folder:
            subprocess.run(["/usr/bin/git", "clone", "--local", "--bare", "--no-hardlinks",
                            "--single-branch", "--no-tags", "--quiet", str(HERE.parents[1]), folder],
                           check=True, env={"PATH": "/usr/bin:/bin", "GIT_ALLOW_PROTOCOL": "file"})
            r = self.run_block(cwd=folder)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (9, b"", b"WW05A identity_or_mode\n"))

    def test_exact_tested_sources(self):
        # Retain both digest checks and capture the public envelope before helper execution.
        r = self.run_block(lambda s: s.replace("pack = json.loads(raw)", "sys.stdout.buffer.write(raw)\nsys.exit(0)"))
        self.assertEqual((r.returncode, r.stderr), (0, b""))
        data = json.loads(r.stdout)
        self.assertEqual(data["helper"], (HERE/"option_b.py").read_text())
        self.assertEqual(len(data["files"]), 15)
        for name, text in data["files"].items():
            self.assertEqual(text, (HERE.parents[1]/name).read_text())

    def test_packer_refused(self):
        r = self.run_block(lambda s: s.replace("read(65537)", 'read(65537)+b"x"'))
        self.assertTrue(r.returncode)
        self.assertFalse(r.stdout)
        self.assertIn(b"packer pin refused", r.stderr)

    def test_envelope_refused(self):
        r = self.run_block(lambda s: s.replace("read(1048577)", 'read(1048577)+b"x"'))
        self.assertTrue(r.returncode)
        self.assertFalse(r.stdout)
        self.assertEqual(r.stderr, b"WW05A source pin refused\n")


if __name__ == "__main__":
    unittest.main()
