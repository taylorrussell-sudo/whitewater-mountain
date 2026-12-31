"""As-of capture selection and controls on detached forecast-1 projections."""
from datetime import datetime
from decimal import Decimal as D

from ..snowstudy import match, replay
from ..snowstudy.ledger import HOUR, UTC, labels, number, position, require, stamp
from .physics import LIMITS, attribution, checked, summarize


def opening(day, period="night", decision="09"):
    """Prior civil 09/16 or elapsed hours before opening. Return UTC instants."""
    morning, afternoon, end = (datetime.fromtimestamp(t, UTC) for t in replay.bounds(day))
    require(period in ("night", "day"), "period")
    if decision in ("09", "16"):
        at = morning if decision == "09" else afternoon
    else:
        require(type(decision) is int and decision > 0, "decision")
        at = end - decision*HOUR
    return support(at, morning if period == "day" else afternoon, end)


def support(at, start, end):
    require(all(t.utcoffset() is not None for t in (at, start, end)), "offset required")
    at, start, end = (t.astimezone(UTC) for t in (at, start, end))
    floor = at.replace(minute=0, second=0, microsecond=0)
    require(all(not (t.minute or t.second or t.microsecond) for t in (start, end)),
            "partial measurement hour")
    left = max(start, floor + HOUR if floor < at else at)
    require(start <= left < end and end-start <= 170*HOUR, "no supported complete hours")
    return dict(at=at, original=start, start=left, end=end,
                stage="remaining" if left > start else "full")


def speed_ms(kmh):
    """Projection helper for the two point editions. Keep original km/h in the source."""
    return None if kmh is None else checked("wind_ms", number(kmh)/D("3.6"))


# Offline projection from a preverified, GMT point. Never open the database.
COLUMNS = {
    "snowfall": ("snow_cm", "cm"),
    "snowfall_water_equivalent": ("solid_mm", "mm"),
    "precipitation": ("total_mm", "mm"),
    "rain": ("rain_mm", "mm"),
    "temperature_2m": ("air_c", "°C"),
    "wet_bulb_temperature_2m": ("bulb_c", "°C"),
    "wind_speed_10m": ("wind_ms", "km/h"),
}


def project_hours(times, values, units, intervals):
    """Normalized accepted columns only. Preserve rejected/omitted masks upstream."""
    require(times and all(type(t) is int and t % 3600 == 0 for t in times)
            and all(a < b for a, b in zip(times, times[1:])), "expected increasing UTC hours")
    require(values.keys() <= COLUMNS.keys(), "unrecognized point field")
    rows = [dict(end=datetime.fromtimestamp(t, UTC).isoformat()) for t in times]
    for key, column in values.items():
        name, unit = COLUMNS[key]
        expected = [-3600, 0] if unit in ("mm", "cm") else [0, 0]
        require(units.get(key) == unit and intervals.get(key) == expected
                and isinstance(column, list) and len(column) == len(times), "unit, support or length")
        for row, value in zip(rows, column):
            row[name] = speed_ms(value) if name == "wind_ms" else checked(name, value)
    return rows


def validate(plan):
    require(plan["edition"] == "ww11b1-1", "analysis edition")
    match.validate(plan)
    through = stamp(plan["through"])
    for site, spec in plan["sites"].items():
        require(site.strip(), "site")
        position(spec["point"])
        labels(spec, "instrument method")
        for model in match.MODELS:
            labels(spec[model], "source version")
            position(spec[model]["cell"])
    for f in plan["forecasts"]:
        require(f["site"] in plan["sites"] and f["product"] == "capture", "capture only")
        require(stamp(f["ingested"]) <= through, "capture beyond snapshot")
        if f.get("water_kind") is not None:
            require(f["water_kind"] == "independent_solid" and
                    f["water_source"] == "snowfall_water_equivalent", "water lineage")
        for row in f["hours"]:
            require(row.keys() <= LIMITS.keys() | {"end"}, "unexpected hour field or unit")
            for key in LIMITS:
                checked(key, row.get(key))


