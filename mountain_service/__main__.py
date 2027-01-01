"""Run the local API, validate a source once, or manage database snapshots."""

import argparse
import fcntl
import logging
import os
import re
import signal
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from threading import Event, Thread

from . import __version__, store
from .cameras import DRIVEBC
from .api import LocalAPI, coverage
from .backcountry import Backcountry
from .collect import Collector, FetchError, fetch_html, fetch_json, sample
from .sources import NELSON_CS, RESORT_SNOW, RESORT_WEATHER, SOURCES

REPOSITORY = Path(__file__).resolve().parents[1]
COLLECTABLE = {**SOURCES, DRIVEBC.key: DRIVEBC}
PROVIDERS = sorted({source.provider for source in COLLECTABLE.values()})


class DatabaseInUse(ValueError):
    pass


def private_path(value):
    path = Path(value).expanduser().resolve()
    if path.is_relative_to(REPOSITORY):
        raise ValueError("Database and backup paths must be outside the repository")
    return path


@contextmanager
def service_lock(path):
    with Path(str(path) + ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise DatabaseInUse("A service or maintenance command already owns this database") from exc
        yield


def edge_origin(value):
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    match = re.fullmatch(rf"https?://({label}(?:\.{label})*)(?::([1-9][0-9]{{0,4}}))?", value)
    if not match or len(match[1]) > 253 or (match[2] and int(match[2]) > 65535):
        raise argparse.ArgumentTypeError("Use a canonical HTTP(S) origin with a DNS name or IPv4 address")
    if (value.startswith("https://") and match[2] == "443"
            or value.startswith("http://") and match[2] == "80"):
        raise argparse.ArgumentTypeError("Omit the default HTTP or HTTPS port")
    return value


def frame_origin_pair(value):
    dashboard, separator, parent = value.partition("=")
    if not separator:
        raise argparse.ArgumentTypeError("Use DASHBOARD_ORIGIN=HOME_ASSISTANT_ORIGIN")
    return edge_origin(dashboard), edge_origin(parent)


def serve(path, port, enabled, origins, frame_origins=(), *, whitewater_webcams=False,
          archive_socket=None, whitewater_clock_confirmed=False, archive_options=None,
          avcan_bulletin=False, avcan_sherpa=False, automatic_bulletin=False):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with service_lock(path):
        store.prepare(path)
        stop, failed = Event(), Event()
        sender = None
        if archive_socket:
            from .archive_writer import Sender
            sender = Sender(archive_socket, **(archive_options or {}))
        collector = Collector(path, [source for key, source in COLLECTABLE.items() if key in enabled],
                              archive_sender=sender)

        def stop_service(signum, frame):
            stop.set()
            collector.wake.set()

        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, stop_service)
        worker = Thread(target=collector.run, args=(stop, failed), daemon=True)
        with LocalAPI(port, path, enabled, failed, time.time, collector=collector,
                      origins=origins, frame_origins=frame_origins, whitewater_webcams=whitewater_webcams,
                      whitewater_clock_confirmed=whitewater_clock_confirmed,
                      backcountry=Backcountry(time.time, bulletins=avcan_bulletin, sherpa=avcan_sherpa,
                                              automatic=automatic_bulletin)) as api:
            logging.info("Local API listening on http://127.0.0.1:%d", api.server_port)
            worker.start()
            try:
                while not stop.is_set():
                    api.handle_request()
            finally:
                stop.set()
                collector.wake.set()
                worker.join(timeout=30)


