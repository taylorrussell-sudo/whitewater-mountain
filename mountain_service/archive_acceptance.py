"""Coverage evidence for a staged activation from a restored archive copy."""

import math
from collections import Counter

from . import archive, archive_format, sources

HOUR = 3600
NEAR_HOURS = 24
NEAR_MINIMUM = 20
POINT_MINIMUM = {"ifs": 153, "hrdps": 36}


def issue(errors, source, site, field, reason):
    errors.append(f"{source}/{site}/{field}: {reason}")


def axis_evidence(times, units, offset, retrieved, requested):
    anchor = retrieved // (HOUR * 1_000_000) * HOUR
    valid = (units == "unixtime" and type(offset) is int and offset == 0
             and isinstance(times, list) and 0 < len(times) <= requested
             and all(type(t) is int and t % HOUR == 0 for t in times)
             and all(b - a == HOUR for a, b in zip(times, times[1:]))
             and anchor - HOUR <= times[0] <= anchor + HOUR
             and times[-1] <= anchor + requested * HOUR)
    if not valid:
        return None
    near = set(range(anchor + HOUR, anchor + (NEAR_HOURS + 1) * HOUR, HOUR))
    return {"slots": len(times), "first_utc": times[0], "last_utc": times[-1],
            "near_slots": len(near.intersection(times))}, near


def column(values, unit, support, times, near, state, expected_unit, expected_support):
    evidence = {"state": state, "unit": unit, "support_seconds": support,
                "numeric": 0, "zero": 0, "missing": 0, "near_numeric": 0}
    if state in ("omitted", "rejected"):
        return evidence, set(), state
    if unit not in expected_unit:
        return evidence, set(), "unexpected unit"
    if support != expected_support:
        return evidence, set(), "unexpected valid-time support"
    if not isinstance(values, list) or len(values) != len(times):
        return evidence, set(), "missing or misaligned array"
    if any(value is not None and (type(value) not in (int, float)
                                  or type(value) is float and not math.isfinite(value)) for value in values):
        return evidence, set(), "non-numeric value"
    numeric = {hour for hour, value in zip(times, values) if value is not None}
    evidence.update(state="returned" if numeric else "all_null", numeric=len(numeric),
                    zero=sum(value == 0 for value in values), missing=len(times) - len(numeric),
                    near_numeric=len(numeric.intersection(near)))
    return evidence, numeric, None if numeric else "all-null array"


def point_evidence(key, revision, retrieved, expanded, errors):
    result = {}
    is_expanded = revision["contract"] == archive_format.CONTRACT
    expected_contract = archive_format.CONTRACT if expanded else archive.HANDOFF_CONTRACT
    if revision["contract"] != expected_contract:
        message = "expanded point record required" if expanded else "legacy-compatible core record required"
        issue(errors, key, "both_sites", "capture", message)
        return result
    forecast = revision if is_expanded else revision.get("forecast", {})
    for site in sources.POINTS:
        entry = forecast.get("points", {}).get(site)
        if not isinstance(entry, dict):
            issue(errors, key, site, "capture", "site missing")
            continue
        optional = entry.get("optional_fields", {})
        if is_expanded:
            row = entry.get("response", {})
            data, units = row.get("hourly", {}), row.get("hourly_units", {})
            times, offset = data.get("time"), row.get("utc_offset_seconds")
        else:
            data, units = entry.get("values", {}), {**forecast.get("units", {}), "time": "unixtime"}
            times, offset = entry.get("times"), 0
        axis = axis_evidence(times, units.get("time"), offset, retrieved, archive.SOURCES[key].hours)
        if axis is None:
            issue(errors, key, site, "time", "invalid continuous UTC hourly axis")
            continue
        axis, near = axis
        fields = archive_format.POINT_FIELDS if expanded else sources.FORECAST_FIELDS
        result[site] = {"axis": axis, "variables": {}}
        common = near.copy()
        for field, expected_unit in fields.items():
            state = optional.get(field, "omitted" if field not in data else "returned")
            support = revision.get("valid_intervals", {}).get(field)
            expected_support = archive_format.POINT_SUPPORT[field]
            evidence, numeric, error = column(data.get(field), units.get(field), support, times, near,
                                              state, (expected_unit,), expected_support)
            result[site]["variables"][field] = evidence
            common.intersection_update(numeric)
            minimum = POINT_MINIMUM[key] if expanded else NEAR_MINIMUM
            if error is None and evidence["numeric"] < minimum:
                error = f"numeric coverage {evidence['numeric']}/{minimum} required slots"
            if error is None and evidence["near_numeric"] < NEAR_MINIMUM:
                error = f"next-day numeric coverage {evidence['near_numeric']}/{NEAR_MINIMUM} required slots"
            if error is not None:
                issue(errors, key, site, field, error)
        result[site]["common_near_numeric"] = len(common)
        if len(common) < NEAR_MINIMUM:
            issue(errors, key, site, "common_hours", f"{len(common)}/{NEAR_MINIMUM} required next-day slots")
    return result


