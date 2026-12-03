"""Online SQLite snapshot and manifest for selective System recovery."""

import hashlib
import json
import os
import shutil
import sqlite3
import time
from contextlib import closing

from . import archive, store

DATABASE = "forecast-archive.sqlite"
MANIFEST = "forecast-archive.json"
ARTIFACTS = (DATABASE, MANIFEST)
COPY_TIMEOUT = 60


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as data:
        for block in iter(lambda: data.read(1024**2), b""):
            digest.update(block)
    return digest.hexdigest()


def contents(db, deadline):
    db.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
    return {"archive_uuid": archive.validate(db, full=True), "application_id": archive.APP_ID,
            "schema_version": archive.VERSION, "source_watermarks": archive.watermarks(db)}


def snapshot(source, directory, timeout=COPY_TIMEOUT):
    archive.check_files(source)
    archive.private(directory, directory=True)
    if shutil.disk_usage(directory).free < archive.size(source) + archive.FREE_FLOOR:
        raise ValueError("Insufficient space for the archive backup")
    deadline = time.monotonic() + timeout

    def progress(status, remaining, total):
        if time.monotonic() >= deadline:
            raise TimeoutError("Archive online backup exceeded its deadline")

    path = directory / DATABASE
    path.touch(mode=0o600, exist_ok=False)
    with archive.connect(source) as src, closing(sqlite3.connect(path, timeout=0.25)) as dst:
        archive.validate(src)
        src.backup(dst, pages=128, progress=progress, sleep=0.025)
        captured_at = store.iso(time.time())
        if dst.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
            raise ValueError("Could not seal the archive snapshot")
        manifest = contents(dst, deadline)
    store.require_no_sidecars(path)
    archive.private(path)
    with path.open("rb") as file:
        os.fsync(file.fileno())
    manifest.update({"captured_at": captured_at, "sha256": checksum(path)})
    archive.atomic_json(directory / MANIFEST, manifest)
    return manifest


def verify(directory, *, owner=None, directory_owner=None, expected=None, timeout=COPY_TIMEOUT):
    path = directory / DATABASE
    file = directory / MANIFEST
    archive.private(directory, directory=True, owner=directory_owner)
    archive.private(path, owner=owner)
    if archive.private(file, owner=owner).st_size > 16 * 1024:
        raise ValueError("Oversized forecast archive manifest")
    store.require_no_sidecars(path)
    manifest = json.loads(file.read_text())
    if not isinstance(manifest, dict) or (expected is not None and manifest != expected):
        raise ValueError("Unexpected forecast archive manifest")
    captured = store.utc(manifest["captured_at"])
    if captured.utcoffset().total_seconds() != 0 or checksum(path) != manifest["sha256"]:
        raise ValueError("Forecast archive checksum or capture timestamp mismatch")
    with archive.connect(path) as db:
        if db.execute("PRAGMA journal_mode").fetchone()[0] != "delete":
            raise ValueError("Expected a standalone archive snapshot")
        metadata = contents(db, time.monotonic() + timeout)
    if any(manifest.get(key) != value for key, value in metadata.items()):
        raise ValueError("Forecast archive manifest identity or watermarks mismatch")
    return manifest
