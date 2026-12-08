"""Fail-closed compatibility and offline recovery checks for the proposed transition."""

import json
import os
import re
import shutil
import sqlite3
import time
from contextlib import closing
from itertools import zip_longest

from mountain_service import archive, archive_backup, store
from . import database, format

SHA = re.compile(r"[0-9a-f]{40}")


def gate(*, writer_pin, backup_pin, writer_schema, backup_schema, accepted_contracts,
         installed_version, verified_version, collector_contract, verified_uuid, archive_uuid,
         verified_pin, expansion_approved=False):
    """Model the checks required before any normal or expanded sender is enabled."""
    if not SHA.fullmatch(writer_pin) or writer_pin != backup_pin or writer_pin != verified_pin:
        raise ValueError("Writer and System callout require one exact verified pin")
    if (not archive_uuid or verified_uuid != archive_uuid
            or installed_version != verified_version):
        raise ValueError("Restore evidence does not match the current archive milestone")
    if (installed_version not in (archive.VERSION, database.VERSION)
            or writer_schema != installed_version or backup_schema != installed_version):
        raise ValueError("Writer or backup cannot use this archive version")
    if archive.HANDOFF_CONTRACT not in accepted_contracts or collector_contract not in accepted_contracts:
        raise ValueError("Writer does not support the active collector and legacy rollback")
    if collector_contract == archive.HANDOFF_CONTRACT:
        return
    if (collector_contract != format.CONTRACT or installed_version != database.VERSION
            or not expansion_approved):
        raise ValueError("Collector cannot enable expanded handoff")


def metadata(db, deadline):
    db.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
    version, identifier = database.identity(db, full=True)
    if version != database.VERSION:
        raise ValueError("Expected expansion archive")
    return {"archive_uuid": identifier, "application_id": archive.APP_ID, "schema_version": version,
            "source_watermarks": archive.watermarks(db)}


def snapshot(source, directory, pin, timeout=archive_backup.COPY_TIMEOUT):
    """Exercise the existing online-copy and manifest protocol with a v2 schema gate."""
    if not SHA.fullmatch(pin):
        raise ValueError("Missing exact compatible runtime")
    deadline = time.monotonic() + timeout
    archive.check_files(source)
    archive.private(directory, directory=True)
    if shutil.disk_usage(directory).free < archive.size(source) + archive.FREE_FLOOR:
        raise ValueError("Insufficient snapshot space")
    path = directory / archive_backup.DATABASE
    if os.path.lexists(directory / archive_backup.MANIFEST):
        raise ValueError("Use a fresh stage")
    store.require_no_sidecars(path)
    path.touch(mode=0o600, exist_ok=False)
    with archive.connect(source) as src, closing(sqlite3.connect(path, timeout=0.25)) as dst:
        if database.identity(src)[0] != database.VERSION:
            raise ValueError("Snapshot requires expanded archive")
        src.backup(dst, pages=128, progress=lambda *_: archive_backup.remaining(deadline), sleep=0.025)
        if dst.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
            raise ValueError("Could not seal snapshot")
        manifest = metadata(dst, deadline)
    store.require_no_sidecars(path)
    archive.private(path)
    with path.open("rb") as output:
        os.fsync(output.fileno())
    manifest.update(captured_at=store.iso(time.time()), sha256=archive_backup.checksum(path, deadline),
                    runtime_commit=pin)
    archive.atomic_json(directory / archive_backup.MANIFEST, manifest)
    return manifest


def verify(directory, *, pin, verified_pin, expected, owner=None, group=None,
           timeout=archive_backup.COPY_TIMEOUT):
    """Compare against external exact receipt evidence, then validate the restored copy."""
    archive.private(directory, directory=True, owner=owner, group=group)
    path = directory / archive_backup.DATABASE
    manifest_file = directory / archive_backup.MANIFEST
    archive.private(path, owner=owner, group=group)
    if archive.private(manifest_file, owner=owner, group=group).st_size > 16 * 1024:
        raise ValueError("Oversized archive manifest")
    store.require_no_sidecars(path)
    manifest = json.loads(manifest_file.read_text())
    if (not SHA.fullmatch(pin) or pin != verified_pin or manifest != expected
            or not isinstance(manifest, dict)):
        raise ValueError("Archive receipt or runtime mismatch")
    if manifest.get("schema_version") == archive.VERSION:
        # The v1 external installation record attests its pin. The v1 manifest has no pin field.
        return archive_backup.verify(directory, owner=owner, group=group, expected=expected,
                                     timeout=timeout)
    deadline = time.monotonic() + timeout
    if (manifest.get("runtime_commit") != pin or store.utc(manifest["captured_at"]).utcoffset().total_seconds()
            or archive_backup.checksum(path, deadline) != manifest["sha256"]):
        raise ValueError("Archive checksum, timestamp or runtime mismatch")
    with archive.connect(path) as db:
        if db.execute("PRAGMA journal_mode").fetchone()[0] != "delete":
            raise ValueError("Expected a standalone snapshot")
        observed = metadata(db, deadline)
    if any(manifest.get(key) != value for key, value in observed.items()):
        raise ValueError("Unexpected identity or watermarks")
    return manifest


def verified_copy(directory, destination, *, pin, verified_pin, expected):
    """Apply the only format transition to an isolated copy of a verified v1 bundle."""
    manifest = verify(directory, pin=pin, verified_pin=verified_pin, expected=expected)
    if manifest["schema_version"] != archive.VERSION:
        raise ValueError("Only v1 checkpoints can be stamped")
    source = directory / archive_backup.DATABASE
    counts = database.audit(source)
    database.experimental_copy(source, destination)
    with archive.connect(destination) as db:
        if (database.identity(db, full=True) != (database.VERSION, manifest["archive_uuid"])
                or archive.watermarks(db) != manifest["source_watermarks"]):
            raise ValueError("Stamped copy identity or watermarks differ")
    if database.audit(destination) != counts:
        raise ValueError("Stamped copy coverage differs")
    with archive.connect(source) as before, archive.connect(destination) as after:
        for query in (
                "SELECT * FROM archive_identity ORDER BY uuid",
                "SELECT * FROM revision ORDER BY hash",
                "SELECT * FROM sighting ORDER BY id"):
            if any(a != b for a, b in zip_longest(before.execute(query), after.execute(query))):
                raise ValueError("Stamped copy changed original rows")
