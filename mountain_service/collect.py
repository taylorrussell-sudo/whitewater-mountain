"""Serial scheduler with persistent per-source and shared provider backoff."""

import json
import logging
import math
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from http.client import HTTPException
from threading import Event, Lock
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import __version__, archive_format, cameras, store, whitewater
from .sources import ARCHIVE_FORECASTS, FREEZING, RESORT_SOURCES

MAX_BODY = 1024 * 1024
HTTP_TIMEOUT = 8
HTTP_BODY_DEADLINE = 15
MANUAL_COOLDOWN = 60
DAILY_WEATHER_REFRESHES = 6
DAY = 86400


class FetchError(Exception):
    def __init__(self, code, policy="retry", retry_after=None):
        super().__init__(code)
        self.code = code
        self.policy = policy
        self.retry_after = retry_after


def retry_after(value, now):
    if value:
        try:
            if value.isascii() and value.isdecimal():
                # Values beyond one hundred years are already a practical stop.
                return now + min(int(value), 100 * 365 * 86400)
            at = parsedate_to_datetime(value)
            return math.ceil((at if at.tzinfo else at.replace(tzinfo=timezone.utc)).timestamp())
        except (ValueError, OSError, OverflowError):
            pass
    return now + 3600


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_response(url, accepted_types, limit):
    request = Request(url, headers={
        "User-Agent": f"Whitewater Mountain Dashboard/{__version__} (private household)",
        "Accept": ", ".join(accepted_types),
    })
    try:
        with build_opener(NoRedirect()).open(request, timeout=HTTP_TIMEOUT) as response:
            if response.headers.get_content_type() not in accepted_types:
                raise FetchError("unexpected_content_type", "interval")
            modified = response.headers.get("Last-Modified")
            deadline = time.monotonic() + HTTP_BODY_DEADLINE
            body = bytearray()
            while len(body) <= limit:
                if time.monotonic() > deadline:
                    raise FetchError("timeout")
                chunk = response.read1(min(65536, limit + 1 - len(body)))
                if not chunk:
                    break
                body.extend(chunk)
            if len(body) > limit:
                raise FetchError("response_too_large", "interval")
    except HTTPError as exc:
        with exc:
            code = exc.code
            if code in (401, 403):
                raise FetchError(f"http_{code}", "stop") from None
            if code == 429 or (code == 503 and exc.headers.get("Retry-After")):
                raise FetchError(f"http_{code}", "provider_wait",
                                 exc.headers.get("Retry-After")) from None
            policy = "retry" if code == 408 or 500 <= code <= 599 else "interval"
            raise FetchError(f"http_{code}", policy) from None
    except TimeoutError:
        raise FetchError("timeout") from None
    except URLError as exc:
        if isinstance(exc.reason, TimeoutError):
            raise FetchError("timeout") from None
        # urllib may wrap a proxy CONNECT denial in URLError.
        if str(exc.reason).startswith("Tunnel connection failed: 403"):
            raise FetchError("proxy_http_403", "stop") from None
        raise FetchError("transport_error") from None
    except (OSError, HTTPException):
        raise FetchError("transport_error") from None
    return bytes(body), modified


def fetch_body(url, accepted_types, limit):
    body, _ = fetch_response(url, accepted_types, limit)
    return body


def fetch_json(url):
    body = fetch_body(url, ("application/json", "application/geo+json"), MAX_BODY)
    try:
        return json.loads(body)
    except (ValueError, RecursionError):
        raise FetchError("invalid_json", "interval") from None


def fetch_html(url):
    return fetch_body(url, ("text/html",), MAX_BODY)


def sample(source, start, clock, fetch):
    return sample_received(source, start, clock, fetch)[0]


def sample_received(source, start, clock, fetch):
    data, received, request, _ = collect_received(source, source.url(start), clock, fetch)
    return data, received, request


def collect_received(source, request, clock, fetch):
    payload = fetch(request)
    received = clock()
    try:
        return source.normalize(payload, datetime.fromtimestamp(received, timezone.utc)), received, request, payload
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError):
        raise FetchError("unexpected_schema", "interval") from None


