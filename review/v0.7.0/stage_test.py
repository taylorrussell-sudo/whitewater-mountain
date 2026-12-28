"""Exercise only GitRelease.stage with disposable files. No service, restore or activation."""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[1].parent
sys.path.insert(0, str(root))
from deploy.pi.upgrade import GitRelease

baseline = "d114cfc567e660edf4edf35c2a7982280dad5a2c"
candidate = "4b34f101f9145e280086e2529d0859b07ddcc6f1"
pinned = subprocess.check_output(["git", "-C", root, "show", baseline + ":deploy/pi/upgrade.py"])
assert (root / "deploy/pi/upgrade.py").read_bytes() == pinned
print("Unchanged upgrade.py", hashlib.sha256(pinned).hexdigest())
manifest = json.loads(Path(__file__).with_name("manifest.json").read_text())
release = GitRelease(root)
with tempfile.TemporaryDirectory() as temporary:
    for revision, version in [(candidate, "0.7.0"), (baseline, "0.6.0")]:
        directory = Path(temporary) / version
        release.stage(revision, version, directory)
        assert {path.name for path in directory.iterdir()} == {"index.html", "poc", "mountain_service"}
        if revision == candidate:
            script = (directory / "mountain_service/dashboard.js").read_bytes()
            assert hashlib.sha256(script).hexdigest() == manifest["dashboard_js"]
            assert (root / "index.html").read_bytes() == (directory / "index.html").read_bytes()
        print("Staged and CLI version checked", revision, version)
