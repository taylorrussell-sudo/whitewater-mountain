"""Durable monthly catalog, indexed replay and writer rollover for SQLite schema 2."""

import hashlib
import json
import os
import shutil
import time
import uuid
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from . import archive, archive_backup, archive_format, store

CATALOG = "forecast-archive.catalog.json"
LAYOUT = "monthly"
VERSION = 1
MAX_CATALOG_BYTES = 4 * 1024**2
RUNWAY_DAYS = 90
PLANNING_ANNUAL_BYTES = 235 * 1024**2
RUNWAY_BYTES = PLANNING_ANNUAL_BYTES * RUNWAY_DAYS // 365


def name(number):
    return f"segment-{number:08d}.sqlite"


def month(timestamp_us):
    return archive_format.utc(timestamp_us).strftime("%Y-%m")


def digest(value):
    return hashlib.sha256(store.encode(value).encode()).hexdigest()


def write_catalog(path, catalog):
    record = {"catalog": catalog, "sha256": digest(catalog)}
    if len(store.encode(record).encode()) + 1 > MAX_CATALOG_BYTES:
        raise ValueError("Archive catalog exceeds its supported size")
    archive.atomic_json(path, record)


def load(path, *, owner=None, group=None):
    archive.private(path.parent, directory=True, owner=owner, group=group)
    if archive.private(path, owner=owner, group=group).st_size > MAX_CATALOG_BYTES:
        raise ValueError("Oversized archive catalog")
    record = json.loads(path.read_text())
    catalog = record["catalog"]
    identifier = catalog["archive_uuid"]
    if (set(record) != {"catalog", "sha256"} or record["sha256"] != digest(catalog)
            or catalog["version"] != VERSION or catalog["schema_version"] != archive.EXPANDED_VERSION
            or str(uuid.UUID(identifier)) != identifier):
        raise ValueError("Invalid archive catalog checksum, identity or version")
    last_id = 0
    prior = None
    entries = [*catalog["sealed"], catalog["active"]]
    for number, entry in enumerate(entries):
        active = number == len(entries) - 1
        if (entry["name"] != name(number) or entry["after_id"] != last_id
                or month(entry["opened_us"]) != entry["month"]):
            raise ValueError("Invalid archive segment sequence")
        if prior is not None and (prior["sealed_us"] != entry["opened_us"]
                                  or entry["month"] < prior["month"]
                                  or (entry["month"] == prior["month"] and not prior.get("legacy"))):
            raise ValueError("Invalid archive segment coverage sequence")
        if not active:
            if (entry["last_id"] < last_id or entry["opened_us"] > entry["sealed_us"]
                    or (entry.get("legacy") and number != 0)):
                raise ValueError("Invalid archive sealed segment coverage")
            last_id = entry["last_id"]
        prior = entry
    return catalog


def coverage(db):
    return {
        "sources": archive.watermarks(db),
        "first_id": db.execute("SELECT min(id) FROM sighting").fetchone()[0],
        "last_id": db.execute("SELECT max(id) FROM sighting").fetchone()[0],
        "first_ingested_us": db.execute("SELECT min(ingested_us) FROM sighting").fetchone()[0],
        "last_ingested_us": db.execute("SELECT max(ingested_us) FROM sighting").fetchone()[0],
    }


def summary(target, sources):
    for key, current in sources.items():
        if key in target:
            prior = target[key]
            target[key] = {
                "captures": prior["captures"] + current["captures"],
                "first_retrieved_us": min(prior["first_retrieved_us"], current["first_retrieved_us"]),
                "last_retrieved_us": max(prior["last_retrieved_us"], current["last_retrieved_us"]),
                "last_write_us": max(prior["last_write_us"], current["last_write_us"]),
                "cadence_gaps": prior["cadence_gaps"] + current["cadence_gaps"],
            }
        else:
            target[key] = current.copy()


def validate_ids(db, after_id):
    first, last = db.execute("SELECT min(id), max(id) FROM sighting").fetchone()
    if first is not None and first <= after_id:
        raise ValueError("Segment sighting IDs overlap")
    return last


