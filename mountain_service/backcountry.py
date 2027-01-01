"""Disposable, opt-in Avalanche Canada guidance for the Whitewater Lodge point."""

import json
import re
import struct
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from threading import Lock, Thread, Timer
from urllib.parse import urlencode
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .collect import FetchError, fetch_response, retry_after
from .sources import LODGE
from .store import iso

POINT_URL = "https://avcan-services-api.prod.avalanche.ca/forecasts/en/products/point?" + urlencode({
    "lat": LODGE["latitude"], "long": LODGE["longitude"],
})
SHERPA_URL = ("https://meteograms.avalanche.ca/ac/data/meteograms/HRDPS_snl_mp/"
              "LAMc.{hour:02d}Z_Kootenay.Boundary_Sherpa.png")
ELEVATIONS = {"alp": "Alpine", "tln": "Treeline", "btl": "Below treeline"}
ASPECTS = ("n", "ne", "e", "se", "s", "sw", "w", "nw")
RATINGS = {"low": (1, "Low"), "moderate": (2, "Moderate"), "considerable": (3, "Considerable"),
           "high": (4, "High"), "extreme": (5, "Extreme")}
PACIFIC_CHANGE = datetime(2026, 3, 8, 10, tzinfo=timezone.utc)
IMAGE_LIMIT = 2_500_000


class BulletinText(HTMLParser):
    """Keep readable text and paragraph boundaries from provider markup."""

    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = None

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden = tag
        elif tag in ("p", "li", "br", "h2", "h3", "h4", "div") and not self.hidden:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag == self.hidden:
            self.hidden = None
        elif tag in ("p", "li", "h2", "h3", "h4", "div") and not self.hidden:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain(markup):
    if not isinstance(markup, str):
        return ""
    parser = BulletinText()
    parser.feed(markup)
    return "\n".join(" ".join(line.split()) for line in "".join(parser.parts).splitlines()
                     if line.strip())


def instant(value):
    at = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if at.tzinfo is None:
        raise ValueError("Timestamp needs an offset")
    return at


def region_date(value, zone):
    at = instant(value)
    if zone.key == "America/Vancouver" and at >= PACIFIC_CHANGE:
        zone = timezone(timedelta(hours=-7))
    return at.astimezone(zone).date().isoformat()


def display(item):
    return plain(item.get("display")) if isinstance(item, dict) else ""


def problem_view(problem):
    data = problem.get("data") or {}
    elevations = {item["value"] for item in data.get("elevations") or []}
    aspects = {item["value"] for item in data.get("aspects") or []}
    pairs = set(data.get("aspectElevations") or [])
    return {
        "name": display(problem["type"]),
        "comment": plain(problem.get("comment")),
        "elevations": [label for code, label in ELEVATIONS.items() if code in elevations],
        "aspects": [code.upper() for code in ASPECTS if code in aspects],
        "paired_aspects": {label: [code.upper() for code in ASPECTS if f"{code}_{key}" in pairs]
                           for key, label in ELEVATIONS.items() if any(
                               f"{code}_{key}" in pairs for code in ASPECTS)},
    }


def weather_discussion(sections):
    """Only display a single unambiguous weather summary. Keep ratings independent."""
    if not isinstance(sections, list):
        return ""
    matches = [section.get("content") for section in sections
               if isinstance(section, dict) and isinstance(section.get("type"), dict)
               and section["type"].get("value") == "weather-summary"]
    return plain(matches[0]) if len(matches) == 1 else ""


def bulletin_view(product):
    """The documented point endpoint resolves the live grouping, which can change daily."""
    if product is None:
        return None
    if product["type"] != "avalancheforecast" or product["owner"]["value"] != "avalanche-canada":
        raise ValueError("Unexpected forecast type or owner")
    report = product["report"]
    issued, expires = (instant(report[field]).timestamp() for field in ("dateIssued", "validUntil"))
    version = product["version"]
    url = product["url"]
    title = plain(report["title"])
    if (expires <= issued or type(version) is not int or version < 1 or not title
            or not re.fullmatch(r"https://avalanche\.ca/(?:en/)?forecasts/[a-zA-Z0-9_-]+", url)):
        raise ValueError("Invalid edition metadata")
    timezone_name = report["timezone"]
    zone = ZoneInfo(timezone_name)
    ratings = {}
    for entry in report["dangerRatings"]:
        date = region_date(entry["date"]["value"], zone)
        if date in ratings or len(ratings) >= 3:
            raise ValueError("Invalid danger rating dates")
        by_elevation = entry["ratings"]
        ratings[date] = {
            label: RATINGS.get(((by_elevation.get(key) or {}).get("rating") or {}).get("value"))
            for key, label in ELEVATIONS.items()
        }
    confidence = report.get("confidence") or {}
    return {
        "title": title, "url": url, "issued_at": iso(issued), "valid_until": iso(expires),
        "timezone": timezone_name, "version": version,
        "days": [{"date": date, "ratings": ratings[date]} for date in sorted(ratings)],
        "confidence": display(confidence.get("rating")),
        "confidence_detail": [plain(item) for item in confidence.get("statements") or []],
        "problems": [problem_view(item) for item in report.get("problems") or []],
        "weather": weather_discussion(report.get("summaries")),
    }


def load_bulletin(now, fetch):
    body, _ = fetch(POINT_URL, ("application/json", "application/geo+json"), 100_000)
    return bulletin_view(json.loads(body))


