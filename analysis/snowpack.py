"""Summarize B.C. ASWS hourly snowpack editions offline, at a fixed UTC hour."""

import argparse
import csv
from calendar import isleap
from collections import Counter
from datetime import date, datetime, timedelta
import hashlib
import json
from math import isfinite
from pathlib import Path
from statistics import mean, median, quantiles

DAY = timedelta(days=1)
METRICS = {"depth": "cm", "swe": "mm"}


def water_year_start(day):
    return day.year - (day.month < 10)


def parse_edition(path, station):
    """An hourly catalogue table has UTC labels and no per-value QA column."""
    samples = {}
    with path.open(encoding="utf-8-sig", newline="") as body:
        rows = csv.reader(body)
        header = next(rows, [])
        if (not header or header[0] != "DATE(UTC)" or station == "DATE(UTC)"
                or header.count(station) != 1):
            raise ValueError(f"{path.name}: expected a unique station column in a DATE(UTC) table")
        column = header.index(station)
        for line, row in enumerate(rows, 2):
            if len(row) != len(header):
                raise ValueError(f"{path.name}:{line}: incomplete or overwide record")
            at = datetime.strptime(row[0], "%Y-%m-%d %H:%M")
            if at.minute or at in samples:
                raise ValueError(f"{path.name}:{line}: duplicate or non-hourly timestamp")
            raw = row[column].strip()
            try:
                value = float(raw) if raw else None
            except ValueError:
                value = float("nan")
            if value is not None and (not isfinite(value) or value < 0):
                samples[at] = ("invalid", None)
            else:
                samples[at] = ("blank" if value is None else "numeric", value)
    if not samples:
        raise ValueError(f"{path.name}: empty edition")
    digest = hashlib.sha256()
    with path.open("rb") as body:
        for block in iter(lambda: body.read(1024 * 1024), b""):
            digest.update(block)
    return samples, {"file": path.name, "sha256": digest.hexdigest(),
                     "first_label_utc": min(samples).isoformat() + "Z",
                     "last_label_utc": max(samples).isoformat() + "Z",
                     "rows": len(samples)}


def expected_dates(year, end):
    start = date(year, 10, 1)
    count = (min(date(year + 1, 10, 1), end + DAY) - start).days
    return (start + DAY * n for n in range(count))


def seasonal_summary(year, by_day, hourly_status, end):
    dates = list(expected_dates(year, end))
    values = {day: by_day[day] for day in dates if day in by_day}
    hourly = hourly_status.get(year, Counter())
    expected_hours = len(dates) * 24
    daily = {"numeric": len(values), "expected": len(dates)}
    peak = max(values, key=values.get) if values else None
    # Describe a measured run of zero readings after the observed peak.
    zero_run = None
    if peak is not None and values[peak] > 0:
        streak = 0
        for day in dates:
            if day <= peak:
                continue
            streak = streak + 1 if values.get(day) == 0 else 0
            if streak == 7:
                zero_run = day - 6 * DAY
                break
    return {"hourly": {"expected": expected_hours, "numeric": hourly["numeric"],
                       "blank": hourly["blank"], "invalid": hourly["invalid"],
                       "absent": expected_hours - sum(hourly.values())},
            "fixed_hour": daily,
            "observed_daily_max": values[peak] if peak else None,
            "first_daily_max_date": peak.isoformat() if peak else None,
            "first_post_peak_seven_zero_days_start": zero_run.isoformat() if zero_run else None}


def reference_curve(by_day, ref_start, ref_end, minimum):
    bins = {}
    for day, value in by_day.items():
        if ref_start <= water_year_start(day) <= ref_end:
            bins.setdefault(day.strftime("%m-%d"), []).append(value)
    curve = {}
    for day in sorted(expected_dates(2019, date(2020, 9, 30)), key=lambda d: d.strftime("%m-%d")):
        key = day.strftime("%m-%d")
        values = bins.get(key, [])
        possible = sum(1 for year in range(ref_start, ref_end + 1)
                       if key != "02-29" or isleap(year + 1))
        stats = {"n": len(values), "possible": possible}
        if len(values) >= minimum:
            p10, p90 = quantiles(values, n=10, method="inclusive")[::8]
            stats.update(mean=mean(values), median=median(values), p10=p10, p90=p90)
        curve[key] = stats
    return curve


def compare(value, reference):
    result = {"value": value, **reference}
    for method in ("median", "mean"):
        normal = reference.get(method)
        result[f"percent_of_{method}"] = 100 * value / normal if normal and value is not None else None
    normal = reference.get("median")
    result["departure_from_median"] = value - normal if value is not None and normal is not None else None
    return result


