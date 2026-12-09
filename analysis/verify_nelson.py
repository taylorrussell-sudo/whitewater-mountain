"""Verify archived Nelson temperature forecasts offline against ECCC Climate Hourly."""

import argparse
import csv
import hashlib
import json
import math
import re
import sqlite3
from collections import Counter
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from statistics import mean, median
from zoneinfo import ZoneInfo

from mountain_service import archive, archive_migration, archive_segments, store
from mountain_service.sources import NELSON, returned_point

HORIZONS = (6, 12, 24)
MICRO = 1_000_000
HOUR = 3600
SOURCES = ("ifs", "hrdps")
CLIMATE_ID = "1145M29"
STATION_ID = 6839
OBSERVATION_SOURCE = "https://api.weather.gc.ca/collections/climate-hourly"
REGIMES = ("below_-1C", "-1_to_1C", "above_1C")
LOCAL_PERIODS = ("00–05", "06–11", "12–17", "18–23")
PACIFIC = ZoneInfo("America/Vancouver")
PACIFIC_CHANGE = datetime(2026, 3, 8, 10, tzinfo=timezone.utc)
UTC_TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:Z|[+]00:00)?")


def parse_utc(label, *, implied=False, hourly=False):
    if not isinstance(label, str) or not UTC_TIMESTAMP.fullmatch(label):
        raise ValueError("Expected YYYY-MM-DDTHH:MM:SS in UTC")
    stamp = datetime.fromisoformat(label.replace("Z", "+00:00"))
    if stamp.tzinfo is None and implied:
        stamp = stamp.replace(tzinfo=timezone.utc)  # The ECCC UTC_DATE field is UTC.
    if stamp.tzinfo is None:
        raise ValueError("Expected an explicit UTC offset")
    if hourly and (stamp.minute or stamp.second):
        raise ValueError("Expected a whole UTC hour")
    return int(stamp.timestamp())


