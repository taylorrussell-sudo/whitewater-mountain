"""Small synthetic forecasts covering analytical branches. No provider data."""

from copy import deepcopy
from datetime import timedelta

from analysis.snowfall_attribution import FIELDS, REFERENCE, compare, elevation_bridge, profile_evidence
from analysis.snowfall_drivers import utc_hour

START = "2026-01-15T12:00"
END = "2026-01-16T12:00"
SITE = [49.442, -117.145, 1630]
HOURS = [(utc_hour(START) + timedelta(hours=i)).isoformat(timespec="minutes") for i in range(1, 25)]


def point(model, rows, *, site=SITE, init="2026-01-15T06:00", adjustment="site"):
    data = {key: [0 if unit != "°C" else -5] * len(HOURS) for key, unit in FIELDS.items()}
    for i, (p, s, t, w) in enumerate(rows, start=4):
        data["precipitation"][i] = p
        data["snowfall_water_equivalent"][i] = s
        data["snowfall"][i] = REFERENCE * s
        data["temperature_2m"][i] = t
        data["wet_bulb_temperature_2m"][i] = w
    lat, lon, elevation = site
    return {
        "site": site, "interval_seconds": [-3600, 0], "model": model, "product": "Synthetic exact run",
        "init_utc": init, "adjustment": adjustment, "processing": "fixture-v1",
        "grid_id": model + "-fixture", "cell": [1, 1],
        "response": {
            "latitude": lat + 0.01, "longitude": lon - 0.01, "elevation": elevation,
            "utc_offset_seconds": 0, "hourly_units": {"time": "iso8601", **FIELDS},
            "hourly": {"time": HOURS, **data},
        },
    }


def event(title, first, second, **extra):
    return {"title": title, "start": START, "end": END, "ifs": point("IFS HRES", first),
            "hrdps": point("HRDPS", second), **extra}


def cases():
    events = {
        "amount": event("Precipitation disagreement", [(1.6, 1.6, -3, -3.5)] * 12,
                        [(3.2, 3.2, -4, -4.5)] * 12),
        "cold": event("Cold snowfall", [(2, 2, -7, -8)] * 10, [(2.1, 2.1, -8, -9)] * 10),
        "mixed": event("Near-freezing precipitation", [(3, 1, 0.8, 0.2)] * 8,
                       [(3, 2.5, -0.3, -0.6)] * 8),
        "warm": event("Warming through freezing", [(2, 2, -0.8, -1)] * 4 + [(2, 0, 1, 0.6)] * 4,
                      [(2, 2, -1.1, -1.4)] * 4 + [(2, 1, 0.2, -0.2)] * 4),
        "complex": event("Warm layer above colder air", [(2, 1.9, -2, -2.5)] * 8,
                         [(2, 1, -1.2, -1.5)] * 8, profile={
                             "model": "GFS 0.25°", "valid": HOURS[6], "ground": 1450,
                             "levels": [[1350, 1], [1550, -2], [1750, -1], [1950, 1],
                                        [2150, 2], [2450, -2], [2850, -5]],
                             "pressures": [875, 850, 825, 800, 775, 750, 700],
                         }),
        "missing": event("Missing fields and hours", [(2, 1, 0.5, 0.1)] * 8, [(4, 4, -2, -3)] * 8),
        "conversion": event("Conversion sensitivity", [(2, 2, -4, -5)] * 8, [(2, 2, -4, -5)] * 8),
    }
    missing = events["missing"]["ifs"]
    missing["init_utc"] = None
    missing["product"] = "Synthetic rolling response"
    for key in ("precipitation", "snowfall_water_equivalent"):
        del missing["response"]["hourly"][key]
        del missing["response"]["hourly_units"][key]
    missing["response"]["hourly"]["snowfall"][8] = None
    events["conversion"]["hrdps"]["response"]["hourly"]["snowfall"][4:12] = [2.4] * 8

    mixed = events["mixed"]
    mixed["grid"] = {key: deepcopy(mixed[key]) for key in ("ifs", "hrdps")}
    for point_data in mixed["grid"].values():
        point_data["adjustment"] = "disabled"
        point_data["response"]["elevation"] = 1820
    grid_ifs = mixed["grid"]["ifs"]["response"]["hourly"]
    grid_ifs["snowfall_water_equivalent"][4:12] = [2.5] * 8
    grid_ifs["snowfall"][4:12] = [1.75] * 8
    grid_ifs["temperature_2m"][4:12] = [-0.4] * 8
    grid_ifs["wet_bulb_temperature_2m"][4:12] = [-0.7] * 8
    earlier = point("IFS HRES", [(3, 2, 0.2, -0.1)] * 8, init="2026-01-15T00:00")
    mixed["earlier"] = {"ifs": earlier}
    return events


def review_cases():
    for key, case in cases().items():
        first, second, start, end = (case[key] for key in ("ifs", "hrdps", "start", "end"))
        bridge = None
        if "grid" in case:
            result = elevation_bridge(first, second, case["grid"]["ifs"], case["grid"]["hrdps"], start, end)
            if result["differential_adjustment_cm"] is not None:
                bridge = {key: result[key]["difference_cm"]
                          for key in ("grid_option", "ifs_adjustment", "hrdps_adjustment")}
        yield key, {
            "title": case["title"], "start": case["start"], "end": case["end"],
            "report": compare(first, second, start, end), "bridge": bridge,
            "profile": profile_evidence(case["profile"]) if "profile" in case else None,
        }


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=cases())
    args = parser.parse_args()
    print(json.dumps(cases()[args.case], indent=2, allow_nan=False))
