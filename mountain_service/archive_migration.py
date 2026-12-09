"""Semantic audit and copy-only archive migration primitives."""

import hashlib
import heapq
import os
import shutil
import time
from contextlib import ExitStack
from itertools import zip_longest

from . import archive, archive_backup, archive_format, archive_segments, store

AUDIT_TIMEOUT = 600
ORDERED_TABLES = ("SELECT uuid FROM archive_identity ORDER BY uuid",
                  "SELECT hash, payload FROM revision ORDER BY hash",
                  "SELECT * FROM sighting ORDER BY id")


def check_detached(path, owner=None):
    archive.check_files(path, owner)
    store.require_no_sidecars(path)
    with path.open("rb") as raw:
        if raw.read(20) != b"SQLite format 3\x00" + b"\x10\x00\x01\x01":
            raise ValueError("Recovery inspection requires a detached standalone 4 KiB-page archive")


def audit_rows(db, version, deadline):
    active = None
    previous_window = None
    # Sort narrow sighting keys first, and decode repeated revisions once.
    for identifier, key, retrieved, ingested, gap, digest in db.execute(
            "SELECT id, source, retrieved_us, ingested_us, gap_before_seconds, revision_hash "
            "FROM sighting ORDER BY revision_hash, retrieved_us, id"):
        archive_backup.remaining(deadline)
        archive_format.utc(retrieved)
        if digest != active:
            payload = db.execute("SELECT payload FROM revision WHERE hash = ?", (digest,)).fetchone()[0]
            revision = archive.decode_revision(digest, payload, version)
            storage_digest = hashlib.sha256(payload).hexdigest()
            active = digest
            previous_window = None
        contract = revision["contract"]
        if (revision.get("source") != key or type(ingested) is not int or ingested <= 0
                or gap is not None and (type(gap) is not int or gap < 2 * archive.SOURCES[key].interval)):
            raise ValueError("Invalid archive sighting")
        hour = retrieved // 3_600_000_000
        if hour != previous_window:
            archive_format.validate_revision(key, retrieved, revision, legacy=contract == archive.HANDOFF_CONTRACT)
            previous_window = hour
        row = (store.encode([identifier, key, retrieved, ingested, gap, digest, storage_digest])
               + "\n").encode()
        yield (digest, retrieved, identifier), row, key, contract
    if db.execute("SELECT count(*) FROM revision").fetchone()[0] != db.execute(
            "SELECT count(DISTINCT revision_hash) FROM sighting").fetchone()[0]:
        raise ValueError("Archive contains an unreferenced revision")


def segment_rows(path, catalog, stack, owner, deadline):
    files = archive_segments.check_hashes(path, catalog, deadline, owner=owner)
    entries = [*catalog["sealed"], catalog["active"]]
    sources = {}
    streams = []
    last_id = 0
    for file, entry in zip(files, entries):
        check_detached(file, owner)
        db = stack.enter_context(archive.connect(file))
        db.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
        db.execute("BEGIN")
        archive_segments.check_sealed(db, catalog["archive_uuid"], full=True)
        observed = archive_segments.coverage(db)
        archive_segments.summary(sources, observed["sources"])
        if observed["first_id"] is not None:
            if observed["first_id"] <= last_id:
                raise ValueError("Segment sighting IDs overlap")
            last_id = observed["last_id"]
        if "sha256" in entry and any(entry[key] != value for key, value in
                                     {**observed, "last_id": last_id}.items()):
            raise ValueError("Sealed segment coverage differs from catalog")
        streams.append(audit_rows(db, archive.EXPANDED_VERSION, deadline))
    return heapq.merge(*streams), sources, last_id


def audit(path, *, owner=None, timeout=AUDIT_TIMEOUT, prefix_id=None, expanded_since_us=None):
    """Verify every revision and sighting in a detached archive or restored catalog."""
    deadline = time.monotonic() + timeout
    with ExitStack() as stack:
        if path.name == archive_segments.CATALOG:
            catalog = archive_segments.load(path, owner=owner)
            version, identifier = catalog["schema_version"], catalog["archive_uuid"]
            rows, sources, last_id = segment_rows(path, catalog, stack, owner, deadline)
        else:
            check_detached(path, owner)
            db = stack.enter_context(archive.connect(path))
            db.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
            db.execute("BEGIN")
            version = archive.schema_version(db)
            identifier = archive.validate(db, full=True, versions=archive.READ_VERSIONS)
            rows, sources = audit_rows(db, version, deadline), archive.watermarks(db)
            last_id = db.execute("SELECT coalesce(max(id), 0) FROM sighting").fetchone()[0]
        counts = {}
        history, prefix = hashlib.sha256(), hashlib.sha256()
        expanded_sources = set()
        for (_, retrieved, sighting_id), row, key, contract in rows:
            counts[str(contract)] = counts.get(str(contract), 0) + 1
            history.update(row)
            if prefix_id is not None and sighting_id <= prefix_id:
                prefix.update(row)
            if expanded_since_us is not None and retrieved >= expanded_since_us and contract != archive.HANDOFF_CONTRACT:
                expanded_sources.add(key)
    result = {"archive_uuid": identifier, "schema_version": version, "contracts": counts,
              "history_sha256": history.hexdigest(), "sources": sources, "last_sighting_id": last_id}
    if prefix_id is not None:
        result["prefix_sha256"] = prefix.hexdigest()
    if expanded_since_us is not None:
        result["expanded_sources"] = sorted(expanded_sources)
    return result


