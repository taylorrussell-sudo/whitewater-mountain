"""Download a new, bounded private edition of Nelson CS Climate Hourly."""

import argparse
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .verify_nelson import CLIMATE_ID, HOUR, OBSERVATION_SOURCE, format_utc, load_observations, parse_utc

AGENT = "Whitewater Mountain private forecast verification (manual research)"
PROPERTIES = "CLIMATE_IDENTIFIER,STN_ID,ID,UTC_DATE,LOCAL_DATE,LOCAL_HOUR,TEMP,TEMP_FLAG,FLAG"
DAY = 24 * HOUR
MAX_RESPONSE = 512 * 1024


def now_utc():
    return format_utc(int(datetime.now(timezone.utc).timestamp()))


def read_json(response):
    content = response.read(MAX_RESPONSE + 1)
    if len(content) > MAX_RESPONSE:
        raise ValueError("Provider response exceeded 512 KiB")
    document = json.loads(content)
    if not isinstance(document, dict):
        raise ValueError("Expected a JSON object")
    return document


def download(url):
    # Each invocation is an explicit one-off. HTTP errors are surfaced without retry.
    with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=20) as response:
        return read_json(response)


def request_windows(start, end, chunk_days=7):
    """Cover a fixed UTC window even when the API filters by local date."""
    for first in range(start, end, chunk_days * DAY):
        last = min(end, first + chunk_days * DAY)
        local_start = datetime.fromtimestamp(first, timezone.utc).date() - timedelta(days=1)
        local_end = datetime.fromtimestamp(last, timezone.utc).date()
        query = urlencode({"CLIMATE_IDENTIFIER": CLIMATE_ID, "limit": (chunk_days + 3) * 24, "f": "json",
                           "properties": PROPERTIES,
                           "datetime": f"{local_start}T00:00:00Z/{local_end}T23:59:59Z"})
        yield first, last, f"{OBSERVATION_SOURCE}/items?{query}"


def fetch(start, end, output, chunk_days=7):
    if not 0 < end - start <= 31 * DAY:
        raise ValueError("Choose a positive assessment window of at most 31 days")
    if not 1 <= chunk_days <= 31:
        raise ValueError("Chunk size must be between 1 and 31 days")
    if end - HOUR > parse_utc(now_utc()):
        raise ValueError("The final target hour must have elapsed")
    output.mkdir(mode=0o700)
    requests = []
    paths = []
    for index, (first, last, url) in enumerate(request_windows(start, end, chunk_days), 1):
        data = download(url)
        received = now_utc()
        features = data["features"]
        if (data["type"] != "FeatureCollection" or not isinstance(features, list)
                or any(link.get("rel") == "next" for link in data.get("links", []))
                or data.get("numberMatched", len(features)) != len(features)
                or data.get("numberReturned", len(features)) != len(features)):
            raise ValueError("Incomplete or invalid GeoMet response. Retry with a smaller date window.")
        path = output / f"observations-{index:02}.geojson"
        # Padding overlaps adjacent requests. Each chunk owns its own UTC targets.
        rows = [row for row in features if first <= parse_utc(
            row["properties"]["UTC_DATE"], implied=True, hourly=True) < last]
        content = json.dumps({"type": "FeatureCollection", "features": rows}, allow_nan=False).encode()
        path.write_bytes(content)
        paths.append(path)
        requests.append({"file": path.name, "sha256": hashlib.sha256(content).hexdigest(),
                         "url": url, "received_utc": received, "returned_rows": len(features)})
    observations = load_observations(paths, start, end)
    eligible = sum(obs["status"] == "eligible" for obs in observations.values())
    manifest = {"start_utc": format_utc(start), "end_utc": format_utc(end),
                "retrieved_utc": requests[-1]["received_utc"], "source": OBSERVATION_SOURCE,
                "expected_hours": (end - start) // HOUR, "eligible_hours": eligible,
                "requests": requests}
    (output / "edition.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", required=True, help="first UTC valid hour, inclusive")
    parser.add_argument("--end", required=True, help="UTC boundary, exclusive")
    parser.add_argument("--output", required=True, type=Path, help="new private directory")
    parser.add_argument("--chunk-days", default=7, type=int, help="maximum days per request (default 7)")
    args = parser.parse_args(argv)
    try:
        start, end = (parse_utc(value, hourly=True) for value in (args.start, args.end))
        print(json.dumps(fetch(start, end, args.output, args.chunk_days), indent=2))
    except (KeyError, TypeError, ValueError, OSError, URLError) as exc:
        print(f"Observation download stopped: {exc}", file=sys.stderr)
        if isinstance(exc, HTTPError) and exc.headers.get("Retry-After"):
            print(f"Retry-After: {exc.headers['Retry-After']}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
