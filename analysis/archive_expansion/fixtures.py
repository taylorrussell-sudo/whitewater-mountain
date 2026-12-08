"""Deterministic, changing synthetic forecasts with structured missing data."""

import math
from datetime import datetime, timezone
from random import Random

from mountain_service import archive, sources
from . import format

START = 1796688000
PIN_V1 = "6f99edd726585a3a8de4254bbc2ab0b97497cb21"
PIN_V2 = "2" * 40  # Synthetic identity, never a deployment pin.


def response(key, retrieval, edition, *, stress=False, legacy=False):
    model = format.MODELS[key]
    fields = (sources.PROFILE_FIELDS if key == format.PROFILE else
              sources.FORECAST_FIELDS if legacy else format.POINT_FIELDS)
    points = (sources.LODGE,) if key == format.PROFILE else sources.POINTS.values()
    rng = Random(edition)
    axis = [retrieval // 3600 * 3600 + idx * 3600 for idx in range(model.hours)]
    rows = []
    for site, point in enumerate(points):
        terrain = 1550 if key == format.PROFILE else point["elevation"]
        row = {**point, "elevation": terrain, "utc_offset_seconds": 0}
        row["hourly_units"] = {"time": "unixtime", **fields}
        row["hourly"] = {"time": axis}
        for field, unit in fields.items():
            column = []
            for i in range(len(axis)):
                if key == "hrdps" and not stress and i > 44 or rng.random() < 0.018:
                    column.append(None)
                    continue
                wave = math.sin((axis[i] / 3600 + site * 5) * 0.26)
                jitter = rng.uniform(-1, 1)
                if key == format.PROFILE:
                    pressure = int(field.rsplit("_", 1)[1][:-3])
                    height = 160 + (1000 - pressure) * 12 + wave * 45 + jitter * 10
                    value = height if unit == "m" else 8 - height * 0.0068 + wave * 3 + jitter
                elif unit == "°C":
                    value = wave * 5 - site * 3 - (2 if "wet_bulb" in field else 0) + jitter
                elif unit == "km/h":
                    value = abs(wave * 24 + jitter * 12)
                else:
                    wet = max(0, wave + 0.3) * (1 + abs(jitter) * 3)
                    value = wet * {"rain": 0.38, "snowfall_water_equivalent": 0.62,
                                   "snowfall": 0.434, "precipitation": 1}[field]
                column.append(value if stress else round(value, 2 if unit == "m" else 1))
            row["hourly"][field] = column
        rows.append(row)
    return rows[0] if key == format.PROFILE else rows


def captures(key, edition=0, *, stress=False):
    seconds = START + edition * format.MODELS[key].interval
    retrieved = seconds * 1_000_000
    now = datetime.fromtimestamp(seconds, timezone.utc)
    return format.request_for(key, now), response(key, seconds, edition, stress=stress), retrieved


def legacy_packet(key, edition=0):
    seconds = START + edition * format.MODELS[key].interval
    now = datetime.fromtimestamp(seconds, timezone.utc)
    source = format.MODELS[key]
    data = source.normalize(response(key, seconds, edition, legacy=True), now)
    return archive.envelope(source, source.url(now), data, seconds * 1_000_000)
