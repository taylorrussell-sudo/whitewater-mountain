"""Unprivileged launcher for one approved, already detached pair. See operator.md."""
import os
from pathlib import Path
import pwd
import re
import resource
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

PILOT = "research/ww-05a-forecast-verification-pilot"
BASE = "d114cfc567e660edf4edf35c2a7982280dad5a2c"
WRITER = "6f99edd726585a3a8de4254bbc2ab0b97497cb21"
OPERATOR = "1724982bb75d56945974917da0bad5a0eb4ce558"
REVIEW = "77497f3f449838397025e35a4b32f98dfee06bdd"
MODULES = {
    PILOT: ("diagnose", "study", "terminal"),
    "mountain_service": ("__init__", "archive", "archive_backup", "archive_format",
                         "archive_migration", "archive_segments", "store", "sources", "whitewater"),
    "poc": ("__init__", "sources", "store"),
}


def git(*args):
    # No checkout imports, hooks, network transports or worktree content.
    return subprocess.check_output(
        ["/usr/bin/git", "--no-replace-objects", *args], stdin=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, timeout=10,
        env={"PATH": "/usr/bin:/bin", "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1",
             "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"})


def launch(approved):
    home = Path.home()
    if (os.getuid() != os.geteuid() or os.getgid() != os.getegid()
            or os.getuid() < 1000 or os.getuid() == 65534
            or pwd.getpwuid(os.getuid()).pw_name == "whitewater-mountain"
            or not home.is_absolute() or len(home.parts) < 2
            or home.parts[1] in {"var", "etc", "run", "srv", "opt", "usr", "proc", "sys", "dev"}
            or home.resolve(strict=True) != home or home.stat().st_uid != os.getuid()
            or home.stat().st_mode & 0o022 or not re.fullmatch("[a-f0-9]{40}", approved)
            or git("rev-parse", "HEAD").strip() != approved.encode()):
        return 9
    for pin in (BASE, WRITER, OPERATOR, REVIEW):
        git("merge-base", "--is-ancestor", pin, approved)
    if shutil.disk_usage(home).free < 257 * 1024**2:
        return 6
    pair = home / "ww05a-detached"
    if not pair.is_dir() or pair.is_symlink():
        return 3
    # Only public pinned modules in disposable scratch. Never stage the source or receipt.
    with TemporaryDirectory(prefix=".ww05a-code-", dir=home) as scratch:
        for package, names in MODULES.items():
            directory = Path(scratch) / package
            directory.mkdir(parents=True)
            for name in names:
                relative = f"{package}/{name}.py"
                source = git("cat-file", "blob", approved + ":" + relative)
                if len(source) > 256 * 1024:
                    return 6
                with (Path(scratch) / relative).open("xb") as target:
                    target.write(source)
        result = subprocess.run(
            [sys.executable, "-ISB", PILOT + "/diagnose.py", "--detached", str(pair), "--owner"],
            cwd=scratch, env={"HOME": str(home), "TMPDIR": scratch, "LANG": "C.UTF-8"},
            capture_output=True, timeout=130, close_fds=True)
    if result.returncode:
        return result.returncode if result.returncode in range(2, 9) else 7
    if result.stderr or not 0 < len(result.stdout) <= 16384:
        return 7
    sys.stdout.buffer.write(result.stdout)
    return 0


def main():
    try:
        os.umask(0o077)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        rc = launch(sys.argv[1]) if len(sys.argv) == 2 else 9
    except (OSError, MemoryError, subprocess.TimeoutExpired):
        rc = 6
    except (KeyError, subprocess.CalledProcessError):
        rc = 9
    except Exception:
        rc = 7
    if rc:
        label = {2: "missing_evidence", 3: "unsafe_or_incomplete_pair",
                 4: "receipt_identity_or_integrity", 5: "invalid_history",
                 6: "resource_or_scratch_failure", 7: "analysis_failed",
                 8: "insufficient_paired_history", 9: "tool_or_identity"}.get(rc, "failed")
        print("WW05A", label, file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
