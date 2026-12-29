"""Exercise the published pipeline unprivileged, limiting any transport to local files."""
from pathlib import Path
import json
import os
import subprocess
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1]
UPDATED = b"WW05A 1/3 - Updating independent research objects from GitHub\n"
LOCAL = b"WW05A 2/3 - Git identities and public code verified\nWW05A 3/3 - Local preflight only\n"
REFUSED = b"WW05A identity_or_mode\n"


class Block(unittest.TestCase):
    def setUp(self):
        self.assertNotEqual(os.getuid(), 0)
        fence = chr(96)*3
        self.command, = (HERE/"option-b.md").read_text().split(fence+"bash\n")[1:]
        self.command = self.command.split(fence)[0]
        self.assertEqual(self.command.count("/usr/bin/sudo -- "), 1)
        self.assertEqual(self.command.count("GIT_ALLOW_PROTOCOL=https:ssh"), 1)
        self.rev = self.command.split("  rev=")[1].splitlines()[0]
        self.ref = "refs/ww05a/verified/"+self.rev
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.repo = self.home/"ww05a-research.git"
        self.env = {"HOME": str(self.home), "PATH": "/usr/bin:/bin", "GIT_ALLOW_PROTOCOL": "file",
                    "GIT_CONFIG_NOSYSTEM": "1"}

    def git(self, *args):
        return subprocess.check_output(["/usr/bin/git", *args], cwd=self.home, env=self.env,
                                       timeout=15, stdin=subprocess.DEVNULL).decode().strip()

    def run_block(self, edit=lambda cmd: cmd):
        if not self.repo.exists():
            self.git("clone", "--local", "--bare", "--no-hardlinks", "--single-branch",
                     "--no-tags", "--quiet", str(SOURCE), str(self.repo))
        command = self.command.replace("/usr/bin/sudo -- ", "").replace(
            "GIT_ALLOW_PROTOCOL=https:ssh", "GIT_ALLOW_PROTOCOL=file")
        self.assertNotIn("/usr/bin/sudo", command)
        return subprocess.run(["/bin/bash", "--noprofile", "--norc", "-c", edit(command)],
                              cwd=self.home, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=20, env=self.env)

    def test_auth_boundary(self):
        self.assertIn('ns["main"]("preflight", pack["files"])', self.command)
        self.assertNotIn("mode=", self.command)
        for _ in range(2):
            r = self.run_block()
            self.assertEqual((r.returncode, r.stdout, r.stderr), (9, LOCAL, REFUSED))
        self.assertEqual(self.git("-C", str(self.repo), "rev-parse", self.ref), self.rev)

    def test_update_bare_repo_from_local_only(self):
        at = ("-C", str(self.repo))
        self.git("init", "--bare", "--quiet", str(self.repo))
        old = "332d2125c004e20f441b6195d32a35eb026cba25"
        self.git(*at, "fetch", "-q", "--no-write-fetch-head", str(SOURCE), old+":refs/heads/keep")
        source = '"$url" refs/heads/codex/ww-05a-forecast-verification-pilot'
        self.assertEqual(self.command.count(source), 1)
        r = self.run_block(lambda s: s.replace(source, '"'+str(SOURCE)+'" HEAD'))
        self.assertEqual((r.returncode, r.stdout, r.stderr), (9, UPDATED+LOCAL, REFUSED))
        self.assertFalse((self.repo/"FETCH_HEAD").exists())
        self.assertEqual(set(self.git(*at, "show-ref").splitlines()),
                         {old+" refs/heads/keep", self.rev+" "+self.ref})
        self.assertEqual(self.run_block().stdout, LOCAL)

    def test_wrong_origin(self):
        self.git("init", "--bare", "-q", str(self.repo))
        self.git("-C", str(self.repo), "remote", "add", "origin", "https://invalid.example/private")
        r = self.run_block()
        self.assertEqual((r.returncode, r.stdout, r.stderr), (9, UPDATED, b"WW05A research_remote\n"))

    def test_reject_checkout_alias_and_permissions(self):
        real = self.home/"checkout"
        self.git("init", "-q", str(real))
        self.repo.symlink_to(real)
        self.assertEqual(self.run_block().stderr, b"WW05A research_directory\n")
        self.repo.unlink()
        real.rename(self.repo)
        self.repo.chmod(0o770)
        self.assertEqual(self.run_block().stderr, b"WW05A research_permissions\n")
        self.repo.chmod(0o700)
        self.assertEqual(self.run_block().stderr, b"WW05A bare_repository\n")

    def test_exact_tested_sources(self):
        r = self.run_block(lambda s: s.replace("pack = json.loads(raw)", "sys.stdout.buffer.write(raw)\nsys.exit(0)"))
        self.assertEqual((r.returncode, r.stderr), (0, b""))
        data = json.loads(r.stdout.removeprefix(LOCAL))
        self.assertEqual(data["helper"], (HERE/"option_b.py").read_text())
        self.assertEqual(len(data["files"]), 15)
        for name, text in data["files"].items():
            self.assertEqual(text, (SOURCE/name).read_text())

    def test_packer_refused(self):
        r = self.run_block(lambda s: s.replace("read(65537)", 'read(65537)+b"x"'))
        self.assertTrue(r.returncode)
        self.assertFalse(r.stdout)
        self.assertIn(b"packer pin refused", r.stderr)

    def test_local_envelope_refused(self):
        r = self.run_block(lambda s: s.replace("  pin=", "  pin=0"))
        self.assertEqual((r.returncode, r.stdout, r.stderr), (9, b"", b"WW05A envelope_pin\n"))
        self.assertFalse((self.repo/self.ref).exists())

    def test_envelope_refused(self):
        r = self.run_block(lambda s: s.replace("read(1048577)", 'read(1048577)+b"x"'))
        self.assertEqual((r.returncode, r.stdout, r.stderr), (1, LOCAL, b"WW05A source pin refused\n"))


if __name__ == "__main__":
    unittest.main()