def seasonal_comparison(by_day, ref_start, ref_end, as_of, hour, minimum):
    """Align four water years on a leap-capable Oct–Sep axis, preserving nulls."""
    season = water_year_start(as_of)
    if not 1 <= ref_start <= ref_end < season or not 2 <= minimum <= ref_end - ref_start + 1:
        raise ValueError("Select completed reference years and a supported minimum")
    if not 0 <= hour < 24:
        raise ValueError("Expected a fixed UTC hour from 0 to 23")
    seasons = list(range(season, season - 4, -1))
    curve = reference_curve(by_day, ref_start, ref_end, minimum)
    rows = []
    for template in expected_dates(2019, date(2020, 9, 30)):
        key = template.strftime("%m-%d")
        values = []
        observation_utc = None
        for year in seasons:
            try:
                day = template.replace(year=year + (template.month < 10))
            except ValueError:  # Never fold a missing Feb 29 into a neighbouring day.
                values.append(None)
                continue
            value = by_day.get(day) if day <= as_of else None
            values.append(value)
            if year == season and value is not None:
                observation_utc = f"{day}T{hour:02d}:00:00Z"
        rows.append({"day": key, "observation_utc": observation_utc, "previous": values[1:],
                     **compare(values[0], curve[key])})
    return {"seasons": seasons, "days": rows}


def study_metric(archive, current, station, ref_start, ref_end, as_of, hour, minimum, *, seasonal=False):
    history, history_source = parse_edition(archive, station)
    recent, recent_source = parse_edition(current, station)
    season = water_year_start(as_of)
    rollover = datetime(season, 10, 1)
    if max(history) >= rollover or min(recent) < rollover:
        raise ValueError("Expected distinct archived water years and the as-of current water-year edition")
    if seasonal:
        if max(recent).date() >= date(season + 1, 10, 1):
            raise ValueError("Current edition extends beyond the as-of water year")
        first_label, last_label = min(history).date(), max(history).date()
        if first_label > date(ref_start, 10, 1) or last_label < date(ref_end + 1, 9, 30):
            raise ValueError("Archive labels must span the completed reference years")
    elif max(history).year < ref_end + 1 or not min(recent).date() <= as_of <= max(recent).date():
        raise ValueError("Input editions do not cover the requested periods")
    by_day = {}
    hourly = {}
    first_year = water_year_start(min(history).date())
    if ref_start < first_year:
        raise ValueError("Reference starts before archive coverage")
    samples = []
    # Previous water years include 24 UTC hours per date. The as-of year
    # stops at the selected hour, so later hours are outside the denominator.
    cutoff = datetime.combine(as_of, datetime.min.time()).replace(hour=hour)
    for edition in (history, recent):
        for at, (status, value) in edition.items():
            if at > cutoff:
                continue
            year = water_year_start(at.date())
            hourly.setdefault(year, Counter())[status] += 1
            if status == "numeric":
                samples.append(at)
                if at.hour == hour:
                    by_day[at.date()] = value
    if seasonal:
        return {"archive": history_source, "current": recent_source,
                **seasonal_comparison(by_day, ref_start, ref_end, as_of, hour, minimum)}
    seasons = {year: seasonal_summary(year, by_day, hourly, as_of)
               for year in range(first_year, season + 1)}
    seasons[season]["hourly"]["expected"] -= 23 - hour
    seasons[season]["hourly"]["absent"] -= 23 - hour
    curve = reference_curve(by_day, ref_start, ref_end, minimum)
    key = as_of.strftime("%m-%d")
    previous = []
    for year in range(season - 1, max(first_year - 1, season - 4), -1):
        previous_calendar_year = year + (as_of.month < 10)
        try:
            day = as_of.replace(year=previous_calendar_year)
        except ValueError:  # February 29 has no value in non-leap years.
            day = None
        previous.append({"water_year_start": year, "date": day.isoformat() if day else None,
                         "value": by_day.get(day), "in_reference": ref_start <= year <= ref_end})
    return {"archive": history_source, "current": recent_source,
            "first_numeric_utc": min(samples).isoformat() + "Z" if samples else None,
            "last_numeric_utc": max(samples).isoformat() + "Z" if samples else None,
            "seasons": seasons, "reference_curve": curve,
            "as_of": compare(by_day.get(as_of), curve[key]), "previous": previous}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--station", default="2D14P Redfish Creek", help="Exact station column")
    for metric in METRICS:
        for edition in ("archive", "current"):
            parser.add_argument(f"--{metric}-{edition}", type=Path, required=True)
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    parser.add_argument("--hour", type=int, choices=range(24), default=0, metavar="UTC_HOUR")
    parser.add_argument("--reference", nargs=2, type=int, required=True, metavar=("FIRST", "LAST"),
                        help="Inclusive water-year start years")
    parser.add_argument("--minimum", type=int, default=10, help="Minimum valid years per calendar date")
    parser.add_argument("--seasonal", action="store_true", help="Export daily comparison and previous season traces")
    args = parser.parse_args()
    start, end = args.reference
    if not 1 <= start <= end < water_year_start(args.as_of) or not 2 <= args.minimum <= end - start + 1:
        parser.error("Select completed reference years and a minimum between 2 and the reference length")
    report = {"station": args.station, "as_of_date": args.as_of.isoformat(), "hour_utc": args.hour,
              "reference_water_year_starts": args.reference, "minimum_years": args.minimum,
              "metrics": {}}
    for metric, unit in METRICS.items():
        archive = getattr(args, f"{metric}_archive")
        current = getattr(args, f"{metric}_current")
        report["metrics"][metric] = {"unit": unit, **study_metric(
            archive, current, args.station, start, end, args.as_of, args.hour, args.minimum, seasonal=args.seasonal)}
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