class Collector:
    def __init__(self, path, sources, clock=time.time, fetch=fetch_json, monotonic=time.monotonic,
                 fetch_image=None, fetch_resort=fetch_html, archive_sender=None):
        self.path = path
        self.sources = sources
        self.clock = clock
        self.fetch = fetch
        self.archive_sender = archive_sender
        self.fetch_resort = fetch_resort
        self.fetch_image = fetch_image or (lambda url: fetch_body(url, ("image/jpeg",), cameras.MAX_IMAGE))
        self.camera_frame = None
        self.next_prune = 0
        self.monotonic = monotonic
        self.wake = Event()
        self.lock = Lock()
        self.refresh_state = "idle"
        self.outcomes = {}
        self.manual_allowed_at = 0

    def refresh_status(self):
        day = int(self.clock()) // DAY
        with store.connect(self.path) as db, self.lock:
            remaining = DAILY_WEATHER_REFRESHES - store.manual_weather_used(db, day)
            return {
                "state": self.refresh_state,
                "outcomes": self.outcomes.copy(),
                "weather_budget": {"limit": DAILY_WEATHER_REFRESHES, "remaining": max(0, remaining),
                                   "resets_at": store.iso((day + 1) * DAY)},
                "retry_in": max(0, math.ceil(self.manual_allowed_at - self.monotonic())),
            }

    def request_refresh(self):
        with self.lock:
            if not self.sources:
                return 409, "no_enabled_sources"
            if self.refresh_state in ("queued", "running"):
                return 409, "refresh_in_progress"
            now = self.monotonic()
            if now < self.manual_allowed_at:
                return 429, "manual_cooldown"
            self.manual_allowed_at = now + MANUAL_COOLDOWN
            self.refresh_state = "queued"
            self.outcomes = {source.key: "queued" for source in self.sources}
            self.wake.set()
            return 202, None

    def cycle(self, stop=None, manual=False):
        now = int(self.clock())
        with store.connect(self.path, write=True) as db:
            if now >= self.next_prune:
                store.prune(db, now)
                self.next_prune = now + 3600
            charged_days = set()
            for source in self.sources:
                if stop is not None and stop.is_set():
                    return
                if manual:
                    with self.lock:
                        self.outcomes[source.key] = "checking"
                outcome = self.refresh_if_due(db, source, charged_days if manual else None)
                if manual:
                    with self.lock:
                        self.outcomes[source.key] = outcome

    def refresh_if_due(self, db, source, charged_days=None):
        now = int(self.clock())
        control = store.control(db, source.provider)
        previous = store.state(db, source.key)
        if control and control["blocked"]:
            return "provider_blocked"
        if control and control["resume_at"] > now:
            return "provider_cooldown"
        if previous and previous["next_due"] > now:
            if previous["error"]:
                return "backoff"
            # Manual checks may advance a healthy forecast or road still without
            # shortening the SWOB cadence or DriveBC's 15-minute minimum.
            spacing = {"open-meteo": MANUAL_COOLDOWN, "drivebc": cameras.MANUAL_SPACING}
            if (charged_days is None or source.provider not in spacing
                    or now < previous["checked"] + spacing[source.provider]):
                return "recently_checked"
            if source.provider == "open-meteo":
                day = now // DAY
                if day not in charged_days:
                    # Reserve before the request, including failed upstream attempts.
                    if not store.charge_manual_weather(db, day, DAILY_WEATHER_REFRESHES):
                        return "weather_budget_exhausted"
                    charged_days.add(day)
        is_resort = source.provider == whitewater.PROVIDER
        if is_resort:
            for other in RESORT_SOURCES:
                last = store.state(db, other.key)
                if last and now < last["checked"] + whitewater.CRAWL_DELAY:
                    return "provider_spacing"
        data = None
        error = None
        cooldown = None
        failures = 0
        delay = source.interval
        start = datetime.fromtimestamp(now, timezone.utc)
        request = source.url(start) if source.kind != "camera" else None
        expanded_request = None
        if source in ARCHIVE_FORECASTS and getattr(self.archive_sender, "expanded_points", False):
            candidate = archive_format.request_for(source.key, start)
            if (not store.expanded_request_rejected(db, candidate)
                    and self.archive_sender.expanded_ready(source)):
                request = expanded_request = candidate
        try:
            if source.kind == "camera":
                payload = self.fetch(cameras.METADATA_URL)
                data = cameras.update(payload, self.camera_frame, int(self.clock()), self.fetch_image)
            else:
                data, received, request, payload = collect_received(
                    source, request, self.clock, self.fetch_resort if is_resort else self.fetch)
            if data is None:
                error = "no_data"
        except cameras.InvalidCamera as exc:
            error = str(exc)
        except FetchError as exc:
            error = exc.code
            if exc.policy == "retry" and source.kind != "camera" and not is_resort:
                failures = min((previous["failures"] if previous else 0) + 1, 12)
                delay = min(source.interval, 60 * (2 ** (failures - 1)))
            elif exc.policy == "stop":
                cooldown = (True, None)
            elif exc.policy == "provider_wait":
                resume = max(int(self.clock()) + 300, retry_after(exc.retry_after, int(self.clock())))
                cooldown = (False, resume)
        if expanded_request and error in {"http_400", "http_404", "http_422",
                                          "unexpected_schema", "no_data"}:
            store.reject_expanded_request(db, expanded_request)
            logging.warning("%s expanded forecast rejected; next eligible request uses core fields", source.key)
        completed = int(self.clock())
        store.save(db, source, completed, data, error, failures, completed + delay, cooldown)
        if self.archive_sender is not None:
            if source == FREEZING and error in (None, "no_data") and getattr(self.archive_sender, "expanded_profile", False):
                # A structurally valid profile can lack sufficient samples for any crossing.
                self.archive_sender.offer_expanded(source, request, payload, int(received * 1_000_000))
            elif error is None and source in ARCHIVE_FORECASTS:
                stamp = int(received * 1_000_000)
                if expanded_request:
                    self.archive_sender.offer_expanded(source, request, payload, stamp, baseline=data)
                else:
                    self.archive_sender.offer(source, request, data, stamp)
        if source.kind == "camera" and error is None:
            with self.lock:
                self.camera_frame = data
        if error:
            logging.warning("%s refresh: %s", source.key, error)
        return "failed" if error else "updated"

    def run(self, stop, failed):
        while not stop.is_set():
            self.wake.clear()
            with self.lock:
                manual = self.refresh_state == "queued"
                if manual:
                    self.refresh_state = "running"
            cycle_failed = False
            try:
                self.cycle(stop, manual)
            except Exception:
                cycle_failed = True
                failed.set()
                logging.error("Collection cycle failed")
            else:
                failed.clear()
            finally:
                if manual:
                    with self.lock:
                        self.refresh_state = "failed" if cycle_failed or stop.is_set() else "complete"
                        for key, outcome in self.outcomes.items():
                            if outcome in ("queued", "checking"):
                                self.outcomes[key] = "interrupted"
            if self.archive_sender is not None:
                self.archive_sender.report_drops()
            if not stop.is_set():
                self.wake.wait(30 if cycle_failed else 5)
