"""Candidate callout for the existing locked Restic System backup job."""

import argparse
import fcntl
import json
import os
import shutil
import sqlite3
import stat
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from . import archive, archive_backup, store

ARCHIVE_FAILED = 3
SYSTEM_FAILED = 1


def require_lock(path, fd):
    """Require the inherited, locked open description of the existing lock."""
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as probe:
        inode = os.fstat(probe.fileno())
        inherited = os.fstat(fd)
        if (not stat.S_ISREG(inode.st_mode) or inode.st_nlink != 1
                or (inode.st_dev, inode.st_ino) != (inherited.st_dev, inherited.st_ino)):
            raise ValueError("Pass the existing System backup lock descriptor")
        try:
            fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            pass
        else:
            raise ValueError("System backup lock is missing")
        # This succeeds only on the same open description as the holder.
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


def restic(command, arguments, timeout, lock_fd):
    # Keep the existing credential context. Errors report the stage instead
    # of printing Restic output that can contain private paths or arguments.
    result = subprocess.run([*command, *arguments], capture_output=True,
                            timeout=timeout, check=True, pass_fds=(lock_fd,))
    return result.stdout


def stage(source, directory, timeout):
    owner = source.parent.lstat()
    archive.private(source.parent, directory=True, owner=owner.st_uid)
    if owner.st_uid != os.geteuid():
        os.chown(directory, owner.st_uid, owner.st_gid)
    # SQLite's read-only WAL connection can create sidecars. Open it as the
    # archive owner, even when the existing Restic job runs as root.
    identity = ({"user": owner.st_uid, "group": owner.st_gid, "extra_groups": []}
                if owner.st_uid != os.geteuid() else {})
    subprocess.run([sys.executable, "-EsB", "-m", "mountain_service.forecast_archive",
                    "snapshot", str(source), str(directory)], check=True,
                   capture_output=True, timeout=timeout, cwd=Path(__file__).resolve().parents[1], **identity)
    manifest = archive_backup.verify(directory, owner=owner.st_uid, directory_owner=owner.st_uid)
    return owner.st_uid, manifest


def recover(restic_cmd, snapshot_id, paths, scratch, timeout, lock_fd):
    if (len(snapshot_id) != 64 or any(c not in "0123456789abcdef" for c in snapshot_id)
            or {p.name for p in paths} != set(archive_backup.ARTIFACTS)
            or len({p.parent for p in paths}) != 1 or any(not p.is_absolute() for p in paths)):
        raise ValueError("Expected a full snapshot ID and two exact archive paths")
    filters = [arg for p in paths for arg in ("--include", "/" + p.name)]
    # Scope the restore root to the exact archived bundle directory. This
    # also avoids applying metadata for unrelated shared filesystem ancestors.
    subtree = f"{snapshot_id}:{paths[0].parent}"
    archive.private(scratch, directory=True)
    restored = scratch / "bundle"
    restored.mkdir(mode=0o700)
    restic(restic_cmd, ["restore", subtree, "--target", str(restored), *filters], timeout, lock_fd)
    files = {p for p in scratch.rglob("*") if p.is_symlink() or not p.is_dir()}
    if files != {restored / name for name in archive_backup.ARTIFACTS}:
        raise ValueError("Selective archive restore contains unexpected files")
    return restored


