"""Rebuild the exact Git selection, check production/rollback ABI and legacy adapter output."""
from tempfile import TemporaryDirectory
import json
from pathlib import Path
import subprocess

from transition import REPO, CURRENT, ROLLBACK, BASE, V1, upgrade, lab, tool
import hashlib

UTILITY = "1724982bb75d56945974917da0bad5a0eb4ce558"
REFERENCE = "82dcf89bac7e6c28c7849d3cb317243f9271de23"


def show(pin, file):
    return subprocess.check_output(["git", "--no-replace-objects", "show", pin+":"+file], cwd=REPO)


def verify(root):
    report = {}
    for pin, version in [(V1, "0.5.1"), (REFERENCE, "0.5.3"), (ROLLBACK, "0.7.0"),
                         (CURRENT, "0.7.1"), (BASE, "0.7.1")]:
        tree = root/pin
        upgrade.GitRelease(REPO).stage(pin, version, tree)
        abi = tool.compatible(tree, 1 if pin == V1 else 2)
        if pin != V1:
            tool.staged_runtime(abi)
            assert abi["monthly_catalog"] == 1
        report[pin] = dict(abi=abi, staged_digest=lab.adapter.tree_digest(upgrade.file_tree(tree)))
    assert report[CURRENT] == report[BASE]
    file = "deploy/pi/upgrade.py"
    assert show(UTILITY, file) == show(BASE, file)
    for file in ("archive_adapter.py", "archive_migrate.py", "upgrade.py", lab.adapter.WRITER):
        data = show(BASE, "deploy/pi/"+file)
        assert data == show(REFERENCE, "deploy/pi/"+file)
        report[file] = hashlib.sha256(data).hexdigest()
    # Verify exact legacy rendering without running the fixture script.
    folder = root/"original"
    folder.mkdir()
    for file in ("archive_adapter.py", "upgrade.py"):
        (folder/file).write_bytes(show(V1, "deploy/pi/"+file))
    layout = lab.adapter.Layout()
    original = lab.fixture(layout, root)
    old = subprocess.check_output(["/usr/bin/python3", "-EsB", "-c", """
import sys,archive_adapter as a
p=a.Layout()
sha=sys.argv[1]
sys.stdout.buffer.write(a.patch_script(sys.stdin.buffer.read(),p,p.pin_parent/sha,sha,240))
""", V1], cwd=folder, input=original)
    assert old == lab.adapter.patch_script(original, layout, layout.pin_parent/V1, V1, 240)
    report["identical_v1_render"] = True
    return report


if __name__ == "__main__":
    assert __debug__
    with TemporaryDirectory() as tmp:
        print(json.dumps(verify(Path(tmp)), indent=2))
