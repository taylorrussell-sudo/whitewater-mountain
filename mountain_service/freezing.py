"""Surface-air 0°C estimates from the existing station cache."""

from itertools import product
from math import isfinite

from poc.sources import NELSON, utc

from . import store, whitewater
from .sources import NELSON_CS, RESORT_WEATHER

MAX_AGE = 2 * 3600
MAX_SKEW = 30 * 60
SENSITIVITY = 0.5
STATIONS = {
    "nelson": ("Nelson CS", NELSON["elevation"]),
    **{key: (name, elevation) for key, name, elevation in whitewater.STATIONS.values()},
}
PAIRS = (("nelson", "lodge"), ("lodge", "summit"))


def station(site, reading, now, enabled, retrieved_at=None):
    name, elevation = STATIONS[site]
    result = {"id": site, "name": name, "elevation_m": elevation, "status": "missing",
              "valid_at": None, "source_time_label": None, "retrieved_at": None,
              "source_id": None, "reported_elevation_m": None, "temperature_c": None}
    if not enabled or not reading:
        return {**result, "status": "disabled"} if not enabled else result
    temperature = reading.get("temperature_c")
    valid_at = reading.get("valid_at")
    try:
        valid = utc(valid_at).timestamp()
    except (AttributeError, TypeError, ValueError, OverflowError, OSError):
        return {**result, "status": "invalid"}
    result.update(valid_at=store.iso(valid), source_time_label=reading.get("source_time_label"),
                  source_id=reading.get("source_id"), retrieved_at=reading.get("retrieved_at", retrieved_at))
    if site != "nelson" and (reading.get("elevation") != elevation or reading.get("station") != name):
        return {**result, "status": "invalid"}
    result["reported_elevation_m"] = reading.get("elevation")
    if temperature is None:
        return result
    if type(temperature) not in (int, float) or not isfinite(temperature):
        return {**result, "status": "invalid"}
    age = now - valid
    status = "future" if age < 0 else "stale" if age > MAX_AGE else "fresh"
    return {**result, "temperature_c": temperature, "status": status}


def choose_group(stations, valley_options):
    lodge = stations["lodge"]
    summit = stations["summit"]
    if lodge["status"] != "fresh":
        return {}
    candidates = [(valley, lodge) for valley in valley_options]
    if summit["status"] == "fresh":
        candidates += [(valley, lodge, summit) for valley in valley_options]
        candidates.append((lodge, summit))

    def window(group):
        times = [utc(item["valid_at"]).timestamp() for item in group]
        return len(group), max(times), min(times) - max(times)

    ranked = [(window(group), group) for group in candidates]
    _, group = max((item for item in ranked if item[0][2] >= -MAX_SKEW),
                   key=lambda item: item[0], default=(None, ()))
    return {item["id"]: item for item in group}


def bracket_feature(left, right):
    """Retain the full station bracket and screen sensitivity to endpoint temperatures."""
    z1, z2 = left["elevation_m"], right["elevation_m"]
    t1, t2 = left["temperature_c"], right["temperature_c"]
    feature = {"station_ids": [left["id"], right["id"]], "bracket_lower_m": z1, "bracket_upper_m": z2,
               "sensitivity_range_m": None, "direction": "undetermined"}
    if t1 * t2 < 0:
        def interpolate(a, b):
            return z1 + (z2 - z1) * -a / (b - a)

        root = interpolate(t1, t2)
        corners = product((t1 - SENSITIVITY, t1 + SENSITIVITY), (t2 - SENSITIVITY, t2 + SENSITIVITY))
        bounds = [interpolate(a, b) for a, b in corners if a * b < 0]
        return {**feature, "type": "interpolated_crossing", "lower_m": root, "upper_m": root,
                "direction": "cold_to_warm" if t1 < t2 else "warm_to_cold",
                "near_zero": min(abs(t1), abs(t2)) <= SENSITIVITY,
                "sensitivity_range_m": [min(bounds), max(bounds)] if len(bounds) == 4 else None}
    if t1 == t2 == 0:
        return {**feature, "type": "zero_endpoint_interval", "lower_m": z1, "upper_m": z2}
    return None


