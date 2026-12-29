"""Explicit sealed v1 pair only. No service entry points, provider calls or output files."""
import hashlib
import json
import os
import re
from pathlib import Path
import resource
import signal
import sys
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
from mountain_service import archive, archive_backup as backup, archive_format as fmt
from mountain_service import archive_migration, store
from study import Timeline, report, U, H, LIMIT


class Stop(Exception):
    pass


def check(condition, status):
    if not condition:
        raise Stop(status)


def seal(folder, expected):
    # Trusted, quiescent local scratch. No path traversal, aliases or extra artifacts.
    check(folder.is_absolute() and folder.resolve(strict=True) == folder
          and folder.name == "ww05a-detached" and folder.parts[1] not in
          {"var", "etc", "run", "srv", "opt", "usr", "proc", "sys", "dev"}, 3)
    archive.private(folder, directory=True)
    with os.scandir(folder) as items:
        for i, item in enumerate(items):
            check(i < 2 and item.name in backup.ARTIFACTS, 3)
    dbpath = folder / backup.DATABASE
    meta = folder / backup.MANIFEST
    files = [archive.private(p) for p in (meta, dbpath)]
    check(files[0].st_size <= 16384 and 0 < files[1].st_size <= 64 * 1024**2, 6)
    archive_migration.check_detached(dbpath)
    raw = meta.read_bytes()
    check(hashlib.sha256(raw).hexdigest() == expected, 4)
    return [(s.st_dev, s.st_ino, s.st_size, s.st_ctime_ns, s.st_mtime_ns) for s in files], raw


def decode(db, key, retrieved, digest):
    blob, = db.execute("SELECT payload FROM revision WHERE hash=?", (digest,)).fetchone()
    check(type(blob) is bytes and len(blob) <= 66000, 5)
    revision = archive.decode_revision(digest, blob, 1)
    fmt.validate_revision(key, retrieved, revision, legacy=True)
    model = archive.POINT_SOURCES[key]
    now = fmt.utc(retrieved)
    rows = []
    for site in ("lodge", "nelson"):
        p = revision["forecast"]["points"][site]
        rows.append(dict(**p["returned_point"], utc_offset_seconds=0,
                         hourly_units={"time": "unixtime", **revision["forecast"]["units"]},
                         hourly={"time": p["times"], **p["values"]}))
    # Rebuild normalized contract from the reviewed producer including request and provenance.
    data = model.normalize(rows, now)
    packet = archive.envelope(model, model.url(now), data, retrieved)
    check(data and len(packet) <= archive.MAX_ENVELOPE and
          store.encode(fmt.parse(packet)["revision"]) == store.encode(revision) and
          hashlib.sha256(store.encode(revision).encode()).hexdigest() == digest, 5)
    return data["points"]


def inventory(db, captured, mark=lambda _: None):
    mark("inventory")
    timelines = {key: Timeline() for key in archive.POINT_SOURCES}
    seen = set()
    first = captured
    for index, (i, key, r, w, digest, gap) in enumerate(db.execute(
            "SELECT id,source,retrieved_us,ingested_us,revision_hash,gap_before_seconds "
            "FROM sighting ORDER BY id"), 1):
        check(index <= 3000, 6)
        check(i == index and key in timelines and type(r) is type(w) is int
              and 1772964000 * U <= r <= captured and 0 < w <= captured, 5)
        first = min(first, r)
        check(captured - first <= LIMIT * 24 * H * U, 6)
        timeline = timelines[key]
        delta = (r - timeline.maximum) // U if timeline.maximum else 0
        check(gap == (delta if delta >= 6 * H else None), 5)
        mark("decode")
        points = decode(db, key, r, digest)
        mark("inventory")
        timeline.add(i, r, w, digest, points, gap)
        seen.add(digest)
    check(db.execute("SELECT count(*) FROM revision").fetchone()[0] == len(seen), 5)
    return timelines


def run(folder, expected, *, detailed=False, owner_uuid=None, summary=False, mark=lambda _: None):
    stage = 3
    try:
        mark("detached")
        start, raw = seal(folder, expected)
        stage = 4
        mark("manifest")
        meta = fmt.parse(raw)
        check(raw == (store.encode(meta) + "\n").encode() and type(meta["application_id"]) is int
              and type(meta["schema_version"]) is int
              and meta["schema_version"] == 1, 4)
        if owner_uuid is not None:
            check(meta["archive_uuid"] == owner_uuid, 4)
        captured = datetime.fromisoformat(meta["captured_at"])
        check(captured.tzinfo == timezone.utc and 2026 <= captured.year <= 2035
              and captured <= datetime.now(timezone.utc), 4)
        epoch = captured - datetime(1970, 1, 1, tzinfo=timezone.utc)
        through = (epoch.days * 86400 + epoch.seconds) * U + epoch.microseconds
        mark("verify")
        backup.verify(folder, expected=meta, timeout=50)
        mark("database")
        with archive.connect(folder / backup.DATABASE) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("PRAGMA temp_store=MEMORY")
            db.execute("PRAGMA cache_size=-1024")
            db.execute("BEGIN")
            archive.validate(db)
            check(store.encode(meta["source_watermarks"]) == store.encode(archive.watermarks(db)), 4)
            stage = 5
            series = inventory(db, through, mark)
            stage = 7
            mark("eligibility")
            owner = owner_uuid is not None
            if owner:
                check(all(len(line.rows) >= 2 for line in series.values()), 8)
            result = report(series, through, detailed, owner, summary, mark=mark)
            mark("eligibility")
            if owner:
                check(result["overnight"]["both"] and result["day24"]["both"], 8)
        stage = 3
        mark("reseal")
        check(seal(folder, expected)[0] == start, 3)
        return result
    except (MemoryError, TimeoutError) as exc:
        raise Stop(6) from exc
    except Stop:
        raise
    except Exception as exc:
        raise Stop(stage) from exc


