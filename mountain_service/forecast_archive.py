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

from . import __version__, archive, archive_acceptance, archive_backup, archive_migration, archive_segments, store
from .__main__ import private_path
from .archive_writer import STATUS_INTERVAL, Writer, expanded_compatibility


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("writer", "as-of", "status", "snapshot", "verify", "audit", "identity", "coverage", "prepare-expansion", "prepare-monthly"):
        commands.add_parser(name).add_argument("database", type=Path)
    commands.add_parser("compatibility", help="print runtime, schema and handoff versions")
    for name in ("writer", "snapshot", "verify"):
        mode = commands.choices[name]
        mode.add_argument("--schema", type=int, choices=archive.READ_VERSIONS, default=archive.VERSION)
        mode.add_argument("--runtime-commit")
    commands.choices["snapshot"].add_argument("destination", type=Path)
    for name in ("prepare-expansion", "prepare-monthly"):
        commands.choices[name].add_argument("destination", type=Path)
        commands.choices[name].add_argument("--prefix-id", type=int)
    coverage = commands.choices["coverage"]
    coverage.add_argument("stage", type=int, choices=(1, 2, 3))
    coverage.add_argument("since_us", type=int)
    coverage.add_argument("after_id", type=int)
    coverage.add_argument("through_us", type=int)
    for name in ("audit", "as-of", "identity", "coverage"):
        commands.choices[name].add_argument("--file-owner", type=int)
    commands.choices["audit"].add_argument("--prefix-id", type=int)
    commands.choices["audit"].add_argument("--expanded-since-us", type=int)
    commands.choices["audit"].add_argument("--timeout", type=int, default=archive_migration.AUDIT_TIMEOUT)
    commands.choices["verify"].add_argument("--layout", choices=(archive_segments.LAYOUT,))
    commands.choices["verify"].add_argument("--audit", action="store_true")
    commands.choices["verify"].add_argument("--file-owner", type=int, help="expected restored directory and file UID")
    commands.choices["verify"].add_argument("--group", type=int, help="expected restored directory and file GID")
    replay = commands.choices["as-of"]
    replay.add_argument("source", choices=archive.SOURCES)
    replay.add_argument("cutoff_us", type=int, help="UTC Unix epoch in integer microseconds")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    os.umask(0o077)
    if args.action == "compatibility":
        print(store.encode({"runtime_version": __version__, "application_id": archive.APP_ID,
                            "schema_version": archive.VERSION, "handoff_contract": archive.HANDOFF_CONTRACT,
                            "read_schemas": list(archive.READ_VERSIONS), "produced_handoffs": [1, 2],
                            "expansion": expanded_compatibility(), "staged_acceptance": 1, "monthly_catalog": archive_segments.VERSION}))
        return 0
    try:
        # Resolve the containing directory only through a canonical, private
        # path. Never silently follow a symlink at the database pathname.
        path = args.database.absolute()
        if path != private_path(path):
            raise ValueError("Use a canonical archive path outside the repository")
        if args.action in ("writer", "snapshot", "verify"):
            archive_backup.format_gate(args.schema, args.runtime_commit)
            if (args.action != "verify" and args.runtime_commit
                    and Path(__file__).resolve().parents[1].name != args.runtime_commit):
                raise ValueError("Run the expanded writer or snapshot from the exact pinned runtime directory")
        if args.action == "writer":
            stop = Event()

            def stop_writer(signum, frame):
                stop.set()

            signal.signal(signal.SIGTERM, stop_writer)
            signal.signal(signal.SIGINT, stop_writer)
            writer = Writer(path, version=args.schema, pin=args.runtime_commit)
            writer.serve(writer.state_directory / "ingest.sock", stop)
        elif args.action == "as-of":
            print(store.encode(archive.as_of(path, args.source, args.cutoff_us, owner=args.file_owner)))
        elif args.action == "snapshot":
            destination = args.destination.absolute()
            if destination != private_path(destination):
                raise ValueError("Use a canonical private snapshot directory outside the repository")
            archive_backup.snapshot(path, destination, version=args.schema, runtime_commit=args.runtime_commit)
        elif args.action == "verify":
            manifest = archive_backup.verify(path, owner=args.file_owner, group=args.group,
                                             version=args.schema, runtime_commit=args.runtime_commit, layout=args.layout)
            if args.audit:
                name = archive_segments.CATALOG if args.layout else archive_backup.DATABASE
                archive_migration.audit(path / name, owner=args.file_owner)
            print(store.encode(manifest))
        elif args.action == "identity" and path.name == archive_segments.CATALOG:
            with archive_segments.Reader(path, owner=args.file_owner) as reader:
                print(store.encode(reader.identity()))
        elif args.action == "identity":
            archive.check_files(path, args.file_owner)
            with archive.connect(path) as db:
                db.execute("BEGIN")
                identifier = archive.validate(db, versions=archive.READ_VERSIONS)
                last_id = db.execute("SELECT coalesce(max(id), 0) FROM sighting").fetchone()[0]
                print(store.encode({"archive_uuid": identifier, "schema_version": archive.schema_version(db),
                                    "last_sighting_id": last_id}))
        elif args.action == "coverage" and path.name == archive_segments.CATALOG:
            catalog = archive_segments.load(path, owner=args.file_owner)
            for file in archive_segments.inventory(path, catalog, owner=args.file_owner):
                archive_migration.check_detached(file, args.file_owner)
            with archive_segments.Reader(path, owner=args.file_owner) as reader:
                print(store.encode(archive_acceptance.report(None, args.stage, args.since_us,
                                                             args.after_id, args.through_us, reader=reader)))
        elif args.action == "coverage":
            archive_migration.check_detached(path, args.file_owner)
            with archive.connect(path) as db:
                db.execute("BEGIN")
                archive.validate(db, versions=(archive.EXPANDED_VERSION,))
                print(store.encode(archive_acceptance.report(db, args.stage, args.since_us,
                                                             args.after_id, args.through_us)))
        elif args.action == "audit":
            print(store.encode(archive_migration.audit(path, owner=args.file_owner, timeout=args.timeout,
                                                       prefix_id=args.prefix_id,
                                                       expanded_since_us=args.expanded_since_us)))
        elif args.action in ("prepare-expansion", "prepare-monthly"):
            destination = args.destination.absolute()
            if destination != private_path(destination):
                raise ValueError("Use a canonical private migration stage outside the repository")
            prepare = archive_migration.prepare_monthly if args.action == "prepare-monthly" else archive_migration.prepare
            print(store.encode(prepare(path, destination, prefix_id=args.prefix_id)))
        else:
            directory = path.parent.parent if path.name == archive_segments.CATALOG else path.parent
            status = directory / "status.json"
            archive.private(directory, directory=True)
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