def backup(source, scratch, lock, lock_fd, restic_cmd, backup_args, *, tag="System", timeout=300):
    require_lock(lock, lock_fd)
    status_file = scratch / "backup-status.json"
    scratch_ready = False
    try:
        if not scratch.is_absolute() or scratch != scratch.resolve():
            raise ValueError("Use a canonical System scratch path")
        archive.private(scratch, directory=True)
        scratch_ready = True
        archive.private(status_file)
        prior = json.loads(status_file.read_text()).get("last_verified")
    except FileNotFoundError:
        if not scratch_ready:
            print("Archive backup scratch is missing; check the private scratch directory", file=sys.stderr)
        prior = None
    except (OSError, ValueError, AttributeError):
        prior = None
        print("Previous archive backup status unreadable; check earlier verified System snapshots",
              file=sys.stderr)

    def status(state, verified=prior):
        if not scratch_ready:
            return False
        try:
            archive.atomic_json(status_file, {"status": state, "checked_at": store.iso(time.time()),
                                              "last_verified": verified})
        except OSError:
            print("System forecast archive status write failed; check the private scratch directory",
                  file=sys.stderr, flush=True)
            return False
        return True

    status("in_progress")
    archive_error = None
    # Staging resides with the source so the writer's UID can open both.
    # Restore uses separate owner-only scratch with the existing job UID.
    stage_dir = None
    try:
        try:
            if not scratch_ready or not source.is_absolute() or source != source.resolve():
                raise ValueError("Archive source or scratch path is unavailable or unsafe")
            stage_dir = TemporaryDirectory(prefix=".system-archive-", dir=source.parent)
            directory = Path(stage_dir.name)
            owner, manifest = stage(source, directory, min(90, timeout))
            if shutil.disk_usage(scratch).free < (directory / archive_backup.DATABASE).stat().st_size + archive.FREE_FLOOR:
                raise ValueError("Insufficient space to verify a selective restore")
            paths = [directory / name for name in archive_backup.ARTIFACTS]
        except (OSError, ValueError, KeyError, sqlite3.Error, subprocess.SubprocessError):
            archive_error = "staging_failed_check_archive_identity_space_and_permissions"
            paths = []

        try:
            result = restic(restic_cmd, ["backup", "--json", *backup_args, *map(str, paths)], timeout, lock_fd)
        except (OSError, subprocess.SubprocessError):
            status("system_backup_failed")
            print("Restic System backup failed; inspect the existing job and repository", file=sys.stderr)
            return SYSTEM_FAILED
        if not archive_error:
            try:
                summaries = [row["snapshot_id"] for line in result.splitlines()
                             if (row := json.loads(line)).get("message_type") == "summary"]
                if len(summaries) != 1 or not summaries[0]:
                    raise ValueError("Restic did not identify the new System snapshot")
                snapshots = json.loads(restic(restic_cmd, ["snapshots", "--json", summaries[0]], timeout, lock_fd))
                if len(snapshots) != 1 or tag not in snapshots[0].get("tags", []):
                    raise ValueError("Could not resolve the exact tagged System snapshot")
                snapshot_id = snapshots[0]["id"]
                with TemporaryDirectory(prefix="verify-", dir=scratch) as target:
                    restored = recover(restic_cmd, snapshot_id, paths, Path(target), timeout, lock_fd)
                    archive_backup.verify(restored, owner=owner, expected=manifest)
            except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, subprocess.SubprocessError):
                archive_error = "verification_failed_check_exact_snapshot_paths_excludes_and_contents"
        if archive_error:
            status(archive_error)
            print(f"Forecast archive backup failed ({archive_error}); base System backup completed",
                  file=sys.stderr)
            return ARCHIVE_FAILED
        if not status("verified", {"snapshot_id": snapshot_id, "paths": list(map(str, paths)),
                                   "manifest": manifest}):
            return ARCHIVE_FAILED
        return 0
    finally:
        if stage_dir is not None:
            stage_dir.cleanup()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--lock", required=True, type=Path)
    parser.add_argument("--lock-fd", required=True, type=int)
    parser.add_argument("--restic", default="restic")
    parser.add_argument("--restic-arg", action="append", default=[])
    parser.add_argument("--tag", default="System")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("backup_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if (not 1 <= args.timeout <= 3600 or args.backup_args[:1] != ["--"]
                or len(args.backup_args) < 2 or not args.lock.is_absolute() or args.lock != args.lock.resolve()):
            raise ValueError
        return backup(args.source, args.scratch, args.lock, args.lock_fd,
                      [args.restic, *args.restic_arg], args.backup_args[1:], tag=args.tag, timeout=args.timeout)
    except (OSError, TypeError, ValueError):
        print("System archive callout requires the canonical existing held lock, "
              "a valid timeout and the job's backup arguments", file=sys.stderr)
        return SYSTEM_FAILED


if __name__ == "__main__":
    raise SystemExit(main())
