"""Version-gated copy of the archive protocol for synthetic qualification."""

import hashlib
import shutil
import sqlite3
import time
import uuid
import zlib
from contextlib import closing

from mountain_service import archive
from . import format

VERSION = 2


def identity(db, *, full=False):
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version == archive.VERSION:
        return version, archive.validate(db, full=full)
    expected = {sql.strip() for sql in archive.SCHEMA.split(";") if sql.strip()}
    if (version != VERSION or db.execute("PRAGMA application_id").fetchone()[0] != archive.APP_ID
            or db.execute("PRAGMA page_size").fetchone()[0] != archive.PAGE_SIZE
            or {row[0] for row in db.execute("SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL")}
            != expected):
        raise ValueError("Unknown archive schema")
    rows = db.execute("SELECT uuid FROM archive_identity LIMIT 2").fetchall()
    if len(rows) != 1 or str(uuid.UUID(rows[0][0])) != rows[0][0]:
        raise ValueError("Invalid archive identity")
    if full and (db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
                 or db.execute("PRAGMA foreign_key_check").fetchone() is not None):
        raise ValueError("Archive integrity check failed")
    return version, rows[0][0]


def experimental_copy(checkpoint, destination):
    """Copy a verified, standalone synthetic v1 checkpoint and stamp only the copy."""
    archive.check_files(checkpoint)
    archive.private(destination.parent, directory=True)
    with archive.connect(checkpoint) as source:
        archive.validate(source, full=True)
        if source.execute("PRAGMA journal_mode").fetchone()[0] != "delete":
            raise ValueError("Expected a standalone checkpoint")
        destination.touch(mode=0o600, exist_ok=False)
        with closing(sqlite3.connect(destination)) as target:
            source.backup(target)
            with target:
                target.execute("BEGIN IMMEDIATE")
                target.execute(f"PRAGMA user_version={VERSION}")
            identity(target, full=True)


def open_writer(db):
    if identity(db)[0] != VERSION:
        raise ValueError("Writer requires a verified expansion copy")
    if db.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
        raise ValueError("Expected WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA wal_autocheckpoint=0")
    db.execute("PRAGMA cache_size=-512")


def record(db, path, message, *, budget=archive.BUDGET, free_floor=archive.FREE_FLOOR,
           clock=time.time_ns):
    # The boot check also validates the exact DDL. Recheck the gate for each write.
    if db.execute("PRAGMA user_version").fetchone()[0] != VERSION:
        raise ValueError("Schema gate changed")
    try:
        capture = format.unpack(message)
        canonical = format.canonical(capture["revision"])
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError, RecursionError,
            zlib.error) as exc:
        raise archive.InvalidEnvelope("Invalid expansion envelope") from exc
    digest = hashlib.sha256(canonical).hexdigest()
    compressed = zlib.compress(canonical, 1)
    key, retrieved = capture["source"], capture["retrieved_us"]

    if shutil.disk_usage(path.parent).free < free_floor + archive.WAL_RESERVE:
        raise archive.Paused("low_disk")
    if archive.wal_size(path) >= archive.WAL_RESERVE or archive.size(path) + archive.WAL_RESERVE > budget:
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if archive.size(path) + archive.WAL_RESERVE > budget:
            raise archive.Paused("capacity")
    max_pages = (budget - archive.WAL_RESERVE) // archive.PAGE_SIZE
    if db.execute(f"PRAGMA max_page_count={max_pages}").fetchone()[0] > max_pages:
        raise archive.Paused("capacity")
    with db:
        db.execute("BEGIN IMMEDIATE")
        previous = db.execute("SELECT MAX(retrieved_us) FROM sighting WHERE source = ?",
                              (key,)).fetchone()[0]
        delta = (retrieved - previous) // 1_000_000 if previous is not None else 0
        gap = delta if delta >= 2 * format.MODELS[key].interval else None
        db.execute("INSERT OR IGNORE INTO revision VALUES (?, ?)", (digest, compressed))
        ingested = clock() // 1000
        db.execute("INSERT INTO sighting(source,retrieved_us,ingested_us,revision_hash,gap_before_seconds)"
                   " VALUES (?,?,?,?,?)", (key, retrieved, ingested, digest, gap))
    return key, retrieved, ingested, gap


def decoded(key, retrieved, ingested, digest, payload, version):
    raw = format.decode_zlib(payload)
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Forecast revision checksum mismatch")
    revision = format.parse(raw)
    legacy = revision.get("contract") == 1
    if version == archive.VERSION and not legacy:
        raise ValueError("Expanded revision in legacy archive")
    format.validate_revision(key, retrieved, revision, legacy=legacy)
    if type(ingested) is not int or ingested <= 0:
        raise ValueError("Invalid ingestion timestamp")
    return {"retrieved_us": retrieved, "ingested_us": ingested, "revision_sha256": digest,
            "revision": revision}


SELECT = """
SELECT s.source, s.retrieved_us, s.ingested_us, r.hash, r.payload
FROM sighting s JOIN revision r ON r.hash = s.revision_hash
"""


def as_of(path, key, cutoff_us):
    archive.check_files(path)
    with archive.connect(path) as db, db:
        db.execute("BEGIN")
        version, _ = identity(db)
        row = db.execute(SELECT + " WHERE s.source = ? AND s.retrieved_us <= ?"
                         " ORDER BY s.retrieved_us DESC, s.id DESC LIMIT 1",
                         (key, cutoff_us)).fetchone()
        return decoded(*row, version) if row is not None else None


def audit(path):
    """Stream every sighting for explicit offline recovery qualification."""
    archive.check_files(path)
    with archive.connect(path) as db, db:
        db.execute("BEGIN")
        version, _ = identity(db, full=True)
        counts = {}
        for row in db.execute(SELECT):
            contract = decoded(*row, version)["revision"]["contract"]
            counts[contract] = counts.get(contract, 0) + 1
        return counts
