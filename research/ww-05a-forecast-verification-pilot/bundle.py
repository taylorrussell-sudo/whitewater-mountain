"""Build a deterministic public source envelope from Git as the checkout owner."""
import json
import os
import re
import subprocess
import sys

PILOT = "research/ww-05a-forecast-verification-pilot"
PINS = ("0483a876538fc6b772b2aa36ff86b8f91213a26e",
        "65afc485190e6b1a4855b1e94a657e945b2a11b3",
        "332d2125c004e20f441b6195d32a35eb026cba25",
        "3442162675a0743f6d22d949ddee74a6629ef8e2",
        "d907a6023dc8fb6c4ffa121d584e53a9f21defd8",
        "ddcd980a1d282216d06a3e056cd2f1fabac6fc14",
        "7a748179a92a280282f344a005825dd424eec0d6",
        "d063ef0be5c81b49ac3f4e0e27bf8a6407cb373b",
        "fa1eba6818df18852c1301ed7b7fa384307e37c8",
        "d114cfc567e660edf4edf35c2a7982280dad5a2c",
        "6f99edd726585a3a8de4254bbc2ab0b97497cb21",
        "1724982bb75d56945974917da0bad5a0eb4ce558")


def build(revision):
    def git(*args):
        return subprocess.check_output(
            ["/usr/bin/git", "--no-replace-objects", *args], timeout=10,
            stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={"PATH": "/usr/bin:/bin", "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1",
                 "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"})

    def read(name):
        return git("cat-file", "blob", revision + ":" + name).decode()

    if not os.getuid() or not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError
    for pin in PINS:
        git("merge-base", "--is-ancestor", pin, revision)
    # Parse the reviewed module list strictly as data. Never import checkout code.
    import ast
    tree = ast.parse(read(PILOT + "/owner.py"))
    spec, = [n.value for n in tree.body if isinstance(n, ast.Assign)
             and getattr(n.targets[0], "id", None) == "MODULES"]
    modules = {PILOT if isinstance(key, ast.Name) and key.id == "PILOT" else ast.literal_eval(key):
               ast.literal_eval(value) for key, value in zip(spec.keys, spec.values)}
    files = {f"{p}/{m}.py": read(f"{p}/{m}.py") for p, names in modules.items() for m in names}
    return json.dumps(dict(helper=read(PILOT + "/option_b.py"), files=files),
                      sort_keys=True, separators=(",", ":")).encode()


if __name__ == "__main__":
    try:
        sys.stdout.buffer.write(build(sys.argv[1]))
    except Exception:
        sys.exit("WW05A public pin unavailable")
