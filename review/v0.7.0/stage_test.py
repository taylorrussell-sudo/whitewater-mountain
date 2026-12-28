"""Stage A -> B -> A in scratch and hash actual loopback responses. No activation."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[1]
sys.path.insert(0, str(root))
from deploy.pi.upgrade import GitRelease, RUNTIME_PATHS

baseline = "d114cfc567e660edf4edf35c2a7982280dad5a2c"
candidate = "9d991908c9292e72c94ab619a7cc8f55209aff40"
approved = {
    "html_off": "b19f2820b8f4eebf7926983d8b07a3ff3fda5f3bfb4b1a8f46df89163e6c7890",
    "html_on": "47357c82e7dd8e402dcd658a5fae4f6fa9837db85cd2de1aeca6586c16fbc6ec",
    "dashboard_js": "b9c1c41ce7d7ae169ea2ec92dadd4a22e8fdf7eb7d369c72976d19b4481f8b3f",
}
manifest = json.loads((here / "manifest.json").read_text())


def git(*args):
    return subprocess.check_output(["git", "-C", root, *args])


def sha256(data):
    return subprocess.check_output(["sha256sum"], input=data).split()[0].decode()


# Import the exact archive in a clean interpreter. No provider or collector.
probe = """
import sys
import threading
import time
from pathlib import Path
from urllib.request import build_opener, ProxyHandler
from mountain_service import api

assert Path(api.__file__).resolve() == Path.cwd() / "mountain_service/api.py"
client = build_opener(ProxyHandler({}))
out = Path(sys.argv[1])
for enabled, flag in [(False, "off"), (True, "on")]:
    with api.LocalAPI(0, out/"unused", set(), threading.Event(), time.time,
                      whitewater_webcams=enabled) as server:
        t = threading.Thread(target=server.serve_forever, args=(0.05,))
        t.start()
        try:
            for path, key, mime in [("/", "html", "text/html"), ("/dashboard.js", "js", "text/javascript")]:
                url = f"http://127.0.0.1:{server.server_port}{path}"
                with client.open(url, timeout=5) as response:
                    assert response.status == 200 and response.geturl() == url
                    assert response.headers.get_content_type() == mime
                    assert response.headers["Cache-Control"] == "no-store"
                    csp = response.headers["Content-Security-Policy"]
                    assert ("https://webcams.skiwhitewater.com/" in csp) == (enabled and key == "html")
                    body = response.read()
                    assert len(body) == int(response.headers["Content-Length"])
                    (out/(key+"_"+flag)).write_bytes(body)
        finally:
            server.shutdown()
            t.join()
"""


def check(revision, version):
    with tempfile.TemporaryDirectory() as temp:
        out = Path(temp)
        directory = out / "runtime"
        GitRelease(root).stage(revision, version, directory)
        assert {path.name for path in directory.iterdir()} == set(RUNTIME_PATHS)
        subprocess.run(["/usr/bin/python3", "-EsB", "-c", probe, out], cwd=directory, check=True)
        bodies = {key: (out/key).read_bytes() for key in ("html_off", "html_on", "js_off", "js_on")}
        script = bodies.pop("js_off")
        assert script == bodies.pop("js_on") == (directory/"mountain_service/dashboard.js").read_bytes()
        bodies["dashboard_js"] = script
        hashes = {key: sha256(data) for key, data in bodies.items()}
        if revision == candidate:
            lines = script.split(b"\n")
            begin, end = ["  // Mountain transport v1 · ".encode() + tag for tag in (b"begin", b"end")]
            assert lines.count(begin) == lines.count(end) == 1
            block = b"\n".join(lines[lines.index(begin):lines.index(end)+1])
            fixture = (here / "authenticated.js.txt").read_bytes()
            assert fixture.endswith(b"\n") and not fixture.endswith(b"\n\n")
            hashes.update(native_block=sha256(block), fixture_block=sha256(fixture[:-1]))
            assert hashes == manifest
        else:
            assert hashes == approved
        return {
            "commit": revision, "cli_version": version,
            "runtime_git_objects": {p: git("rev-parse", revision+":"+p).decode().strip() for p in RUNTIME_PATHS},
            "served_bytes": {key: len(data) for key, data in bodies.items()},
            "sha256": hashes,
        }


if __name__ == "__main__":
    utility = git("show", baseline+":deploy/pi/upgrade.py")
    assert utility == (root/"deploy/pi/upgrade.py").read_bytes()
    assert sha256(utility) == "ccc2478ab948257b04c46f5eee4fc650b670f1029ee6305cf98d8beccc2a33af"
    git("diff", "--exit-code", candidate, "--", *RUNTIME_PATHS)
    first = check(baseline, "0.6.0")
    second = check(candidate, "0.7.0")
    assert check(baseline, "0.6.0") == first
    print(json.dumps({
        "upgrade_py_sha256": sha256(utility), "accepted_and_rollback": first, "candidate": second,
        "staged_in_order": [baseline, candidate, baseline],
    }, indent=2))