def sherpa_cycle(now):
    # Use the latest of the two previously verified slots with five hours for publication.
    at = datetime.fromtimestamp(now - 5 * 3600, timezone.utc)
    return at.replace(hour=(at.hour // 12) * 12, minute=0, second=0, microsecond=0)


def load_sherpa(now, fetch):
    cycle = sherpa_cycle(now)
    body, modified = fetch(SHERPA_URL.format(hour=cycle.hour), ("image/png",), IMAGE_LIMIT)
    if not (len(body) >= 45 and body.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
            and body.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82")):
        raise ValueError("Invalid chart header")
    width, height = struct.unpack_from(">II", body, 16)
    if not (0 < width <= 2048 and 0 < height <= 2048):
        raise ValueError("Unexpected chart dimensions")
    updated = parsedate_to_datetime(modified).timestamp() if modified else 0
    if not cycle.timestamp() <= updated <= min(now, cycle.timestamp() + 12 * 3600):
        return None
    return {"cycle_at": iso(cycle.timestamp()), "file_updated_at": iso(updated),
            "image": f"/v1/backcountry/sherpa/{int(cycle.timestamp())}.png", "body": body}


class DisposableFeed:
    """One in-flight check per product, with a single expiring in-memory result."""

    def __init__(self, enabled, clock, fetch, load, interval, *, align_expiry=False):
        self.enabled = enabled
        self.clock = clock
        self.fetch = fetch
        self.load = load
        self.interval = interval
        self.align_expiry = align_expiry
        self.lock = Lock()
        self.data = None
        self.expires = 0
        self.next_attempt = 0
        self.latest_edition = None
        self.status = "unavailable" if enabled else "disabled"
        self.checking = False
        self.pruner = None

    def _drop(self, status):
        self.data = None
        self.status = status

    def _prune(self, expected):
        with self.lock:
            if self.data is expected:
                self._drop("expired")
                self.pruner = None

    def _check(self, started):
        wait = self.interval
        status = "unavailable"
        try:
            data = self.load(started, self.fetch)
            if data is not None:
                status = "available"
        except FetchError as exc:
            data = None
            if exc.policy == "stop":
                status, wait = "blocked", float("inf")
            elif exc.policy == "provider_wait":
                wait = max(wait, retry_after(exc.retry_after, self.clock()) - started)
        except (ValueError, KeyError, AttributeError, TypeError, OverflowError, RecursionError, ZoneInfoNotFoundError):
            data, status = None, "malformed"

        with self.lock:
            now = self.clock()
            expiry = started + self.interval + 30
            if data and "issued_at" in data:
                issued = instant(data["issued_at"]).timestamp()
                version = data["version"]
                url = data["url"]
                valid_until = instant(data["valid_until"]).timestamp()
                expiry = min(expiry, valid_until)
                if issued > now:
                    data, status = None, "unavailable"
                elif self.is_superseded(issued, url, version):
                    data, status = None, "superseded"
                elif now < expiry:
                    self.latest_edition = (issued, url, version)
                    # Reserve the next slot for a known imminent rollover. Never
                    # stretch the cache to fill the (at most 270 s) extra gap.
                    if self.align_expiry and 0 < valid_until - (started + wait) <= 300:
                        wait = valid_until - started
            if data and "cycle_at" in data:
                # A previous slot cannot survive once the next slot is eligible.
                expiry = min(expiry, instant(data["cycle_at"]).timestamp() + 17 * 3600)
            if data and now >= expiry:
                data, status = None, "expired"
            if self.pruner:
                self.pruner.cancel()
                self.pruner = None
            self.next_attempt = started + wait
            self.checking = False
            self.expires = expiry
            self.data, self.status = data, status
            if data:
                self.pruner = Timer(expiry - now, self._prune, (data,))
                self.pruner.daemon = True
                self.pruner.start()

    def is_superseded(self, issued, url, version):
        if self.latest_edition is None:
            return False
        newest_issue, newest_url, newest_version = self.latest_edition
        return issued < newest_issue or (issued == newest_issue and (
            url != newest_url or version < newest_version))

    def snapshot(self, *, refresh=True):
        with self.lock:
            now = self.clock()
            if self.data is not None and now >= self.expires:
                self._drop("expired")
            if refresh and self.enabled and now >= self.next_attempt and not self.checking:
                self.checking = True
                Thread(target=self._check, args=(now,), daemon=True).start()
            status = "checking" if self.checking and self.data is None else self.status
            due = (self.next_attempt if self.enabled and not self.checking
                   and self.next_attempt != float("inf") else None)
            return status, self.data, now, self.expires, self.checking, due

    def view(self, *, refresh=True):
        return self.snapshot(refresh=refresh)[:4]


class Backcountry:
    def __init__(self, clock, *, bulletins=False, sherpa=False, automatic=False, fetch=fetch_response):
        self.automatic = bulletins and automatic
        self.bulletin = DisposableFeed(bulletins, clock, fetch, load_bulletin, 2 * 3600,
                                       align_expiry=self.automatic)
        self.sherpa = DisposableFeed(sherpa, clock, fetch, load_sherpa, 2 * 3600)

    def status(self, product):
        feed = self.bulletin if product == "bulletin" else self.sherpa
        status, data, now, expiry, checking, due = feed.snapshot()
        hints = {"checking": checking, "next_check_at": iso(due)} if feed is self.bulletin else {}
        return {**hints, "status": status, "as_of": iso(now),
                "cache_until": iso(expiry) if data else None,
                "data": {key: value for key, value in data.items() if key != "body"} if data else None}

    def image(self, path):
        _, data, _, _ = self.sherpa.view(refresh=False)
        return data["body"] if data and path == data["image"] else None