def inventory(path, catalog, *, owner=None, group=None, active=True):
    """Check required files. The live active DB may have SQLite sidecars."""
    paths = []
    for entry in catalog["sealed"]:
        file = path.parent / entry["name"]
        if archive.private(file, owner=owner, group=group).st_size != entry["bytes"]:
            raise ValueError("Sealed segment size mismatch")
        store.require_no_sidecars(file)
        paths.append(file)
    if active:
        file = path.parent / catalog["active"]["name"]
        archive.check_files(file, owner)
        archive.private(file, owner=owner, group=group)
        paths.append(file)
    return paths


def evidence(path, db, deadline):
    return {"bytes": path.stat().st_size, "sha256": archive_backup.checksum(path, deadline),
            **coverage(db)}


def check_sealed(db, identifier, *, full=False):
    if (db.execute("PRAGMA journal_mode").fetchone()[0] != "delete"
            or archive.validate(db, full=full, versions=(archive.EXPANDED_VERSION,)) != identifier):
        raise ValueError("Segment is not standalone or its UUID differs")


def check_hashes(path, catalog, deadline, *, owner=None, group=None, active=True):
    files = inventory(path, catalog, owner=owner, group=group, active=active)
    for file, entry in zip(files, catalog["sealed"]):
        if archive_backup.checksum(file, deadline) != entry["sha256"]:
            raise ValueError("Sealed segment checksum mismatch")
    return files


def active_entry(number, opened_us, last_id):
    return {"name": name(number), "opened_us": opened_us, "month": month(opened_us), "after_id": last_id}


def create_empty(path, identifier):
    # os.replace is safe only while the single writer/cutover lock is held.
    with TemporaryDirectory(dir=path.parent) as scratch:
        staged = Path(scratch) / "initial"
        archive.create(staged, archive.EXPANDED_VERSION, identifier)
        with staged.open("rb") as raw:
            os.fsync(raw.fileno())
        os.replace(staged, path)
        archive.sync_directory(path.parent)


def standalone(path, identifier, *, empty=False):
    store.require_no_sidecars(path)
    with archive.connect(path) as db:
        check_sealed(db, identifier, full=True)
        if empty and (db.execute("SELECT 1 FROM sighting LIMIT 1").fetchone() is not None
                      or db.execute("SELECT 1 FROM revision LIMIT 1").fetchone() is not None):
            raise ValueError("Unpublished successor contains archive data")


def rollover(path, catalog, now_us, *, free_floor=archive.FREE_FLOOR):
    """Called with the stable writer lock and no writer connection open."""
    old = catalog["active"]
    if month(now_us) <= old["month"]:
        return catalog
    if shutil.disk_usage(path.parent).free < free_floor + archive.WAL_RESERVE:
        raise archive.Paused("rollover_low_disk")
    source = path.parent / old["name"]
    with archive.connect(source, write=True) as db:
        if archive.validate(db, versions=(archive.EXPANDED_VERSION,)) != catalog["archive_uuid"]:
            raise ValueError("Active segment UUID differs")
        busy, _, _ = db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if busy or db.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
            raise archive.Paused("rollover_reader_held")
        check_sealed(db, catalog["archive_uuid"], full=True)
        segment = evidence(source, db, time.monotonic() + archive_backup.COPY_TIMEOUT)
    store.require_no_sidecars(source)
    with source.open("rb") as raw:
        os.fsync(raw.fileno())
    last_id = segment["last_id"] if segment["last_id"] is not None else old["after_id"]
    if segment["first_id"] is not None and segment["first_id"] <= old["after_id"]:
        raise ValueError("Active segment contains overlapping sighting IDs")
    next_active = active_entry(len(catalog["sealed"]) + 1, now_us, last_id)
    successor = path.parent / next_active["name"]
    if os.path.lexists(successor):
        archive.private(successor)
        standalone(successor, catalog["archive_uuid"], empty=True)
    else:
        create_empty(successor, catalog["archive_uuid"])
    # The old active and empty successor are both recoverable before publication.
    # Once the catalog is durable, the old file is never opened for writing again.
    archive.sync_directory(path.parent)
    updated = {**catalog, "active": next_active,
               "sealed": [*catalog["sealed"], {**old, **segment,
                                              "last_id": last_id, "sealed_us": now_us}]}
    write_catalog(path, updated)
    return updated


