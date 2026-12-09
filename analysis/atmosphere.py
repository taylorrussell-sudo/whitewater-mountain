"""Inspect one atmospheric column at a time using the existing GFS coverage rules."""

import argparse
from itertools import groupby
import json
from math import isfinite
from pathlib import Path

from mountain_service import archive, archive_format, freezing, sources


def finite(value):
    return type(value) in (int, float) and isfinite(value)


def thermal_layers(pairs, features):
    """Group adjacent linear segments by their side of 0°C."""
    layers = []
    for lower, upper in zip(pairs, pairs[1:]):
        z0, t0 = lower["height_gpm"], lower["temperature_c"]
        z1, t1 = upper["height_gpm"], upper["temperature_c"]
        pieces = [(z0, z1, "warm" if t0 + t1 > 0 else "cold" if t0 + t1 < 0 else "zero")]
        if t0 * t1 < 0:
            root = features[(z0, z1)]
            pieces = [(z0, root, "warm" if t0 > 0 else "cold"),
                      (root, z1, "warm" if t1 > 0 else "cold")]
        for base, top, kind in pieces:
            if layers and layers[-1]["kind"] == kind:
                layers[-1]["upper_gpm"] = top
            else:
                layers.append({"lower_gpm": base, "upper_gpm": top, "kind": kind})
    return layers


def analyze(levels, terrain_m, pressures=sources.LEVELS):
    """Analyze the declared pressure axis, including null placeholders.

    The terrain comparison deliberately follows the qualified archive convention.
    The terrain input is a model-cell elevation, used as a mask proxy in gpm.
    """
    levels, pressures = tuple(levels), tuple(pressures)
    if (not finite(terrain_m) or not pressures or len(levels) != len(pressures)
            or not all(finite(p) and p > 0 for p in pressures)
            or any(a <= b for a, b in zip(pressures, pressures[1:]))
            or any(value is not None and not finite(value) for row in levels for value in row)):
        raise ValueError("Invalid pressure axis, terrain or sample")
    crossings, coverage = sources.profile_coverage(levels, terrain_m, pressures)
    samples = []
    runs = []
    run = []
    for p, (z, t) in zip(pressures, levels):
        state = ("masked" if p in coverage["below_terrain_hpa"] else
                 "missing" if p in coverage["missing_hpa"] else "sampled")
        sample = {"pressure_hpa": p, "height_gpm": z, "temperature_c": t, "state": state}
        samples.append(sample)
        if state == "sampled":
            run.append(sample)
        elif run:
            runs.append(run)
            run = []
    if run:
        runs.append(run)

    features = []
    gradients = []
    layers = []
    warm_nose = False
    if coverage["reason"] == "non_monotonic_heights":
        runs = []
    for run, interval in zip(runs, coverage["intervals"]):
        roots = {}
        sign_brackets = iter((p, q) for p, q in zip(run, run[1:])
                             if p["temperature_c"] * q["temperature_c"] < 0)
        for feature in crossings or ():
            base, top = feature["lower_m"], feature["upper_m"]
            if not interval["lower_m"] <= base <= top <= interval["upper_m"]:
                continue
            if feature["method"] == "linear_bracket":
                left, right = next(sign_brackets)
                roots[left["height_gpm"], right["height_gpm"]] = base
            else:
                left = next((p for p in reversed(run) if p["height_gpm"] < base), None)
                right = next((p for p in run if p["height_gpm"] > top), None)
            direction = "unresolved"
            if left and right:
                a, b = left["temperature_c"], right["temperature_c"]
                direction = "touch" if a * b > 0 else "warming" if b > a else "cooling"
            features.append({"lower_gpm": base, "upper_gpm": top, "method": feature["method"],
                             "direction": direction,
                             "bracket_hpa": [left["pressure_hpa"] if left else None,
                                             right["pressure_hpa"] if right else None]})

        for a, b in zip(run, run[1:]):
            low, high = a["height_gpm"], b["height_gpm"]
            gradients.append({"lower_gpm": low, "upper_gpm": high, "lower_hpa": a["pressure_hpa"],
                              "upper_hpa": b["pressure_hpa"],
                              "c_per_km": 1000 * (b["temperature_c"] - a["temperature_c"]) / (high - low)})
        run_layers = thermal_layers(run, roots)
        # Require both cold flanks within this contiguous run. An exact-zero band can separate signs.
        signs = [kind for kind, _ in groupby(layer["kind"] for layer in run_layers if layer["kind"] != "zero")]
        warm_nose |= any(signs[i - 1:i + 2] == ["cold", "warm", "cold"] for i in range(1, len(signs) - 1))
        layers.extend(run_layers)

    temperatures = [sample["temperature_c"] for run in runs for sample in run]
    sampled_sign = ("cold" if temperatures and max(temperatures) < 0 else
                    "warm" if temperatures and min(temperatures) > 0 else
                    "mixed_or_zero" if temperatures else None)
    sign_changes = sum(feature["direction"] in ("warming", "cooling") for feature in features)
    lower_unsampled = (coverage["lowest_sampled_m"] is None
                       or coverage["lowest_sampled_m"] > terrain_m)
    if not gradients:
        interpretation = "insufficient"
    elif warm_nose:
        interpretation = "warm_between_cold"
    elif sign_changes > 1:
        interpretation = "multiple_crossings"
    elif sampled_sign in ("warm", "cold"):
        interpretation = f"sampled_{sampled_sign}"
    else:
        interpretation = "zero_features" if features else "unresolved"

    return {"coverage": coverage, "samples": samples, "runs": runs, "features": features,
            "gradients": gradients, "layers": layers, "sampled_sign": sampled_sign,
            "inversions": [g for g in gradients if g["c_per_km"] > 0], "sign_changes": sign_changes,
            "warm_between_cold": warm_nose, "terrain_proxy_m": terrain_m,
            "lower_unsampled": lower_unsampled, "upper_unsampled": True,
            "interpretation": interpretation}


