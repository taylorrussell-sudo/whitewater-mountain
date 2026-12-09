"""Exercise monthly archive replay, encrypted snapshot retention and pruning offline."""

import argparse
import fcntl
import hashlib
import json
import os
import subprocess
import time
import zlib
from contextlib import ExitStack
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from mountain_service import archive, archive_backup, archive_format, archive_migration, archive_segments as segments, archive_system
from mountain_service.archive_writer import Writer
from . import fixtures
from .restic_growth import bytes_under, generated

START = date(2026, 1, 1)
EPOCH = date(1970, 1, 1)
PIN = fixtures.PIN_V2
MODE = {"version": 2, "runtime_commit": PIN}


def stamp(day):
    return (day - EPOCH).days * 86_400_000_000


def replay(catalog, comparisons, day):
    # Use an independently laid-out single SQLite database as the query oracle.
    detached = catalog.parent / "oracle.sqlite"
    entries = segments.load(catalog)
    archive.create(detached, 2, entries["archive_uuid"])
    try:
        with archive.connect(detached, write=True) as result:
            for file in segments.inventory(catalog, entries):
                with archive.connect(file) as source, result:
                    result.executemany("INSERT OR IGNORE INTO revision VALUES (?, ?)",
                                       source.execute("SELECT * FROM revision"))
                    result.executemany("INSERT INTO sighting VALUES (?, ?, ?, ?, ?, ?)",
                                       source.execute("SELECT * FROM sighting"))
        expected = [archive.as_of(detached, key, cutoff) for cutoff, key in comparisons]
        started = time.monotonic()
        observed = [archive.as_of(catalog, key, cutoff) for cutoff, key in comparisons]
        cold = time.monotonic() - started
        if expected != observed:
            raise ValueError("Indexed replay differs from the monolithic oracle")
        started = time.monotonic()
        with segments.Reader(catalog) as reader:
            for (cutoff, key), expected_row in zip(comparisons, expected):
                row = reader.select(key, cutoff)
                expected_match = None if expected_row is None else (
                    expected_row["retrieved_us"], expected_row["ingested_us"], expected_row["revision_sha256"])
                if (None if row is None else row[1:4]) != expected_match:
                    raise ValueError("Batched indexed replay differs from the monolithic oracle")
        return {"through": str(day), "requests": len(comparisons), "individual_seconds": cold,
                "batched_selection_seconds": time.monotonic() - started}
    finally:
        detached.unlink()


def exercise(executable, root):
    state = root / "state"
    state.mkdir(mode=0o700)
    legacy = state / "archive.sqlite"
    archive.prepare(legacy)
    with archive.connect(legacy, write=True) as db:
        for retrieved, _, _, old in generated(START - timedelta(days=1)):
            if old is not None:
                archive.record(db, legacy, old, clock=lambda: retrieved * 1000)
    migration = state / "migration"
    migration.mkdir(mode=0o700)
    archive_migration.prepare_monthly(legacy, migration, clock=lambda: stamp(START) * 1000)
    monthly = state / "monthly"
    os.rename(migration / "monthly", monthly)
    catalog = monthly / segments.CATALOG
    repository = root / "encrypted"
    password = root / "password"
    password.write_text(os.urandom(32).hex())
    password.chmod(0o600)
    command = ["/usr/bin/env", "-i", "PATH=/usr/bin:/bin", "LC_ALL=C", "GOMAXPROCS=2",
               str(executable), "--no-cache", "--repo", str(repository), "--password-file", str(password)]
    lock = root / "synthetic-system.lock"
    with lock.open("wb") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX)
        return exercise_locked(command, repository, root, state, catalog, guard.fileno())


