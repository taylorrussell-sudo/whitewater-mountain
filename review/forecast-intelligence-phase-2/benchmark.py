"""Measure isolated archive costs with full-horizon, invented weather.

Run as a module from the checkout, one mode per process.
"""

import argparse
import json
import random
import resource
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from mountain_service import archive, archive_backup
from mountain_service.sources import HRDPS, IFS
from mountain_service.tests.test_service import ANCHOR, forecast


def report(**values):
    print(json.dumps(values, sort_keys=True))


def run(mode, days):
    rng = random.Random(1202)
    cpu = time.process_time()
    elapsed = time.monotonic()
    count = days * 16
    max_wire = 0
    max_combined = 0
    with TemporaryDirectory() as directory:
        path = Path(directory) / "archive.sqlite"
        archive.prepare(path)
        with archive.connect(path, write=True) as db:
            archive.configure_writer(db)
            for cycle in range(days * 8):
                at = ANCHOR + IFS.interval * cycle
                now = datetime.fromtimestamp(at, timezone.utc)
                for source in (IFS, HRDPS):
                    payload = forecast(at, source.hours)
                    for point in payload:
                        hourly = point["hourly"]
                        hourly["temperature_2m"] = [rng.randint(-180, 80) / 10 for _ in hourly["time"]]
                        hourly["wind_speed_10m"] = [rng.randrange(450) / 10 for _ in hourly["time"]]
                        hourly["snowfall"] = [0 if rng.random() < 0.7 else rng.randrange(40) / 10
                                              for _ in hourly["time"]]
                    data = source.normalize(payload, now)
                    if mode != "baseline":
                        message = archive.envelope(source, source.url(now), data, at * 1_000_000)
                        max_wire = max(max_wire, len(message))
                    if mode == "write":
                        archive.record(db, path, message)
                        max_combined = max(max_combined, archive.size(path))
            report(mode=mode, captures=count, cpu_s=round(time.process_time() - cpu, 3),
                   elapsed_s=round(time.monotonic() - elapsed, 3), max_rss_kib=resource.getrusage(0).ru_maxrss,
                   max_wire_bytes=max_wire, max_database_and_wal_bytes=max_combined)
            if mode == "write":
                with TemporaryDirectory() as output:
                    elapsed = time.monotonic()
                    archive_backup.snapshot(path, Path(output))
                    seconds = time.monotonic() - elapsed
                    snapshot_bytes = (Path(output) / archive_backup.DATABASE).stat().st_size
                    elapsed = time.monotonic()
                    archive_backup.verify(Path(output))
                    report(snapshot_bytes=snapshot_bytes, sqlite_backup_s=round(seconds, 3),
                           local_verify_s=round(time.monotonic() - elapsed, 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("baseline", "encode", "write"))
    parser.add_argument("--days", type=int, default=365)
    args = parser.parse_args()
    run(args.mode, args.days)
