"""Candidate callout for the existing locked Restic System backup job."""

import argparse
import fcntl
import json
import os
import re
import shutil
import signal
import sqlite3
import stat
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from . import archive, archive_backup, archive_install, archive_segments, store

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


def run_child(command, timeout, **options):
    # Kill the whole Restic/Rclone process group on timeout. Keep private
    # diagnostics off stdout and stderr, and reap the foreground process.
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          start_new_session=True, **options) as child:
        try:
            output, _ = child.communicate(timeout=timeout)
        except BaseException:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            raise
        if child.returncode:
            raise subprocess.CalledProcessError(child.returncode, command)
        return output


def restic(command, arguments, timeout, lock_fd):
    return run_child([*command, *arguments], timeout, pass_fds=(lock_fd,))


def stage(source, directory, deadline, *, runtime_directory=None, version=archive.VERSION, runtime_commit=None,
          layout=None):
    if (source.name == archive_segments.CATALOG) != (layout == archive_segments.LAYOUT):
        raise ValueError("System source path differs from the recorded archive layout")
    owner = source.parent.lstat()
    archive.private(source.parent, directory=True, owner=owner.st_uid, group=owner.st_gid)
    if (owner.st_uid, owner.st_gid) != (os.geteuid(), os.getegid()):
        os.chown(directory, owner.st_uid, owner.st_gid)
    # SQLite's read-only WAL connection can create sidecars. Open it as the
    # archive owner, without the System job's environment or lock descriptor.
    identity = ({"user": owner.st_uid, "group": owner.st_gid, "extra_groups": []}
                if os.geteuid() == 0 else {})
    flags = ["--schema", str(version), "--runtime-commit", runtime_commit] if runtime_commit else []
    run_child([sys.executable, "-EsB", "-m", "mountain_service.forecast_archive",
               "snapshot", str(source), str(directory), *flags],
              archive_backup.remaining(deadline), cwd=runtime_directory or Path(__file__).resolve().parents[1],
              env={"LANG": "C.UTF-8"}, **identity)
    manifest = archive_backup.verify(directory, owner=owner.st_uid, group=owner.st_gid,
                                     timeout=archive_backup.remaining(deadline),
                                     version=version, runtime_commit=runtime_commit, layout=layout,
                                     sealed_root=source.parent if layout else None)
    return owner.st_uid, owner.st_gid, manifest


def recover(restic_cmd, snapshot_id, paths, scratch, timeout, lock_fd):
    if (not re.fullmatch(r"[0-9a-f]{64}", snapshot_id) or not paths
            or len(set(paths)) != len(paths) or any(not p.is_absolute() for p in paths)):
        raise ValueError("Expected a full snapshot ID and exact archive paths")
    bundle = paths[0].parent
    # Restore archive directories as child nodes so Restic applies their modes and ownership.
    if not re.fullmatch(r"\.system-archive-[a-z0-9_-]+", bundle.name):
        raise ValueError("Expected the archived archive staging directory")
    staged = [p for p in paths if p.parent == bundle]
    sealed = [p for p in paths if p.parent != bundle]
    names = {p.name for p in staged}
    monthly = archive_segments.CATALOG in names
    if monthly:
        if (len(staged) != 3 or archive_backup.MANIFEST not in names
                or not all(re.fullmatch(r"segment-[0-9]{8}\.sqlite", p.name)
                           for p in paths if p.name not in (archive_segments.CATALOG, archive_backup.MANIFEST))
                or any(p.parent != bundle.parent / archive_segments.LAYOUT for p in sealed)
                or len({p.name for p in paths}) != len(paths)):
            raise ValueError("Invalid monthly archive restore selection")
    elif sealed or names != set(archive_backup.ARTIFACTS):
        raise ValueError("Expected two exact monolithic archive artifacts")
    archive.private(scratch, directory=True)
    if any(scratch.iterdir()):
        raise ValueError("Selective archive restore requires empty scratch")
    deadline = time.monotonic() + timeout
    filters = [arg for p in paths for arg in ("--include", f"/{p.parent.name}/{p.name}")]
    subtree = f"{snapshot_id}:{bundle.parent}"
    restic(restic_cmd, ["restore", subtree, "--target", str(scratch), *filters],
           archive_backup.remaining(deadline), lock_fd)
    files = {p for p in scratch.rglob("*") if p.is_symlink() or not p.is_dir()}
    if files != {scratch / p.parent.name / p.name for p in paths}:
        raise ValueError("Selective archive restore contains unexpected files")
    restored = scratch / bundle.name
    for file in sealed:
        os.rename(scratch / file.parent.name / file.name, restored / file.name)
    return restored


