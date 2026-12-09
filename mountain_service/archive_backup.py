"""Online SQLite snapshot and manifest for selective System recovery."""

import hashlib
import json
import os
import re
import shutil
import sqlite3
import time
from contextlib import closing

from . import archive, store

DATABASE = "forecast-archive.sqlite"
MANIFEST = "forecast-archive.json"
ARTIFACTS = (DATABASE, MANIFEST)
COPY_TIMEOUT = 60


def remaining(deadline):
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise TimeoutError("Forecast archive deadline exceeded")
    return seconds


def checksum(path, deadline):
    digest = hashlib.sha256()
    with path.open("rb") as data:
        for block in iter(lambda: data.read(1024**2), b""):
            remaining(deadline)
            digest.update(block)
    return digest.hexdigest()


def contents(db, deadline, version):
    db.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
    return {"archive_uuid": archive.validate(db, full=True, versions=(version,)), "application_id": archive.APP_ID,
            "schema_version": version, "source_watermarks": archive.watermarks(db)}


def format_gate(version, runtime_commit):
    if version == archive.VERSION and runtime_commit is None:
        return {}
    if version == archive.EXPANDED_VERSION and re.fullmatch(r"[0-9a-f]{40}", runtime_commit or ""):
        return {"runtime_commit": runtime_commit}
    raise ValueError("Backup schema requires the matching runtime pin")


def snapshot(source, directory, timeout=COPY_TIMEOUT, *, version=archive.VERSION, runtime_commit=None):
    deadline = time.monotonic() + timeout
    pin = format_gate(version, runtime_commit)
    archive.check_files(source)
    archive.private(directory, directory=True)
    if shutil.disk_usage(directory).free < archive.size(source) + archive.FREE_FLOOR:
        raise ValueError("Insufficient space for the archive backup")

    def progress(status, remaining_pages, total):
        remaining(deadline)

    path = directory / DATABASE
    path.touch(mode=0o600, exist_ok=False)
    with archive.connect(source) as src, closing(sqlite3.connect(path, timeout=0.25)) as dst:
        archive.validate(src, versions=(version,))
        src.backup(dst, pages=128, progress=progress, sleep=0.025)
        captured_at = store.iso(time.time())
        if dst.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
            raise ValueError("Could not seal the archive snapshot")
        manifest = contents(dst, deadline, version)
        manifest.update(pin)
    store.require_no_sidecars(path)
    archive.private(path)
    with path.open("rb") as file:
        os.fsync(file.fileno())
    manifest.update({"captured_at": captured_at, "sha256": checksum(path, deadline)})
    archive.atomic_json(directory / MANIFEST, manifest)
    return manifest


def verify(directory, *, owner=None, group=None, expected=None, timeout=COPY_TIMEOUT,
           version=archive.VERSION, runtime_commit=None):
    deadline = time.monotonic() + timeout
    pin = format_gate(version, runtime_commit)
    path = directory / DATABASE
    file = directory / MANIFEST
    archive.private(directory, directory=True, owner=owner, group=group)
    archive.private(path, owner=owner, group=group)
    if archive.private(file, owner=owner, group=group).st_size > 16 * 1024:
        raise ValueError("Oversized forecast archive manifest")
    store.require_no_sidecars(path)
    manifest = json.loads(file.read_text())
    if not isinstance(manifest, dict) or (expected is not None and manifest != expected):
        raise ValueError("Unexpected forecast archive manifest")
    captured = store.utc(manifest["captured_at"])
    if captured.utcoffset().total_seconds() != 0 or checksum(path, deadline) != manifest["sha256"]:
        raise ValueError("Forecast archive checksum or capture timestamp mismatch")
    with archive.connect(path) as db:
        if db.execute("PRAGMA journal_mode").fetchone()[0] != "delete":
            raise ValueError("Expected a standalone archive snapshot")
        metadata = {**contents(db, deadline, version), **pin}
    if {key: value for key, value in manifest.items() if key not in ("captured_at", "sha256")} != metadata:
        raise ValueError("Forecast archive manifest identity or watermarks mismatch")
    return manifest
