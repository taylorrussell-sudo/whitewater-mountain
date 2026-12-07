"""Retrieve or score a bounded, retrospective winter temperature study."""

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from statistics import mean
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode

from .fetch_nelson import download, now_utc, read_json
from .mountain_observations import SITES, load_mountain_observations
from .verification_metrics import error_metrics, contingency
from .verify_nelson import (
    HOUR, civil_period, finite_temperature, format_utc, load_observations, parse_utc, ratio,
)
from mountain_service.sources import IFS, HRDPS, NELSON, returned_point

MODELS = {source.key: source.model for source in (IFS, HRDPS)}
GUIDANCE = (*MODELS, "equal_weight")
LEADS = (6, 12, 24)
PREVIOUS_FIELD = "temperature_2m_previous_day1"
SINGLE_FIELD = "temperature_2m"


@dataclass(frozen=True)
class Window:
    id: str
    regime: str
    start: int
    end: int


def read_plan(path):
    raw = path.read_bytes()
    data = json.loads(raw)
    windows = sorted(
        (Window(row["id"], row["regime"], parse_utc(row["start"], hourly=True),
                parse_utc(row["end"], hourly=True)) for row in data["windows"]),
        key=lambda w: w.start,
    )
    if (not windows or any(not w.id or not w.regime or w.end <= w.start for w in windows)
            or len({w.id for w in windows}) != len(windows)
            or any(left.end > right.start for left, right in zip(windows, windows[1:]))):
        raise ValueError("Expected distinct, non-overlapping positive study windows")
    periods = [(date.fromisoformat(first), date.fromisoformat(last))
               for first, last in data["previous_periods"]]
    periods.sort()
    if (any(not 1 <= (last - first).days <= 32 for first, last in periods)
            or any(left[1] > right[0] for left, right in zip(periods, periods[1:]))):
        raise ValueError("Expected non-overlapping Previous Runs periods up to 32 days each")
    bounds = [(parse_utc(f"{first}T00:00:00Z"), parse_utc(f"{last}T00:00:00Z")) for first, last in periods]
    for window in windows:
        if any(not any(first <= at < last for first, last in bounds)
               for at in range(window.start, window.end, HOUR)):
            raise ValueError("Previous Runs periods must include all study windows")
    sorted_runs = sorted(parse_utc(value, hourly=True) for value in data.get("initializations", []))
    if (len(set(sorted_runs)) != len(sorted_runs) or any(run % (6 * HOUR) for run in sorted_runs)
            or any(not all(any(w.start <= run + lead * HOUR < w.end for w in windows) for lead in LEADS)
                   for run in sorted_runs)):
        raise ValueError("Each unique 00/06/12/18Z initialization must have all three leads inside study windows")
    return windows, periods, sorted_runs, hashlib.sha256(raw).hexdigest()


def planned_requests(product, periods, runs, point=NELSON):
    for model, model_id in MODELS.items():
        site = {"latitude": point["latitude"], "longitude": point["longitude"],
                "elevation": point["elevation"], "temperature_unit": "celsius", "timezone": "GMT",
                "timeformat": "unixtime", "models": model_id}
        if product == "previous":
            for first, last in periods:
                params = {"hourly": PREVIOUS_FIELD, "start_date": first.isoformat(),
                          "end_date": (last - timedelta(days=1)).isoformat()}
                yield model, "https://previous-runs-api.open-meteo.com/v1/forecast?" + urlencode({**site, **params})
        else:
            for run in runs:
                params = {"hourly": SINGLE_FIELD, "run": format_utc(run)[:16], "forecast_hours": 36}
                yield model, "https://single-runs-api.open-meteo.com/v1/forecast?" + urlencode({**site, **params})


def download_forecasts(product, periods, runs, plan_digest, output, cap, point=NELSON):
    requests = list(planned_requests(product, periods, runs, point))
    if not 1 <= len(requests) <= cap:
        raise ValueError(f"{product} requires {len(requests)} requests with a cap of {cap}")
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
    output.mkdir(mode=0o700)
    records = []
    for index, (model, url) in enumerate(requests):
        if index:
            sleep(0.3)
        status = 200
        try:
            data = download(url)
        except HTTPError as exc:
            if product != "single" or exc.code != 400:
                raise
            status = exc.code
            with exc:
                data = read_json(exc)
            if "model run is not available" not in data.get("reason", "").lower():
                raise ValueError("Unexpected Single Runs bad request") from exc
        records.append({"model": model, "url": url, "http_status": status, "retrieved_utc": now_utc(),
                        "payload": data})
    document = {"product": product, "study_sha256": plan_digest, "records": records}
    (output / "forecasts.json").write_text(json.dumps(document, allow_nan=False) + "\n", encoding="utf-8")
    return len(records)


