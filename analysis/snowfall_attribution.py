"""Reconcile saved preceding-hour forecasts at one requested point. No network I/O."""

import argparse
from datetime import datetime, timezone
import json
from math import isfinite
from pathlib import Path

from mountain_service import archive, archive_format
from mountain_service.sources import POINTS, profile_coverage

from .snowfall_drivers import HOUR, UNITS, classify_difference, utc_hour

# Reference for the sampled provider product. This is a depth conversion, not a density estimate.
REFERENCE = 0.7
FIELDS = {**UNITS, "temperature_2m": "°C", "wet_bulb_temperature_2m": "°C"}
PRECIP, SOLID, SNOW = UNITS
TERMS = ("amount", "phase", "conversion", "unassigned")


def finite(value):
    return type(value) in (int, float) and isfinite(value)


def point_series(document):
    """Read optional columns without replacing missing fields or invalid values with zero."""
    units, hourly = document["hourly_units"], document["hourly"]
    encoding = units.get("time")
    if document["utc_offset_seconds"] != 0 or encoding not in ("iso8601", "unixtime"):
        raise ValueError("Expected a UTC point response")
    axis = hourly["time"]
    if encoding == "unixtime":
        if any(type(v) is not int or v % 3600 for v in axis):
            raise ValueError("Expected integer UTC epoch hours")
        times = [datetime.fromtimestamp(v, timezone.utc).replace(tzinfo=None) for v in axis]
    else:
        times = [utc_hour(label) for label in axis]
    if not times or any(a >= b for a, b in zip(times, times[1:])):
        raise ValueError("Expected ordered unique hourly labels")
    series = {at: {} for at in times}
    for field, unit in FIELDS.items():
        if field not in hourly and field not in units:
            continue
        values = hourly.get(field)
        if units.get(field) != unit or not isinstance(values, list) or len(times) != len(values):
            raise ValueError(f"Invalid unit or axis for {field}")
        for at, value in zip(times, values):
            if finite(value) and (unit == "°C" or value >= 0):
                series[at][field] = value
    return series


def bounds(start, end):
    first, last = utc_hour(start), utc_hour(end)
    count = (last - first) // HOUR
    if not 1 <= count <= 168:
        raise ValueError("Choose 1 to 168 whole preceding-hour bins")
    return [first + i * HOUR for i in range(1, count + 1)]


def series(point, times):
    if point["interval_seconds"] != [-3600, 0]:
        raise ValueError("Expected preceding-hour accumulations")
    location = point["site"]
    if (len(location) != 3 or not all(finite(v) for v in location)
            or abs(location[0]) > 90 or abs(location[1]) > 180):
        raise ValueError("Expected requested latitude, longitude and target elevation")
    init = point.get("init_utc")
    if init is not None and utc_hour(init) > times[0] - HOUR:
        raise ValueError("Initialization falls inside or after the first interval")
    rows = point_series(point["response"])
    return [rows.get(at, {}) for at in times]


def hourly_terms(a, b):
    gap = b[SNOW] - a[SNOW]
    if any(SOLID not in row or (row[SOLID] == 0 and row[SNOW] > 0) for row in (a, b)):
        return (0, 0, 0, gap), False
    solid_gap = REFERENCE * (b[SOLID] - a[SOLID])
    conversion = gap - solid_gap
    if PRECIP in a and PRECIP in b:
        split = classify_difference(*(tuple(row[key] for key in UNITS) for row in (a, b)))
        if split is not None:
            amount, phase = split
            return (REFERENCE * amount, REFERENCE * phase, conversion, 0), True
        if all(row[PRECIP] == row[SOLID] == row[SNOW] == 0 for row in (a, b)):
            return (0, 0, 0, 0), True
    return (0, 0, conversion, solid_gap), False


def totals_for(rows, fields):
    totals = {}
    coverage = {}
    for field in fields:
        pairs = [(a[field], b[field]) for a, b in rows if field in a and field in b]
        coverage[field] = len(pairs)
        totals[field] = list(map(sum, zip(*pairs))) if pairs else None
    return totals, coverage


def describe(result):
    """Prototype heuristics in centimetres, deliberately independent of forecast skill."""
    if result["common_hours"] != result["expected_hours"]:
        return "Incomplete snowfall comparison"
    if abs(result["difference_cm"]) <= 1 and result["absolute_hourly_difference_cm"] <= 1:
        return "Models broadly agree on snowfall"
    if result["decomposed_hours"] != result["common_hours"]:
        return "Insufficient information to explain the difference"
    terms = result["contributions_cm"]
    gross = result["absolute_contributions_cm"]
    for key, label in (("amount", "Mostly precipitation amount"), ("phase", "Mostly precipitation phase")):
        if (terms[key] * result["difference_cm"] > 0
                and abs(terms[key]) >= 2 * sum(v for k, v in gross.items() if k != key)):
            return label
    return "Several factors in the snowfall difference"