def format_utc(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat().replace("+00:00", "Z")


def civil_period(seconds):
    at = datetime.fromtimestamp(seconds, timezone.utc)
    zone = timezone(timedelta(hours=-7)) if at >= PACIFIC_CHANGE else PACIFIC
    return LOCAL_PERIODS[at.astimezone(zone).hour // 6]


def read_observation_edition(path, start, end):
    edition = json.loads(path.read_text(encoding="utf-8"))
    if (edition["source"] != OBSERVATION_SOURCE
            or parse_utc(edition["start_utc"], hourly=True) != start
            or parse_utc(edition["end_utc"], hourly=True) != end):
        raise ValueError("Observation edition station product or assessment window does not match")
    filenames = [row["file"] for row in edition["requests"]]
    if not filenames or any(not re.fullmatch(r"observations-[0-9]+[.]geojson", name) for name in filenames):
        raise ValueError("Invalid observation edition file names")
    paths = [path.parent / name for name in filenames]
    for file, entry in zip(paths, edition["requests"]):
        if hashlib.sha256(file.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError("Observation edition file checksum mismatch")
    return paths, parse_utc(edition["retrieved_utc"])


def finite_temperature(value):
    return type(value) in (int, float) and -90 <= value <= 65


def load_observations(paths, start, end):
    """Read downloaded GeoJSON pages. Only the temperature flag and row flag govern eligibility."""
    by_time = {}
    for path in paths:
        with path.open(encoding="utf-8") as file:
            collection = json.load(file)
        if collection["type"] != "FeatureCollection" or not isinstance(collection["features"], list):
            raise ValueError("Expected ECCC Climate Hourly GeoJSON FeatureCollection")
        for feature in collection["features"]:
            props = feature["properties"]
            geometry = feature["geometry"]
            lon, lat = geometry["coordinates"][:2]
            if (props["CLIMATE_IDENTIFIER"] != CLIMATE_ID or props["STN_ID"] != STATION_ID
                    or geometry["type"] != "Point" or not isinstance(props["ID"], str)
                    or not props["ID"] or abs(lon - NELSON["longitude"]) > 0.01
                    or abs(lat - NELSON["latitude"]) > 0.01
                    or not math.isfinite(lon) or not math.isfinite(lat)):
                raise ValueError("Observation identity or location does not match Nelson CS")
            at = parse_utc(props["UTC_DATE"], implied=True, hourly=True)
            if not start <= at < end:
                continue
            temp, flag, row_flag = props["TEMP"], props["TEMP_FLAG"], props["FLAG"]
            if flag not in (None, "") or row_flag not in (None, ""):
                status = "flagged_observation"
            elif not finite_temperature(temp):
                status = "missing_temperature" if temp is None else "invalid_observation"
            else:
                status = "eligible"
            observation = {
                "status": status, "id": props["ID"], "utc_label": props["UTC_DATE"],
                "local_date": props["LOCAL_DATE"], "local_hour": props["LOCAL_HOUR"],
                "temperature_c": temp if finite_temperature(temp) else None,
                "temp_flag": flag, "row_flag": row_flag,
            }
            previous = by_time.get(at)
            if previous is None:
                by_time[at] = observation
            elif previous != observation:
                by_time[at] = {"status": "conflicting_observations"}
    return by_time


def forecast_series(source, revision, retrieved_us=None):
    model = archive.SOURCES[source]
    if revision["contract"] == 2:
        from mountain_service import archive_format
        archive_format.validate_revision(source, retrieved_us, revision, legacy=False)
        row = revision["points"]["nelson"]["response"]
        values = row["hourly"].get("temperature_2m", [None] * len(row["hourly"]["time"]))
        point = {"requested_point": NELSON, "returned_point": returned_point(row, NELSON, 0.25,
                                                                             downscaled=True)}
        return point, dict(zip(row["hourly"]["time"], values))
    forecast = revision["forecast"]
    point = forecast["points"]["nelson"]
    if (revision["source"] != source or revision["contract"] != archive.HANDOFF_CONTRACT
            or revision["path"] != "live" or revision["provider"] != model.provider
            or revision["vertical_adjustment"] != "requested_elevation"
            or revision["valid_intervals"]["temperature_2m"] != [0, 0]
            or forecast["model"] != model.model or forecast["model_issued_at"] is not None
            or forecast["units"]["temperature_2m"] != "°C" or point["requested_point"] != NELSON):
        raise ValueError("Unexpected archived point, model, time support or temperature unit")
    returned_point(point["returned_point"], NELSON, 0.25, downscaled=True)
    times = point["times"]
    values = point["values"]["temperature_2m"]
    if (not isinstance(times, list) or not isinstance(values, list)
            or not 0 < len(times) == len(values) <= model.hours
            or any(type(t) is not int or t % HOUR != 0 for t in times)
            or any(left >= right for left, right in zip(times, times[1:]))):
        raise ValueError("Invalid archived temperature time axis")
    return point, dict(zip(times, values))


def inspect_forecast(select, decode, source, cutoff, valid, max_age):
    row = select(source, cutoff * MICRO)
    if row is None:
        return {"status": "no_sighting"}
    sighting, retrieved_us, _, digest, payload = row
    age = (cutoff * MICRO - retrieved_us) / MICRO
    result = {"sighting_id": sighting, "retrieved_us": retrieved_us, "revision_sha256": digest,
              "age_hours": age / HOUR}
    if age > max_age * HOUR:
        return {**result, "status": "old_sighting"}
    series = decode(source, digest, retrieved_us, payload)
    if series is None:
        return {**result, "status": "incompatible_revision"}
    point, values = series
    result.update(requested_point=point["requested_point"], returned_point=point["returned_point"])
    if valid not in values:
        return {**result, "status": "no_valid_hour"}
    temperature = values[valid]
    if temperature is None:
        return {**result, "status": "null_forecast"}
    if not finite_temperature(temperature):
        return {**result, "status": "invalid_temperature"}
    return {**result, "status": "eligible", "temperature_c": temperature}


def verify(archive_path, observations, start, end, max_age):
    cases = []
    with ExitStack() as stack:
        if archive_path.name == archive_segments.CATALOG:
            catalog = archive_segments.load(archive_path)
            for segment in archive_segments.inventory(archive_path, catalog):
                archive_migration.check_detached(segment)
            reader = stack.enter_context(archive_segments.Reader(archive_path))
            version, identity, inventory = archive.EXPANDED_VERSION, reader.identifier, reader.watermarks()
            select = reader.select
        else:
            archive_migration.check_detached(archive_path)
            db = stack.enter_context(archive.connect(archive_path))
            version = archive.schema_version(db)
            identity = archive.validate(db, versions=archive.READ_VERSIONS)
            inventory = archive.watermarks(db)

            def select(source, cutoff):
                row = archive_segments.read_row(db, source, cutoff)
                if row is None:
                    return None
                match = db.execute("SELECT payload FROM revision WHERE hash = ?", (row[3],)).fetchone()
                if match is None:
                    raise ValueError("Archive sighting references a missing revision")
                return (*row, match[0])

        @lru_cache(maxsize=32)
        def decode(source, digest, retrieved_us, payload):
            revision = archive.decode_revision(digest, payload, version)
            try:
                return forecast_series(source, revision, retrieved_us)
            except (KeyError, TypeError, ValueError, OverflowError):
                return None

        for valid in range(start, end, HOUR):
            obs = observations.get(valid, {"status": "no_observation"})
            period = civil_period(valid)
            temp = obs.get("temperature_c")
            regime = None
            if obs["status"] == "eligible":
                regime = REGIMES[0] if temp < -1 else REGIMES[2] if temp > 1 else REGIMES[1]
            for horizon in HORIZONS:
                cutoff = valid - horizon * HOUR
                forecasts = {key: inspect_forecast(select, decode, key, cutoff, valid, max_age)
                             for key in SOURCES}
                paired = obs["status"] == "eligible" and all(
                    value["status"] == "eligible" for value in forecasts.values())
                cases.append({"valid_utc": format_utc(valid), "cutoff_utc": format_utc(cutoff),
                              "horizon_hours": horizon, "local_time_period": period,
                              "observed_regime": regime, "observation": obs,
                              "forecasts": forecasts, "common_pair": paired})
    return cases, {"uuid": identity, "schema_version": version, "sources": inventory}


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def age_distribution(values):
    if not values:
        return {"n": 0, "min_h": None, "p50_h": None, "p90_h": None, "max_h": None}
    ordered = sorted(values)
    return {"n": len(values), "min_h": ordered[0], "p50_h": median(ordered),
            "p90_h": ordered[math.ceil(0.9 * len(values)) - 1], "max_h": ordered[-1]}


def summarize(cases):
    paired = [case for case in cases if case["common_pair"]]
    observed = [case for case in cases if case["observation"]["status"] == "eligible"]
    result = {
        "targets": len(cases), "eligible_observations": len(observed), "common_pairs": len(paired),
        "paired_coverage_all": ratio(len(paired), len(cases)),
        "paired_coverage_observed": ratio(len(paired), len(observed)),
        "observation_status": dict(Counter(case["observation"]["status"] for case in cases)),
        "models": {},
    }
    for key in SOURCES:
        selected = [case["forecasts"][key] for case in cases]
        status = Counter(forecast["status"] for forecast in selected)
        errors = [case["forecasts"][key]["temperature_c"] - case["observation"]["temperature_c"]
                  for case in paired]
        result["models"][key] = {
            "status": dict(status), "available_coverage_all": ratio(status["eligible"], len(cases)),
            "bias_c": mean(errors) if errors else None,
            "mae_c": mean(abs(error) for error in errors) if errors else None,
            "rmse_c": math.sqrt(mean(error**2 for error in errors)) if errors else None,
            "retrieval_age_selected": age_distribution(
                [forecast["age_hours"] for forecast in selected if "age_hours" in forecast]),
            "retrieval_age_paired": age_distribution([case["forecasts"][key]["age_hours"] for case in paired]),
        }
    return result


def by_horizon(cases):
    report = {}
    for h in HORIZONS:
        segment = [c for c in cases if c["horizon_hours"] == h]
        report[str(h)] = {
            "overall": summarize(segment),
            "observed_temperature_regime": {
                label: summarize([c for c in segment if c["observed_regime"] == label])
                for label in REGIMES
            },
            "nelson_civil_time": {
                label: summarize([c for c in segment if c["local_time_period"] == label])
                for label in LOCAL_PERIODS
            },
        }
    return report


def tighter_age(cases, hours):
    result = []
    for case in cases:
        forecasts = {
            key: {**forecast, "status": "old_sighting"}
            if forecast.get("age_hours", 0) > hours else forecast
            for key, forecast in case["forecasts"].items()
        }
        paired = case["common_pair"] and all(f["status"] == "eligible" for f in forecasts.values())
        result.append({**case, "common_pair": paired, "forecasts": forecasts})
    return result


def human_report(report):
    def metrics(entry):
        model = entry["models"]
        return " | ".join(
            f"{key.upper()} " + ("/".join(f"{model[key][field]:+.2f}" if field == "bias_c"
                                        else f"{model[key][field]:.2f}"
                                        for field in ("bias_c", "mae_c", "rmse_c"))
                                 if entry["common_pairs"] else "—")
            for key in SOURCES)

    lines = [
        "Nelson CS · forecast archive verification · temperature (°C)",
        f"{report['start_utc']} to {report['end_utc']} (exclusive)",
        "Hours denote cutoffs before valid time. Bias = forecast − observed.",
        "Common pairs only · model columns show bias / MAE / RMSE.",
    ]
    for horizon, groups in report["by_horizon"].items():
        overall = groups["overall"]
        n, m = overall["common_pairs"], overall["targets"]
        lines.append(f"\n{horizon}h · {n}/{m} common pairs ({n / m:.0%}) · {metrics(overall)}")
        lines.append(f"  Observation status {overall['observation_status']}")
        for key, info in overall["models"].items():
            age = info["retrieval_age_selected"]
            age_label = (f"{age['min_h']:.2f}/{age['p50_h']:.2f}/{age['p90_h']:.2f}/{age['max_h']:.2f}h"
                         if age["n"] else "—")
            lines.append(f"  {key.upper()} {info['status']} · age min/p50/p90/max {age_label}")
        for group in ("observed_temperature_regime", "nelson_civil_time"):
            for label, entry in groups[group].items():
                if entry["targets"]:
                    lines.append(f"  {label} · {entry['common_pairs']}/{entry['targets']} · {metrics(entry)}")
    lines.append("\nThe JSON includes the tighter 3h age sensitivity and all breakdowns.")
    return "\n".join(lines) + "\n"


def write_exports(output, report, cases, summary):
    output.mkdir(mode=0o700)
    (output / "summary.txt").write_text(summary, encoding="utf-8")
    (output / "summary.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    columns = ["valid_utc", "cutoff_utc", "horizon_hours", "local_time_period", "observed_regime", "common_pair"]
    obs_fields = ["status", "id", "utc_label", "local_date", "local_hour", "temperature_c", "temp_flag", "row_flag"]
    fc_fields = ["status", "sighting_id", "retrieved_us", "revision_sha256", "age_hours", "temperature_c",
                 "requested_point", "returned_point"]
    with (output / "cases.csv").open("x", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([*columns, *(f"observation_{k}" for k in obs_fields),
                         *(f"{source}_{k}" for source in SOURCES for k in fc_fields)])
        for case in cases:
            fields = [case["forecasts"][source].get(key) for source in SOURCES for key in fc_fields]
            serialized = [json.dumps(value, separators=(",", ":"), allow_nan=False)
                          if isinstance(value, dict) else value for value in fields]
            writer.writerow([*(case[key] for key in columns),
                             *(case["observation"].get(key) for key in obs_fields), *serialized])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True, help="detached owner-only SQLite archive or monthly catalog")
    obs_group = parser.add_mutually_exclusive_group(required=True)
    obs_group.add_argument("--observations", action="append", type=Path,
                           help="ECCC Climate Hourly GeoJSON file (repeat for multiple pages)")
    obs_group.add_argument("--observation-edition", type=Path, help="edition.json produced by fetch_nelson")
    parser.add_argument("--observations-retrieved-at", help="UTC timestamp for manually supplied GeoJSON")
    parser.add_argument("--start", required=True, help="first UTC valid hour, inclusive")
    parser.add_argument("--end", required=True, help="last UTC boundary, exclusive")
    parser.add_argument("--output", type=Path, required=True, help="new private directory for report files")
    args = parser.parse_args(argv)
    try:
        start, end = (parse_utc(label, hourly=True) for label in (args.start, args.end))
        if args.observation_edition is not None:
            if args.observations_retrieved_at:
                raise ValueError("The observation edition already records retrieval time")
            paths, observed_at = read_observation_edition(args.observation_edition, start, end)
        else:
            paths = args.observations
            observed_at = parse_utc(args.observations_retrieved_at)
        if end <= start:
            raise ValueError("End must follow start")
        if end - HOUR > observed_at:
            raise ValueError("Observation export precedes the final target hour")
        observations = load_observations(paths, start, end)
        cases, identity = verify(args.archive, observations, start, end, max_age=6)
        # At a tighter age limit the latest eligible sighting cannot change.
        tighter = tighter_age(cases, hours=3)
        report = {
            "format_version": 1, "comparison": "prospective_archive_as_of",
            "station": {"name": "Nelson CS", "climate_id": CLIMATE_ID, "station_id": STATION_ID},
            "observation_source": OBSERVATION_SOURCE, "observation_credit": "Environment and Climate Change Canada",
            "observations_retrieved_utc": format_utc(observed_at), "temperature_unit": "°C",
            "model_initialization": None, "start_utc": format_utc(start), "end_utc": format_utc(end),
            "max_age_hours": 6, "archive": identity, "by_horizon": by_horizon(cases),
            "age_sensitivity_3h": {
                str(h): summarize([c for c in tighter if c["horizon_hours"] == h])
                for h in HORIZONS
            },
        }
        summary = human_report(report)
        write_exports(args.output, report, cases, summary)
    except (KeyError, TypeError, ValueError, OverflowError, OSError, sqlite3.Error) as exc:
        parser.exit(2, f"Verification failed: {exc}\n")
    print(summary, end="")


if __name__ == "__main__":
    main()
