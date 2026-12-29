"""Replay detached JSON only. All times normalized before comparisons."""
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from .ledger import HOUR, PACIFIC, UTC, labels, number, position, require, stamp

MODELS = ("IFS", "HRDPS")
FIELDS = ("snow_cm", "solid_mm", "total_mm", "air_c", "wind_ms")


def window(day, period, lead):
    """Return UTC decision and remaining whole-hour support."""
    require(period in ("night", "day") and type(lead) is int and lead > 0, "bad decision")
    d = date.fromisoformat(day)
    end = datetime.combine(d, time(9), PACIFIC).astimezone(UTC)
    start = datetime.combine(d - timedelta(days=1),
                             time(16 if period == "night" else 9), PACIFIC).astimezone(UTC)
    cutoff = end - lead * HOUR
    return cutoff, max(start, cutoff), end


def validate(data):
    require(data["format"] == "forecast-1" and data["scope"] in ("synthetic", "approved"),
            "forecast format")
    # Fail closed on stale zoneinfo rather than silently shifting a season.
    require(window("2026-12-29", "night", 24)[2].hour == 16,
            "update America/Vancouver time zone rules")
    ids, runs = set(), set()
    for f in data["forecasts"]:
        labels(f, "model version site source rights product")
        require(f["model"] in MODELS and f["product"] in ("capture", "run"), "bad product")
        require(type(f["id"]) is int and f["id"] not in ids, "duplicate sighting ID")
        ids.add(f["id"])
        if data["scope"] == "approved":
            require(f["rights"] != "synthetic", "practice forecast in approved plan")
        position(f["point"])
        position(f["cell"])
        init, got, saved, public = [stamp(f[k]) if f[k] is not None else None
                                    for k in ("init", "retrieved", "ingested", "published")]
        if public:
            labels(f, "evidence")
            require(not init or public >= init, "release before run")
        if f["product"] == "capture":
            require(got and saved and (not init or init <= got) and (not public or public <= got),
                    "invalid capture times")
        else:
            key = (f["model"], f["site"], init)
            require(init and key not in runs, "one retrospective edition per initialization")
            runs.add(key)
        if any(r.get("solid_mm") is not None for r in f["hours"]):
            labels(f, "water_source")
            require(f.get("water_kind") == "independent_solid", "unqualified water source")
        times = set()
        for row in f["hours"]:
            t = stamp(row["end"])
            require(t not in times and not (t.minute or t.second or t.microsecond),
                    "duplicate or partial forecast hour")
            require(not init or t > init, "accumulation starts before initialization")
            times.add(t)
            for field in FIELDS:
                if row.get(field) is not None:
                    number(row[field], signed=field == "air_c")
            if row.get("solid_mm") is not None and row.get("total_mm") is not None:
                require(row["solid_mm"] <= row["total_mm"], "solid water exceeds total")


def select(data, task, model, at, start, end):
    """Return audit record plus complete hourly vector or None. No fallback."""
    require(at <= start < end, "nonfuture window")
    product = task["product"]
    specs = data["sites"][task["site"]]
    expect = specs[model]
    pool = [f for f in data["forecasts"] if f["site"] == task["site"]
            and f["product"] == product and f["model"] == model]
    audit = {"expected": (end-start)//HOUR, "reason": "absent"}
    if product == "capture":
        f = max((f for f in pool if stamp(f["retrieved"]) <= at),
                key=lambda f: (stamp(f["retrieved"]), f["id"]), default=None)
    else:
        require(product == "run", "invalid product")
        init = stamp(task["run"])
        if init > at:
            return dict(audit, reason="future initialization"), None
        f = next((f for f in pool if stamp(f["init"]) == init), None)
    if f is None:
        return audit, None
    audit.update({k: v for k, v in f.items() if k != "hours"})
    if f["init"]:
        audit["opening_lead_h"] = (end - stamp(f["init"])).total_seconds()/3600
    if product == "capture":
        got = stamp(f["retrieved"])
        if not got <= stamp(f["ingested"]) <= at:
            return dict(audit, reason="ingestion clock"), None
        if at-got > 6*HOUR:
            return dict(audit, reason="stale capture"), None
        audit["availability"] = "received"
    else:
        audit["availability"] = "retrospective only"
        if f["published"] and stamp(f["published"]) > at:
            return dict(audit, reason="published too late"), None
    if f["point"] != specs["point"] or f["cell"] != expect["cell"]:
        return dict(audit, reason="site or grid changed"), None
    if f["version"] != expect["version"] or f["source"] != expect["source"]:
        return dict(audit, reason="source or version changed"), None
    hours = {stamp(row["end"]): row for row in f["hours"]}
    times = [start + HOUR*i for i in range(1, audit["expected"]+1)]
    rows = [hours.get(t, {}) for t in times]
    audit["missing"] = [t.isoformat() for t, r in zip(times, rows) if r.get("snow_cm") is None]
    audit["complete"] = len(times)-len(audit["missing"])
    if audit["missing"]:
        last = max((t for t, row in hours.items() if row.get("snow_cm") is not None), default=start)
        reason = "interior gap" if stamp(audit["missing"][0]) <= last else "missing tail"
        return dict(audit, reason=reason), None
    audit["missing_fields"] = {field: sum(r.get(field) is None for r in rows) for field in FIELDS}

    def total(field):
        if all(r.get(field) is not None for r in rows):
            return sum(number(r[field]) for r in rows)
        return None

    solid, total_mm = total("solid_mm"), total("total_mm")
    audit.update(solid_mm=solid, total_mm=total_mm, phase="unknown", temperature="unknown")
    if total_mm is not None and solid is not None:
        audit["phase"] = ("dry" if not total_mm else "liquid" if not solid else
                          "solid" if solid == total_mm else "mixed")
    if all(r.get("air_c") is not None for r in rows):
        temps = [number(r["air_c"], signed=True) for r in rows]
        audit["temperature"] = ("below freezing" if max(temps) < 0 else
                                "above freezing" if min(temps) > 0 else "touches or crosses zero")
    return dict(audit, reason="ok"), rows


def candidates(rows):
    """Independent calculations from hourly water, never reverse delivered cm."""
    raw = sum(number(r["snow_cm"]) for r in rows)
    result = {"raw": raw}
    if any(r.get("solid_mm") is None for r in rows):
        return result
    solid = [number(r["solid_mm"]) for r in rows]
    for ratio in (7, 10, 15):
        result[str(ratio) + ":1"] = sum(solid)*ratio/10
    if all(r.get("air_c") is not None and r["air_c"] <= 0 for r in rows):
        # Anderson fresh snow curve restricted to nonpositive air temperatures.
        def cold_density(row):
            x = max(Decimal(0), 15 + number(row["air_c"], signed=True))
            return 50 + Decimal("1.7")*x*x.sqrt()
        result["cold"] = sum(100*w/cold_density(r) for w, r in zip(solid, rows))
    if all(r.get("air_c") is not None and r.get("wind_ms") is not None for r in rows):
        # Vionnet et al. (2012), Crocus fresh snow density, kg/m³.
        def density(row):
            air = number(row["air_c"], signed=True)
            wind = number(row["wind_ms"])
            return max(Decimal(50), 109 + 6*air + 26*wind.sqrt())
        result["crocus"] = sum(100*w/density(r) for w, r in zip(solid, rows))
    return result
