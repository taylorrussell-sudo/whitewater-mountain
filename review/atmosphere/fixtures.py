"""Synthetic UTC forecast and station cases. No saved live measurements."""

import json

from analysis.atmosphere import analyze, near_freezing, surface_contrast
from mountain_service.freezing import STATIONS
from mountain_service.sources import FREEZING, LEVELS
from poc.sources import LODGE

AS_OF = 1796828400  # Dec 9, 2026, 15 UTC
TERRAIN = 1320
HEIGHTS = [160, 365, 585, 805, 1040, 1280, 1505, 1750, 2010, 2280, 2545, 2835, 3120,
           3720, 4350, 5000, 5650]
CASES = {
    "complex": ("Warm layer between cold layers", [-4, 2, 3, -2, -5, -7, -9]),
    "single": ("Single freezing crossing", [5, 3, 1, -2, -4, -6, -8]),
    "multiple": ("Multiple crossings", [5, 2, -2, -4, 1, 2, 3]),
    "cold": ("Cold sampled layers", [-1, -2, -3, -5, -6, -8, -10]),
    "warm": ("Warm sampled layers", [9, 8, 7, 6, 5, 4, 3]),
    "subzero": ("Subzero inversion", [-8, -4, -2, -3, -5, -7, -9]),
    "gap": ("Missing pressure level", [-4, 2, None, -2, -4, -6, -8]),
    "terrain": ("Below-terrain samples", [-4, 2, 3, -2, -5, -7, -9]),
    "lower": ("Unresolved lower atmosphere", [None, None, None, -2, -4, -6, -8]),
    "zero": ("Exact-zero layer", [2, 0, 0, -2, -4, -6, -8]),
    "stations": ("Station contrast only", [None] * 7),
    "stale": ("Stale station reading", [-4, 2, 3, -2, -5, -7, -9]),
    "timing": ("Mismatched station times", [-4, 2, 3, -2, -5, -7, -9]),
}


def station(site, temperature, valid):
    name, elevation = STATIONS[site]
    return {"name": name, "site": site, "elevation_m": elevation, "temperature_c": temperature,
            "valid_unix": valid, "clock_confirmed": site == "nelson", "kind": "observed",
            "source": "ECCC" if site == "nelson" else "Whitewater"}


def case_hour(key, temps, index):
    delta = (0, -2, 2)[index]
    valid = AS_OF + index * 3 * 3600
    terrain = 1720 if key == "terrain" else TERRAIN
    if key == "stations":
        levels = [(None, None)] * len(LEVELS)
    else:
        temperature = [7, 6, 5, 4, 3, 2, *(t if t is None else t + delta for t in temps)]
        upper = {"warm": [None] * 4, "multiple": [3, 3, 3, 3]}
        temperature.extend(upper.get(key, [-12, -15, -19, -24]))
        levels = list(zip(HEIGHTS, temperature))
    forecasts = []
    for source, valley, lodge, wet in (("ECMWF IFS HRES", -5, 0.5, -0.2),
                                      ("Canadian HRDPS", -3.5, -0.8, -1.1)):
        def reading(site, temp):
            name, elevation = STATIONS[site]
            return {"name": name, "elevation_m": elevation, "temperature_c": temp + delta,
                    "source": source, "edition": "synthetic", "kind": "forecast", "valid_unix": valid}
        low, high = reading("nelson", valley), reading("lodge", lodge)
        forecasts.append({"source": source, "nelson": low, "lodge": high, "wet_bulb_c": wet + delta,
                          "near_dry": near_freezing(high["temperature_c"]), "near_wet": near_freezing(wet + delta),
                          "contrast": surface_contrast(low, high)})

    return {"valid_unix": valid, "model": FREEZING.model, "provider": FREEZING.provider,
            "grid_km": 25, "requested_coordinates": {k: LODGE[k] for k in ("latitude", "longitude")},
            "returned_coordinates": {"latitude": 49.50, "longitude": -117.25},
            "profile": analyze(levels, terrain), "forecasts": forecasts}


def review_cases():
    for key, (label, temps) in CASES.items():
        observed = [
            station("nelson", -6, AS_OF - (10800 if key == "stale" else 3600 if key == "timing" else 1200)),
            station("lodge", -1.5, AS_OF - 600),
            station("summit", -3, AS_OF - 900),
        ]
        yield key, {"label": label, "as_of": AS_OF, "observed": observed,
                    "contrast": surface_contrast(*observed[:2], as_of=AS_OF),
                    "hours": [case_hour(key, temps, index) for index in range(3)]}


if __name__ == "__main__":
    print(json.dumps(dict(review_cases()), indent=2, allow_nan=False))
