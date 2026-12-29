"""WW-09A. No inputs except repository code and previously published aggregate counts.
Run with PYTHONPATH=. python3 -B research/ww-09a-archive/qualify.py
"""
import csv
import json
import math
import os
import platform
import random
import resource
import shutil
import socket
import sqlite3
import time
import zlib
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from analysis.archive_expansion import fixtures
from analysis.snowstudy import match
from mountain_service import archive, archive_acceptance as gates, archive_backup as backup
from mountain_service import archive_format as fmt, archive_migration as migration
from mountain_service import archive_segments as segments, collect, sources
from mountain_service.tests.test_archive_acceptance import accepted_payload, packet

HERE = Path(__file__).resolve().parent
MIB = 1 << 20
US = 1_000_000
DAY = 86400
START = int(datetime(2026, 11, 15, tzinfo=timezone.utc).timestamp())
DAYS = 31
SOLID = "snowfall_water_equivalent"
PROFILE = fmt.PROFILE
WATER = {"precipitation": "mm", SOLID: "mm"}
LATER = {"relative_humidity_2m": "%", "wind_direction_10m": "°"}
MODE = dict(version=2, runtime_commit=fixtures.PIN_V2)  # placeholder only


def checked(condition, msg):
    if not condition:
        raise AssertionError(msg)


def weighted(fields, sites, hours):
    count = fields / 10
    return sites * max(1, count, count * hours / (24 * 14))