def backup(source, scratch, lock, lock_fd, restic_cmd, backup_args, *, tag="System", timeout=300,
           configuration_root=None, runtime_directory=None, relative_system_root=False):
    started = time.monotonic()
    # Work shares one budget. Keep a tail for cleanup, and spend only a
    # bounded fraction on optional staging before the base System backup.
    deadline = started + timeout - min(5, timeout / 10)
    stage_deadline = min(deadline, started + min(90, timeout / 4))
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
    mode = {}
    # Staging resides with the source so the writer's UID can open both.
    # Restore uses separate owner-only scratch with the existing job UID.
    stage_dir = None
    try:
        try:
            if not scratch_ready or not source.is_absolute() or source != source.resolve():
                raise ValueError("Archive source or scratch path is unavailable or unsafe")
            configuration = None
            if configuration_root is not None:
                if not configuration_root.is_absolute() or configuration_root != configuration_root.resolve():
                    raise ValueError("Use the existing canonical randomized System stage")
                archived_root = configuration_root
                if relative_system_root:
                    name = configuration_root.name
                    if configuration_root != Path.cwd() / name or backup_args != ["--tag", tag, name]:
                        raise ValueError("Relative System input must name the staged category from its parent")
                    archived_root = Path("/") / name
                config_bundle = configuration_root / archive_install.BUNDLE
                configuration = archive_install.verify(config_bundle)
                config_digest = archive_install.fingerprint(config_bundle / archive_install.RECORD)["sha256"]
                if runtime_directory is not None and str(runtime_directory) != configuration["runtime"]["path"]:
                    raise ValueError("System callout is not running from the recorded archive runtime")
                if configuration["format"] == archive.EXPANDED_VERSION:
                    if runtime_directory is None or Path(__file__).resolve().parents[1] != runtime_directory:
                        raise ValueError("Expanded System callout must load from the exact runtime pin")
                    mode = {"version": archive.EXPANDED_VERSION,
                            "runtime_commit": configuration["runtime"]["commit"]}
                    if "layout" in configuration["runtime"]:
                        mode["layout"] = configuration["runtime"]["layout"]
            monthly = mode.get("layout") == archive_segments.LAYOUT
            root = source.parent.parent if monthly else source.parent
            if monthly and source.parent != root / archive_segments.LAYOUT:
                raise ValueError("Unexpected monthly archive path")
            stage_dir = TemporaryDirectory(prefix=".system-archive-", dir=root)
            directory = Path(stage_dir.name)
            owner, group, manifest = stage(source, directory, stage_deadline,
                                           runtime_directory=runtime_directory, **mode)
            if monthly:
                paths = [directory / archive_backup.MANIFEST, directory / archive_segments.CATALOG,
                         directory / manifest["active"]["name"],
                         *(source.parent / entry["name"] for entry in manifest["sealed"])]
                restore_bytes = manifest["active"]["bytes"] + sum(entry["bytes"] for entry in manifest["sealed"])
            else:
                paths = [directory / name for name in archive_backup.ARTIFACTS]
                restore_bytes = (directory / archive_backup.DATABASE).stat().st_size
            if shutil.disk_usage(scratch).free < restore_bytes + archive.FREE_FLOOR:
                raise ValueError("Insufficient space to verify a selective restore")
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, subprocess.SubprocessError):
            archive_error = "staging_failed_check_configuration_archive_identity_space_and_permissions"
            paths = []

        try:
            result = restic(restic_cmd, ["backup", "--json", *backup_args, *map(str, paths)],
                            archive_backup.remaining(deadline), lock_fd)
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
                snapshots = json.loads(restic(restic_cmd, ["snapshots", "--json", summaries[0]],
                                              archive_backup.remaining(deadline), lock_fd))
                if len(snapshots) != 1 or tag not in snapshots[0].get("tags", []):
                    raise ValueError("Could not resolve the exact tagged System snapshot")
                snapshot_id = snapshots[0]["id"]
                if configuration is not None:
                    with TemporaryDirectory(prefix="configuration-", dir=scratch) as target:
                        restic(restic_cmd, ["restore", f"{snapshot_id}:{archived_root}", "--target", target,
                                           "--include", f"/{archive_install.BUNDLE}"],
                               archive_backup.remaining(deadline), lock_fd)
                        restored_config = Path(target) / archive_install.BUNDLE
                        if (archive_install.verify(restored_config) != configuration or
                                archive_install.fingerprint(restored_config / archive_install.RECORD)["sha256"] != config_digest):
                            raise ValueError("Archived configuration set differs from the staged installation")
                with TemporaryDirectory(prefix="verify-", dir=scratch) as target:
                    restored = recover(restic_cmd, snapshot_id, paths, Path(target),
                                       archive_backup.remaining(deadline), lock_fd)
                    archive_backup.verify(restored, owner=owner, group=group, expected=manifest,
                                          timeout=archive_backup.remaining(deadline), **mode)
            except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, subprocess.SubprocessError):
                archive_error = "verification_failed_check_exact_snapshot_paths_excludes_and_contents"
        if archive_error:
            status(archive_error)
            print(f"Forecast archive backup failed ({archive_error}); base System backup completed",
                  file=sys.stderr)
            return ARCHIVE_FAILED
        receipt = {"snapshot_id": snapshot_id, "paths": list(map(str, paths)), "manifest": manifest,
                   "archive_uid": owner, "archive_gid": group}
        if configuration is not None:
            receipt["configuration"] = {"path": str(archived_root / archive_install.BUNDLE),
                                        "record_sha256": config_digest, "runtime": configuration["runtime"],
                                        "files": configuration["files"], "writer_at_boot": configuration["writer_at_boot"]}
        if not status("verified", receipt):
            return ARCHIVE_FAILED
        return 0
    finally:
        if stage_dir is not None:
            stage_dir.cleanup()