def surface_estimate(sources, valley_rows, now, *, clock_confirmed):
    valley = sources[NELSON_CS.key]
    resort = sources[RESORT_WEATHER.key]
    mountain = (resort["data"] or {}).get("stations", {})
    stations = {"nelson": station("nelson", valley["data"], now, valley["status"] != "disabled")}
    for site in ("lodge", "summit"):
        stations[site] = station(site, mountain.get(site), now, resort["status"] != "disabled",
                                 resort.get("snapshot_retrieved_at"))

    disabled = not clock_confirmed or resort["status"] == "disabled"
    valley_options = [station("nelson", row, now, True) for row in valley_rows]
    group = {} if disabled else choose_group(stations, [item for item in valley_options if item["status"] == "fresh"])
    segments = []
    features = []
    assessed = []
    for first, last in PAIRS:
        ok = first in group and last in group
        a, b = (group.get(site, stations[site]) for site in (first, last))
        flags = ["broad_bracket"] if first == "nelson" else []
        if ok:
            assessed.append((a, b))
            if min(abs(a["temperature_c"]), abs(b["temperature_c"])) <= SENSITIVITY:
                flags.append("near_zero")
            feature = bracket_feature(a, b)
            if feature:
                features.append({**feature, "flags": flags})
        status = "assessed" if ok else "disabled" if disabled else (
            "time_mismatch" if a["status"] == b["status"] == "fresh" else "missing_eligible_station")
        segments.append({"station_ids": [first, last], "status": status, "flags": flags})

    # Zero endpoints represented by an interval need no separate point marker.
    in_interval = {site for feature in features if feature["type"] == "zero_endpoint_interval"
                   for site in feature["station_ids"]}
    for site, item in group.items():
        if item["temperature_c"] != 0 or site in in_interval:
            continue
        elevation = item["elevation_m"]
        neighbours = [b if a["id"] == site else a for a, b in assessed if site in (a["id"], b["id"])]
        bracket = sorted([item, *neighbours], key=lambda entry: entry["elevation_m"])
        direction = "undetermined"
        if len(neighbours) == 2:
            low, high = (other["temperature_c"] for other in neighbours)
            direction = ("touch" if low * high > 0 else "cold_to_warm" if low < high else "warm_to_cold")
        features.append({"type": "sampled_zero", "lower_m": elevation, "upper_m": elevation,
                         "direction": direction, "station_ids": [site],
                         "bracket_lower_m": bracket[0]["elevation_m"], "bracket_upper_m": bracket[-1]["elevation_m"],
                         "sensitivity_range_m": None, "flags": []})

    times = sorted(item["valid_at"] for item in group.values())
    temperatures = [item["temperature_c"] for item in group.values()]
    thermal = ("all_above_zero" if temperatures and min(temperatures) > 0 else
               "all_below_zero" if temperatures and max(temperatures) < 0 else None)
    state = ("disabled" if disabled else "resolved" if features else
             "no_crossing_in_assessed_pairs" if assessed else "insufficient_coverage")
    return {
        "kind": "observed_surface_estimate", "method_version": 1,
        "height_reference": "metres above sea level", "as_of": store.iso(now),
        "state": state, "coverage": ("complete" if len(assessed) == 2 else "partial" if assessed else "none"),
        "reason_codes": (["whitewater_clock_unconfirmed"] if not clock_confirmed else
                         ["whitewater_weather_disabled"] if disabled else []),
        "whitewater_clock": {"assumption": "Whitewater local Pacific civil time", "confirmed": clock_confirmed},
        "source_refs": [NELSON_CS.metadata(), RESORT_WEATHER.metadata()],
        "stations": [{**group.get(site, item), "used": site in group,
                      "status": ("time_mismatch" if group and site not in group and item["status"] == "fresh"
                                 else group.get(site, item)["status"])}
                     for site, item in stations.items()],
        "segments": segments, "features": sorted(features, key=lambda feature: feature["lower_m"]),
        "sampled_temperature_state": thermal, "valid_from": times[0] if times else None,
        "valid_through": times[-1] if times else None, "max_skew_seconds": MAX_SKEW,
    }
