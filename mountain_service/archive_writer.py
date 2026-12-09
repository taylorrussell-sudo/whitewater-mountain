"""Bounded local handoff and independent SQLite archive writer."""

import fcntl
import json
import re
import logging
import os
import shutil
import socket
import sqlite3
import stat
import time
import uuid
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

from . import archive, archive_format, store

STATUS_INTERVAL = 60
PIN = re.compile(r"[0-9a-f]{40}")


def expanded_compatibility():
    return {"application_id": archive.APP_ID, "schema_version": archive.EXPANDED_VERSION,
            "accepted_handoffs": [archive.HANDOFF_CONTRACT, archive_format.CONTRACT],
            "backup_contract": 2}


def writer_identity(pin, identifier):
    if not PIN.fullmatch(pin) or str(uuid.UUID(identifier)) != identifier:
        raise ValueError("Expected the exact archive runtime pin and UUID")
    return {**expanded_compatibility(), "runtime_commit": pin, "archive_uuid": identifier}



class Sender:
    """Collector-owned, best-effort Unix datagrams. Never waits for a writer."""

    def __init__(self, address, *, expanded_profile=False, expanded_points=False, pin="", identifier=""):
        self.address = os.fspath(address)
        self.expanded_profile = expanded_profile
        self.expanded_points = expanded_points
        self.required = None
        if expanded_profile or expanded_points:
            try:
                self.required = writer_identity(pin, identifier)
            except ValueError:
                logging.error("Expanded archive disabled because the runtime pin or UUID is invalid")
        self.socket = None
        self.drops = Counter()
        self.next_report = 0

    def expanded_ready(self, source):
        enabled = self.expanded_profile if source.key == archive_format.PROFILE else self.expanded_points
        if not enabled:
            return False
        try:
            address = Path(self.address)
            if address.name != "ingest.sock" or self.required is None:
                raise ValueError("Missing expanded handoff configuration")
            status_path = address.with_name("status.json")
            archive.private(address.parent, directory=True)
            if archive.private(status_path).st_size > 16 * 1024:
                raise ValueError("Oversized writer status")
            status = json.loads(status_path.read_text())
            endpoint = address.lstat()
            age = time.time() - store.utc(status["report_at"]).timestamp()
            if (not stat.S_ISSOCK(endpoint.st_mode) or endpoint.st_uid != os.geteuid()
                    or stat.S_IMODE(endpoint.st_mode) != 0o600
                    or status["socket"] != [endpoint.st_dev, endpoint.st_ino]
                    or status["compatibility"] != self.required
                    or status["status"] != "ready" or not 0 <= age <= 2 * STATUS_INTERVAL):
                raise ValueError("Writer is unavailable or incompatible")
        except (AttributeError, OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
            self.drops[source.key, "incompatible_writer"] += 1
            return False
        return True

    def offer(self, source, request, data, retrieved_us):
        self._offer(source, lambda: archive.envelope(source, request, data, retrieved_us))

    def offer_expanded(self, source, request, payload, retrieved_us, *, baseline=None):
        if not self.expanded_ready(source):
            return False
        return self._offer(source, lambda: archive_format.packet(
            source.key, request, payload, retrieved_us, baseline=baseline))

    def _offer(self, source, encode):
        try:
            message = encode()
            if len(message) > archive.MAX_ENVELOPE:
                self.drops[source.key, "oversized"] += 1
                return False
            if self.socket is None:
                with ExitStack() as cleanup:
                    sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM | socket.SOCK_NONBLOCK)
                    cleanup.callback(sock.close)
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 256 * 1024)
                    self.socket = sock
                    cleanup.pop_all()
            self.socket.sendto(message, self.address)
            return True
        except archive_format.Oversized:
            self.drops[source.key, "oversized"] += 1
        except BlockingIOError:
            self.drops[source.key, "queue_full"] += 1
        except OSError:
            self.drops[source.key, "writer_unavailable"] += 1
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
            self.drops[source.key, "invalid_envelope"] += 1
        return False

    def report_drops(self):
        now = time.monotonic()
        if self.drops and now >= self.next_report:
            self.next_report = now + 60
            logging.warning("Forecast archive handoff drops since last report: %s",
                            store.encode({f"{source}/{reason}": count
                                          for (source, reason), count in sorted(self.drops.items())}))
            self.drops.clear()


def error_code(exc):
    code = getattr(exc, "sqlite_errorcode", 0) & 0xff
    if code in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
        return "database_locked"
    if code == sqlite3.SQLITE_FULL:
        return "capacity_or_disk_full"
    return "check_database_and_permissions"


