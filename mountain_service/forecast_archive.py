"""Operate the private forecast archive locally."""

import argparse
import json
import logging
import os
import signal
import sqlite3
import time
from pathlib import Path
from threading import Event

from . import archive, archive_backup, store
from .__main__ import private_path
from .archive_writer import STATUS_INTERVAL, Writer


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("writer", "as-of", "status", "snapshot", "verify"):
        commands.add_parser(name).add_argument("database", type=Path)
    commands.choices["snapshot"].add_argument("destination", type=Path)
    commands.choices["verify"].add_argument("--file-owner", type=int, help="expected restored file UID")
    replay = commands.choices["as-of"]
    replay.add_argument("source", choices=archive.SOURCES)
    replay.add_argument("cutoff_us", type=int, help="UTC Unix epoch in integer microseconds")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    os.umask(0o077)
    try:
        # Resolve the containing directory only through a canonical, private
        # path. Never silently follow a symlink at the database pathname.
        path = args.database.absolute()
        if path != private_path(path):
            raise ValueError("Use a canonical archive path outside the repository")
        if args.action == "writer":
            stop = Event()

            def stop_writer(signum, frame):
                stop.set()

            signal.signal(signal.SIGTERM, stop_writer)
            signal.signal(signal.SIGINT, stop_writer)
            Writer(path).serve(path.with_name("ingest.sock"), stop)
        elif args.action == "as-of":
            print(store.encode(archive.as_of(path, args.source, args.cutoff_us)))
        elif args.action == "snapshot":
            destination = args.destination.absolute()
            if destination != private_path(destination):
                raise ValueError("Use a canonical private snapshot directory outside the repository")
            archive_backup.snapshot(path, destination)
        elif args.action == "verify":
            print(store.encode(archive_backup.verify(path, owner=args.file_owner)))
        else:
            status = path.with_name("status.json")
            archive.private(path.parent, directory=True)
            archive.private(status)
            health = json.loads(status.read_text())
            age = time.time() - store.utc(health["report_at"]).timestamp()
            health["stale"] = not 0 <= age <= 2 * STATUS_INTERVAL
            print(store.encode(health))
            return int(health["stale"] or health["status"] != "ready")
    except (KeyError, TypeError, OSError, sqlite3.Error, ValueError) as exc:
        logging.error("Forecast archive %s failed (%s)", args.action, type(exc).__name__)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