def point_rows(key, when, seed, stress):
    """Generate paired arrays forward from synthetic total and solid, no snow inversion."""
    rng = random.Random(seed)
    count = archive.SOURCES[key].hours
    times = [when // 3600 * 3600 + i * 3600 for i in range(count)]
    result = []
    for site, coords in enumerate(sources.POINTS.values()):
        units = fmt.POINT_FIELDS | LATER
        columns = {field: [] for field in units}
        for i, valid in enumerate(times):
            temp = 5 * math.sin(valid / 13751 + site) + rng.uniform(-2, 2)
            total = rng.random() * 5 if stress or rng.random() < 0.42 else 0.0
            solid = total * (rng.random() if stress else min(1, max(0, (2 - temp) / 4)))
            values = dict(temperature_2m=temp, wind_speed_10m=rng.random()*55,
                          precipitation=total, snowfall_water_equivalent=solid,
                          snowfall=solid*0.7, rain=total-solid,
                          wet_bulb_temperature_2m=temp-rng.random()*3,
                          relative_humidity_2m=rng.random()*100, wind_direction_10m=rng.random()*360)
            for field, value in values.items():
                if not stress:
                    value = round(value, 1)
                    if key == "hrdps" and i >= 40:
                        value = None
                columns[field].append(value)
        result.append(dict(coords, utc_offset_seconds=0, hourly_units=dict(units, time="unixtime"),
                           hourly=dict(columns, time=times)))
    return result


def point_packet(key, when, rows, width):
    """Widths 5 and 9 are size models only. Never offer those to a writer."""
    src = archive.SOURCES[key]
    stamp = when * US
    now = fmt.utc(stamp)
    options = {3: {}, 5: WATER, 7: fmt.EXTRA, 9: fmt.EXTRA | LATER}[width]
    fields = sources.FORECAST_FIELDS | options
    body = [fmt.project(row, fields) for row in rows]
    if width == 3:
        url = src.url(now)
        wire = archive.envelope(src, url, src.normalize(body, now), stamp)
        return url, body, wire, wire
    url = fmt.request_for(key, now)
    if width == 7:
        wire = fmt.packet(key, url, body, stamp)
        return url, body, fmt.decode_zlib(wire[len(fmt.MAGIC):]), wire
    # Same metadata costs, with a hypothetical request and variable inventory.
    # This changes the strict URL and record. It does not define a usable ABI.
    example = fmt.revision(key, url, rows, stamp)
    url = sources.hourly_url(src.model, fields, src.hours, sources.POINTS.values(),
                             ",".join(str(p["elevation"]) for p in sources.POINTS.values()),
                             precipitation_unit="mm")
    example["request"] = url
    example["valid_intervals"] = {f: fmt.POINT_SUPPORT.get(f, [0, 0]) for f in fields}
    for site, row in zip(sources.POINTS, body):
        example["points"][site] = dict(response=row, optional_fields=dict.fromkeys(options, "returned"))
    raw = fmt.canonical(dict(retrieved_us=stamp, source=key, revision=example))
    return url, body, raw, fmt.MAGIC + zlib.compress(raw, 1)


def schedule(extra):
    # Volume model only. No scheduler, forced retries or simulation of cooldowns.
    for day in range(DAYS):
        events = []
        for key, model in archive.SOURCES.items():
            events.extend((s, key) for s in range(0, DAY, model.interval))
            events.extend((1800 + s*4*3600, key) for s in range(extra))
        for offset, key in sorted(events):
            yield START + day * DAY + offset + 10, key


def admissions(stress):
    """Same seeded changes, hours and precision across candidates."""
    sizes = defaultdict(Counter)
    for seed, (when, key) in enumerate(schedule(6 if stress else 0)):
        if key != PROFILE:
            rows = point_rows(key, when, seed, stress)
            cases = {n: point_packet(key, when, rows, n) for n in (3, 5, 7, 9)}
        else:
            body = fixtures.response(key, when, seed, stress=stress)
            url = fmt.request_for(key, fmt.utc(when*US))
            wire = fmt.packet(key, url, body, when*US)
            cases = {34: (url, body, fmt.decode_zlib(wire[len(fmt.MAGIC):]), wire)}
        for n, (url, body, raw, wire) in cases.items():
            size = sizes[f"{key}_{n}"]
            size["count"] += 1
            size["body_bytes"] += len(fmt.canonical(body))
            for name, num in (("url", len(url)), ("body", len(fmt.canonical(body))),
                              ("json", len(raw)), ("wire", len(wire))):
                size[name] = max(size[name], num)
            checked(size["body"] <= collect.MAX_BODY and size["json"] <= fmt.MAX_JSON and
                    size["wire"] <= archive.MAX_ENVELOPE, "fixture exceeds budget")
        yield when, key, cases.get(3, [None])[-1], cases[34 if key == PROFILE else 7][-1], sizes


def recover(root, path, monthly, version):
    """Standalone local copy, with every sealed file. No Restic or System job."""
    stage, restored = root / "stage", root / "restore"
    opts = MODE if version == 2 else {}
    stage.mkdir(mode=0o700)
    started = time.perf_counter()
    manifest = backup.snapshot(path, stage, **opts)
    if monthly:
        opts = dict(opts, layout="monthly")
    backup.verify(stage, expected=manifest, sealed_root=path.parent if monthly else None, **opts)
    copied = time.perf_counter()
    shutil.copytree(stage, restored)
    for entry in manifest.get("sealed", []):
        shutil.copy2(path.parent / entry["name"], restored / entry["name"])
    backup.verify(restored, expected=manifest, **opts)
    verified = time.perf_counter()
    db = restored / (segments.CATALOG if monthly else backup.DATABASE)
    audit = migration.audit(db, prefix_id=2)
    probes = 0
    for source, bounds in audit["sources"].items():
        for t in [bounds["first_retrieved_us"]-1, bounds["first_retrieved_us"],
                  (START+16*DAY)*US, bounds["last_retrieved_us"]]:
            checked(archive.as_of(path, source, t) == archive.as_of(db, source, t), "replay")
            probes += 1
    total = sum(p.stat().st_size for p in restored.iterdir())
    return audit, dict(bundle_bytes=total, stage_bytes=sum(p.stat().st_size for p in stage.iterdir()),
                       stage_check_s=round(copied-started, 4), local_copy_check_s=round(verified-copied, 4),
                       audit_replay_s=round(time.perf_counter()-verified, 4), probes=probes)


def compare(stress):
    with TemporaryDirectory() as tmp, ExitStack() as opened:
        root = Path(tmp)
        seed = root / "initial.sqlite"
        archive.prepare(seed)
        with archive.connect(seed, write=True) as db:
            for key in archive.POINT_SOURCES:
                stamp = (START-3*3600)*US
                archive.record(db, seed, packet(key, stamp, expanded=False), clock=lambda: stamp*1000)
        original = migration.audit(seed)
        roots = {layout: root/layout for layout in ("core", "single", "monthly")}
        for folder in roots.values():
            folder.mkdir(mode=0o700)
        migration.prepare_monthly(seed, roots["monthly"], clock=lambda: START*US*1000)
        migration.prepare(seed, roots["single"])
        paths = dict(monthly=roots["monthly"]/segments.LAYOUT/segments.CATALOG,
                     single=roots["single"]/"expanded.sqlite", core=roots["core"]/"points.sqlite")
        shutil.copy2(seed, paths["core"])
        stats = {k: Counter() for k in paths}
        for k, p in paths.items():
            if k != "monthly":
                stats[k]["initial"] = p.stat().st_size
        cat = paths["monthly"]
        catalog = segments.load(cat)
        active = cat.parent / catalog["active"]["name"]
        stats["monthly"]["initial"] = active.stat().st_size + catalog["sealed"][0]["bytes"]
        conns = {}
        for name, path in paths.items():
            conn = opened.enter_context(archive.connect(active if name == "monthly" else path, write=True))
            archive.configure_writer(conn, version=1 if name == "core" else 2)
            conns[name] = conn
        previous = original["sources"].copy()
        for when, key, core, expanded, sizes in admissions(stress):
            if segments.month(when*US) != catalog["active"]["month"]:
                conns["monthly"].close()
                start = time.perf_counter()
                catalog = segments.rollover(cat, catalog, when*US)
                stats["monthly"]["rollover_s"] = round(time.perf_counter()-start, 4)
                segments.summary(previous, catalog["sealed"][-1]["sources"])
                active = cat.parent / catalog["active"]["name"]
                conns["monthly"] = opened.enter_context(archive.connect(active, write=True))
                archive.configure_writer(conns["monthly"], version=2)
            for name, db in conns.items():
                if name == "core" and core is None:
                    continue
                file = active if name == "monthly" else paths[name]
                stat = stats[name]
                options = {}
                if name == "monthly":
                    options = dict(after_id=catalog["active"]["after_id"], previous_retrieved=previous)
                start = time.process_time()
                archive.record(db, file, core if name == "core" else expanded,
                               clock=lambda: (when*US+100)*1000, version=1 if name == "core" else 2,
                               **options)
                stat["cpu"] += time.process_time()-start
                stat["writes"] += 1
                stat["peak_wal"] = max(stat["peak_wal"], archive.wal_size(file))
                stat["peak_db_wal"] = max(stat["peak_db_wal"], archive.size(file))
        opened.close()
        audits = {}
        for name, path in paths.items():
            stat = stats[name]
            stat["mean_writer_cpu_ms"] = round(stat.pop("cpu")*1000/stat["writes"], 3)
            files = segments.inventory(cat, catalog) if name == "monthly" else [path]
            stat["db_bytes"] = sum(f.stat().st_size for f in files)
            stat["growth_mib"] = round((stat["db_bytes"] - stat["initial"])/MIB, 4)
            stat["projected_mib_120d"] = round(stat["growth_mib"]*120/DAYS, 2)
            stat["projected_mib_365d"] = round(stat["growth_mib"]*365/DAYS, 2)
            audit, result = recover(roots[name], path, name == "monthly", 1 if name == "core" else 2)
            checked(audit["prefix_sha256"] == original["history_sha256"] and
                    audit["archive_uuid"] == original["archive_uuid"] and
                    audit["last_sighting_id"] == stat["writes"]+2, "lost history")
            audits[name] = audit
            stat.update(result)
        checked(audits["single"] == audits["monthly"], "layouts disagree")
        return dict(payload=sizes, database=stats, history_equal=True)

def support(lead, age, horizon, *, hole=False):
    """One synthetic Lodge capture. Use the existing archive gate and study selector."""
    cutoff, start, end = match.window("2027-01-20", "night", lead)
    retrieved = cutoff - age*match.HOUR
    stamp = int(retrieved.timestamp())*US
    payload = accepted_payload("hrdps", stamp)
    for row in payload:
        for name in fmt.POINT_FIELDS:
            row["hourly"][name] = [0]*horizon + [None]*(48-horizon)
    if hole:
        payload[0]["hourly"][SOLID][int((end-retrieved)/match.HOUR)-1] = None
    revision = fmt.unpack(packet("hrdps", stamp, payload=payload))["revision"]
    errors = []
    evidence = gates.point_evidence("hrdps", revision, stamp, True, errors)
    row = revision["points"]["lodge"]["response"]
    data = row["hourly"]
    point = [row[k] for k in ("latitude", "longitude", "elevation")]
    spec = dict(cell=point, version="unknown", source="synthetic")
    hours = []
    for i, t in enumerate(data["time"]):
        wind = data["wind_speed_10m"][i]
        hours.append(dict(end=datetime.fromtimestamp(t, timezone.utc).isoformat(),
                          snow_cm=data["snowfall"][i], solid_mm=data[SOLID][i],
                          total_mm=data["precipitation"][i], air_c=data["temperature_2m"][i],
                          wind_ms=None if wind is None else wind/3.6))
    task = dict(site="lodge", product="capture")
    capture = dict(**task, **spec, model="HRDPS", rights="synthetic", id=1,
                   point=point, init=None, published=None, retrieved=retrieved.isoformat(),
                   ingested=(retrieved+timedelta(microseconds=100)).isoformat(),
                   hours=hours, water_kind="independent_solid", water_source=SOLID)
    plan = dict(format="forecast-1", scope="synthetic", forecasts=[capture],
                sites={"lodge": dict(point=point, HRDPS=spec)})
    match.validate(plan)
    audit, selected = match.select(plan, task, "HRDPS", cutoff, start, end)
    return dict(gate=not errors, common=evidence["lodge"]["common_near_numeric"],
                expected=audit["expected"], snow=audit["reason"],
                water=bool(selected and audit["solid_mm"] is not None and audit["total_mm"] is not None))


def coverage():
    # All scenarios start at the retrieval hour (+0). Vary age in whole hours.
    return dict(by_horizon={h: {lead: sum(support(lead, age, h)["water"] for age in range(1, 7))
                                for lead in (3, 6, 12, 17, 24, 36, 48, 72)}
                            for h in (36, 40, 45, 48)},
                one_missing_solid=support(24, 1, 40, hole=True))


def interruptions():
    """Real local Unix datagrams. Discard the entire undrained synthetic queue on close."""
    wire = packet(PROFILE, START*US, payload=fixtures.response(PROFILE, START, 22, stress=True))
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"scratch.sqlite"
        address = str(Path(tmp)/"test.sock")
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as rx, \
                socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as tx:
            rx.bind(address)
            tx.setblocking(False)
            tx.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 256*1024)
            refused = 0
            for _ in range(128):
                try:
                    tx.sendto(wire, address)
                except BlockingIOError:
                    refused += 1
        archive.create(path, 2, "00000000-0000-4000-8000-000000000001")
        with archive.connect(path, write=True) as writer, archive.connect(path) as reader:
            archive.configure_writer(writer, version=2)
            reader.execute("BEGIN")
            reader.execute("SELECT count(*) FROM sighting").fetchone()
            for i in range(100):
                t = START+i*21600
                msg = packet(PROFILE, t*US, payload=fixtures.response(PROFILE, t, i, stress=True))
                try:
                    archive.record(writer, path, msg, version=2, clock=lambda: t*US*1000)
                except archive.Paused as exc:
                    checked(str(exc) == "wal_reader_held", "wrong pause")
                    break
            else:
                raise AssertionError("reader did not block checkpoint")
            wal = archive.wal_size(path)
            reader.rollback()
            # A later, independently simulated due capture. No replay of rejected frame.
            archive.record(writer, path, packet(PROFILE, (t+21600)*US), version=2,
                           clock=lambda: (t+21600)*US*1000)
            n, gaps = writer.execute("SELECT count(*), count(gap_before_seconds) FROM sighting").fetchone()
            checked(n == i+1 and gaps == 1, "commits before pause lost or gap missing")
            pages = writer.execute("PRAGMA max_page_count").fetchone()[0]
            checked(pages*archive.PAGE_SIZE == archive.BUDGET-archive.WAL_RESERVE, "page budget")
        return dict(datagram_bytes=len(wire), offered=128, refused=refused,
                    admitted_lost_on_close=128-refused, before_pause=i, wal_bytes=wal,
                    committed_after_resume=n, gaps=gaps, max_pages=pages)


