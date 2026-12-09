"""Private prospective forecast history and its read-only replay interface."""

import hashlib
import json
import os
import shutil
import sqlite3
import stat
import time
import uuid
import zlib
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from . import store
from .sources import ARCHIVE_FORECASTS, FREEZING

APP_ID = 0x574D4641  # WMFA
VERSION = 1
HANDOFF_CONTRACT = 1  # Historical sender used with both writer pins.
EXPANDED_VERSION = 2
READ_VERSIONS = (VERSION, EXPANDED_VERSION)
BUDGET = 512 * 1024**2
FREE_FLOOR = 256 * 1024**2
WAL_RESERVE = 1024**2   # Headroom for a single bounded transaction.
PAGE_SIZE = 4096
MAX_ENVELOPE = 64 * 1024
POINT_SOURCES = {source.key: source for source in ARCHIVE_FORECASTS}
SOURCES = {**POINT_SOURCES, FREEZING.key: FREEZING}
SCHEMA = """
CREATE TABLE archive_identity (uuid TEXT PRIMARY KEY NOT NULL);
CREATE TABLE revision (
    hash TEXT PRIMARY KEY NOT NULL, payload BLOB NOT NULL
) WITHOUT ROWID;
CREATE TABLE sighting (
    id INTEGER PRIMARY KEY, source TEXT NOT NULL, retrieved_us INTEGER NOT NULL,
    ingested_us INTEGER NOT NULL, revision_hash TEXT NOT NULL REFERENCES revision(hash),
    gap_before_seconds INTEGER
);
CREATE INDEX sighting_replay ON sighting(source, retrieved_us DESC, id DESC);
"""


class InvalidEnvelope(ValueError):
    pass


class Paused(ValueError):
    pass


def private(path, *, directory=False, owner=None, group=None):
    info = path.lstat()
    owner = os.geteuid() if owner is None else owner
    kind, mode = (stat.S_ISDIR, 0o700) if directory else (stat.S_ISREG, 0o600)
    if (not kind(info.st_mode) or stat.S_IMODE(info.st_mode) != mode or info.st_uid != owner
            or (group is not None and info.st_gid != group)
            or (not directory and info.st_nlink != 1)):
        raise ValueError("Expected owner-only archive directory or file")
    return info


def check_files(path, owner=None):
    private(path.parent, directory=True, owner=owner)
    private(path, owner=owner)
    for suffix in ("-wal", "-shm", "-journal"):
        try:
            private(Path(str(path) + suffix), owner=owner)
        except FileNotFoundError:
            pass  # A SQLite connection can close and remove its sidecars.


