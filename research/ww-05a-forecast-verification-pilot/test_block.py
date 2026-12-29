"""Exercise the published pipeline as an ordinary user, removing sudo in every test."""
from pathlib import Path
import os
import subprocess
import unittest

HERE = Path(__file__).resolve().parent


class Block(unittest.TestCase):
    def run_block(self, edit=lambda cmd: cmd):
        self.assertNotEqual(os.getuid(), 0)
        command = (HERE/"option-b.md").read_text().split("```bash\n")[1].split("```")[0]
        self.assertEqual(command.count("/usr/bin/sudo -- "), 1)
        command = edit(command.replace("/usr/bin/sudo -- ", ""))
        self.assertNotIn("sudo", command)
        return subprocess.run(["/bin/bash", "--noprofile", "--norc", "-c", command],
                              cwd=HERE.parents[1], stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=20, env={"PATH": "/usr/bin:/bin"})

    def test_auth_boundary(self):
        for mode in ("preflight", "run", "detail"):
            r = self.run_block(lambda s: s.replace("mode=preflight", "mode="+mode))
            self.assertEqual((r.returncode, r.stdout, r.stderr), (9, b"", b"WW05A identity_or_mode\n"))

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
