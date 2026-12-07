"""Read specific, qualified provincial temperature editions for offline verification."""

import csv
from datetime import datetime, timezone, timedelta

from .verify_nelson import finite_temperature, format_utc

SITES = {
    "redfish": {"station": "Redfish Creek (2D14P)", "latitude": 49.69008, "longitude": -117.08650,
                "elevation": 2100, "source": "B.C. ASWS archived hourly air temperature",
                "measurement_support": "Hourly labels; averaging and per-value QA unreported"},
    "southridge": {"station": "Southridge RAWS (31321)", "latitude": 49.41778, "longitude": -117.16111,
                   "elevation": 1990, "source": "B.C. Weather Archive February 2026 PRES TEMP",
                   "measurement_support": "Top-of-hour present temperature; RAW/ST row type, no per-value QA"},
}


def redfish_rows(reader):
    if not {"DATE(UTC)", "2D14P Redfish Creek"}.issubset(reader.fieldnames or ()):
        raise ValueError("Expected the licensed ASWS hourly temperature CSV with Redfish Creek")
    for row in reader:
        label = datetime.strptime(row["DATE(UTC)"].strip(), "%Y-%m-%d %H:%M")
        if label.minute:
            raise ValueError("Expected hourly ASWS temperature labels")
        at = int(label.replace(tzinfo=timezone.utc).timestamp())
        yield at, row["2D14P Redfish Creek"], "unreported"


def southridge_rows(reader):
    if not {"CODE", "DATE TIME", "OBS TYPE", "PRES TEMP"}.issubset(reader.fieldnames or ()):
        raise ValueError("Expected a Southridge provincial archive CSV")
    # Evidence from same-sensor UTC matching in PR #29 applies only to this edition.
    offset = timezone(timedelta(hours=-8))
    for row in reader:
        label = datetime.strptime(row["DATE TIME"], "%Y/%m/%d %H:%M")
        if row["CODE"] != "31321" or (label.year, label.month) != (2026, 2) or label.minute:
            raise ValueError("Expected hourly Southridge station 31321 labels in February 2026")
        yield int(label.replace(tzinfo=offset).timestamp()), row["PRES TEMP"], row["OBS TYPE"]


def load_mountain_observations(site, paths, start, end):
    by_time = {}
    parse_rows = redfish_rows if site == "redfish" else southridge_rows
    for path in paths:
        with path.open(encoding="utf-8-sig", newline="") as file:
            for at, value, row_type in parse_rows(csv.DictReader(file)):
                if not start <= at < end:
                    continue
                value = value.strip() if value is not None else ""
                temperature = float(value) if value else None
                if temperature is None or temperature == -99:
                    status = "missing_temperature"
                elif not finite_temperature(temperature) or row_type not in {"unreported", "RAW", "ST"}:
                    status = "invalid_reading"
                else:
                    status = "eligible"
                record = {"id": f"{site}/{format_utc(at)}", "status": status,
                          "temperature_c": temperature if status == "eligible" else None,
                          "row_type": row_type}
                if at in by_time and record != by_time[at]:
                    record = {"status": "conflicting_observations"}
                by_time[at] = record
    return by_time