class Writer:
    def __init__(self, path, budget=archive.BUDGET, free_floor=archive.FREE_FLOOR, *,
                 version=archive.VERSION, pin=None):
        self.path = path
        if version not in archive.READ_VERSIONS or (version == archive.EXPANDED_VERSION) != bool(pin):
            raise ValueError("Writer schema and runtime pin disagree")
        if pin and not PIN.fullmatch(pin):
            raise ValueError("Expected a full archive runtime commit")
        self.version = version
        self.pin = pin
        self.compatibility = None
        self.endpoint = None
        self.budget = budget
        self.free_floor = free_floor
        self.state = "starting"
        self.drops = Counter()
        self.sources = {}
        self.next_status = 0

    def publish(self, *, force=False):
        now = time.time()
        if not force and time.monotonic() < self.next_status:
            return
        self.next_status = time.monotonic() + STATUS_INTERVAL
        try:
            sources = {key: {**self.sources.get(key, {}),
                             "coverage": self.coverage(key, now)} for key in archive.SOURCES}
            archive.atomic_json(self.path.parent / "status.json", {
                "status": self.state, "report_at": store.iso(now),
                "compatibility": self.compatibility, "socket": self.endpoint,
                "combined_bytes": archive.size(self.path), "budget_bytes": self.budget,
                "free_bytes": shutil.disk_usage(self.path.parent).free,
                "sources": sources, "writer_drops_since_start": dict(self.drops),
            }, durable=False)
        except OSError:
            logging.warning("Forecast archive status could not be written")

    def coverage(self, key, now):
        last = self.sources.get(key, {}).get("last_retrieved_us")
        if last is None:
            return "no_capture"
        if now - last / 1_000_000 >= 2 * archive.SOURCES[key].interval:
            return "cadence_gap"
        return "recent_capture"

    def serve(self, address, stop):
        archive.private(self.path.parent, directory=True)
        if address.parent != self.path.parent or address.name != "ingest.sock":
            raise ValueError("Use ingest.sock in the private archive state directory")
        lock = address.with_name("writer.lock")
        fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "rb") as guard, socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            archive.private(lock)
            fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if os.path.lexists(address):
                info = address.lstat()
                if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.geteuid():
                    raise ValueError("Unsafe archive socket entry")
                address.unlink()
            sock.bind(str(address))
            try:
                address.chmod(0o600)
                endpoint = address.lstat()
                self.endpoint = [endpoint.st_dev, endpoint.st_ino]
                self.publish(force=True)
                sock.settimeout(2)
                self.run(sock, stop)
            finally:
                address.unlink()

    def run(self, sock, stop):
        with ExitStack() as connection:
            db = None
            while not stop.is_set():
                try:
                    payload = sock.recv(archive.MAX_ENVELOPE + 1)
                except socket.timeout:
                    payload = None
                before = self.state
                try:
                    if db is None:
                        db = self.open(connection)
                        self.state = "ready"
                    if payload is not None:
                        result = archive.record(db, self.path, payload, budget=self.budget,
                                                free_floor=self.free_floor, version=self.version)
                        archive.advance_watermarks(self.sources, *result)
                        self.state = "ready"
                    elif self.version == archive.EXPANDED_VERSION and self.state != "ready":
                        archive.require_capacity(db, self.path, budget=self.budget,
                                                 free_floor=self.free_floor, version=self.version)
                        self.state = "ready"
                except archive.InvalidEnvelope:
                    self.failed("invalid_envelope", True)
                except archive.Paused as exc:
                    self.failed(str(exc), payload is not None)
                except (OSError, sqlite3.Error, ValueError) as exc:
                    self.failed(error_code(exc), payload is not None)
                    if db is None or self.state == "check_database_and_permissions":
                        connection.close()
                        db = None
                self.publish(force=self.state != before)
            self.state = "stopped"
            self.publish(force=True)

    def open(self, connection):
        if shutil.disk_usage(self.path.parent).free < self.free_floor + archive.WAL_RESERVE:
            raise archive.Paused("low_disk")
        archive.prepare(self.path, version=self.version)
        archive.check_files(self.path)
        db = connection.enter_context(archive.connect(self.path, write=True))
        archive.configure_writer(db, version=self.version)
        if self.pin:
            self.compatibility = writer_identity(self.pin, archive.validate(db, versions=(self.version,)))
        self.sources = archive.watermarks(db)
        return db

    def failed(self, reason, had_capture):
        if had_capture:
            self.drops[reason] += 1
        if self.state != reason:
            logging.warning("Forecast archive writer status: %s", reason)
        self.state = reason