def planning(nominal, high):
    """Recompute encrypted factors from prior synthetic physical repository measurements."""
    rows = defaultdict(list)
    with (HERE.parent/"forecast-archive-expansion"/"restic-growth-cycles.csv").open() as f:
        for record in csv.DictReader(f):
            rows[record["layout"]].append(record)
    results = {}
    for layout, key in (("monthly", "monthly"), ("single", "v2-continuous"), ("core", "v1-continuous")):
        sample = rows[key]
        checked(len(sample) == 43, "missing prior evidence")
        ratio = int(sample[-1]["repository"])/int(sample[-1]["logical_input"])
        results[layout] = {"prior_factor": round(ratio, 4)}
        for name, run, fraction in (("nominal", nominal, 0.85), ("high", high, 0.95)):
            stats = run["database"][layout]
            total = stats["projected_mib_120d"]
            transfer = fraction*total
            results[layout][name] = dict(projected_encrypted_120d_mib=round(total*ratio, 2),
                                         full_mib=round(transfer, 2),
                                         recurring_gib_30d=round(transfer*1440/1024, 2),
                                         transfer_s={v: round(transfer/v, 2) for v in (0.5, 1, 5)})
    return results


def main():
    os.umask(0o077)
    nominal, high = compare(False), compare(True)
    for run in (nominal, high):
        run["mean_body_kib_day"] = {
            n: round(sum(run["payload"][key]["body_bytes"] for key in
                         (f"ifs_{n}", f"hrdps_{n}", f"{PROFILE}_34")) / DAYS / 1024, 2)
            for n in (3, 5, 7, 9)}
    print(json.dumps(dict(nominal=nominal, high=high, projected=planning(nominal, high),
                          age_sweep=coverage(), interruptions=interruptions(),
                          environment=dict(machine=platform.machine(), os_page=os.sysconf("SC_PAGESIZE"),
                                           python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                                           process_peak_kib_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)),
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