def exercise_locked(command, repository, root, state, catalog, fd):
    def run(*args, timeout=300):
        return archive_system.restic(command, list(map(str, args)), timeout, fd)

    run("init", "--repository-version", "2")
    checkpoints, probes, replay_metrics = {}, {}, []
    year_ends = (date(2026, 12, 31), date(2028, 12, 31), date(2030, 12, 31))
    # Seven daily samples spanning each of three monthly rollovers, then year 1/3/5.
    sample = {date(2026, month, 1) + timedelta(days=offset)
              for month in (2, 3, 4) for offset in range(-3, 4)}
    retained_days = {date(2026, 2, 2), date(2026, 4, 2), *year_ends}
    writer = Writer(catalog, version=2, pin=PIN)
    with ExitStack() as conn:
        end = year_ends[-1]
        day = START
        while day <= end:
            if day == START or day.day == 1:
                conn.close()
                db = writer.open(conn, stamp(day))
            for key, model in archive.SOURCES.items():
                for hour in range(0, 86_400, model.interval):
                    ingested = stamp(day) + hour * 1_000_000
                    delayed = day.day == 2 and key == "ifs" and hour == 0
                    retrieved = ingested - 3 * 86_400_000_000 if delayed else ingested
                    now = archive_format.utc(retrieved)
                    seconds = retrieved // 1_000_000
                    request = archive_format.request_for(key, now)
                    data = fixtures.response(key, seconds, seconds)
                    if delayed:
                        message = archive_format.packet(key, request, data, retrieved)
                        archive.record(db, writer.active_path, message, version=2,
                                       after_id=writer.catalog["active"]["after_id"],
                                       previous_retrieved=writer.sealed_watermark,
                                       clock=lambda: ingested * 1000)
                    else:
                        # Populate multi-year benchmark data via the same canonical
                        # encoder. Recovery still audits every row using production validation.
                        revision = archive_format.revision(key, request, data, retrieved)
                        raw = archive_format.canonical(revision)
                        hashed = hashlib.sha256(raw).hexdigest()
                        with db:
                            db.execute("INSERT OR IGNORE INTO revision VALUES (?, ?)",
                                       (hashed, zlib.compress(raw, 1)))
                            db.execute("""
                                INSERT INTO sighting(id, source, retrieved_us, ingested_us, revision_hash)
                                VALUES ((SELECT max(?, coalesce(max(id), 0)) + 1 FROM sighting), ?, ?, ?, ?)
                            """, (writer.catalog["active"]["after_id"], key, retrieved, ingested, hashed))
                    if hour == 0 or (day.day == 2 and hour == model.interval):
                        probes[(retrieved, key)] = retrieved
            if day in year_ends:
                comparisons = list(probes)[::max(1, len(probes) // 360)]
                replay_metrics.append(replay(catalog, comparisons, day))
            if day in sample or day in year_ends:
                before = bytes_under(repository)
                start = time.monotonic()
                with TemporaryDirectory(prefix=".system-archive-", dir=state) as work:
                    stage = Path(work)
                    manifest = archive_backup.snapshot(catalog, stage, **MODE)
                    archive_backup.verify(stage, layout="monthly", sealed_root=catalog.parent, **MODE)
                    paths = [stage / archive_backup.MANIFEST, stage / segments.CATALOG,
                             stage / manifest["active"]["name"],
                             *(catalog.parent / entry["name"] for entry in manifest["sealed"])]
                    if day == date(2026, 3, 1):
                        try:
                            run("backup", "--tag", "Interrupted", *paths, timeout=0.01)
                        except subprocess.TimeoutExpired:
                            pass
                        else:
                            raise ValueError("Interrupted backup did not time out")
                        if json.loads(run("snapshots", "--json", "--tag", "Interrupted")):
                            raise ValueError("Interrupted backup unexpectedly published a snapshot")
                    output = run("backup", "--json", "--tag", "Synthetic-System", *paths)
                    summary = [row for line in output.splitlines()
                               if (row := json.loads(line)).get("message_type") == "summary"][0]
                    saved = json.loads(run("snapshots", "--json", summary["snapshot_id"]))[0]
                    staged_bytes = bytes_under(stage)
                    logical = sum(path.stat().st_size for path in paths if path.suffix == ".sqlite")
                    if day in retained_days:
                        checks = list(probes)[::max(1, len(probes) // 120)]
                        results = [archive.as_of(catalog, key, cutoff) for cutoff, key in checks]
                        checkpoints[str(day)] = (saved["id"], paths, manifest, checks, results)
                print(json.dumps({"day": str(day), "logical_sqlite_bytes": logical, "stage_bytes": staged_bytes,
                                  "repository_bytes": bytes_under(repository), "repository_delta": bytes_under(repository) - before,
                                  "plain_added_bytes": summary["data_added"], "packed_added_bytes": summary["data_added_packed"],
                                  "backup_and_stage_seconds": time.monotonic() - start}), flush=True)
            day += timedelta(days=1)

    retained = {item[0] for item in checkpoints.values()}
    snapshot_ids = {item["id"] for item in json.loads(run("snapshots", "--json", "--tag", "Synthetic-System"))}
    expired = snapshot_ids - retained
    before_prune = bytes_under(repository)
    run("forget", *sorted(expired))
    after_forget = bytes_under(repository)
    run("prune")
    after_prune = bytes_under(repository)
    run("check", "--read-data")
    if retained != {item["id"] for item in json.loads(run("snapshots", "--json", "--tag", "Synthetic-System"))}:
        raise ValueError("Unexpected retained snapshot set")
    recoveries = {}
    for day, (identifier, paths, manifest, checks, expected) in checkpoints.items():
        with TemporaryDirectory(dir=root) as target:
            start = time.monotonic()
            recovered = archive_system.recover(command, identifier, paths, Path(target), 300, fd)
            archive_backup.verify(recovered, layout="monthly", expected=manifest, timeout=300, **MODE)
            restore_seconds = time.monotonic() - start
            path = recovered / segments.CATALOG
            start = time.monotonic()
            audit = archive_migration.audit(path)
            if sum(audit["contracts"].values()) != sum(row["captures"] for row in manifest["source_watermarks"].values()):
                raise ValueError("Restored archive sightings differ from the checkpoint")
            if [archive.as_of(path, key, cutoff) for cutoff, key in checks] != expected:
                raise ValueError("Replay differs after encrypted retention and pruning")
            recoveries[day] = {"restore_and_verify_seconds": restore_seconds,
                               "audit_and_replay_seconds": time.monotonic() - start,
                               "restore_scratch_bytes": bytes_under(Path(target)),
                               "last_id": audit["last_sighting_id"], "replay_probes": len(checks)}
    return {"snapshots_expired": len(expired), "snapshots_retained": len(retained),
            "before_prune_bytes": before_prune, "after_forget_bytes": after_forget,
            "after_prune_bytes": after_prune, "replay": replay_metrics, "recoveries": recoveries}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restic", required=True, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    with TemporaryDirectory(prefix="monthly-archive-qualification-") as scratch:
        print(json.dumps(exercise(args.restic.resolve(strict=True), Path(scratch)), sort_keys=True))


if __name__ == "__main__":
    main()