def hard_timeout(signum, frame):
    try:
        os.write(2, b"System archive callout deadline exceeded; check job status, lock and private staging\n")
    finally:
        os._exit(SYSTEM_FAILED)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--configuration-root", required=True, type=Path,
                        help="the existing randomized System staging directory with the archive configuration set")
    parser.add_argument("--relative-system-root", action="store_true",
                        help="restore the category at /NAME, as stored by Restic from the stage parent")
    parser.add_argument("--lock", required=True, type=Path)
    parser.add_argument("--lock-fd", required=True, type=int)
    parser.add_argument("--restic", default="restic")
    parser.add_argument("--restic-arg", action="append", default=[])
    parser.add_argument("--tag", default="System")
    parser.add_argument("--timeout", required=True, type=int,
                        help="overall callout budget in seconds, within the unchanged System job allowance")
    parser.add_argument("backup_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if (not 1 <= args.timeout <= 3600 or args.backup_args[:1] != ["--"]
                or len(args.backup_args) < 2 or not args.lock.is_absolute() or args.lock != args.lock.resolve()):
            raise ValueError
        # The command-line boundary also covers filesystem bookkeeping and
        # cleanup, which lack per-operation timeouts. Work timeouts above
        # leave a tail for normal cleanup before this last-resort alarm.
        signal.signal(signal.SIGALRM, hard_timeout)
        signal.setitimer(signal.ITIMER_REAL, args.timeout)
        try:
            return backup(args.source, args.scratch, args.lock, args.lock_fd,
                          [args.restic, *args.restic_arg], args.backup_args[1:],
                          tag=args.tag, timeout=args.timeout, configuration_root=args.configuration_root,
                          runtime_directory=Path(__file__).resolve().parents[1],
                          relative_system_root=args.relative_system_root)
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
    except (OSError, TypeError, ValueError):
        print("System archive callout requires the canonical existing held lock, "
              "a valid timeout and the job's backup arguments", file=sys.stderr)
        return SYSTEM_FAILED


if __name__ == "__main__":
    raise SystemExit(main())
