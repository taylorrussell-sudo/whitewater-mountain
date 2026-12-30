"""Cold archive restore via Rclone local. Count the complete Rclone-to-Restic pipe."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import json
import subprocess
import shutil

from season import BASE, b, now, s, size

COUNTER = """#!/usr/bin/python3
import shutil, subprocess, sys
from pathlib import Path
with subprocess.Popen(["/usr/bin/rclone", *sys.argv[1:]], stdout=subprocess.PIPE) as child:
    n = 0
    while data := child.stdout.read1(65536):
        n += len(data)
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
    Path(__file__).with_suffix(".bytes").write_text(str(n))
    sys.exit(child.wait())
"""


def measure(repo, stress):
    with TemporaryDirectory() as work:
        root = Path(work)
        config = root/"fixture.conf"
        config.write_text("[fixture]\ntype = local\n")
        counter = root/"count"
        counter.write_text(COUNTER)
        counter.chmod(0o700)
        env = dict(HOME=work, RESTIC_PASSWORD="temporary-fixture", RCLONE_CONFIG=str(config),
                   PATH=os.defpath, GOMAXPROCS="2")
        command = [shutil.which("restic"), "--no-cache", "-r", repo]
        snapshots = sorted(json.loads(subprocess.check_output([*command, "snapshots", "--json"], env=env)),
                           key=lambda x: x["time"])
        assert len({tuple(x["paths"]) for x in snapshots}) == len(snapshots)
        assert all(x["hostname"] == "fixture" and x["tags"] == ["raspberry-pi-system"] for x in snapshots)
        for d in [30, 90, 120, 180]:
            if d > len(snapshots):
                break
            snap = snapshots[d-1]
            files = [Path(f) for f in snap["paths"] if Path(f).name != "raspberry-pi-system"]
            stage = files[0].parent
            restore = root/str(d)
            start = now()
            subprocess.run([command[0], "--no-cache", "-o", "rclone.program="+str(counter),
                            "-r", "rclone:fixture:"+str(repo), "restore", snap["id"]+":"+str(stage.parent),
                            "--target", restore, "--verify",
                            *["--include=/"+str(f.relative_to(stage.parent)) for f in files]],
                           env=env, check=True, timeout=300, stdout=subprocess.DEVNULL)
            elapsed = now()-start
            bundle = restore/stage.name
            for f in files:
                if f.parent != stage:
                    (restore/f.relative_to(stage.parent)).rename(bundle/f.name)
            manifest = b.verify(bundle, version=2, runtime_commit=BASE, layout=s.LAYOUT)
            assert manifest["active"]["last_id"] == 428+d*(38 if stress else 20)
            print(json.dumps(dict(stress=stress, day=d, repository_snapshots=len(snapshots),
                                  bundle=size(bundle), response_bytes=int(counter.with_suffix(".bytes").read_text()),
                                  seconds=round(elapsed, 4))), flush=True)