def parity(source, target, deadline):
    with archive.connect(source) as before, archive.connect(target) as after:
        for query in ORDERED_TABLES:
            for left, right in zip_longest(before.execute(query), after.execute(query)):
                archive_backup.remaining(deadline)
                if left != right:
                    raise ValueError("Stamped copy differs from the original archive rows")


def prepare(source, directory, *, prefix_id=None):
    """Keep a sealed final v1 checkpoint and version-stamp a separate copy."""
    limit = time.monotonic() + AUDIT_TIMEOUT * 3
    archive.check_files(source)
    archive.private(directory, directory=True)
    if list(directory.iterdir()) or shutil.disk_usage(directory).free < 2 * archive.size(source) + archive.FREE_FLOOR:
        raise ValueError("Use a fresh private migration stage with headroom for both copies")
    store.require_no_sidecars(source)
    # The caller holds the stable writer lock. Leave the original readable
    # without WAL sidecars so a new read-only query cannot race publication.
    with archive.connect(source, write=True) as db:
        archive.validate(db)
        if db.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
            raise ValueError("Quiesced v1 archive could not leave WAL mode")
    store.require_no_sidecars(source)
    manifest = archive_backup.snapshot(source, directory)
    before = directory / archive_backup.DATABASE
    after = directory / "expanded.sqlite"
    historical = audit(before, prefix_id=prefix_id)
    shutil.copyfile(before, after)
    after.chmod(0o600)
    with archive.connect(after, write=True) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(f"PRAGMA user_version={archive.EXPANDED_VERSION}")
    parity(source, before, limit)
    parity(before, after, limit)
    observed = audit(after, prefix_id=prefix_id)
    if observed != {**historical, "schema_version": archive.EXPANDED_VERSION}:
        raise ValueError("Semantic audit of original and stamped archive differs")
    for key, counts in historical["sources"].items():
        for cutoff in (counts["first_retrieved_us"]-1, counts["first_retrieved_us"], counts["last_retrieved_us"]):
            if archive.as_of(before, key, cutoff) != archive.as_of(after, key, cutoff):
                raise ValueError("Stamped archive changes historical as-of replay")
    with after.open("rb") as output:
        os.fsync(output.fileno())
    result = {"final_v1_manifest": manifest, "audit": observed,
              "candidate_sha256": archive_backup.checksum(after, limit)}
    archive.atomic_json(directory / "transition.json", result)
    return result


def prepare_monthly(source, directory, *, prefix_id=None, clock=time.time_ns):
    """Preserve the installed archive as one sealed legacy segment and open a monthly successor."""
    result = prepare(source, directory, prefix_id=prefix_id)
    monthly = directory / archive_segments.LAYOUT
    monthly.mkdir(mode=0o700)
    sealed = monthly / archive_segments.name(0)
    os.rename(directory / "expanded.sqlite", sealed)
    now = clock() // 1000
    identifier = result["audit"]["archive_uuid"]
    with archive.connect(sealed) as db:
        observed = archive_segments.evidence(sealed, db, time.monotonic() + AUDIT_TIMEOUT)
    opened = min(now, observed["first_ingested_us"] or now)
    entry = {**archive_segments.active_entry(0, opened, 0), **observed, "legacy": True,
             "sealed_us": now, "last_id": observed["last_id"] or 0}
    active = archive_segments.active_entry(1, now, entry["last_id"])
    archive_segments.create_empty(monthly / active["name"], identifier)
    catalog = monthly / archive_segments.CATALOG
    archive_segments.write_catalog(catalog, {"version": archive_segments.VERSION,
                                             "schema_version": archive.EXPANDED_VERSION,
                                             "archive_uuid": identifier, "sealed": [entry], "active": active})
    if audit(catalog, prefix_id=prefix_id) != result["audit"]:
        raise ValueError("Monthly migration changed the historical audit")
    archive.sync_directory(directory)
    result["candidate_catalog_sha256"] = archive_backup.checksum(catalog, time.monotonic() + 30)
    archive.atomic_json(directory / "transition.json", result)
    return result