def compare(first, second, start, end):
    """Compare second minus first, retaining the coverage of every accumulated field."""
    if first["site"] != second["site"]:
        raise ValueError("Requested sites or target elevations differ")
    times = bounds(start, end)
    rows = list(zip(series(first, times), series(second, times)))
    common = [(a, b) for a, b in rows if SNOW in a and SNOW in b]
    totals, coverage = totals_for(common, UNITS)
    parts = [hourly_terms(a, b) for a, b in common]
    contributions = gross = None
    if parts:
        columns = list(zip(*(p for p, _ in parts)))
        contributions = {key: sum(values) for key, values in zip(TERMS, columns)}
        gross = {key: sum(map(abs, values)) for key, values in zip(TERMS, columns)}
    difference = totals[SNOW][1] - totals[SNOW][0] if common else None
    result = {
        "expected_hours": len(times), "common_hours": len(common),
        "decomposed_hours": sum(ok for _, ok in parts),
        "totals": totals, "field_hours": coverage, "difference_cm": difference,
        "absolute_hourly_difference_cm": sum(abs(b[SNOW] - a[SNOW]) for a, b in common),
        "absolute_contributions_cm": gross,
        "contributions_cm": contributions,
        "closure_error_cm": difference - sum(contributions.values()) if parts else None,
        "model_context": [context(p, [pair[i] for pair in rows], times)
                          for i, p in enumerate((first, second))],
    }
    result["indicator"] = describe(result)
    return result


