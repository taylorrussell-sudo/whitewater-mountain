"""Record and verify the archive configuration set in existing System staging."""

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
from pathlib import Path
from tempfile import TemporaryDirectory

from . import __version__, archive, archive_segments, store
from .archive_writer import expanded_compatibility

BUNDLE = "mountain-archive"
RECORD = "installation.json"
FILES = {"writer": "writer.service", "opt_in": "collector.conf", "system_job": "system-backup"}
RUNTIME_ROOT = Path("/opt/whitewater-mountain/archive-releases")


def fingerprint(path):
    info = path.lstat()
    mode = stat.S_IMODE(info.st_mode)
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_nlink != 1
            or mode & 0o7022 or info.st_size > 1024**2):
        raise ValueError("Expected a protected configuration file owned by the System job")
    # Configuration inputs are bounded; never log their contents.
    return {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "mode": mode, "uid": info.st_uid, "gid": info.st_gid}


def runtime(commit, version=archive.VERSION, layout=None):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Use the reviewed full pinned runtime commit")
    common = {"commit": commit, "path": str(RUNTIME_ROOT / commit), "version": __version__}
    if layout == archive_segments.LAYOUT and version == archive.EXPANDED_VERSION:
        return {**common, **expanded_compatibility(), "layout": layout,
                "catalog_version": archive_segments.VERSION}
    if layout is not None:
        raise ValueError("Unknown archive installation layout")
    if version == archive.EXPANDED_VERSION:
        return {**common, **expanded_compatibility()}
    if version != archive.VERSION:
        raise ValueError("Unknown installation record schema")
    return {**common, "schema_version": version, "application_id": archive.APP_ID,
            "handoff_contract": archive.HANDOFF_CONTRACT}


def record(directory, commit, writer, opt_in, system_job, writer_at_boot, *, version=archive.VERSION, layout=None):
    """Create one configuration set under the existing fresh System stage."""
    archive.private(directory.parent, directory=True)
    pin = runtime(commit, version, layout)
    if os.path.lexists(directory):
        raise FileExistsError(directory)
    with TemporaryDirectory(prefix='.archive-config-', dir=directory.parent) as scratch:
        staged = Path(scratch) / BUNDLE
        staged.mkdir(mode=0o700)
        entries = {}
        for key, source in (("writer", writer), ("opt_in", opt_in), ("system_job", system_job)):
            if not source.is_absolute() or source != source.resolve():
                raise ValueError("Use canonical installed configuration paths")
            try:
                metadata = fingerprint(source)
            except FileNotFoundError:
                if key != "opt_in":
                    raise
                metadata = None
            if metadata:
                target = staged / FILES[key]
                shutil.copyfile(source, target)
                if target.stat().st_gid != metadata["gid"]:
                    os.chown(target, -1, metadata["gid"])
                target.chmod(metadata["mode"])
            entries[key] = {"installed_path": str(source), "file": metadata}
        evidence = {"format": version, "runtime": pin, "writer_at_boot": writer_at_boot, "files": entries}
        archive.atomic_json(staged / RECORD, evidence)
        verify(staged)
        os.rename(staged, directory)
        archive.sync_directory(directory.parent)
        return evidence


def verify(directory):
    archive.private(directory, directory=True)
    if archive.private(directory / RECORD).st_size > 16 * 1024:
        raise ValueError("Oversized archive installation record")
    evidence = json.loads((directory / RECORD).read_text())
    if (type(evidence["format"]) is not int
            or evidence["runtime"] != runtime(evidence["runtime"]["commit"], evidence["format"],
                                             evidence["runtime"].get("layout"))
            or type(evidence["writer_at_boot"]) is not bool or set(evidence["files"]) != set(FILES)):
        raise ValueError("Archive installation record is incompatible with this runtime")
    expected = {RECORD}
    for key, name in FILES.items():
        entry = evidence["files"][key]
        installed = Path(entry["installed_path"])
        if not installed.is_absolute() or ".." in installed.parts:
            raise ValueError("Invalid installed configuration destination")
        if key == "opt_in" and entry["file"] is None:
            continue
        expected.add(name)
        if fingerprint(directory / name) != entry["file"]:
            raise ValueError("Recovered archive configuration contents or ownership differ")
    if {path.name for path in directory.iterdir()} != expected:
        raise ValueError("Unexpected archive configuration contents")
    working_directory = "WorkingDirectory=" + evidence["runtime"]["path"]
    unit = (directory / FILES["writer"]).read_text().splitlines()
    if [line for line in unit if line.startswith("WorkingDirectory=")] != [working_directory]:
        raise ValueError("Writer unit and backup runtime are pinned to different paths")
    if evidence["format"] == archive.EXPANDED_VERSION:
        commit = evidence["runtime"]["commit"]
        command = [line for line in unit if line.startswith("ExecStart=")]
        if len(command) != 1 or not command[0].endswith(f" --schema 2 --runtime-commit {commit}"):
            raise ValueError("Writer command and System backup use different runtime contracts")
        database = command[0].rsplit(" --schema 2", 1)[0].rsplit(" ", 1)[-1]
        if (Path(database).name == archive_segments.CATALOG) != bool(evidence["runtime"].get("layout")):
            raise ValueError("Writer command and System backup use different runtime contracts")
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    stage = commands.add_parser("record")
    stage.add_argument("directory", type=Path)
    stage.add_argument("--commit", required=True)
    stage.add_argument("--writer", required=True, type=Path)
    stage.add_argument("--opt-in", required=True, type=Path)
    stage.add_argument("--system-job", required=True, type=Path)
    stage.add_argument("--writer-at-boot", action="store_true")
    stage.add_argument("--schema", type=int, choices=archive.READ_VERSIONS, default=archive.VERSION)
    stage.add_argument("--layout", choices=(archive_segments.LAYOUT,))
    commands.add_parser("verify").add_argument("directory", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.action == "record":
            record(args.directory, args.commit, args.writer, args.opt_in, args.system_job, args.writer_at_boot, version=args.schema, layout=args.layout)
        else:
            print(store.encode(verify(args.directory)))
    except (OSError, ValueError, KeyError, TypeError):
        parser.exit(1, "Archive installation record failed; check pin, paths, contents and permissions\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