ERROR = {2: "usage", 3: "unsafe_or_incomplete_input", 4: "receipt_or_snapshot_invalid",
         5: "sighting_or_revision_invalid", 6: "resource_limit", 7: "analysis_failed",
         8: "insufficient_paired_history", 9: "unapproved_tool_or_identity"}


def limit(signum, *_):
    raise Stop(6, "cpu" if signum == signal.SIGXCPU else "wall")


def probe_report(folder, mark):
    """Exercise the dropped analyst with a tiny fabricated v1 history in RAM only."""
    import sqlite3
    import zlib
    from mountain_service.sources import POINTS, FORECAST_FIELDS
    mark("fixture")
    archive.private(folder, directory=True)
    check(not any(folder.iterdir()), 3)
    epoch = 1796342400  # synthetic Dec 4 2026 UTC
    through = (epoch + 96*H)*U
    db = sqlite3.connect(":memory:")
    try:
        db.executescript(f"PRAGMA page_size=4096; {archive.SCHEMA} "
                         f"PRAGMA application_id={archive.APP_ID}; PRAGMA user_version=1;")
        db.execute("INSERT INTO archive_identity VALUES (?)", ("00000000-0000-4000-8000-000000000001",))
        for hour in (9, 15, 21):
            t = epoch + hour*H
            r = t*U + 123456
            for model in archive.POINT_SOURCES.values():
                rows = [dict(**point, utc_offset_seconds=0,
                             hourly_units=dict(time="unixtime", **FORECAST_FIELDS),
                             hourly=dict(time=list(range(t, t+42*H, H)), temperature_2m=[-2]*42,
                                         snowfall=[0, .5, .25]*14, wind_speed_10m=[None]*42))
                        for point in POINTS.values()]
                data = model.normalize(rows, fmt.utc(r))
                packet = archive.envelope(model, model.url(None), data, r)
                raw = store.encode(fmt.parse(packet)["revision"]).encode()
                key = hashlib.sha256(raw).hexdigest()
                db.execute("INSERT INTO revision VALUES(?,?)", (key, zlib.compress(raw, 1)))
                db.execute("INSERT INTO sighting VALUES(NULL,?,?,?,?,?)",
                           (model.key, r, r+U, key, None if hour == 9 else 6*H))
        archive.validate(db, full=True)
        series = inventory(db, through, mark)
    finally:
        db.close()
    result = report(series, through, False, True, True, mark=mark)
    mark("fixture_check")
    check(result["overnight"]["both"] == result["day24"]["both"] == 1
          and result["day24"]["to_start"][6][0] == 1, 7)
    return result


def execute(args, *, mark=lambda _: None, save=None, probe=False):
    mark("arguments")
    check(len(args) in (2, 3) and args[0] == "--detached"
          and (len(args) == 2 or args[2] in ("--details", "--owner", "--summary", "--expanded")), 2)
    folder = Path(args[1])
    check(os.geteuid() != 0 and folder == Path.home() / "ww05a-detached", 3)
    mark("limits")
    signal.signal(signal.SIGALRM, limit)
    signal.signal(signal.SIGXCPU, limit)
    signal.alarm(10 if probe else 120)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (8, 9) if probe else (75, 80))
    cap = 256 * 1024**2
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    summary = args[-1] in ("--summary", "--expanded")
    owner = summary or args[-1] == "--owner"
    if probe:
        result = probe_report(folder, mark)
    else:
        mark("handoff")
        expected = sys.stdin.readline(66).strip()
        check(re.fullmatch("[0-9a-f]{64}", expected), 2)
        uuid = None
        if owner:
            uuid = sys.stdin.readline(38).strip()
            check(len(uuid) == 36 and not sys.stdin.read(1), 4)
        result = run(folder, expected, detailed=args[-1] == "--details", owner_uuid=uuid,
                     summary=summary, mark=mark)
    mark("serialize")
    output = json.dumps(result, allow_nan=False, separators=(",", ":"))
    if owner:
        mark("terminal_import")
        from terminal import render, brief
        if summary:
            output = brief(result, mark=mark)
            if args[-1] == "--expanded":
                if save:
                    save(output)
                output = brief(result, True, mark=mark)
        else:
            output = render(result) + "\n" + output
        mark("output")
        check(len(output.encode()) <= 16384, 6)
    return output


def main(args):
    try:
        print(execute(args))
        return 0
    except Stop as exc:
        code = exc.args[0]
    except (MemoryError, TimeoutError):
        code = 6
    except Exception:
        code = 7
    print("WW05A", ERROR[code], file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
