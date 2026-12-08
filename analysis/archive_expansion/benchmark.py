"""Bounded synthetic benchmark. Writes only inside a new temporary directory."""

import argparse
import json
import resource
import shutil
import socket
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from mountain_service import archive, archive_backup
from . import database, fixtures, format, handoff, qualification

MIB = 1024**2


def create_fixture(root):
    old = root / "original.sqlite"
    archive.prepare(old)
    with archive.connect(old, write=True) as conn:
        archive.configure_writer(conn)
        for key in format.POINT_MODELS:
            archive.record(conn, old, fixtures.legacy_packet(key))
    stage = root / "v1"
    stage.mkdir(mode=0o700)
    expected = archive_backup.snapshot(old, stage)
    path = root / "expanded.sqlite"
    qualification.verified_copy(stage, path, pin=fixtures.PIN_V1, verified_pin=fixtures.PIN_V1,
                                expected=expected)
    return path


def benchmark(days, stress, manual, near_mib):
    with TemporaryDirectory(prefix="wmfa-bench-") as scratch:
        root = Path(scratch)
        path = create_fixture(root)
        rate = {"ifs": 8 + manual, "hrdps": 8 + manual, format.PROFILE: 4 + manual}
        results = {key: dict(captures=0, provider_bytes_max=0, json_bytes_max=0,
                             datagram_bytes_max=0, collector_cpu_ms=0, writer_cpu_ms=0)
                   for key in rate}
        initial = archive.bytes_at(path)
        started = time.monotonic()
        wal_peak, day = 0, 0
        captured_total = 0
        with archive.connect(path, write=True) as db:
            database.open_writer(db)
            while day < days or (near_mib and archive.bytes_at(path) < near_mib * MIB):
                for key, n in rate.items():
                    for i in range(n):
                        ordinal = day * n + i
                        request, payload, retrieved = fixtures.captures(key, ordinal, stress=stress)
                        row = results[key]
                        begin = time.process_time()
                        message = format.packet(key, request, payload, retrieved)
                        row["collector_cpu_ms"] += (time.process_time() - begin) * 1000
                        begin = time.process_time()
                        database.record(db, path, message)
                        row["writer_cpu_ms"] += (time.process_time() - begin) * 1000
                        row["captures"] += 1
                        row["provider_bytes_max"] = max(row["provider_bytes_max"],
                                                        len(format.canonical(payload)))
                        row["json_bytes_max"] = max(row["json_bytes_max"],
                                                    len(format.decode_zlib(message[len(format.MAGIC):])))
                        row["datagram_bytes_max"] = max(row["datagram_bytes_max"], len(message))
                        wal_peak = max(wal_peak, archive.wal_size(path))
                        captured_total += 1
                day += 1
            ingest_wall = time.monotonic() - started
            burst = None
            if not near_mib:
                burst = burst_fixture(db, path)
            before_snapshot = {"db_bytes": archive.bytes_at(path), "wal_bytes": archive.wal_size(path)}
            snapshot_dir = root / "snapshot"
            snapshot_dir.mkdir(mode=0o700)
            start_snapshot = time.monotonic()
            manifest = qualification.snapshot(path, snapshot_dir, fixtures.PIN_V2)
            snapshot_seconds = time.monotonic() - start_snapshot
            restore = root / "restored"
            start_restore = time.monotonic()
            shutil.copytree(snapshot_dir, restore)
            qualification.verify(restore, pin=fixtures.PIN_V2, verified_pin=fixtures.PIN_V2,
                                 expected=manifest)
            restore_seconds = time.monotonic() - start_restore
            snapshot_bytes = archive.bytes_at(snapshot_dir / archive_backup.DATABASE)
            distribution(db, results)
    return {"stress": stress, "manual_batches_per_day": manual, "simulated_days": day,
            "seed_bytes": initial, "snapshots_bytes_each": snapshot_bytes,
            "two_copies_bytes": 2 * snapshot_bytes,
            "snapshot_seconds": snapshot_seconds, "restore_copy_and_verify_seconds": restore_seconds,
            "projected_mib_at_1_3_5_years": [
                round((snapshot_bytes - initial) * 365 * years / day / MIB, 1) for years in (1, 3, 5)],
            "wal_peak_bytes": wal_peak, "before_snapshot": before_snapshot,
            "pipeline_seconds": ingest_wall, "captures_per_second": captured_total / ingest_wall,
            "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "sources": results, "burst": burst}


def distribution(db, results):
    for key, row in results.items():
        row["compressed_revision_count"], row["mean_compressed_revision_bytes"], \
            row["max_compressed_revision_bytes"] = db.execute("""
            SELECT count(*), round(avg(n)), max(n) FROM (
                SELECT DISTINCT r.hash, length(r.payload) AS n FROM revision r
                JOIN sighting s ON s.revision_hash=r.hash WHERE s.source=?)
            """, (key,)).fetchone()
        for field in ("collector_cpu_ms", "writer_cpu_ms"):
            row["mean_" + field] = round(row.pop(field) / row["captures"], 3)


def burst_fixture(db, path):
    address = path.with_name("benchmark.sock")
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as reader, \
            socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sender:
        reader.bind(str(address))
        reader.settimeout(2)
        tx = handoff.Sender(sender)
        rx = handoff.Receiver(db, path)
        message = format.packet(format.PROFILE, *fixtures.captures(format.PROFILE, stress=True))
        start = time.monotonic()
        accepted = sum(tx.offer(format.PROFILE, message, address) for _ in range(128))
        send_ms = (time.monotonic() - start) * 1000
        start = time.monotonic()
        committed = sum(rx.receive(reader) for _ in range(accepted))
        drain_ms = (time.monotonic() - start) * 1000
    return {"offered": 128, "accepted": accepted, "committed": committed,
            "queue_full": tx.drops[format.PROFILE, "queue_full"], "offer_ms": send_ms,
            "drain_ms": drain_ms, "writer_drops": dict(rx.drops)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=14, choices=range(1, 32), metavar="1–31")
    parser.add_argument("--stress", action="store_true")
    parser.add_argument("--manual", type=int, default=0, choices=range(7), metavar="0–6")
    parser.add_argument("--near-mib", type=int, default=0, choices=(0, 480))
    args = parser.parse_args()
    if args.near_mib and not args.stress:
        parser.error("--near-mib requires --stress")
    print(json.dumps(benchmark(args.days, args.stress, args.manual, args.near_mib), indent=2))


if __name__ == "__main__":
    main()