def sync_directory(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_json(path, value, *, durable=True):
    with TemporaryDirectory(dir=path.parent) as scratch:
        staged = Path(scratch) / "payload"
        with os.fdopen(os.open(staged, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as output:
            output.write(store.encode(value) + "\n")
            if durable:
                output.flush()
                os.fsync(output.fileno())
        os.replace(staged, path)
        if durable:
            sync_directory(path.parent)


def schema_version(db):
    return db.execute("PRAGMA user_version").fetchone()[0]


def validate(db, *, full=False, versions=(VERSION,)):
    if (db.execute("PRAGMA application_id").fetchone()[0] != APP_ID
            or schema_version(db) not in versions
            or db.execute("PRAGMA page_size").fetchone()[0] != PAGE_SIZE):
        raise ValueError("Unexpected forecast archive identity, schema version or page size")
    # Compare SQLite's stored definitions. No automatic schema upgrades or repairs.
    expected = {sql.strip() for sql in SCHEMA.split(";") if sql.strip()}
    actual = {row[0] for row in db.execute("SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL")}
    if actual != expected:
        raise ValueError("Unexpected forecast archive schema")
    identities = db.execute("SELECT uuid FROM archive_identity LIMIT 2").fetchall()
    if len(identities) != 1 or str(uuid.UUID(identities[0][0])) != identities[0][0]:
        raise ValueError("Invalid forecast archive UUID")
    if full and (db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
                 or db.execute("PRAGMA foreign_key_check").fetchone() is not None):
        raise ValueError("Forecast archive integrity check failed")
    return identities[0][0]


@contextmanager
def connect(path, *, write=False, timeout=0.25):
    mode = "rw" if write else "ro"
    with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=" + mode, uri=True,
                                 timeout=timeout)) as db:
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA trusted_schema = OFF")
        yield db


def create(path, version, identifier):
    path.touch(mode=0o600, exist_ok=False)
    with closing(sqlite3.connect(path)) as db:
        db.execute(f"PRAGMA page_size = {PAGE_SIZE}")
        db.executescript(f"BEGIN IMMEDIATE; {SCHEMA} PRAGMA application_id = {APP_ID}; "
                         f"PRAGMA user_version = {version}; COMMIT;")
        with db:
            db.execute("INSERT INTO archive_identity VALUES (?)", (identifier,))


def prepare(path, *, version=VERSION):
    private(path.parent, directory=True)
    if version != VERSION:
        # Expanded writers require a migrated archive. A missing DB is an error.
        check_files(path)
        return
    if not os.path.lexists(path):
        store.require_no_sidecars(path)
        with TemporaryDirectory(dir=path.parent) as scratch:
            staged = Path(scratch) / "initial"
            create(staged, VERSION, str(uuid.uuid4()))
            # Writer owns the stable flock. Publish the committed inode once.
            os.replace(staged, path)
        sync_directory(path.parent)


def bytes_at(file):
    try:
        return file.stat().st_size
    except FileNotFoundError:
        return 0


def wal_size(path):
    return bytes_at(Path(str(path) + "-wal"))


def size(path):
    return bytes_at(path) + wal_size(path)


def configure_writer(db, *, version=VERSION):
    validate(db, versions=(version,))
    if db.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
        raise ValueError("Forecast archive requires WAL mode")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA wal_autocheckpoint=0")
    db.execute("PRAGMA cache_size=-512")


def envelope(source, request, data, retrieved_us):
    return store.encode({
        "source": source.key,
        "retrieved_us": retrieved_us,
        "revision": {
            "contract": HANDOFF_CONTRACT, "path": "live", "provider": source.provider,
            "source": source.key, "provenance": source.metadata(), "request": request,
            "vertical_adjustment": "requested_elevation",
            "valid_intervals": {
                "temperature_2m": [0, 0], "wind_speed_10m": [0, 0], "snowfall": [-3600, 0],
            },
            "forecast": data,
        },
    }).encode()


def require_capacity(db, path, *, budget, free_floor, version):
    if shutil.disk_usage(path.parent).free < free_floor + WAL_RESERVE:
        raise Paused("low_disk")
    if wal_size(path) >= WAL_RESERVE or size(path) + WAL_RESERVE > budget:
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if size(path) + WAL_RESERVE > budget:
            raise Paused("capacity")
        if version == EXPANDED_VERSION and wal_size(path) >= WAL_RESERVE:
            raise Paused("wal_reader_held")
    # SQLite enforces a separate main-file bound. Each transaction writes one
    # bounded payload and two indexes, leaving WAL_RESERVE for dirty pages.
    max_pages = (budget - WAL_RESERVE) // PAGE_SIZE
    if db.execute(f"PRAGMA max_page_count={max_pages}").fetchone()[0] > max_pages:
        raise Paused("capacity")


def record(db, path, message, *, budget=BUDGET, free_floor=FREE_FLOOR, clock=time.time_ns,
           version=VERSION, after_id=0, previous_retrieved=None):
    if schema_version(db) != version:
        raise Paused("incompatible_schema")
    try:
        if version == EXPANDED_VERSION:
            from . import archive_format
            capture = archive_format.unpack(message)
            source = SOURCES[capture["source"]]
        elif version == VERSION:
            if len(message) > MAX_ENVELOPE:
                raise ValueError("Oversized archive envelope")
            capture = json.loads(message)
            source = POINT_SOURCES[capture["source"]]
            retrieved = capture["retrieved_us"]
            if (type(retrieved) is not int or retrieved <= 0
                    or capture["revision"]["source"] != source.key
                    or capture["revision"]["contract"] != HANDOFF_CONTRACT):
                raise ValueError("Invalid capture identity or timestamp")
        else:
            raise ValueError("Unsupported writer version")
        retrieved = capture["retrieved_us"]
        canonical = store.encode(capture["revision"]).encode()
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError, RecursionError, zlib.error) as exc:
        raise InvalidEnvelope("Invalid archive envelope") from exc
    digest = hashlib.sha256(canonical).hexdigest()
    compressed = zlib.compress(canonical, level=1)

    require_capacity(db, path, budget=budget, free_floor=free_floor, version=version)
    with db:
        db.execute("BEGIN IMMEDIATE")
        previous = db.execute("SELECT MAX(retrieved_us) FROM sighting WHERE source = ?", (source.key,)).fetchone()[0]
        prior = (previous_retrieved or {}).get(source.key, {}).get("last_retrieved_us")
        if prior is not None:
            previous = prior if previous is None else max(previous, prior)
        gap = (retrieved - previous) // 1_000_000 if previous is not None else 0
        db.execute("INSERT OR IGNORE INTO revision VALUES (?, ?)", (digest, compressed))
        ingested = clock() // 1000
        gap = gap if gap >= 2 * source.interval else None
        db.execute("INSERT INTO sighting(id,source,retrieved_us,ingested_us,revision_hash,gap_before_seconds)"
                   " VALUES ((SELECT max(?, coalesce(max(id), 0)) + 1 FROM sighting),?,?,?,?,?)",
                   (after_id, source.key, retrieved, ingested, digest, gap))
    return source.key, retrieved, ingested, gap