def profile_evidence(revision, retrieved, errors):
    key, site = archive_format.PROFILE, "lodge_grid"
    if revision["contract"] != archive_format.CONTRACT or revision.get("kind") != "pressure_profile":
        issue(errors, key, site, "capture", "expanded pressure profile required")
        return {}
    row = revision["response"]
    data, units = row["hourly"], row["hourly_units"]
    times = data.get("time")
    axis = axis_evidence(times, units.get("time"), row.get("utc_offset_seconds"), retrieved, sources.FREEZING.hours)
    if axis is None:
        issue(errors, key, site, "time", "invalid continuous UTC hourly axis")
        return {}
    axis, near = axis
    terrain = revision.get("native_terrain_m")
    support = revision.get("valid_interval_seconds")
    if type(terrain) not in (int, float) or not -500 <= terrain <= 9000 or terrain != row.get("elevation"):
        issue(errors, key, site, "terrain", "invalid returned grid terrain")
        return {}
    if revision.get("pressure_levels_hpa") != list(sources.LEVELS):
        issue(errors, key, site, "pressure_levels", "unexpected pressure levels")
        return {}
    variables = {}
    complete = True
    for field, expected_unit in sources.PROFILE_FIELDS.items():
        state = "returned" if field in data or field in units else "omitted"
        allowed = ("m", "meter") if expected_unit == "m" else (expected_unit,)
        evidence, _, error = column(data.get(field), units.get(field), support, times, near, state, allowed, [0, 0])
        variables[field] = evidence
        # Missing values can be genuine, including entirely masked lower levels.
        if error is not None and error != "all-null array":
            issue(errors, key, site, field, error)
            complete = False
    result = {"axis": axis, "terrain_m": terrain, "variables": variables}
    if not complete:
        return result
    coverage = Counter()
    usable = 0
    masked, missing = Counter(), Counter()
    for valid, (_, diagnostics) in zip(times, archive_format.profile_diagnostics(revision)):
        coverage[diagnostics["state"]] += 1
        masked.update(diagnostics["below_terrain_hpa"])
        missing.update(diagnostics["missing_hpa"])
        if valid in near and diagnostics["state"] in ("resolved", "no_crossing_in_sampled_layers"):
            usable += 1
    result.update(near_usable=usable, hourly_states=dict(coverage),
                  below_terrain_slots=dict(masked), missing_level_slots=dict(missing))
    if usable < NEAR_MINIMUM:
        issue(errors, key, site, "pressure_profile",
              f"{usable}/{NEAR_MINIMUM} required next-day profiles with adjacent above-terrain samples")
    return result


def report(db, stage, since_us, after_id, through_us, *, reader=None):
    """Inspect the latest eligible sighting from each source, without blending revisions."""
    if stage not in (1, 2, 3) or not 0 < since_us <= through_us or after_id < 0:
        raise ValueError("Invalid activation coverage window")
    keys = list(archive.POINT_SOURCES)
    if stage >= 2:
        keys.append(archive_format.PROFILE)
    result = {"stage": stage, "since_us": since_us, "after_id": after_id,
              "through_us": through_us, "sources": {}, "errors": []}
    errors = result["errors"]
    for key in keys:
        if reader is not None:
            sighting = reader.select(key, through_us, since_us=since_us, after_id=after_id)
        else:
            sighting = db.execute("""
                SELECT s.id, s.retrieved_us, s.ingested_us, s.revision_hash, r.payload
                FROM sighting s JOIN revision r ON r.hash = s.revision_hash
                WHERE s.source = ? AND s.retrieved_us BETWEEN ? AND ?
                  AND s.ingested_us BETWEEN ? AND ? AND s.id > ?
                ORDER BY s.retrieved_us DESC, s.id DESC LIMIT 1
            """, (key, since_us, through_us, since_us, through_us, after_id)).fetchone()
        if sighting is None:
            site = "lodge_grid" if key == archive_format.PROFILE else "both_sites"
            issue(errors, key, site, "capture", "no eligible sighting in restored snapshot")
            continue
        identifier, retrieved, ingested, digest, payload = sighting
        revision = archive.decode_revision(digest, payload, archive.EXPANDED_VERSION)
        if key == archive_format.PROFILE:
            evidence = profile_evidence(revision, retrieved, errors)
        else:
            evidence = point_evidence(key, revision, retrieved, stage == 3, errors)
        result["sources"][key] = {"sighting_id": identifier, "retrieved_us": retrieved,
                                  "ingested_us": ingested, "revision_sha256": digest,
                                  "coverage": evidence}
    return result
