"""Descriptive Lodge replay on WW-05A timelines. UTC microseconds for receipt clocks."""
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from statistics import median

from .ledger import PACIFIC, UTC, number, require
from .match import window

U = 1_000_000
H = 3600
HU = H * U
MODELS = ("ifs", "hrdps")
LEVELS = (0, 5, 10, 15, 25, 40)
# Minutes before opening. Include a 36 h planning check in batch only.
DECISIONS = (4320, 2880, 1680, 1495, 1440, 1260, 1020, 900, 780, 720, 660, 540, 360, 240, 180, 120)
TARGET = date(2026, 12, 30)


def local(us):
    return (datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=us)).astimezone(PACIFIC).isoformat()


def bounds(day):
    require(window("2026-12-30", "day", 24)[2].hour == 16, "update tzdata")
    _, start, end = window(day.isoformat(), "day", 72)
    night = window(day.isoformat(), "night", 72)[1]
    return tuple(int(t.timestamp()) for t in (start, night, end))


def tier(cm):
    return sum(cm >= n if n else cm > 0 for n in LEVELS)


class History:
    def __init__(self, line):
        line.order()
        self.rows = line.rows
        self.position = {}
        self.last = []
        latest = 0
        for i, c in enumerate(self.rows):
            self.position[c.i] = i
            latest = max(latest, c.points["lodge"]["times"][-1])
            self.last.append(latest)
        self.reused = set()
        seen = set()
        for c in sorted(self.rows, key=lambda x: (x.w, x.i)):
            if c.digest in seen:
                self.reused.add(c.i)
            seen.add(c.digest)

    def choose(self, at):
        i = bisect_right(self.rows, at, key=lambda c: c.r)
        c = self.rows[i-1] if i else None
        if not c:
            return None, "absent"
        if not c.r <= c.w <= at:
            return None, "late_or_clock"
        if at - c.r > 6 * HU:
            return None, "stale"
        return c, "ok"


def fields(c):
    p = c.points["lodge"]
    return dict(zip(p["times"], zip(*(p["values"][k] for k in
                                      ("snowfall", "temperature_2m", "wind_speed_10m")))))


def amount(data, start, end, detail=False):
    """Preceding-hour bins. Preserve the missing mask even on short horizons."""
    times = range(start + H, end + 1, H)
    missing = [t for t in times if t not in data or data[t][0] is None]
    result = dict(hours=len(times), missing=len(missing), cm=None)
    if detail:
        result.update(start=local(start*U), end=local(end*U),
                      missing_ends=[local(t*U) for t in missing])
        if missing:
            result["partial_only_cm"] = sum(number(data[t][0]) for t in times if t not in missing) if len(missing) < len(times) else None
    if missing or not times:
        return result
    total = Decimal(0)
    curve, wet = {}, []
    for t in times:
        snow, air, wind = data[t]
        total += number(snow)
        curve[t] = total
        if snow:
            wet.append(t)
    half = next((t for t in wet if curve[t]*2 >= total), None)
    air = [data[t][1] for t in wet if data[t][1] is not None]
    result.update(cm=total, tier=tier(total), half=half, near=any(abs(x) <= 1 for x in air),
                  unknown_air=len(wet)-len(air))
    if detail:
        wind = [data[t][2] for t in wet if data[t][2] is not None]
        peak = max(data[t][0] for t in times)
        result.update(half_local=local(half*U) if half else None, wet_ends=[local(t*U) for t in wet], peak_cm=peak,
                      peak_ends=[local(t*U) for t in wet if data[t][0] == peak],
                      cumulative_cm=list(curve.values()), unknown_wind=len(wet)-len(wind),
                      wet_air_c=[min(air), max(air)] if air else None,
                      wet_wind_kmh=[min(wind), max(wind)] if wind else None,
                      depth_scale_only={str(r): total*r/7 for r in (10, 15)})
    return result


def compare(a, b):
    if a["cm"] is None or b["cm"] is None:
        return dict(agreement="missing" if a["cm"] == b["cm"] else "single")
    low, high = sorted((a["cm"], b["cm"]))
    gap = high-low
    split = [x for x in LEVELS[1:] if low < x <= high]
    timing = low >= 5 and abs(a["half"]-b["half"]) >= 3*H
    phase = a["near"] or b["near"]
    if 15 in split or (high >= 5 and 2*gap >= high) or low == 0 < high:
        label = "split"
    elif split or gap >= 5 or timing or phase or a["unknown_air"] or b["unknown_air"]:
        label = "moderate"
    else:
        label = "strong"
    return dict(agreement=label, gap=gap, higher=("tie" if not gap else
                "ifs" if a["cm"] == high else "hrdps"), timing=timing, near=phase, split=split)


