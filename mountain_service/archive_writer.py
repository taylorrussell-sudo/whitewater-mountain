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

from . import archive, archive_format, archive_segments, store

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
        self.monthly = path.name == archive_segments.CATALOG
        self.state_directory = path.parent.parent if self.monthly else path.parent
        self.active_path = path
        self.catalog = None
        self.outage_started = None
        self.capacity_advisory = False
        if self.monthly and version != archive.EXPANDED_VERSION:
            raise ValueError("Monthly archive requires the pinned dual-format writer")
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
            capacity = {}
            if self.catalog is not None:
                sealed_bytes = sum(entry["bytes"] for entry in self.catalog["sealed"])
                active_bytes = archive.size(self.active_path)
                total = sealed_bytes + active_bytes
                free = shutil.disk_usage(self.path.parent).free
                reserve = archive.FREE_FLOOR + 2 * total
                advisory = free - reserve < 3 * archive_segments.RUNWAY_BYTES or (
                    self.budget - active_bytes < self.budget // 10)
                if advisory and not self.capacity_advisory:
                    logging.warning("Monthly forecast archive capacity advisory. Check active limit and restore headroom.")
                self.capacity_advisory = advisory
                capacity = {"layout": archive_segments.LAYOUT, "active_month": self.catalog["active"]["month"],
                            "sealed_segments": len(self.catalog["sealed"]), "aggregate_bytes": total,
                            "restore_and_staging_reserve_bytes": reserve,
                            "capacity_advisory": advisory}
            archive.atomic_json(self.state_directory / "status.json", {
                "status": self.state, "report_at": store.iso(now),
                "compatibility": self.compatibility, "socket": self.endpoint,
                "combined_bytes": archive.size(self.active_path), "budget_bytes": self.budget,
                "possible_loss_since": self.outage_started, **capacity,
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
        archive.private(self.state_directory, directory=True)
        if address.parent != self.state_directory or address.name != "ingest.sock":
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
                logging.warning("Replacing a leftover archive socket. Check source gaps since the last writer report.")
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
            payload = None
            while not stop.is_set():
                if payload is None:
                    try:
                        payload = sock.recv(archive.MAX_ENVELOPE + 1)
                    except socket.timeout:
                        pass
                before = self.state
                preparing = True
                try:
                    now_us = time.time_ns() // 1000
                    if self.catalog is not None and archive_segments.month(now_us) > self.catalog["active"]["month"]:
                        connection.close()
                        db = None
                    if db is None:
                        db = self.open(connection, now_us)
                        self.state = "ready"
                    preparing = False
                    if payload is not None:
                        after_id = self.catalog["active"]["after_id"] if self.monthly else 0
                        result = archive.record(db, self.active_path, payload, budget=self.budget,
                                                free_floor=self.free_floor, version=self.version,
                                                after_id=after_id, previous_retrieved=self.sealed_watermark,
                                                clock=lambda: now_us * 1000)
                        archive.advance_watermarks(self.sources, *result)
                        self.state = "ready"
                    elif self.version == archive.EXPANDED_VERSION and self.state != "ready":
                        archive.require_capacity(db, self.active_path, budget=self.budget,
                                                 free_floor=self.free_floor, version=self.version)
                        self.state = "ready"
                except archive.InvalidEnvelope:
                    self.failed("invalid_envelope", True)
                except archive.Paused as exc:
                    self.failed(str(exc), payload is not None and not (preparing and self.monthly))
                except (OSError, sqlite3.Error, ValueError, KeyError, TypeError) as exc:
                    self.failed(error_code(exc), payload is not None and not (preparing and self.monthly))
                    if preparing or self.state == "check_database_and_permissions":
                        connection.close()
                        db = None
                if self.state == "ready" and before not in ("ready", "starting"):
                    logging.warning("Forecast archive writer resumed after possible loss since %s",
                                    self.outage_started)
                    self.outage_started = None
                self.publish(force=self.state != before)
                if preparing and self.monthly and db is None and payload is not None:
                    # Retain the frame across retry. The sender remains nonblocking
                    # and reports any subsequent backlog overflow.
                    stop.wait(2)
                else:
                    payload = None
            if payload is not None:
                self.failed("shutdown_with_uncommitted_capture", True)
            self.state = "stopped"
            self.publish(force=True)

    def open(self, connection, now_us):
        if shutil.disk_usage(self.path.parent).free < self.free_floor + archive.WAL_RESERVE:
            raise archive.Paused("low_disk")
        self.sealed_watermark = {}
        if self.monthly:
            # Also resolves interrupted publication where rename succeeded but
            # directory sync failed. Never write before it is durable.
            archive.sync_directory(self.path.parent)
            catalog = archive_segments.load(self.path)
            archive_segments.writer_inventory(self.path, catalog, verify=self.catalog is None)
            self.catalog = archive_segments.rollover(self.path, catalog, now_us, free_floor=self.free_floor)
            self.active_path = self.path.parent / self.catalog["active"]["name"]
            for entry in self.catalog["sealed"]:
                archive_segments.summary(self.sealed_watermark, entry["sources"])
        else:
            archive.prepare(self.path, version=self.version)
        archive.check_files(self.active_path)
        with ExitStack() as opened:
            db = opened.enter_context(archive.connect(self.active_path, write=True))
            identifier = archive.validate(db, versions=(self.version,))
            if self.monthly:
                if identifier != self.catalog["archive_uuid"]:
                    raise ValueError("Active segment UUID differs")
                archive_segments.validate_ids(db, self.catalog["active"]["after_id"])
            archive.configure_writer(db, version=self.version)
            self.sources = {key: value.copy() for key, value in self.sealed_watermark.items()}
            archive_segments.summary(self.sources, archive.watermarks(db))
            connection.enter_context(opened.pop_all())
        if self.pin:
            self.compatibility = writer_identity(self.pin, identifier)
        return db

    def failed(self, reason, had_capture):
        if self.outage_started is None:
            self.outage_started = store.iso(time.time())
        if had_capture:
            self.drops[reason] += 1
        if self.state != reason:
            logging.warning("Forecast archive writer status: %s", reason)
        self.state = reason
