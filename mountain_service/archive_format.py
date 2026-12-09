"""Validate projected provider responses and encode explicit versioned revisions."""

import json
import zlib
from datetime import datetime, timezone

from . import archive, sources, store
from poc.sources import number, require

CONTRACT = 2
MAGIC = b"WMFA2\0"
MAX_JSON = 128 * 1024
PROFILE = sources.FREEZING.key
POINT_MODELS = archive.POINT_SOURCES
MODELS = {**POINT_MODELS, PROFILE: sources.FREEZING}
EXTRA = {"precipitation": "mm", "snowfall_water_equivalent": "mm", "rain": "mm",
         "wet_bulb_temperature_2m": "°C"}
POINT_FIELDS = {**sources.FORECAST_FIELDS, **EXTRA}
POINT_SUPPORT = {name: [-3600, 0] if unit in {"mm", "cm"} else [0, 0]
                 for name, unit in POINT_FIELDS.items()}


class Oversized(ValueError):
    pass


def request_for(key, now):
    source = MODELS[key]
    if key == PROFILE:
        return source.url(now)
    points = sources.POINTS.values()
    elevations = ",".join(str(point["elevation"]) for point in points)
    return sources.hourly_url(source.model, POINT_FIELDS, source.hours, points, elevations,
                              precipitation_unit="mm")