def sample(f, target):
    start, end = target["start"], target["end"]
    times = [start + i*HOUR for i in range(1, (end-start)//HOUR+1)]
    rows = {stamp(r["end"]): r for r in f["hours"]}
    result = summarize(rows.get(t, {}) for t in times)
    data = {}
    for t, h in zip(times, result["hours"]):
        h.update(end=t.isoformat(), absent=t not in rows)
        r = h["raw"]
        u = r["wind_ms"]
        data[int(t.timestamp())] = (r["snow_cm"], r["air_c"], None if u is None else u*D("3.6"))
    timing = replay.amount(data, int(start.timestamp()), int(end.timestamp()), True)
    timing.pop("depth_scale_only", None)
    result["timing"] = timing
    return result


def select(plan, model, site, target):
    spec = plan["sites"][site]
    at = target["at"]
    if at > stamp(plan["through"]):
        return dict(status="beyond snapshot")
    pool = sorted((f for f in plan["forecasts"] if f["model"] == model and f["site"] == site
                   and stamp(f["retrieved"]) <= at),
                  key=lambda f: (stamp(f["retrieved"]), f["id"]), reverse=True)
    if not pool:
        return dict(status="absent")

    def compatible(f):
        return f["point"] == spec["point"] and all(
            f[k] == spec[model][k] for k in ("source", "version", "cell"))

    chosen = pool[0]
    got = stamp(chosen["retrieved"])
    audit = {k: v for k, v in chosen.items() if k != "hours"}
    audit["lead_hours"] = (target["end"]-got).total_seconds()/3600
    if not got <= stamp(chosen["ingested"]) <= at:
        return dict(status="ingestion clock", audit=audit)
    if at-got > 6*HOUR:
        return dict(status="stale", audit=audit)
    if not compatible(chosen):
        return dict(status="site, grid or product drift", audit=audit)
    result = sample(chosen, target)
    result.update(status="ok", audit=audit, previous=None)
    if result["snow_cm"] is not None:
        for old in pool[1:]:
            if not stamp(old["retrieved"]) <= stamp(old["ingested"]) <= at:
                continue
            if not compatible(old):
                break
            before = sample(old, target)["snow_cm"]
            if before is not None:
                result["previous"] = dict(id=old["id"], retrieved=old["retrieved"],
                                          cm=before, delta_cm=result["snow_cm"]-before)
                break
    return result


def forecast(plan, site, target):
    validate(plan)
    return _forecast(plan, site, target)


def _forecast(plan, site, target):
    require(target == support(target["at"], target["original"], target["end"]), "support")
    result = {m: select(plan, m, site, target) for m in match.MODELS}
    result["agreement"] = replay.compare(*(result[m].get("timing", {"cm": None})
                                            for m in match.MODELS))
    if all("hours" in result[m] for m in match.MODELS):
        result["hrdps_minus_ifs"] = attribution(*(result[m]["hours"] for m in match.MODELS))
    return result


def contrast(a, b):
    """Two selected results, same model/run/processing. Difference B minus A."""
    x, y = a["audit"], b["audit"]
    require(x["init"] and y["init"] and stamp(x["init"]) == stamp(y["init"])
            and all(x[k] == y[k] for k in ("model", "version", "source"))
            and [h["end"] for h in a["hours"]] == [h["end"] for h in b["hours"]],
            "need same run, product and hours")
    horizontal = x["point"][:2] != y["point"][:2]
    vertical = x["point"][2] != y["point"][2]
    changed = x["cell"][:2] != y["cell"][:2]
    require(horizontal or vertical, "identical target")
    kind = "combined" if vertical and (horizontal or changed) else (
        "height" if vertical else "geography")
    keys = ("snow_cm", "solid_mm", "total_mm", "crocus_cm")
    return dict(kind=kind, cell_changed=changed, water=attribution(a["hours"], b["hours"]),
                delta={k: b[k]-a[k] if None not in (a[k], b[k]) else None for k in keys})


def detached_v1(series, through, day, decision="09", period="night"):
    """WW-05A validated in-memory timeline hook. Never open an archive."""
    target = opening(day, period, decision)
    at = int(target["at"].timestamp())*replay.U
    histories = {m: replay.History(series[m]) for m in replay.MODELS}
    row = replay.decision(histories, through, replay.bounds(day), at)
    key = period + ("_remaining" if target["stage"] == "remaining" else "")
    out = dict(target=target, agreement=row["pairs"][key])
    for m in replay.MODELS:
        item = row[m]
        if item["status"] != "ok":
            out[m] = dict(status=item["status"])
            continue
        summary = item[key].copy()
        summary.pop("depth_scale_only", None)
        temps = summary.get("wet_air_c")
        state = "unknown"
        if summary["cm"] == 0:
            state = "no forecast snow"
        elif temps and not summary["unknown_air"]:
            state = ("marginal" if summary["near"] else "cold" if temps[1] < -1
                     else "warm" if temps[0] > 1 else "variable")
        capture = histories[m].choose(at)[0]
        out[m] = dict(summary, thermal=state, id=item["id"], retrieved=item["retrieved"],
                      ingested=item["ingested"], cell=capture.points["lodge"]["returned_point"])
    return out
