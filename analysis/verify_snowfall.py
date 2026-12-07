"""Score qualified fresh-snow observations against complete preceding-hour forecasts."""

import argparse
import json
from math import isfinite
from pathlib import Path
from statistics import mean

from .verification_metrics import contingency, error_metrics
from .verify_nelson import HOUR, parse_utc, ratio
from .verify_winter import GUIDANCE, MODELS

THRESHOLDS_CM = (5, 10, 15, 20)
SUPPORT = ("measurement_method", "reporting_cutoff", "reset_convention", "source",
           "retrieved_utc", "licence")


def snowfall_cm(value):
    if type(value) not in (int, float) or not isfinite(value) or value < 0:
        raise ValueError("Expected finite nonnegative snowfall in centimetres")
    return value


def intervals(rows):
    result = []
    for row in rows:
        first, end = (parse_utc(row[k], hourly=True) for k in ("start_utc", "end_utc"))
        status = row["status"]
        amount = row["snowfall_cm"]
        if (not first < end or end - first > 48 * HOUR or status not in {"measured", "trace", "missing"}
                or (status != "measured" and amount is not None)):
            raise ValueError("Invalid observation interval or snowfall status")
        result.append((first, end, status, snowfall_cm(amount) if status == "measured" else None))
    result.sort()
    if not result or any(a[1] > b[0] for a, b in zip(result, result[1:])):
        raise ValueError("Expected non-overlapping snowfall observation intervals")
    return result


def study(observations, forecasts, lead_hours):
    for entry in SUPPORT:
        if not isinstance(observations.get(entry), str) or not observations[entry].strip():
            raise ValueError(f"Document observation {entry}")
    retrieval = parse_utc(observations["retrieved_utc"])
    windows = intervals(observations["intervals"])
    if (observations["quantity"] != "fresh_snowfall_depth_cm"
            or forecasts["quantity"] != "preceding_hour_snowfall_depth_cm"
            or retrieval < windows[-1][1]
            or not observations["site_id"] or forecasts["site_id"] != observations["site_id"]
            or forecasts["requested_point"] != observations["point"]):
        raise ValueError("Use matching site, snowfall quantities and a sufficiently recent observation edition")
    product = forecasts["product"]
    if product == "previous":
        offset = forecasts["nominal_offset_hours"]
        if lead_hours is not None or type(offset) is not int or not 1 <= offset <= 168:
            raise ValueError("Previous Runs require a nominal offset and no exact start lead")
    elif product == "single":
        if type(lead_hours) is not int or not 0 <= lead_hours <= 48:
            raise ValueError("Single Runs require an exact start lead from 0 to 48 hours")
        offset = None
    else:
        raise ValueError("Unsupported snowfall forecast product")
    point = observations["point"]
    bounds = {"latitude": (-90, 90), "longitude": (-180, 180), "elevation": (-500, 9000)}
    if any(type(point[k]) not in (int, float) or not lo <= point[k] <= hi for k, (lo, hi) in bounds.items()):
        raise ValueError("Invalid station point")
    hourly = {}
    for row in forecasts["hours"]:
        stamp = row["initialization_utc"]
        if product == "previous" and stamp is not None:
            raise ValueError("Previous Runs cannot identify initialization")
        init = parse_utc(stamp, hourly=True) if product == "single" else None
        valid = parse_utc(row["valid_utc"], hourly=True)
        model = row["model"]
        value = row["snowfall_cm"]
        key = model, init, valid
        if (init is not None and valid < init) or key in hourly or model not in MODELS:
            raise ValueError("Unexpected model, invalid lead, or duplicate forecast hour")
        hourly[key] = snowfall_cm(value) if value is not None else None
    by_duration = {}
    for first, end, status, obs in windows:
        run = first - lead_hours * HOUR if product == "single" else None
        totals = {}
        for model in MODELS:
            bins = [hourly.get((model, run, at)) for at in range(first + HOUR, end + HOUR, HOUR)]
            totals[model] = sum(bins) if all(v is not None for v in bins) else None
        both = all(v is not None for v in totals.values())
        totals["equal_weight"] = mean(totals.values()) if both else None
        by_duration.setdefault((end - first) // HOUR, []).append((status, obs, totals))
    groups = {}
    for duration, cases in by_duration.items():
        common = [(status, obs, fc) for status, obs, fc in cases
                  if status != "missing" and fc["equal_weight"] is not None]
        measured = [(obs, fc) for status, obs, fc in common if status == "measured"]
        groups[duration] = {"targets": len(cases), "common_event_pairs": len(common),
                            "common_measured_pairs": len(measured), "guidance": {}}
        for model in GUIDANCE:
            groups[duration]["guidance"][model] = {
                "available": sum(fc[model] is not None for _, _, fc in cases),
                **{f"{k}_cm": v for k, v in error_metrics([fc[model] - obs for obs, fc in measured]).items()},
                "accumulation_ratio": ratio(sum(fc[model] for _, fc in measured), sum(obs for obs, _ in measured)),
                "thresholds_cm": {cm: contingency((obs is not None and obs >= cm, fc[model] >= cm)
                                                  for _, obs, fc in common) for cm in THRESHOLDS_CM}}
    return {"site_id": observations["site_id"], "point": point, "product": product,
            "start_lead_hours": lead_hours, "nominal_offset_hours": offset,
            "observation_support": {k: observations[k] for k in SUPPORT}, "duration_hours": groups}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observations", type=Path, required=True)
    parser.add_argument("--forecasts", type=Path, required=True)
    parser.add_argument("--start-lead-hours", type=int, help="Required only for Single Runs")
    args = parser.parse_args()
    try:
        result = study(json.loads(args.observations.read_bytes()), json.loads(args.forecasts.read_bytes()),
                       args.start_lead_hours)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.exit(2, f"Snowfall verification stopped: {exc}\n")


if __name__ == "__main__":
    main()
