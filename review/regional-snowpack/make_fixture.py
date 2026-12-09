"""Generate fictional daily pack readings and pass them through the shared analysis."""

import json
import sys
from datetime import date
from math import sin
from pathlib import Path

REVIEW = Path(__file__).resolve().parent
sys.path.insert(0, str(REVIEW.parents[1]))

from analysis.snowpack import METRICS, expected_dates, seasonal_comparison

AS_OF = date(2026, 12, 8)
REFERENCE = (2005, 2024)
MINIMUM = 10
# Day offsets from Oct 1; fictional seasonal profiles with different peak timing.
PROFILES = {
    "depth": [(0, 0), (23, 12), (56, 97), (101, 185), (165, 285),
              (190, 310), (218, 251), (252, 118), (280, 0), (366, 0)],
    "swe": [(0, 0), (23, 18), (56, 286), (101, 560), (165, 920),
            (201, 1160), (222, 1190), (254, 794), (287, 0), (366, 0)],
}


def synthetic_readings(metric):
    readings = {}
    for year in range(2005, 2027):
        factor = 0.59 if year == 2026 else 1 + 0.19 * sin(year * 1.4) + 0.13 * sin(year * 2.8)
        profile = PROFILES[metric]
        for offset, day in enumerate(expected_dates(year, AS_OF)):
            if year == 2026 and 40 <= offset <= 43:
                continue  # a visible current-season outage
            if 232 <= offset <= 239 and year < 2018:
                continue  # below the main reference's ten-year threshold
            if (year * 37 + offset * 23 + (metric == "swe") * 41) % 107 == 0 and day != AS_OF:
                continue  # metric-specific gaps
            for (start, low), (end, high) in zip(profile, profile[1:]):
                if start <= offset < end:
                    base = low + (high - low) * (offset - start) / (end - start)
                    break
            variation = 1 + 0.08 * sin(offset / 8 + year) + 0.025 * sin(offset / 2.8)
            readings[day] = round(base * factor * variation)
    return readings


def fixture():
    return {"kind": "synthetic", "provenance": "make_fixture.py, fictional seasonal profiles (v1)",
            "station": "Redfish Creek", "station_id": "2D14P", "elevation_m": 2100,
            "as_of_date": AS_OF.isoformat(), "hour_utc": 0, "reference_water_year_starts": REFERENCE,
            "minimum_years": MINIMUM, "metrics": {
                metric: {"unit": unit, **seasonal_comparison(
                    synthetic_readings(metric), *REFERENCE, AS_OF, 0, MINIMUM)}
                for metric, unit in METRICS.items()}}


if __name__ == "__main__":
    print(json.dumps(fixture(), separators=(",", ":"), allow_nan=False))