def context(point, rows, times):
    init = point.get("init_utc")
    wet = [row for row in rows if row.get(PRECIP, 0) >= 0.1]
    temperatures = {}
    for field in ("temperature_2m", "wet_bulb_temperature_2m"):
        values = [row[field] for row in wet if field in row]
        temperatures[field] = {"range_c": [min(values), max(values)] if values else None,
                               "hours": len(values), "near_zero_hours": sum(abs(t) <= 1 for t in values)}
    return {
        "model": point["model"], "product": point["product"], "init_utc": init,
        "lead_end_hours": [(at - utc_hour(init)) // HOUR for at in (times[0], times[-1])] if init else None,
        "retrieved_utc": point.get("retrieved_utc"),
        "grid_coordinates": [point["response"].get(key) for key in ("latitude", "longitude")],
        "adjustment": point.get("adjustment"), "provider_elevation_m": point["response"].get("elevation"),
        "wet_hours": len(wet), "wet_hour_temperatures": temperatures,
    }


def control(before, after, start, end, kind):
    """Measure a within-model point-product contrast with explicit control metadata."""
    if kind not in ("elevation", "initialization"):
        raise ValueError("Choose an elevation or initialization control")
    for key in ("model", "product", "site", "grid_id", "cell", "processing"):
        if before.get(key) is None or before[key] != after.get(key):
            raise ValueError(f"Control requires matched {key}")
    if not before.get("init_utc") or not after.get("init_utc"):
        raise ValueError("Control requires exact initialization")
    init_matches = before["init_utc"] == after["init_utc"]
    adjustments = before.get("adjustment"), after.get("adjustment")
    if kind == "elevation":
        if not init_matches or adjustments != ("disabled", "site"):
            raise ValueError("Elevation control requires same run and disabled → site adjustment")
    elif init_matches or adjustments[0] not in ("disabled", "site") or adjustments[0] != adjustments[1]:
        raise ValueError("Initialization control requires different exact runs and matched adjustment")
    times = bounds(start, end)
    rows = list(zip(series(before, times), series(after, times)))
    deltas = {}
    for field in ("temperature_2m", "wet_bulb_temperature_2m"):
        values = [b[field] - a[field] for a, b in rows if field in a and field in b]
        deltas[field] = {"hours": len(values), "difference_range_c": [min(values), max(values)]
                         if values else None}
    return {"kind": kind, "comparison": compare(before, after, start, end), "temperature_shift": deltas}


def elevation_bridge(ifs_site, hrdps_site, ifs_grid, hrdps_grid, start, end):
    """Telescope the site gap into the grid-option gap and differential elevation response."""
    a = control(ifs_grid, ifs_site, start, end, "elevation")["comparison"]
    b = control(hrdps_grid, hrdps_site, start, end, "elevation")["comparison"]
    grid = compare(ifs_grid, hrdps_grid, start, end)
    site = compare(ifs_site, hrdps_site, start, end)
    full = all(r["common_hours"] == r["expected_hours"] for r in (a, b, grid, site))
    adjustment = b["difference_cm"] - a["difference_cm"] if full else None
    return {
        "grid_option": grid, "site": site, "ifs_adjustment": a, "hrdps_adjustment": b,
        "differential_adjustment_cm": adjustment,
        "closure_error_cm": site["difference_cm"] - grid["difference_cm"] - adjustment if full else None,
    }


def profile_evidence(profile):
    """Show pressure-only dry-bulb structure for the named source and valid hour."""
    utc_hour(profile["valid"])
    ground, levels, pressures = profile["ground"], profile["levels"], profile["pressures"]
    if (not finite(ground) or not levels or len(levels) != len(pressures)
            or not all(finite(p) and p > 0 for p in pressures)
            or any(a <= b for a, b in zip(pressures, pressures[1:]))
            or any(v is not None and not finite(v) for level in levels for v in level)):
        raise ValueError("Invalid profile axis or samples")
    crossings, coverage = profile_coverage(levels, ground, pressures)
    cold_below = warm_above = warm_nose = False
    if crossings is not None:
        for height, temp in levels:
            if height is None or height <= ground or temp is None:
                cold_below = warm_above = False
            elif temp < 0:
                warm_nose |= warm_above
                cold_below, warm_above = True, False
            elif temp > 0 and cold_below:
                warm_above = True
    return {"model": profile["model"], "valid": profile["valid"], "crossings": crossings,
            "coverage": coverage, "warm_nose": warm_nose}


def archived_point(sighting, site):
    """Project an as-of sighting without inventing fields, lead, or grid elevation."""
    record = sighting["revision"]
    if record["contract"] == archive_format.CONTRACT:
        point = record["requested_points"][site]
        response = record["points"][site]["response"]
        model, init = record["model"], record["model_issued_at"]
    elif record["contract"] == archive.HANDOFF_CONTRACT:
        forecast = record["forecast"]
        saved = forecast["points"][site]
        point = saved["requested_point"]
        response = {
            **saved["returned_point"], "utc_offset_seconds": 0,
            "hourly_units": {"time": "unixtime", **forecast["units"]},
            "hourly": {"time": saved["times"], **saved["values"]},
        }
        model, init = forecast["model"], forecast["model_issued_at"]
    else:
        raise ValueError("Unrecognized archive point contract")
    return {
        "site": [point[key] for key in ("latitude", "longitude", "elevation")],
        "model": model, "product": "Archived Open-Meteo rolling response", "init_utc": init,
        "retrieved_utc": datetime.fromtimestamp(sighting["retrieved_us"] / 1e6, timezone.utc).isoformat(),
        "adjustment": "site", "interval_seconds": record["valid_intervals"][SNOW], "response": response,
    }


def replay(path, site, start, end, cutoff):
    """Select the latest as-seen sighting for each model at one pre-window cutoff."""
    bounds(start, end)
    at = utc_hour(cutoff)
    if at > utc_hour(start):
        raise ValueError("Replay cutoff must be at or before window start")
    cutoff_us = int(at.replace(tzinfo=timezone.utc).timestamp()) * 1_000_000
    sightings = {key: archive.as_of(path, key, cutoff_us) for key in ("ifs", "hrdps")}
    audit = {
        key: ({field: sighting[field] for field in ("retrieved_us", "revision_sha256")} |
              {"age_hours_at_cutoff": (cutoff_us - sighting["retrieved_us"]) / 3.6e9})
        if sighting else None for key, sighting in sightings.items()
    }
    report = None
    if all(sightings.values()):
        report = compare(*(archived_point(sightings[key], site) for key in ("ifs", "hrdps")), start, end)
    return {"cutoff_utc": cutoff, "sightings": audit, "comparison": report}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("manifest", nargs="?", type=Path, help="JSON with point envelopes and start/end UTC")
    inputs.add_argument("--archive", type=Path, help="Verified detached SQLite archive or catalog")
    parser.add_argument("--start", help="UTC window start for archive replay")
    parser.add_argument("--end", help="UTC window end for archive replay")
    parser.add_argument("--cutoff", help="UTC as-seen retrieval cutoff at or before window start")
    parser.add_argument("--site", choices=POINTS, default="lodge")
    args = parser.parse_args()
    if args.archive:
        if not all((args.start, args.end, args.cutoff)):
            parser.error("--archive requires --start, --end, and --cutoff")
        report = replay(args.archive, args.site, args.start, args.end, args.cutoff)
        print(json.dumps(report, indent=2, allow_nan=False))
        return
    if any((args.start, args.end, args.cutoff)):
        parser.error("Use the manifest's start and end for saved point comparison")
    event = json.loads(args.manifest.read_text(encoding="utf-8"))
    start, end = event["start"], event["end"]
    report = compare(event["ifs"], event["hrdps"], start, end)
    if "grid" in event:
        report["elevation_bridge"] = elevation_bridge(
            event["ifs"], event["hrdps"], event["grid"]["ifs"], event["grid"]["hrdps"], start, end)
    if "earlier" in event:
        report["run_sensitivity"] = {key: control(point, event[key], start, end, "initialization")
                                     for key, point in event["earlier"].items() if key in ("ifs", "hrdps")}
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