def profile_hours(capture):
    """Read an unpacked, validated expanded archive capture, retaining its provenance."""
    record = capture["revision"]
    if capture["source"] != archive_format.PROFILE or record.get("kind") != "pressure_profile":
        raise ValueError("Expected an expanded GFS pressure-profile capture")
    retrieved = capture["retrieved_us"]
    archive_format.validate_revision(capture["source"], retrieved, record, legacy=False)
    raw = record["response"]
    times, columns = sources.hourly(raw, sources.PROFILE_FIELDS, sources.FREEZING.hours,
                                   archive_format.utc(retrieved))
    for i, valid in enumerate(times):
        levels = [(columns[f"geopotential_height_{p}hPa"][i], columns[f"temperature_{p}hPa"][i])
                  for p in record["pressure_levels_hpa"]]
        yield {
            "source": capture["source"], "model": record["model"], "grid_km": record["model_grid_km"],
            "provider": record["provider"], "provenance": record["provenance"],
            "issued_at": record["model_issued_at"], "retrieved_us": retrieved, "valid_unix": valid,
            "revision_sha256": capture.get("revision_sha256"),
            "requested_coordinates": record["requested_coordinates"],
            "returned_coordinates": {k: raw[k] for k in ("latitude", "longitude")},
            "height_reference": record["height_reference"], "vertical_adjustment": record["vertical_adjustment"],
            "profile": analyze(levels, record["native_terrain_m"], record["pressure_levels_hpa"]),
        }


def surface_contrast(low, high, *, as_of=None):
    """Compare a pair without treating it as a column. Times are UTC epoch seconds."""
    result = {"kind": low["kind"], "status": "unavailable", "delta_c": None, "positive": None,
              "elevation_difference_m": high["elevation_m"] - low["elevation_m"], "skew_seconds": None}
    if low["kind"] != high["kind"] or result["elevation_difference_m"] <= 0:
        return result
    if not all(finite(row["temperature_c"]) and type(row["valid_unix"]) is int for row in (low, high)):
        return result
    times = [low["valid_unix"], high["valid_unix"]]
    result["skew_seconds"] = abs(times[0] - times[1])
    if low["kind"] == "observed":
        if type(as_of) is not int or max(times) > as_of:
            return {**result, "status": "invalid_time"}
        if as_of - min(times) > freezing.MAX_AGE:
            return {**result, "status": "stale"}
        if result["skew_seconds"] > freezing.MAX_SKEW:
            return {**result, "status": "time_mismatch"}
        status = "aligned" if all(row["clock_confirmed"] for row in (low, high)) else "provisional_clock"
    elif low["kind"] == "forecast":
        if not low.get("edition") or (low["source"], low["edition"]) != (high["source"], high["edition"]):
            return {**result, "status": "different_forecast"}
        if times[0] != times[1]:
            return {**result, "status": "time_mismatch"}
        status = "aligned"
    else:
        return result
    delta = high["temperature_c"] - low["temperature_c"]
    return {**result, "status": status, "delta_c": delta, "positive": delta > 0}


def near_freezing(temperature_c):
    """Descriptive 2 m context with the PR #38 review threshold."""
    return finite(temperature_c) and abs(temperature_c) <= 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Expanded GFS envelope or detached archive")
    parser.add_argument("--cutoff-us", type=int, help="Read a detached archive as of UTC epoch microseconds")
    parser.add_argument("--valid-unix", type=int, help="Require an exact UTC valid hour")
    args = parser.parse_args()
    if args.cutoff_us is None:
        capture = archive_format.unpack(args.input.read_bytes())
    else:
        selected = archive.as_of(args.input, archive_format.PROFILE, args.cutoff_us)
        if selected is None:
            parser.error("No expanded GFS sighting by that cutoff")
        capture = {**selected, "source": archive_format.PROFILE}
    hours = [hour for hour in profile_hours(capture)
             if args.valid_unix is None or hour["valid_unix"] == args.valid_unix]
    if not hours:
        parser.error("No matching valid hour")
    print(json.dumps(hours, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
