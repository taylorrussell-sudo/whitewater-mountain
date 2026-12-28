"""Execute the documented unprivileged block with a fake HOME and synthetic evidence."""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import owner
from synthetic import (MORNING, BASE, H, archive, backup, digest, fixture,
                       morning_schedule, sources, forecast)
from mountain_service import store
from study import revision_summary, endpoint_revisions, Timeline, U


def checkout(*args):
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT,
                                   env=dict(os.environ, GIT_NO_LAZY_FETCH="1",
                                            GIT_ALLOW_PROTOCOL="")).decode()


def block(home, sha, identity, pin=None):
    command = (HERE/"operator.md").read_text().split("```bash\n")[1].split("```")[0]
    pin = pin or checkout("rev-parse", "HEAD").strip()
    return subprocess.run(["/bin/bash", "--noprofile", "--norc", "-c", command], cwd=ROOT,
                          input=f"{pin}\n{sha}\n{identity}\n", capture_output=True,
                          timeout=155, text=True,
                          env={"HOME": str(home), "PATH": "/usr/bin:/bin",
                               "RESTIC_PASSWORD": "synthetic-canary", "PYTHONPATH": str(home)})


def example():
    with TemporaryDirectory() as directory:
        home = Path(directory).resolve()
        folder = fixture(home, morning_schedule(), through=MORNING)
        identity = json.loads((folder/backup.MANIFEST).read_text())["archive_uuid"]
        result = block(home, digest(folder), identity)
        if result.returncode or result.stderr.strip():
            raise RuntimeError("Synthetic procedure failed")
        return ("# SYNTHETIC · December 28 owner diagnostic\n\n"
                "Fabricated 396-sighting example. No private data or observed skill. "
                "The final JSON line and the text come from the same analysis.\n\n"
                "```text\n" + result.stdout + "```\n")


class OwnerTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.guard = self.home/".ww05a-code-previous"
        self.guard.mkdir()
        (self.guard/"keep").write_text("untouched")

    def pair(self, records=()):
        self.folder = fixture(self.home, records, through=MORNING)
        self.meta = self.folder/backup.MANIFEST
        self.db = self.folder/backup.DATABASE
        self.identity = json.loads(self.meta.read_text())["archive_uuid"]
        self.sha = digest(self.folder)

    def run_block(self, code, pin=None):
        before = {p.name for p in self.home.iterdir()}
        result = block(self.home, self.sha, self.identity, pin)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertEqual(before, {p.name for p in self.home.iterdir()})
        self.assertEqual((self.guard/"keep").read_text(), "untouched")
        for private in [self.identity, self.sha, str(self.home), "synthetic-canary",
                        "https", "latitude", "sighting_id", "Traceback", "forecast-archive."]:
            if private:
                self.assertNotIn(private, result.stdout + result.stderr)
        if code:
            self.assertFalse(result.stdout)
            self.assertRegex(result.stderr.strip(), r"^WW05A [a-z_]+$")
        return result.stdout

    def test_current_and_cleanup(self):
        self.pair(morning_schedule())
        before = self.db.read_bytes()
        out = self.run_block(0)
        self.assertEqual(self.db.read_bytes(), before)
        self.assertEqual(digest(self.folder), self.sha)
        self.assertLessEqual(len(out.encode()), 16384)
        self.assertIn("forecasts only", out)
        data = json.loads(out.splitlines()[-1])
        self.assertEqual(data["verification"], "unscored")
        for name in ("ifs", "hrdps"):
            m = data["models"][name]
            self.assertEqual((m["n"], m["reused"], m["writer_flags"]), (198, 3, 0))
            self.assertGreater(m["overlap_changed_common"][0], 0)
            self.assertGreater(m["changes"][5], 0)
        self.assertGreater(data["models"]["hrdps"]["snow_nulls"]["lodge"][2], 0)
        self.assertEqual(data["nelson_candidate"]["pair_hours"], [48,48,48])
        self.assertEqual(data["nelson_candidate"]["start"], "2026-12-05T08:00Z")
        self.assertEqual(data["models"]["hrdps"]["lodge_snow"]["43of48"],
                         data["models"]["hrdps"]["lodge_snow"]["tail5_only"])
        self.assertEqual(data["overnight"]["to_start"]["36"][2][0], 0)
        self.assertGreater(data["at09_next3"]["36"]["hrdps"][0], 0)
        self.assertEqual(set(data["day24"]["to_start"]), {"6", "12", "24", "36"})

    def test_no_owner_credentials_in_child(self):
        self.pair()
        with patch.object(owner.Path, "home", return_value=self.home), \
                patch.object(owner.subprocess, "run") as child, \
                patch.object(owner, "git", return_value=owner.REVIEW.encode()):
            child.return_value.returncode = 4
            self.assertEqual(owner.launch(owner.REVIEW), 4)
            self.assertEqual(set(child.call_args.kwargs["env"]), {"HOME","TMPDIR","LANG"})
            self.assertTrue(child.call_args.kwargs["close_fds"])
            self.assertFalse(Path(child.call_args.kwargs["cwd"]).exists())

    def test_malformed_metadata(self):
        self.pair()
        self.meta.write_text("{")
        self.sha = digest(self.folder)
        self.run_block(4)

    def test_no_pair(self):
        self.identity = str(uuid.uuid4())
        self.sha = "0"*64
        self.run_block(3)

    def test_empty_history(self):
        self.pair()
        self.run_block(8)

    def test_one_source(self):
        self.pair([("ifs", BASE+i*H, 1, forecast(sources.IFS, BASE+i*H)) for i in (0, 3)])
        self.run_block(8)

    def test_no_matched_history(self):
        self.pair([(k, BASE+i*H, 1, forecast(m, BASE+i*H))
                   for k,m in archive.POINT_SOURCES.items() for i in (0,3)])
        self.run_block(8)

    def test_ambiguous_pair(self):
        self.pair()
        (self.folder/"second.json").write_bytes(self.meta.read_bytes())
        self.run_block(3)

    def test_incomplete(self):
        self.pair()
        self.db.unlink()
        self.run_block(3)

    def test_missing_evidence(self):
        self.pair()
        self.sha = ""
        self.run_block(2)

    def test_wrong_receipt(self):
        self.pair()
        self.sha = "0"*64
        self.run_block(4)

    def test_prior_archive_uuid(self):
        self.pair()
        self.identity = str(uuid.uuid4())
        self.run_block(4)

    def test_permissions(self):
        self.pair()
        self.folder.chmod(0o755)
        self.run_block(3)

    def test_sidecar(self):
        self.pair()
        Path(str(self.db)+"-shm").touch(mode=0o600)
        self.run_block(3)

    def test_corrupt(self):
        self.pair()
        with self.db.open("ab") as db:
            db.write(b"damage")
        self.run_block(4)

    def test_bad_pin(self):
        self.pair()
        self.run_block(9, owner.REVIEW)

    def test_root_and_disk_floor(self):
        with patch.object(owner.os, "getuid", return_value=0):
            self.assertEqual(owner.launch(owner.REVIEW), 9)
        with patch.object(owner.shutil, "disk_usage") as usage, \
                patch.object(owner, "git", return_value=owner.REVIEW.encode()), \
                patch.object(owner.Path, "home", return_value=self.home):
            usage.return_value.free = 0
            self.assertEqual(owner.launch(owner.REVIEW), 6)

    def test_significant_condition_and_dry_stability(self):
        self.assertEqual(revision_summary([(5,1),(15,3),(0,None),None],
                                          [(6,2),(14,2),(0,None),(20,9)]),
                         [3,1,0.667,2,1,1])

    def test_reused_selection_does_not_inflate_endpoint_similarity(self):
        series = {k:Timeline() for k in ("ifs","hrdps")}
        for k, line in series.items():
            line.add(1, BASE*U, BASE*U, "x", forecast(archive.POINT_SOURCES[k], BASE)["points"], None)
        row = endpoint_revisions(series, [BASE+6*H])[6]
        self.assertEqual(row["hrdps"], [0,0,None,1])

    def test_pinned_selection_no_restic(self):
        # No subprocess for backup or restore. Exercise the installed selector with a stub.
        self.pair()
        code = checkout("show", owner.WRITER+":mountain_service/archive_system.py")
        module = self.home/"selector.py"
        module.write_text(code)
        spec = importlib.util.spec_from_file_location("mountain_service.selector",module)
        selector = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(selector)
        target = self.home/"stage"
        target.mkdir(mode=0o700)
        bundle = Path("/synthetic/.system-archive-fake")
        paths = [bundle/name for name in backup.ARTIFACTS]
        full_id = "a"*64
        def stub(cmd, argv, timeout, fd):
            self.assertEqual(argv, ["restore", full_id+":/synthetic", "--target", str(target),
                                    "--include", "/"+bundle.name+"/"+backup.DATABASE,
                                    "--include", "/"+bundle.name+"/"+backup.MANIFEST])
            selected = target/bundle.name
            selected.mkdir(mode=0o700)
            for name in backup.ARTIFACTS:
                path = selected/name
                path.touch(mode=0o600)
                path.write_bytes((self.folder/name).read_bytes())
        with patch.object(selector,"restic",side_effect=stub) as intercepted:
            with self.assertRaises(ValueError):
                selector.recover([], "latest", paths, target, 1, -1)
            with self.assertRaises(ValueError):
                selector.recover([], full_id, paths[:1], target, 1, -1)
            folder = selector.recover([], full_id, paths, target, 1, -1)
            self.assertEqual(intercepted.call_count, 1)
        expected = json.loads(self.meta.read_text())
        self.assertEqual(backup.verify(folder, expected=expected), expected)
        self.assertEqual(sha256((store.encode(expected)+"\n").encode()).hexdigest(), self.sha)


if __name__ == "__main__":
    if sys.argv[1:] == ["--example"]:
        print(example(), end="")
    else:
        unittest.main()