def read_row(db, source, cutoff_us, *, since_us=None, after_id=0):
    if since_us is None:
        return db.execute("""
            SELECT id, retrieved_us, ingested_us, revision_hash FROM sighting
            WHERE source = ? AND retrieved_us <= ?
            ORDER BY retrieved_us DESC, id DESC LIMIT 1
        """, (source, cutoff_us)).fetchone()
    return db.execute("""
        SELECT id, retrieved_us, ingested_us, revision_hash FROM sighting
        WHERE source = ? AND retrieved_us BETWEEN ? AND ?
            AND ingested_us BETWEEN ? AND ? AND id > ?
        ORDER BY retrieved_us DESC, id DESC LIMIT 1
    """, (source, since_us, cutoff_us, since_us, cutoff_us, after_id)).fetchone()


class Reader:
    """Use catalog retrieval bounds to skip segments. Decode only the winning row."""

    def __init__(self, path, *, owner=None):
        self.path = path
        self.owner = owner

    def __enter__(self):
        self.catalog = load(self.path, owner=self.owner)
        self.files = inventory(self.path, self.catalog, owner=self.owner)
        self.connections = ExitStack()
        self.databases = {}
        return self

    def __exit__(self, *exc):
        return self.connections.__exit__(*exc)

    @property
    def identifier(self):
        return self.catalog["archive_uuid"]

    def db(self, index):
        if index not in self.databases:
            with ExitStack() as stack:
                db = stack.enter_context(archive.connect(self.files[index]))
                db.execute("BEGIN")
                if archive.validate(db, versions=(archive.EXPANDED_VERSION,)) != self.identifier:
                    raise ValueError("Segment archive UUID differs")
                self.databases[index] = db
                self.connections.enter_context(stack.pop_all())
        return self.databases[index]

    def watermarks(self):
        result = {}
        for segment in self.catalog["sealed"]:
            summary(result, segment["sources"])
        summary(result, archive.watermarks(self.db(-1)))
        return result

    def identity(self):
        active = self.catalog["active"]
        last = self.db(-1).execute("SELECT max(id) FROM sighting").fetchone()[0]
        return {"archive_uuid": self.identifier, "schema_version": archive.EXPANDED_VERSION,
                "last_sighting_id": active["after_id"] if last is None else last}

    def select(self, source, cutoff_us, *, since_us=None, after_id=0):
        best = read_row(self.db(-1), source, cutoff_us, since_us=since_us, after_id=after_id)
        index = -1
        candidates = []
        for number, entry in enumerate(self.catalog["sealed"]):
            bounds = entry["sources"].get(source)
            if (bounds is not None and bounds["first_retrieved_us"] <= cutoff_us
                    and (since_us is None or (entry["last_id"] > after_id
                                              and bounds["last_retrieved_us"] >= since_us))):
                candidates.append((min(cutoff_us, bounds["last_retrieved_us"]), entry["last_id"], number))
        for upper, last_id, number in sorted(candidates, reverse=True):
            if best is not None and (upper, last_id) <= (best[1], best[0]):
                break
            row = read_row(self.db(number), source, cutoff_us, since_us=since_us, after_id=after_id)
            if row is not None and (best is None or (row[1], row[0]) > (best[1], best[0])):
                best, index = row, number
        if best is None:
            return None
        match = self.db(index).execute("SELECT payload FROM revision WHERE hash = ?", (best[3],)).fetchone()
        if match is None:
            raise ValueError("Archive sighting references a missing revision")
        return (*best, match[0])


def writer_inventory(path, catalog, *, verify):
    files = (check_hashes(path, catalog, time.monotonic() + 600) if verify else inventory(path, catalog))
    successor = name(len(catalog["sealed"]) + 1)
    expected = {item.name for item in files}
    extra = {file.name for file in path.parent.glob("segment-*.sqlite*") if file.name not in expected}
    active = catalog["active"]["name"]
    extra -= {active + suffix for suffix in ("-wal", "-shm", "-journal")}
    if extra == {successor}:
        file = path.parent / successor
        archive.private(file)
        standalone(file, catalog["archive_uuid"], empty=True)
    elif extra:
        raise ValueError("Unexpected segment files. Preserve the directory and inspect the catalog.")

    return files