def forecast_axis(payload, field, start, length, point=NELSON):
    # Require the complete requested hour axis; preserve null forecast values.
    hourly = payload["hourly"]
    times = hourly["time"]
    values = hourly[field]
    returned = returned_point(payload, point, 0.25, downscaled=True)
    if (payload.get("utc_offset_seconds") != 0 or payload["hourly_units"].get("time") != "unixtime"
            or payload["hourly_units"].get(field) != "°C" or len(times) != length
            or any(type(t) is not int or t != start + i * HOUR for i, t in enumerate(times))
            or not isinstance(values, list) or len(values) != length
            or any(v is not None and not finite_temperature(v) for v in values)):
        raise ValueError("Unexpected time axis, point or temperature field")
    return returned, dict(zip(times, values))


def load_forecasts(path, product, periods, runs, plan_digest, point=NELSON):
    document = json.loads(path.read_bytes())
    records = document["records"]
    schedule = list(planned_requests(product, periods, runs, point))
    if (document["product"] != product or document["study_sha256"] != plan_digest
            or [(row["model"], row["url"]) for row in records] != schedule):
        raise ValueError("Forecast bundle does not match the fixed study requests")
    values = {model: {} for model in MODELS}
    inventory = []
    items = periods if product == "previous" else runs
    for i, record in enumerate(records):
        parse_utc(record["retrieved_utc"])
        item = items[i % len(items)]
        returned = None
        samples = {}
        if product == "previous":
            if record["http_status"] != 200:
                raise ValueError("Unexpected Previous Runs response status")
            first, last = item
            start = parse_utc(f"{first}T00:00:00Z")
            hours = (last - first).days * 24
            returned, samples = forecast_axis(record["payload"], PREVIOUS_FIELD, start, hours, point)
            values[record["model"]].update(samples)
            stamp = str(first)
        else:
            stamp = format_utc(item)
            if record["http_status"] == 200:
                returned, samples = forecast_axis(record["payload"], SINGLE_FIELD, item, 36, point)
            elif (record["http_status"] != 400
                  or "model run is not available" not in record["payload"].get("reason", "").lower()):
                raise ValueError("Unexpected Single Runs failure record")
            values[record["model"]][item] = samples
        inventory.append({**{k: v for k, v in record.items() if k != "payload"}, "period_or_run": stamp,
                          "hours_returned": len(samples), "finite_hours": sum(v is not None for v in samples.values()),
                          "returned_point": returned})
    return values, inventory


def score_cases(windows, runs, observations, previous, single):
    window_at = {t: window for window in windows for t in range(window.start, window.end, HOUR)}

    def make_case(window, at, guidance, lead, run=None):
        forecasts = {model: series.get(at) for model, series in guidance.items()}
        both = all(value is not None for value in forecasts.values())
        obs = observations.get(at, {"status": "no_observation"})
        forecasts["equal_weight"] = mean(forecasts.values()) if both else None
        return {"product": "single" if run is not None else "previous", "lead_hours": lead,
                "initialization_utc": format_utc(run) if run is not None else None,
                "valid_utc": format_utc(at), "window": window.id, "regime": window.regime,
                "nelson_civil_time": civil_period(at),
                "observation_status": obs["status"], "observation_id": obs.get("id"),
                "observed_c": obs.get("temperature_c"), "observation_row_type": obs.get("row_type"), **forecasts,
                "common_pair": both and obs["status"] == "eligible"}

    cases = [make_case(window, at, previous, 24) for at, window in window_at.items()]
    if single is not None:
        cases.extend(make_case(window_at[run + lead * HOUR], run + lead * HOUR,
                               {model: series[run] for model, series in single.items()}, lead, run)
                     for run in runs for lead in LEADS)
    return cases


def scores(cases):
    paired = [case for case in cases if case["common_pair"]]
    eligible = sum(case["observation_status"] == "eligible" for case in cases)
    result = {"targets": len(cases), "eligible_observations": eligible, "common_pairs": len(paired),
              "paired_coverage_all": ratio(len(paired), len(cases)),
              "paired_coverage_observed": ratio(len(paired), eligible),
              "observation_status": dict(Counter(case["observation_status"] for case in cases)),
              "guidance": {}}
    for key in GUIDANCE:
        errors = error_metrics([case[key] - case["observed_c"] for case in paired])
        near = contingency((abs(case["observed_c"]) <= 1, abs(case[key]) <= 1) for case in paired)
        sensitivity, specificity = near["sensitivity"], near["specificity"]
        result["guidance"][key] = {
            "available": sum(case[key] is not None for case in cases),
            **{f"{k}_c": value for k, value in errors.items()},
            "near_freezing": {**near, "balanced_accuracy": (sensitivity + specificity) / 2
                              if sensitivity is not None and specificity is not None else None},
        }
    return result


def breakdown(cases):
    return {"overall": scores(cases), **{
        axis: {label: scores([row for row in cases if row[axis] == label])
               for label in sorted({row[axis] for row in cases})}
        for axis in ("regime", "window", "nelson_civil_time")
    }}


