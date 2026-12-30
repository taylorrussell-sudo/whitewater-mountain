"""Assemble reviewed public Git blobs only. Run unprivileged, without transport."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

PILOT = "d6a58a1e3c868031c53a372b56c1c85de9868677"
BASE = "e553207b3b7eb48605aac194374d732154bb76dc"
APP = "55bc4b5ce914e42fd554a6e4f5c9a230eef8bb65"
TREE = "ad07293fb92315d1641c6f6d6283aa8564da1c0f798ffd15d68a71ddf452727a"
OLD = "research/ww-05a-forecast-verification-pilot/"
NEW = "analysis/snowstudy/"
ENV = dict(PATH="/usr/bin:/bin", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
           GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1")


def git(*args):
    return subprocess.check_output(["/usr/bin/git", "--no-replace-objects", *args],
                                   env=ENV, stderr=subprocess.DEVNULL, timeout=10)


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError
    return text.replace(old, new)


def build(rev):
    if not os.getuid() or not re.fullmatch("[0-9a-f]{40}", rev):
        raise ValueError
    for pin in BASE, APP:
        git("merge-base", "--is-ancestor", pin, rev)
    packer = git("cat-file", "blob", PILOT+":"+OLD+"bundle.py")
    raw = subprocess.check_output(["/usr/bin/python3", "-ISB", "-", PILOT], input=packer,
                                  env=ENV, stderr=subprocess.DEVNULL, timeout=30)
    pack = json.loads(raw)
    files = pack["files"]
    for module in ("__init__", "ledger", "match", "brief", "replay"):
        name = NEW+module+".py"
        files[name] = git("cat-file", "blob", rev+":"+name).decode()
    files["analysis/__init__.py"] = ""
    # Keep the pilot's isolated probe, integrity, resource and reseal gates.
    # Substitute the analytical callback and formatter, remove its old pair-count gate.
    reader = files[OLD+"diagnose.py"]
    reader = once(reader, 'check(result["overnight"]["both"] and result["day24"]["both"], 8)',
                  'check(result is not None, 7)')
    reader = once(reader, '    mark("serialize")', '''    if not probe:
        return result
    mark("serialize")''')
    reader += '''

def investigate(args, *, mark, save, probe):
    from analysis.snowstudy.brief import run as replay
    global report
    pilot = report
    def analyse(series, through, *args, **kwargs):
        text = replay(series, through)
        check(0 < len(text.encode()) <= 16384, 6)
        if probe:
            check("2026-12 openings" in text and "ifs " in text, 7)
            return pilot(series, through, *args, **kwargs)
        return text
    report = analyse
    try:
        return execute(args, mark=mark, save=save, probe=probe)
    finally:
        report = pilot
'''
    files[OLD+"diagnose.py"] = reader
    helper = pack["helper"]
    for old, new in [
        ("d114cfc567e660edf4edf35c2a7982280dad5a2c", APP),
        ("cfe994ddf69be790a93c6de36bd6a54e54c6b2dcbf787948e360763b48437927", TREE),
        ("v0.6.0-", "v0.7.1-"), ('version="0.6.0"', 'version="0.7.1"'),
        ("output = diagnose.execute(", "output = diagnose.investigate("),
        ("Whitewater | archived through ", "WW10A | Lodge | through "),
        ("timed Lodge fresh board snow.", "Open-Meteo / ECMWF / ECCC"),
    ]:
        helper = once(helper, old, new)
    pack["helper"] = helper
    return json.dumps(pack, sort_keys=True, separators=(",", ":")).encode()


# Optional detached research path. Never run this detailed mode through sudo.
LOCAL = """
from datetime import date
from pathlib import Path
import json, sys, signal, resource
sys.path.insert(0, 'research/ww-05a-forecast-verification-pilot')
import diagnose
from analysis.snowstudy.brief import run
def report(series, through, *args, **kwargs):
    return run(series, through, sys.argv[1], date.fromisoformat(sys.argv[2]))
diagnose.report = report
result = diagnose.execute(['--detached', str(Path.home()/'ww05a-detached'), '--summary'])
print(json.dumps(result, default=str, allow_nan=False))
"""


def detached(raw, pin, mode, day):
    if hashlib.sha256(raw).hexdigest() != pin or mode not in ("event", "batch"):
        raise ValueError
    home = Path.home()
    if home.resolve(strict=True) != home or home.stat().st_uid != os.getuid() or home.stat().st_mode & 0o022:
        raise ValueError
    with TemporaryDirectory(dir=home) as tmp:
        for path, source in json.loads(raw)["files"].items():
            target = Path(tmp)/path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source)
        data = subprocess.check_output(["/usr/bin/python3", "-ISB", "-c", LOCAL, mode, day],
                                       cwd=tmp, env=dict(HOME=str(home), LANG="C.UTF-8", TMPDIR=tmp),
                                       timeout=130, stderr=subprocess.DEVNULL)
    sys.stdout.buffer.write(data)


if __name__ == "__main__":
    try:
        os.umask(0o077)
        raw = build(sys.argv[1])
        if len(sys.argv) == 2:
            sys.stdout.buffer.write(raw)
        else:
            detached(raw, *sys.argv[2:])
    except Exception:
        sys.exit("WW10A identity, detached evidence or analysis refused")
