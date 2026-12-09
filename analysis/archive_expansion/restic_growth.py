"""Compare complete synthetic history in disposable, encrypted local repositories."""

import argparse
import gzip
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import time
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from mountain_service import archive, archive_backup, archive_format, archive_migration, store
from . import fixtures

PIN = fixtures.PIN_V2
START = date(2025, 12, 25)
FINISH = date(2027, 1, 4)
WINDOWS = (date(2026, 1, 1), date(2026, 2, 1), date(2026, 4, 1),
           date(2026, 7, 1), date(2026, 10, 1), date(2027, 1, 1))


def bytes_under(path):
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def restic(executable, root):
    password = root / "password"
    password.write_bytes(os.urandom(32).hex().encode())
    password.chmod(0o600)
    repository = root / "encrypted"
    command = [str(executable), "--no-cache", "--repo", str(repository), "--password-file", str(password)]

    def run(*args):
        return subprocess.check_output([*command, *map(str, args)], timeout=240,
                                       env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GOMAXPROCS": "2"})

    run("init", "--repository-version", "2")
    return repository, run


def generated(day, stress=False):
    seconds = (day - date(1970, 1, 1)).days * 86400
    events = []
    for key, model in archive.SOURCES.items():
        for hour in range(0, 86400, model.interval):
            retrieved = seconds + hour
            stamp = retrieved * 1_000_000
            now = archive_format.utc(stamp)
            payload = fixtures.response(key, retrieved, retrieved, stress=stress)
            packet = archive_format.packet(key, archive_format.request_for(key, now), payload, stamp)
            legacy = None
            if key in archive.POINT_SOURCES:
                legacy = archive.envelope(model, model.url(now), model.normalize(payload, now), stamp)
            events.append((stamp, key, packet, legacy))
    return sorted(events)


def initialize(database, version, identifier=None):
    archive.prepare(database)
    with archive.connect(database, write=True) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(f"PRAGMA user_version={version}")
        if identifier is not None:
            db.execute("UPDATE archive_identity SET uuid = ?", (identifier,))


def interval(day, duration):
    if duration == "continuous":
        return "complete"
    months = {"month": 1, "quarter": 3, "year": 12}[duration]
    return f"{day.year}-{(day.month-1)//months*months+1:02}"


def capture_rows(db, path, events, version):
    for stamp, _, packet, legacy in events:
        if version == archive.VERSION and legacy is None:
            continue
        archive.record(db, path, legacy if version == archive.VERSION else packet, version=version,
                       clock=lambda: stamp * 1000 + 1000)


def snapshot(path, target):
    with archive.connect(path) as source, closing(sqlite3.connect(target)) as copy:
        source.backup(copy)
        if copy.execute("PRAGMA journal_mode=DELETE").fetchone()[0] != "delete":
            raise ValueError("Could not seal the online backup")
    target.chmod(0o600)


def seal(source, target, encoding):
    if encoding != "gzip":
        os.replace(source, target)
        return
    with source.open("rb") as data, target.open("xb") as output:
        with gzip.GzipFile(filename="", mode="wb", fileobj=output, compresslevel=6, mtime=0) as zipped:
            shutil.copyfileobj(data, zipped)
    source.unlink()


def restored_files(path):
    for item in sorted(path.iterdir()):
        if item.suffix == ".gz":
            database = item.with_suffix("")
            with gzip.open(item, "rb") as data, database.open("xb") as decoded:
                shutil.copyfileobj(data, decoded)
            database.chmod(0o600)
            yield database
        else:
            yield item


def replay(paths, queries, *, segmented=False):
    if not segmented:
        return [archive.as_of(paths[0], key, stamp) for stamp, key in queries]
    # The filenames identify calendar time. Query the latest eligible segment,
    # falling back across a boundary only when the requested source is absent.
    results = []
    for stamp, key in queries:
        month = archive_format.utc(stamp).strftime("%Y-%m")
        answer = None
        for path in reversed(paths):
            if path.stem <= month:
                answer = archive.as_of(path, key, stamp)
                if answer is not None:
                    break
        results.append(answer)
    return results


class Layout:
    def __init__(self, root, executable, duration, encoding, compression, version=2):
        self.root = root
        root.mkdir(mode=0o700)
        self.inputs = root / "inputs"
        self.inputs.mkdir(mode=0o700)
        self.working = root / "working.sqlite"
        self.repository, self.restic = restic(executable, root)
        self.duration, self.encoding, self.compression, self.version = duration, encoding, compression, version
        self.period = None
        self.cycles = []
        self.previous = bytes_under(self.repository)
        self.initial_repository = self.previous
        self.logical_sealed = 0

    def day(self, day, events, *, identifier=None, rows=None):
        current = interval(day, self.duration)
        if current != self.period:
            if self.period:
                self.logical_sealed += self.working.stat().st_size
                end = self.inputs / (self.period + (".sqlite.gz" if self.encoding == "gzip" else ".sqlite"))
                seal(self.working, end, self.encoding)
                if self.encoding == "gzip":
                    (self.inputs / f"{self.period}.sqlite").unlink(missing_ok=True)
            initialize(self.working, self.version, identifier)
            self.period = current
        with archive.connect(self.working, write=True) as db:
            if rows is None:
                archive.configure_writer(db, version=self.version)
                capture_rows(db, self.working, events, self.version)
            else:
                with db:
                    db.executemany("INSERT OR IGNORE INTO revision VALUES (?, ?)",
                                   ((row[4], row[6]) for row in rows))
                    db.executemany("INSERT INTO sighting VALUES (?, ?, ?, ?, ?, ?)",
                                   (row[:6] for row in rows))

    def backup(self, day):
        item = self.inputs / f"{self.period}.sqlite"
        item.unlink(missing_ok=True)
        snapshot(self.working, item)
        started = time.monotonic()
        timestamp = f"{day} 23:00:00"
        lines = self.restic("--compression", self.compression, "backup", "--json", "--force", "--time",
                            timestamp, "--host", "synthetic", "--tag", "System", self.inputs).splitlines()
        result = [row for line in lines if (row := json.loads(line))["message_type"] == "summary"][0]
        total = bytes_under(self.repository)
        self.cycles.append({"day": str(day), "logical_input": bytes_under(self.inputs),
                            "repository": total, "stored_increment": total - self.previous,
                            "new_packed": result["data_added_packed"], "new_plain": result["data_added"],
                            "seconds": round(time.monotonic()-started, 3)})
        self.previous = total
        self.last = result["snapshot_id"]

    def restore(self, queries, expected=None, expected_rows=None):
        started = time.monotonic()
        restored = self.root / "restored"
        self.restic("restore", f"{self.last}:{self.root}", "--target", restored, "--include",
                    f"/{self.inputs.name}", "--verify")
        restore_seconds = time.monotonic() - started
        started = time.monotonic()
        paths = list(restored_files(restored / self.inputs.name))
        decode_seconds = time.monotonic() - started
        started = time.monotonic()
        counts = {}
        for path in paths:
            for key, count in archive_migration.audit(path)["contracts"].items():
                counts[key] = counts.get(key, 0) + count
        audit_seconds = time.monotonic() - started
        started = time.monotonic()
        answers = replay(paths, queries, segmented=self.duration != "continuous")
        replay_seconds = time.monotonic() - started
        if expected is not None and answers != expected:
            raise ValueError("Restored history changes as-of results")
        row_hash = restored_row_digest(paths)
        if expected_rows is not None and row_hash != expected_rows:
            raise ValueError("Restored segment rows, archive identity or compressed revisions differ")
        return answers, row_hash, {"initial_repository": self.initial_repository,
                         "database_bytes": self.logical_sealed + self.working.stat().st_size,
                         "pack_bytes": bytes_under(self.repository / "data"),
                         "restore_scratch_bytes": bytes_under(restored),
                         "restore_seconds": restore_seconds, "decode_seconds": decode_seconds,
                         "audit_seconds": audit_seconds, "replay_seconds": replay_seconds,
                         "replay_queries": len(queries), "audited_sightings": counts, "cycles": self.cycles}


SIGHTINGS = ("SELECT s.*, r.payload FROM sighting s JOIN revision r ON r.hash=s.revision_hash "
             "WHERE s.id > ? ORDER BY s.id")


def restored_row_digest(paths):
    digest = hashlib.sha256()
    identifier = None
    for path in paths:
        with archive.connect(path) as db:
            current = archive.validate(db, versions=archive.READ_VERSIONS)
            if identifier is None:
                identifier = current
                digest.update(identifier.encode())
            elif current != identifier:
                raise ValueError("Segments disagree on archive UUID")
            for row in db.execute(SIGHTINGS, (0,)):
                digest.update(store.encode(row[:6]).encode() + b"\0" + hashlib.sha256(row[6]).digest())
    return digest.hexdigest()


def comparison(root, executable, *, smoke=False):
    specs = {"v1-continuous": ("continuous", "sqlite", "auto", 1),
             "v2-continuous": ("continuous", "sqlite", "auto", 2),
             "monthly": ("month", "sqlite", "auto", 2),
             "quarterly": ("quarter", "sqlite", "auto", 2),
             "annual": ("year", "sqlite", "auto", 2),
             "monthly-gzip": ("month", "gzip", "auto", 2),
             "monthly-restic-off": ("month", "sqlite", "off", 2)}
    selected = {str(first + timedelta(days=i)) for first in WINDOWS for i in range(-3, 4)}
    layouts = {name: Layout(root / name, executable, *spec) for name, spec in specs.items()}
    queries = []
    day = START
    finish = WINDOWS[0] if smoke else FINISH
    cursor = 0
    baseline = layouts["v2-continuous"]
    while day <= finish:
        events = generated(day)
        baseline.day(day, events)
        layouts["v1-continuous"].day(day, events)
        with archive.connect(baseline.working) as db:
            identifier = archive.validate(db, versions=(2,))
            rows = db.execute(SIGHTINGS, (cursor,)).fetchall()
        cursor = rows[-1][0]
        for layout in layouts.values():
            if layout.duration != "continuous":
                layout.day(day, None, identifier=identifier, rows=rows)
        if str(day) in selected or day in (START, FINISH):
            queries.extend((stamp + 60_000_000, key) for stamp, key, *_ in events[::2])
            for layout in layouts.values():
                layout.backup(day)
        day += timedelta(days=1)
    baseline_replay, baseline_rows, results = baseline.restore(queries)
    output = {"v2-continuous": results}
    for name, layout in layouts.items():
        if name != "v2-continuous":
            reference = (baseline_replay, baseline_rows) if layout.version == 2 else (None, None)
            _, _, output[name] = layout.restore(queries, *reference)
            if layout.version == 2 and output[name]["audited_sightings"] != results["audited_sightings"]:
                raise ValueError("Restored count differs across layouts")
    return output


def near_capacity(root, executable, target_mib):
    db_path = root / "live.sqlite"
    initialize(db_path, 2)
    start = time.monotonic()
    day = START
    with archive.connect(db_path, write=True) as db:
        archive.configure_writer(db, version=2)
        while db_path.stat().st_size < target_mib * 1024**2:
            capture_rows(db, db_path, generated(day, stress=True), 2)
            day += timedelta(days=1)
    generated_s = time.monotonic() - start
    bundle = root / "bundle"
    bundle.mkdir(mode=0o700)
    start = time.monotonic()
    manifest = archive_backup.snapshot(db_path, bundle, version=2, runtime_commit=PIN)
    snapshot_s = time.monotonic() - start
    repository, run = restic(executable, root)
    start = time.monotonic()
    rows = run("backup", "--json", "--tag", "System", bundle).splitlines()
    summary = [row for line in rows if (row := json.loads(line))["message_type"] == "summary"][0]
    backup_s = time.monotonic() - start
    restore = root / "restore"
    restore.mkdir(mode=0o700)
    start = time.monotonic()
    run("restore", f"{summary['snapshot_id']}:{bundle.parent}", "--include", "/bundle", "--target", restore,
        "--verify")
    restore_s = time.monotonic() - start
    start = time.monotonic()
    archive_backup.verify(restore / "bundle", expected=manifest, version=2, runtime_commit=PIN)
    verified_s = time.monotonic() - start
    start = time.monotonic()
    restored_db = restore / "bundle" / archive_backup.DATABASE
    audit = archive_migration.audit(restored_db, timeout=600)
    audit_s = time.monotonic() - start
    start = time.monotonic()
    for key, counts in audit["sources"].items():
        for cutoff in (counts["first_retrieved_us"], counts["last_retrieved_us"]):
            if archive.as_of(restored_db, key, cutoff) != archive.as_of(db_path, key, cutoff):
                raise ValueError("Near-capacity restore changes replay")
    return {"archive_bytes": db_path.stat().st_size, "repository_bytes": bytes_under(repository),
            "temporary_bytes": bytes_under(bundle) + bytes_under(restore), "generator_seconds": generated_s,
            "snapshot_seconds": snapshot_s, "encrypted_backup_seconds": backup_s, "restore_seconds": restore_s,
            "verify_seconds": verified_s, "semantic_audit_seconds": audit_s, "replay_seconds": time.monotonic()-start,
            "audited_sightings": audit["contracts"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restic", required=True, type=Path)
    parser.add_argument("--near-mib", type=int, choices=range(1, 501), metavar="1..500")
    parser.add_argument("--smoke", action="store_true", help="exercise a short comparison across one year boundary")
    args = parser.parse_args()
    os.umask(0o077)
    with TemporaryDirectory(prefix="archive-restic-") as temp:
        path = Path(temp)
        if args.near_mib:
            report = near_capacity(path, args.restic, args.near_mib)
        else:
            report = comparison(path, args.restic, smoke=args.smoke)
        print(store.encode(report))


if __name__ == "__main__":
    main()