def revision(history, c, at, start, end, current):
    """Previous complete vintage over this SAME future support, never a filled hour."""
    if current["cm"] is None:
        return None
    for index in range(history.position[c.i]-1, -1, -1):
        if history.last[index] < end:
            break
        old = history.rows[index]
        if not old.r <= old.w <= at:
            continue
        if old.points["lodge"]["returned_point"] != c.points["lodge"]["returned_point"]:
            return None
        previous = amount(fields(old), start, end)
        if previous["cm"] is None:
            continue
        lo, hi = sorted((previous["tier"], current["tier"]))
        return dict(previous=old.i, previous_retrieved=local(old.r),
                    previous_ingested=local(old.w), previous_tier=previous["tier"],
                    previous_cm=previous["cm"], payload_same=c.digest == old.digest,
                    delta=current["cm"]-previous["cm"], crossings=LEVELS[lo:hi],
                    half_shift_h=((current["half"]-previous["half"])//H
                                  if current["half"] and previous["half"] else None))
    return None


def windows(day, night, end, at, detail):
    boundary = -(-at//HU)*H
    result = {"day": (day, end), "night": (night, end),
              "remaining": (max(day, boundary), end),
              "night_remaining": (max(night, boundary), end)}
    if detail:
        result.update(to_open=(boundary, end), elapsed=(day, min(end, at//HU*H)),
                      hypothetical_06=(day-3*H, end-3*H), hypothetical_07=(day-2*H, end-2*H),
                      hypothetical_08=(day-H, end-H), hypothetical_16_06=(night, end-3*H))
    return result


def describe(history, c, at, spans, detail):
    data = fields(c)
    usable = [t for t, row in data.items() if row[0] is not None]
    out = dict(id=c.i, retrieved=local(c.r), ingested=local(c.w), init=None,
               age_h=Decimal(at-c.r)/HU, reused=c.i in history.reused,
               axis=[local(min(data)*U), local(max(data)*U)],
               last_snow_end=local(max(usable)*U) if usable else None,
               horizon_h=Decimal(max(usable)*U-at)/HU if usable else None)
    for key, (start, end) in spans.items():
        a = amount(data, start, end, detail)
        a["support"] = ("empty" if start >= end else "future" if at <= start*U else
                        "elapsed" if at >= end*U else "retained_or_mixed")
        if key in ("day", "night", "remaining", "night_remaining", "to_open") and at <= start*U:
            a["revision"] = revision(history, c, at, start, end, a)
        if key in ("day", "night"):
            a["stage"] = ("incomplete" if a["cm"] is None else
                          "retained_or_mixed" if at > start*U else
                          "subsequent_full" if a.get("revision") else "first_comparable_full")
        if key.startswith("hypothetical"):
            reference = out["night" if key == "hypothetical_16_06" else "day"]
            a["boundary_delta_cm"] = (a["cm"]-reference["cm"]
                                      if None not in (a["cm"], reference["cm"]) else None)
        out[key] = a
    return out


def decision(histories, through, times, at, detail=True):
    spans = windows(*times, at, detail)
    row = dict(at=local(at), lead_minutes=(times[-1]*U-at)//(60*U))
    for model, history in histories.items():
        c, status = history.choose(at) if at <= through else (None, "beyond_snapshot")
        row[model] = dict(status=status)
        if c:
            row[model].update(describe(history, c, at, spans, detail))
    row["pairs"] = {k: compare(*(row[m].get(k, {"cm": None}) for m in MODELS)) for k in spans}
    return row


def captures(histories, times):
    start, night, end = times
    for model, history in histories.items():
        for c in history.rows:
            if (end-168*H)*U <= c.r < end*U:
                row = dict(model=model, id=c.i, retrieved=local(c.r), ingested=local(c.w))
                if c.w < c.r or c.w >= end*U:
                    row["excluded"] = "clock_or_post_open_ingestion"
                else:
                    row.update(describe(history, c, c.w, windows(start, night, end, c.w, True), True))
                    row["selected_at_ingestion"] = history.choose(c.w)[0] is c
                    if row["selected_at_ingestion"]:
                        row["pairs"] = decision(histories, c.w, times, c.w, False)["pairs"]
                yield row


def event(histories, through, day=TARGET):
    times = bounds(day)
    rows = [decision(histories, through, times, times[-1]*U-lead*60*U) for lead in DECISIONS]
    for before, after in zip(rows, rows[1:]):
        # Distinguish consecutive decisions from consecutive retrieved vintages.
        at = int(datetime.fromisoformat(after["at"]).timestamp()*U)
        spans = windows(*times, at, False)
        for key, (start, end) in spans.items():
            if start*U < at:
                continue
            old = []
            for m in MODELS:
                previous, current = before[m], after[m]
                if "id" not in previous or "id" not in current:
                    old.append({"cm": None})
                    continue
                history = histories[m]
                c = history.rows[history.position[previous["id"]]]
                latest = history.rows[history.position[current["id"]]]
                if c.points["lodge"]["returned_point"] != latest.points["lodge"]["returned_point"]:
                    old.append({"cm": None})
                    continue
                a = amount(fields(c), start, end)
                old.append(a)
                if a["cm"] is not None and current[key]["cm"] is not None:
                    current[key]["since_decision_cm"] = current[key]["cm"] - a["cm"]
            after["pairs"][key]["previous_decision_same_hours"] = compare(*old)
        after["display_transitions_including_window_changes"] = {k: [v["agreement"], after["pairs"][k]["agreement"]]
                                      for k, v in before["pairs"].items()
                                      if v["agreement"] != after["pairs"][k]["agreement"]}
    return dict(opening=str(day), scoring="unqualified", decisions=rows,
                captures=sorted(captures(histories, times), key=lambda r: (r["retrieved"], r["id"])))


def summarize(changes):
    deltas = [r["delta"] for r in changes]
    shifts = [abs(r["half_shift_h"]) for r in changes if r["half_shift_h"] is not None]
    return dict(n=len(changes), up=sum(x > 0 for x in deltas), down=sum(x < 0 for x in deltas),
                flat=deltas.count(0), median_abs_cm=median(map(abs, deltas)) if deltas else None,
                timed=len(shifts), median_abs_shift_h=median(shifts) if shifts else None,
                crossed=[sum(x in r["crossings"] for r in changes) for x in LEVELS],
                largest=max(changes, key=lambda r: abs(r["delta"]), default=None))


def batch(histories, through, month=TARGET):
    """Group separate openings by decision. Count actual updates separately, once per target."""
    day = month.replace(day=1)
    inventory = {}
    for m, history in histories.items():
        rows = [c for c in history.rows if local(c.r)[:7] == day.isoformat()[:7]]
        inventory[m] = dict(sightings=len(rows), reused=sum(c.i in history.reused for c in rows),
                            first=local(rows[0].r) if rows else None, last=local(rows[-1].r) if rows else None)
    groups, updates, late = defaultdict(list), defaultdict(list), defaultdict(dict)
    while day.month == month.month:
        times = bounds(day)
        end = times[-1]*U
        for lead in sorted((*DECISIONS, 2160), reverse=True):
            at = end-lead*60*U
            if at <= through:
                groups[lead].append(decision(histories, through, times, at, False))
        for m, history in histories.items():
            for c in history.rows:
                if not end-168*HU <= c.r <= c.w < end or history.choose(c.w)[0] is not c:
                    continue
                data = fields(c)
                for key, (start, stop) in windows(*times, c.w, False).items():
                    if key == "night_remaining" or start*U < c.w or start >= stop:
                        continue
                    a = amount(data, start, stop)
                    change = revision(history, c, c.w, start, stop, a)
                    if not change:
                        continue
                    lead_h = Decimal(end-c.w)/HU
                    bucket = next(h for h in (3, 6, 12, 17, 24, 36, 48, 72, 168) if lead_h <= h)
                    change.update(at=local(c.w), opening=str(day), lead_h=lead_h)
                    updates[m, key, bucket].append(change)
                    if key == "remaining":
                        for h in (72, 48, 24, 17, 12, 3):
                            if lead_h < h:
                                record = late[m, h].setdefault(str(day), set())
                                record.update(change["crossings"])
        day += timedelta(days=1)
    report = {}
    for lead, rows in groups.items():
        group = report[lead] = dict(decisions=len(rows))
        for key in ("day", "night", "remaining", "night_remaining"):
            stats = group[key] = {}
            pairs = [r["pairs"][key] for r in rows]
            stats["agreement"] = dict(Counter(p["agreement"] for p in pairs))
            gaps = [p["gap"] for p in pairs if "gap" in p]
            stats["median_gap"] = median(gaps) if gaps else None
            movement = []
            for r in rows:
                a, b = (r[m].get(key, {}) for m in MODELS)
                if a.get("revision") and b.get("revision"):
                    old = abs((a["cm"]-a["revision"]["delta"])-(b["cm"]-b["revision"]["delta"]))
                    movement.append(r["pairs"][key]["gap"]-old)
            stats.update(narrower=sum(x < 0 for x in movement), wider=sum(x > 0 for x in movement),
                         unchanged_gap=movement.count(0))
            for m in MODELS:
                amounts = [r[m][key] for r in rows if key in r[m]]
                totals = [a["cm"] for a in amounts if a["cm"] is not None]
                stats[m] = dict(complete=len(totals), missing_bins=sum(a["missing"] for a in amounts),
                                at_levels=[sum(tier(t) > i for t in totals) for i in range(len(LEVELS))],
                                changes=summarize([a["revision"] for a in amounts if a.get("revision")]))
        for m in MODELS:
            diff = [r[m]["day"]["cm"]-r[m]["night"]["cm"] for r in rows
                    if "day" in r[m] and r[m]["day"]["cm"] is not None and r[m]["night"]["cm"] is not None]
            group[m] = dict(status=dict(Counter(r[m]["status"] for r in rows)),
                            full_day_minus_night_n=len(diff), median_difference=median(diff) if diff else None)
    return dict(month=month.isoformat()[:7], inventory=inventory, decisions=report,
                updates={f"{m}/{k}/{h}": summarize(v) for (m, k, h), v in updates.items()},
                after={f"{m}/{h}": dict(openings=len(days), any_crossing=sum(bool(v) for v in days.values()),
                                        levels=[sum(x in v for v in days.values()) for x in LEVELS])
                       for (m, h), days in late.items()})