def advance_watermarks(sources, key, retrieved, written, gap):
    prior = sources.get(key, {})
    sources[key] = {"captures": prior.get("captures", 0) + 1,
                    "first_retrieved_us": min(prior.get("first_retrieved_us", retrieved), retrieved),
                    "last_retrieved_us": max(prior.get("last_retrieved_us", retrieved), retrieved),
                    "last_write_us": max(prior.get("last_write_us", written), written),
                    "cadence_gaps": prior.get("cadence_gaps", 0) + int(gap is not None)}


def watermarks(db):
    return {source: {"captures": count, "first_retrieved_us": first,
                     "last_retrieved_us": last, "last_write_us": written, "cadence_gaps": gaps}
            for source, count, first, last, written, gaps in db.execute("""
                SELECT source, count(*), min(retrieved_us), max(retrieved_us), max(ingested_us),
                       count(gap_before_seconds) FROM sighting GROUP BY source
            """)}


def decode_revision(digest, payload, version):
    from . import archive_format
    try:
        canonical = archive_format.decode_zlib(payload)
        if hashlib.sha256(canonical).hexdigest() != digest:
            raise ValueError("Forecast revision checksum mismatch")
        revision = archive_format.parse(canonical)
        supported = (HANDOFF_CONTRACT,) if version == VERSION else (HANDOFF_CONTRACT, archive_format.CONTRACT)
        if type(revision.get("contract")) is not int or revision["contract"] not in supported:
            raise ValueError("Revision contract is incompatible with the database version")
        return revision
    except (zlib.error, RecursionError) as exc:
        raise ValueError("Invalid forecast revision compression or JSON") from exc


def as_of(path, source, cutoff_us, *, owner=None):
    """Return the response available by cutoff, even if its coverage is partial."""
    from . import archive_segments

    if path.name == archive_segments.CATALOG:
        version = EXPANDED_VERSION
        with archive_segments.Reader(path, owner=owner) as reader:
            row = reader.select(source, cutoff_us)
    else:
        check_files(path, owner)
        with connect(path) as db, db:
            db.execute("BEGIN")
            version = schema_version(db)
            validate(db, versions=READ_VERSIONS)
            row = db.execute("""
                SELECT s.id, s.retrieved_us, s.ingested_us, r.hash, r.payload
                FROM sighting s JOIN revision r ON r.hash = s.revision_hash
                WHERE s.source = ? AND s.retrieved_us <= ?
                ORDER BY s.retrieved_us DESC, s.id DESC LIMIT 1
            """, (source, cutoff_us)).fetchone()
    if row is None:
        return None
    _, retrieved, ingested, digest, payload = row
    revision = decode_revision(digest, payload, version)
    if revision.get("source") != source:
        raise ValueError("Archived source disagrees with sighting")
    if revision["contract"] != HANDOFF_CONTRACT:
        from . import archive_format
        archive_format.validate_revision(source, retrieved, revision, legacy=False)
    return {"retrieved_us": retrieved, "ingested_us": ingested, "revision_sha256": digest,
            "revision": revision}
