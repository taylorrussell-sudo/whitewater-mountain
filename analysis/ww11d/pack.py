"""Build the public WW-11D envelope from independent Git objects. No checkout imports."""
from hashlib import sha256
import json
import os
import re
import subprocess
import sys

BASE = "961ecd077f0c2fd019d4ad7b3021d1e0c0982c54"
PILOT = "d6a58a1e3c868031c53a372b56c1c85de9868677"
REPLAY = "09c6d7beb7ef79ea594d932902c2f3e346b86236"
OLD = "research/ww-05a-forecast-verification-pilot/"
HERE = "analysis/ww11d/"
ENV = dict(PATH="/usr/bin:/bin", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
           GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1")


def git(*args):
    return subprocess.check_output(["/usr/bin/git", "--no-replace-objects", *args],
                                   env=ENV, stderr=subprocess.DEVNULL, timeout=10)


def verified(raw, digest):
    if sha256(raw).hexdigest() != digest:
        raise ValueError("identity")
    return raw


def original():
    verified(git("cat-file", "blob", PILOT+":"+OLD+"bundle.py"),
             "426199d8e142293ef169a1de71182792d4f895019a796b70d92ce3dd5848f9ee")
    code = verified(git("cat-file", "blob", REPLAY+":analysis/snowstudy/pack.py"),
                    "e1afb6131d2e4dc78924660d5f61164eeed20fa749f4dd55936483d74692e97d")
    raw = subprocess.check_output(["/usr/bin/python3", "-ISB", "-", REPLAY], input=code,
                                  env=ENV, stderr=subprocess.DEVNULL, timeout=40)
    return json.loads(verified(raw, "d8e5b19a2ada6cf4e20232fe7bb95caa1ce5878dacb8e66beedb81dec33277d9"))


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("unexpected original")
    return text.replace(old, new)


def build(rev):
    if not os.getuid() or not re.fullmatch("[0-9a-f]{40}", rev):
        raise ValueError("identity")
    git("merge-base", "--is-ancestor", BASE, rev)
    pack = original()
    files = pack["files"]
    for name in ("analysis/snowfall_drivers", "analysis/ww11b1/__init__", "analysis/ww11b1/physics",
                 "analysis/ww11b1/forecast", HERE+"__init__", HERE+"weather", HERE+"history", HERE+"report"):
        files[name+".py"] = git("cat-file", "blob", rev+":"+name+".py").decode()
    reader = files[OLD+"diagnose.py"]
    reader = once(reader, "from analysis.snowstudy.brief import run as replay",
                  "from analysis.ww11d.report import run as replay")
    reader = once(reader, "    pilot = report", '    pilot = report\n    technical = args[-1] == "--expanded"')
    reader = once(reader, "text = replay(series, through)",
                  'text = replay(series, through, detail=technical)')
    reader = once(reader, '"2026-12 openings" in text and "ifs " in text',
                  '"WW11D | PRIVATE" in text and "crocus n=" in text and "Left diagnostics" in text')
    files[OLD+"diagnose.py"] = reader
    helper = pack["helper"]
    extension = git("cat-file", "blob", rev+":"+HERE+"stages.py").decode()
    start = helper.index("def transaction(mode, files):")
    end = helper.index("def main(mode, files):", start)
    helper = helper[:start]+extension+"\n\n"+helper[end:]
    for old, new in (
        ("import ctypes, sqlite3", "import argparse, ctypes, sqlite3"),
        ('("preflight", "run", "detail")', '("preflight", "selftest", "run", "detail")'),
        ("WW10A | Lodge | through ", "WW11D | PRIVATE | Nelson local through "),
        ("Open-Meteo / ECMWF / ECCC", "https://open-meteo.com/en/licence | ECMWF / ECCC"),
        ("        print(output, end=", '        need(not cancelled, "interrupted")\n        print(output, end='),
        ("                        need(time.monotonic() < END and watch.select",
         '                        need(not cancelled, "interrupted")\n'
         "                        need(time.monotonic() < END and watch.select"),
    ):
        helper = once(helper, old, new)
    pack["helper"] = helper
    return json.dumps(pack, sort_keys=True, separators=(",", ":")).encode()


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(build(sys.argv[1]))
    except Exception:
        sys.exit("WW11D public package refused")