def text_summary(report):
    lines = [f"{report['station']} retrospective winter temperature · common pairs · bias / MAE / RMSE °C",
             "Near-freezing classification uses ±1°C, inclusive. Both models are required for equal weights."]
    for product, profiles in report["scores"].items():
        for lead, groups in profiles.items():
            lines.append(f"\n{product.capitalize()} Runs · {lead}h")
            for axis in ("overall", "regime", "nelson_civil_time"):
                entries = [("All", groups[axis])] if axis == "overall" else groups[axis].items()
                for label, info in entries:
                    parts = [f"{label}: {info['common_pairs']}/{info['targets']} paired"]
                    if info["common_pairs"]:
                        for key in GUIDANCE:
                            m = info["guidance"][key]
                            acc = m["near_freezing"]["accuracy"]
                            parts.append(f"{key} {m['bias_c']:+.2f}/{m['mae_c']:.2f}/{m['rmse_c']:.2f}"
                                         f" ({acc:.0%} near-freezing accuracy)")
                    lines.append(" | ".join(parts))
    return "\n".join(lines) + "\n"


def report_study(plan, previous_file, single_file, observations, observation_utc, output, site="nelson"):
    point = NELSON if site == "nelson" else SITES[site]
    windows, periods, runs, digest = read_plan(plan)
    first, last = windows[0].start, windows[-1].end
    if parse_utc(observation_utc) < last - HOUR:
        raise ValueError("Observation edition precedes the final target")
    observed = (load_observations(observations, first, last) if site == "nelson"
                else load_mountain_observations(site, observations, first, last))
    previous, inventory = load_forecasts(previous_file, "previous", periods, runs, digest, point)
    single = None
    if single_file is not None:
        single, more = load_forecasts(single_file, "single", periods, runs, digest, point)
        inventory += more
    cases = score_cases(windows, runs, observed, previous, single)
    profiles = {"previous": {"24": breakdown([case for case in cases if case["product"] == "previous"])}}
    if single is not None:
        profiles["single"] = {str(h): breakdown([case for case in cases
                              if case["product"] == "single" and case["lead_hours"] == h]) for h in LEADS}
    report = {
        "version": 1, "dataset": f"retrospective_{site}", "study_sha256": digest,
        "requested_point": {key: point[key] for key in ("latitude", "longitude", "elevation")},
        "station": point.get("station", "Nelson CS (1145M29, 6839)"), "temperature_unit": "°C",
        "observation_source": point.get("source", "ECCC Climate Hourly"),
        "observation_support": point.get("measurement_support", "ECCC Climate Hourly QC flags"),
        "observation_export_utc": observation_utc,
        "forecast_credit": "Open-Meteo, ECMWF IFS HRES and Environment and Climate Change Canada HRDPS",
        "forecast_requests": inventory, "scores": profiles,
        "windows": [{"id": w.id, "regime": w.regime, "start_utc": format_utc(w.start),
                     "end_utc": format_utc(w.end)} for w in windows],
    }
    output.mkdir(mode=0o700)
    (output / "summary.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    lines = text_summary(report)
    (output / "summary.txt").write_text(lines, encoding="utf-8")
    with (output / "cases.csv").open("x", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(cases[0]))
        writer.writeheader()
        writer.writerows(cases)
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    retrieve = sub.add_parser("retrieve", help="make one sequential forecast download batch")
    retrieve.add_argument("--product", required=True, choices=("previous", "single"))
    retrieve.add_argument("--max-requests", type=int, default=12)
    score = sub.add_parser("score", help="analyze previously downloaded files offline")
    score.add_argument("--previous", required=True, type=Path)
    score.add_argument("--single", type=Path)
    score.add_argument("--observations", action="append", required=True, type=Path)
    score.add_argument("--observations-retrieved-at", required=True)
    for command in (retrieve, score):
        command.add_argument("--site", choices=("nelson", *SITES), default="nelson")
        command.add_argument("--plan", required=True, type=Path)
        command.add_argument("--output", required=True, type=Path, help="new private directory")
    args = parser.parse_args(argv)
    try:
        if args.command == "retrieve":
            _, periods, runs, digest = read_plan(args.plan)
            count = download_forecasts(args.product, periods, runs, digest, args.output,
                                       args.max_requests, SITES.get(args.site, NELSON))
            print(f"{count} responses saved")
        else:
            print(report_study(args.plan, args.previous, args.single, args.observations,
                               args.observations_retrieved_at, args.output, args.site), end="")
    except (KeyError, TypeError, ValueError, OSError, URLError) as exc:
        print(f"Winter verification stopped: {exc}", file=sys.stderr)
        if isinstance(exc, HTTPError) and exc.headers.get("Retry-After"):
            print(f"Retry-After: {exc.headers['Retry-After']}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