def probe(source):
    start = datetime.now(timezone.utc)
    fetch = fetch_html if source in (RESORT_SNOW, RESORT_WEATHER) else fetch_json
    data = sample(source, start, time.time, fetch)
    status = {"source": source.key, "checked_at": store.iso(time.time()), "status": "no_data"}
    if data is not None:
        status["status"] = "validated_response"
        if source.kind == "forecast":
            status["points"] = {
                name: {"returned_point": point["returned_point"],
                       "coverage": coverage(point["times"], point["values"], int(start.timestamp()) // 3600 * 3600)}
                for name, point in data["points"].items()
            }
        elif source.key == NELSON_CS.key:
            status["accepted_count"] = len(data)
            status["latest_valid_at"] = max(row["valid_at"] for row in data)
        elif source == RESORT_SNOW:
            status["available_fields"] = [key for key, value in data["values"].items() if value is not None]
        elif source == RESORT_WEATHER:
            status["available_stations"] = [key for key, value in data["stations"].items() if value]
        else:
            status["valid_profiles"] = sum(row is not None for row in data["crossings"])
            status["max_crossings"] = max(len(row) for row in data["crossings"] if row is not None)
            status["returned_point"] = data["returned_grid_point"]
    print(store.encode(status))
    return int(data is None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    local = commands.add_parser("serve", help="run the loopback API and scheduled collection")
    local.add_argument("--db", required=True)
    local.add_argument("--port", type=int, default=8765)
    local.add_argument("--collect", choices=COLLECTABLE, action="append", default=[])
    local.add_argument("--avcan-bulletin", action="store_true",
                       help="enable temporary private Avalanche Canada bulletin display")
    local.add_argument("--automatic-bulletin", action="store_true",
                       help="let a visible Overview request guidance (requires --avcan-bulletin)")
    local.add_argument("--avcan-sherpa", action="store_true",
                       help="enable temporary private Sherpa meteogram display")
    local.add_argument("--allow-origin", type=edge_origin, action="append", default=[],
                       help="exact browser origin for an approved private reverse proxy")
    local.add_argument("--allow-frame", type=frame_origin_pair, action="append", default=[],
                       metavar="DASHBOARD_ORIGIN=HOME_ASSISTANT_ORIGIN",
                       help="allow an approved Home Assistant ancestor for this dashboard origin")
    inspect = commands.add_parser("probe", help="perform one live request and print coverage only")
    inspect.add_argument("source", choices=SOURCES)
    for name in ("backup", "restore"):
        command = commands.add_parser(name)
        command.add_argument("source")
        command.add_argument("destination")
    resume = commands.add_parser("resume", help="clear a 401/403 stop after access has been confirmed")
    resume.add_argument("--db", required=True)
    resume.add_argument("provider", choices=PROVIDERS)
    requalify = commands.add_parser("resume-expanded-points", help="clear rejected expanded request shapes")
    requalify.add_argument("--db", required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    os.umask(0o077)
    try:
        if args.command == "serve":
            serve(private_path(args.db), args.port, set(args.collect), args.allow_origin, args.allow_frame,
                  whitewater_webcams=os.environ.get("MOUNTAIN_WHITEWATER_WEBCAMS") == "1",
                  archive_socket=os.environ.get("MOUNTAIN_FORECAST_ARCHIVE_SOCKET"),
                  archive_options={
                      "expanded_profile": os.environ.get("MOUNTAIN_ARCHIVE_GFS") == "1",
                      "expanded_points": os.environ.get("MOUNTAIN_ARCHIVE_POINT_EXTRAS") == "1",
                      "pin": os.environ.get("MOUNTAIN_ARCHIVE_RUNTIME_COMMIT", ""),
                      "identifier": os.environ.get("MOUNTAIN_ARCHIVE_UUID", ""),
                  },
                  whitewater_clock_confirmed=os.environ.get("MOUNTAIN_WHITEWATER_CLOCK_CONFIRMED") == "1",
                  automatic_bulletin=args.automatic_bulletin,
                  avcan_bulletin=args.avcan_bulletin, avcan_sherpa=args.avcan_sherpa)
        elif args.command == "probe":
            return probe(SOURCES[args.source])
        elif args.command == "resume-expanded-points":
            path = private_path(args.db)
            with service_lock(path):
                store.prepare(path)
                with store.connect(path, write=True) as db, db:
                    db.execute("DELETE FROM expanded_request_rejection")
        elif args.command == "resume":
            path = private_path(args.db)
            with service_lock(path), store.connect(path, write=True) as db, db:
                store.validate(db)
                db.execute("DELETE FROM provider_control WHERE provider = ? AND blocked = 1", (args.provider,))
        else:
            target = private_path(args.destination)
            with service_lock(target):
                store.copy_database(private_path(args.source), target)
    except (FetchError, OSError, sqlite3.Error, ValueError) as exc:
        if args.command == "serve" and not isinstance(exc, DatabaseInUse):
            logging.error("Service startup failed (%s)", type(exc).__name__)
        else:
            logging.error("%s: %s", args.command, exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
