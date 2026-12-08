"""Compare snowfall amount and phase in two saved Open-Meteo point responses."""

import argparse
from datetime import datetime, timedelta
import json
from math import isfinite
from pathlib import Path

HOUR = timedelta(hours=1)
UNITS = {"precipitation": "mm", "snowfall_water_equivalent": "mm", "snowfall": "cm"}


def utc_hour(label):
    # Open-Meteo's ISO axis has no offset when requested in GMT.
    at = datetime.fromisoformat(label)
    if at.tzinfo is not None or len(label) != 16 or at.minute:
        raise ValueError("Expected a GMT hourly label in YYYY-MM-DDTHH:MM format")
    return at


def point_series(document):
    if document["utc_offset_seconds"] != 0 or document["hourly_units"].get("time") != "iso8601":
        raise ValueError("Expected an ISO UTC point response")
    columns = document["hourly"]
    times = [utc_hour(t) for t in columns["time"]]
    if not times or any(b <= a for a, b in zip(times, times[1:])):
        raise ValueError("Expected ordered unique hourly labels")
    for field, unit in UNITS.items():
        if document["hourly_units"].get(field) != unit or len(columns[field]) != len(times):
            raise ValueError(f"Invalid unit or axis for {field}")
    return dict(zip(times, zip(*(columns[field] for field in UNITS))))


def valid(row):
    return row is not None and all(type(v) in (int, float) and isfinite(v) and v >= 0 for v in row)


def classify_difference(a, b):
    """Symmetric decomposition of b − a snowfall water, in mm."""
    pa, sa, _ = a
    pb, sb, _ = b
    # Use neither an invented phase fraction for a dry column nor a clipped
    # snow fraction for inconsistent/rounded components.
    if pa <= 0 or pb <= 0 or sa > pa or sb > pb:
        return None
    fa, fb = sa / pa, sb / pb
    return (pb - pa) * (fa + fb) / 2, (fb - fa) * (pa + pb) / 2


def summarize(left, right, start, end):
    """Use whole preceding-hour bins ending in (start, end], with common support."""
    if not start < end <= start + 168 * HOUR:
        raise ValueError("Choose a positive window of up to 168 hours")
    left_series, right_series = point_series(left), point_series(right)
    expected = (end - start) // HOUR
    paired = 0
    wet_both = 0
    amount = phase = unassigned = 0.0
    totals = [[0.0] * len(UNITS) for _ in range(2)]
    max_conversion_error = [None, None]
    for step in range(1, expected + 1):
        at = start + step * HOUR
        a, b = left_series.get(at), right_series.get(at)
        if not valid(a) or not valid(b):
            continue
        paired += 1
        for i, row in enumerate((a, b)):
            for j, value in enumerate(row):
                totals[i][j] += value
            error = abs(row[2] - 0.7 * row[1])
            max_conversion_error[i] = max(max_conversion_error[i] or 0.0, error)
        drivers = classify_difference(a, b)
        if drivers is None:
            unassigned += b[1] - a[1]
        else:
            wet_both += 1
            amount += drivers[0]
            phase += drivers[1]
    return {"expected_hours": expected, "common_hours": paired, "decomposed_hours": wet_both,
            "common_hour_totals": [dict(zip(UNITS, row)) for row in totals] if paired else None,
            "max_conversion_residual_cm": max_conversion_error,
            "difference_second_minus_first_mm": {
                "amount": amount, "phase_fraction": phase, "unassigned": unassigned} if paired else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path, help="Saved JSON for the first model, one site")
    parser.add_argument("second", type=Path, help="Saved JSON for the second model, same requested site")
    parser.add_argument("--start", type=utc_hour, required=True, help="Exclusive bin-end cutoff, UTC")
    parser.add_argument("--end", type=utc_hour, required=True, help="Inclusive bin-end cutoff, UTC")
    args = parser.parse_args()
    first = json.loads(args.first.read_text(encoding="utf-8"))
    second = json.loads(args.second.read_text(encoding="utf-8"))
    result = summarize(first, second, args.start, args.end)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