def utc(retrieved_us):
    require(type(retrieved_us) is int and 0 < retrieved_us <= 253402300799000000,
            "Invalid retrieval timestamp")
    return datetime.fromtimestamp(retrieved_us // 1_000_000, timezone.utc)


def project(row, fields):
    """Copy the numeric arrays and units as supplied, including nulls and absent columns."""
    return {
        **{key: row[key] for key in ("latitude", "longitude", "elevation", "utc_offset_seconds")},
        **{key: {field: row[key][field] for field in ("time", *fields) if field in row[key]}
           for key in ("hourly", "hourly_units")},
    }


def point_response(key, payload, now, *, baseline=None):
    """Return the original core forecast and a validated optional-field projection."""
    source = POINT_MODELS[key]
    if baseline is None:
        baseline = source.normalize(payload, now)
    require(baseline is not None, "No usable core forecast")
    projected = []
    for row in payload:
        clean = project(row, sources.FORECAST_FIELDS)
        states = {}
        for field, unit in EXTRA.items():
            data = row["hourly"].get(field)
            units = row["hourly_units"]
            if field not in row["hourly"] and field not in units:
                states[field] = "omitted"
                continue
            try:
                require(units.get(field) == unit and isinstance(data, list)
                        and len(data) == len(clean["hourly"]["time"]), "Invalid optional column")
                low, high = (-150, 70) if unit == "°C" else (0, 1000)
                for value in data:
                    if value is not None:
                        number(value, low, high)
            except (TypeError, ValueError, OverflowError):
                states[field] = "rejected"
                continue
            clean["hourly"][field] = data.copy()
            clean["hourly_units"][field] = unit
            states[field] = "returned" if any(value is not None for value in data) else "all_null"
        projected.append({"response": clean, "optional_fields": states})
    return baseline, projected


def revision(key, request, payload, retrieved_us, *, baseline=None):
    now = utc(retrieved_us)
    source = MODELS[key]
    require(request == request_for(key, now), "Unexpected forecast request")
    common = {"contract": CONTRACT, "path": "live", "source": key, "provider": source.provider,
              "provenance": source.metadata(), "request": request, "model": source.model,
              "model_issued_at": None}
    if key == PROFILE:
        point = sources.returned_point(payload, sources.LODGE, 0.3, downscaled=False)
        sources.hourly(payload, sources.PROFILE_FIELDS, source.hours, now)
        return {**common, "kind": "pressure_profile", "model_grid_km": 25,
                "requested_coordinates": {k: sources.LODGE[k] for k in ("latitude", "longitude")},
                "native_terrain_m": point["elevation"], "vertical_adjustment": "disabled",
                "height_reference": "geopotential metres above sea level",
                "pressure_levels_hpa": list(sources.LEVELS), "valid_interval_seconds": [0, 0],
                "derivation": "profile_coverage_v1",
                "response": project(payload, sources.PROFILE_FIELDS)}
    _, points = point_response(key, payload, now, baseline=baseline)
    return {**common, "kind": "point_forecast", "model_grid_km": source.grid_km,
            "vertical_adjustment": "requested_elevation", "requested_points": sources.POINTS,
            "valid_intervals": POINT_SUPPORT,
            "points": dict(zip(sources.POINTS, points))}


def profile_diagnostics(record):
    """Recompute derived results without editing or filtering the retained arrays."""
    hourly = record["response"]["hourly"]
    empty = [None] * len(hourly["time"])
    columns = [(hourly.get(f"geopotential_height_{p}hPa", empty),
                hourly.get(f"temperature_{p}hPa", empty)) for p in record["pressure_levels_hpa"]]
    return [sources.profile_coverage([(h[i], t[i]) for h, t in columns], record["native_terrain_m"],
                                     record["pressure_levels_hpa"])
            for i in range(len(empty))]


def canonical(data):
    return store.encode(data).encode()


def decode_zlib(data):
    decoder = zlib.decompressobj()
    raw = decoder.decompress(data, MAX_JSON + 1)
    require(len(raw) <= MAX_JSON and decoder.eof and not decoder.unused_data
            and not decoder.unconsumed_tail,
            "Oversized, truncated or trailing compressed data")
    return raw


def unpack(message):
    require(0 < len(message) <= archive.MAX_ENVELOPE, "Oversized or empty envelope")
    capture = parse(decode_zlib(message[len(MAGIC):]) if message.startswith(MAGIC) else message)
    require(set(capture) == {"retrieved_us", "source", "revision"}, "Unexpected envelope fields")
    validate_revision(capture["source"], capture["retrieved_us"], capture["revision"],
                      legacy=not message.startswith(MAGIC))
    return capture


def parse(raw):
    def object_pairs(pairs):
        value = dict(pairs)
        require(len(value) == len(pairs), "Duplicate JSON key")
        return value

    def invalid_constant(value):
        raise ValueError("Non-finite JSON constant")

    obj = json.loads(raw, object_pairs_hook=object_pairs, parse_constant=invalid_constant)
    require(isinstance(obj, dict), "Expected a JSON object")
    return obj


def packet(key, request, payload, retrieved_us, *, baseline=None):
    record = revision(key, request, payload, retrieved_us, baseline=baseline)
    raw = canonical({"source": key, "retrieved_us": retrieved_us, "revision": record})
    if len(raw) > MAX_JSON:
        raise Oversized("Oversized expanded JSON")
    message = MAGIC + zlib.compress(raw, 1)
    if len(message) > archive.MAX_ENVELOPE:
        raise Oversized("Oversized compressed envelope")
    return message


def validate_revision(key, retrieved_us, record, *, legacy):
    now = utc(retrieved_us)
    require(type(record["contract"]) is int and record["contract"] == (1 if legacy else CONTRACT)
            and record["source"] == key, "Unknown archive format or source mismatch")
    if legacy:
        source = POINT_MODELS[key]
        data = record["forecast"]
        require(record["provider"] == source.provider and record["path"] == "live"
                and isinstance(record["request"], str) and bool(record["request"])
                and data["model"] == source.model and data["model_issued_at"] is None
                and data["units"] == sources.FORECAST_FIELDS
                and record["valid_intervals"] == {field: POINT_SUPPORT[field]
                                                  for field in sources.FORECAST_FIELDS}
                and set(data["points"]) == sources.POINTS.keys(), "Invalid legacy revision")
        # Validate the pinned archive's data shape without rewriting original bytes or provenance.
        for name, point in data["points"].items():
            require(point["requested_point"] == sources.POINTS[name]
                    and point["values"].keys() == sources.FORECAST_FIELDS.keys(), "Invalid legacy point")
            sources.returned_point(point["returned_point"], sources.POINTS[name], 0.25, downscaled=True)
            sources.hourly({"utc_offset_seconds": 0, "hourly_units": {"time": "unixtime", **data["units"]},
                            "hourly": {"time": point["times"], **point["values"]}},
                           sources.FORECAST_FIELDS, source.hours, now)
        return
    if key == PROFILE:
        expected = revision(key, record["request"], record["response"], retrieved_us)
    else:
        require(record["points"].keys() == sources.POINTS.keys(), "Invalid expanded points")
        expected = revision(key, record["request"],
                            [record["points"][name]["response"] for name in sources.POINTS], retrieved_us)
        for name, point in expected["points"].items():
            for field, state in record["points"][name]["optional_fields"].items():
                if state == "rejected":
                    require(point["optional_fields"].get(field) == "omitted",
                            "Rejected field has data or is unknown")
                    point["optional_fields"][field] = state
    require(canonical(expected) == canonical(record), "Revision differs from the validated contract")
