"""Nonblocking datagram transport and loss accounting for the offline fixture."""

import socket
import sqlite3
import zlib
from collections import Counter

from mountain_service import archive, archive_writer
from . import database, format


class Sender:
    def __init__(self, sock):
        sock.setblocking(False)
        self.socket = sock
        self.drops = Counter()

    def offer_capture(self, key, request, payload, retrieved_us, address):
        try:
            message = format.packet(key, request, payload, retrieved_us)
        except format.Oversized:
            self.drops[key, "oversized"] += 1
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError, RecursionError,
                zlib.error):
            self.drops[key, "invalid_envelope"] += 1
        else:
            return self.offer(key, message, address)
        return False

    def offer(self, key, message, address):
        if len(message) > archive.MAX_ENVELOPE:
            self.drops[key, "oversized"] += 1
            return False
        try:
            self.socket.sendto(message, str(address))
        except BlockingIOError:
            self.drops[key, "queue_full"] += 1
        except OSError:
            self.drops[key, "writer_unavailable"] += 1
        else:
            return True
        return False


class Receiver:
    """Exercise real datagrams without an installable or recurring service."""

    def __init__(self, db, path, **bounds):
        database.open_writer(db)
        self.db = db
        self.path = path
        self.bounds = bounds
        self.drops = Counter()
        self.sources = archive.watermarks(db)

    def receive(self, sock):
        data = sock.recv(archive.MAX_ENVELOPE + 1)
        try:
            result = database.record(self.db, self.path, data, **self.bounds)
        except archive.InvalidEnvelope:
            self.drops["invalid_envelope"] += 1
        except archive.Paused as exc:
            self.drops[str(exc)] += 1
        except (OSError, sqlite3.Error, ValueError) as exc:
            self.drops[archive_writer.error_code(exc)] += 1
        else:
            archive.advance_watermarks(self.sources, *result)
            return True
        return False
