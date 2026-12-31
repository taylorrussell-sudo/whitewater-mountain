"""Scheduled checks, complete common support, and fixed-horizon diagnostics."""
from collections import Counter
from datetime import date, datetime, time, timedelta

from ..snowstudy.ledger import PACIFIC, require
from ..snowstudy.replay import (H, U, LEVELS, MODELS, TARGET, History, amount, bounds,
                                compare, local, revision, tier)
from .weather import anchor, describe, distribution, hourly, temperature, wind

CHECKS = ("72h", "48h", "36h", "p09", "p12", "p16", "p18", "p20", "p22",
          "00", "03", "05", "06", "07", "08")
SITES = ("lodge", "nelson")
PERIODS = ("night", "day", "left", "to_open", "next24")
DAY = timedelta(days=1)


def civil(day, hour):
    return int(datetime.combine(day, time(hour), PACIFIC).timestamp())


def schedule(day):
    start, night, end = bounds(day)
    for key in CHECKS:
        if key.endswith("h"):
            at = end-int(key[:-1])*H
        else:
            at = civil(day-DAY if key.startswith("p") else day, int(key[-2:]))
        spans = {"left": (max(at, night), end), "to_open": (at, end), "next24": (at, at+24*H)}
        if at <= start:
            spans["day"] = (start, end)
        if at <= night:
            spans["night"] = (night, end)
        yield key, at, spans


def movement(old, new, same_capture=False, same_payload=False):
    lo, hi = sorted((old["tier"], new["tier"]))
    return dict(before=old["cm"], after=new["cm"], delta=new["cm"]-old["cm"],
                shift=(new["half"]-old["half"])//H if old["half"] and new["half"] else None,
                crossed=LEVELS[lo:hi], same_capture=same_capture, same_payload=same_payload)


def change_stats(changes):
    diffs = [x["delta"] for x in changes]
    shifts = [abs(x["shift"]) for x in changes if x["shift"] is not None]
    small = [x for x in changes if x["before"] < 5]
    return dict(n=len(changes), signed=distribution(diffs), absolute=distribution(map(abs, diffs)),
                up=sum(d > 0 for d in diffs), down=sum(d < 0 for d in diffs), flat=diffs.count(0),
                same=sum(x["same_capture"] for x in changes),
                repeated=sum(x["same_payload"] for x in changes),
                new_abs=distribution(abs(x["delta"]) for x in changes if not x["same_payload"]),
                material=sum(abs(d) >= 5 for d in diffs),
                any_cross=sum(bool(x["crossed"]) for x in changes),
                upward=[sum(k in x["crossed"] and x["delta"] > 0 for x in changes) for k in LEVELS],
                downward=[sum(k in x["crossed"] and x["delta"] < 0 for x in changes) for k in LEVELS],
                small=len(small), grew=sum(x["delta"] >= 5 for x in small),
                to5=sum(x["after"] >= 5 for x in small), to10=sum(x["after"] >= 10 for x in small),
                powder=sum(x["before"] >= 15 for x in changes),
                lost=sum(x["before"] >= 15 > x["after"] for x in changes),
                shifts=distribution(shifts), shifted=sum(h >= 3 for h in shifts))


def previous(before, current, span, new):
    if before is None or current is None or new["cm"] is None:
        return None
    if before.points["lodge"]["returned_point"] != current.points["lodge"]["returned_point"]:
        return None
    old = amount(hourly(before, "lodge"), *span)
    if old["cm"] is None:
        return None
    return movement(old, new, before.i == current.i, before.digest == current.digest)


def one_day(day, histories, through, records=None):
    """Discard each decision's hourly dictionaries before advancing to the next day."""
    rows = {}
    last = {}
    for key, at, spans in schedule(day):
        captures = {}
        row = rows[key] = dict(at=at, status={}, periods={})
        for m in MODELS:
            captures[m], row["status"][m] = (histories[m].choose(at*U) if at*U <= through
                                             else (None, "beyond_snapshot"))
        data = {m: hourly(captures[m], "lodge") for m in MODELS}
        for kind, span in spans.items():
            cell = row["periods"][kind] = {}
            for m in MODELS:
                a = cell[m] = amount(data[m], *span)
                a["change"] = previous(last.get(m), captures[m], span, a)
                if day == TARGET and kind == "left" and captures[m]:
                    a["vintage"] = revision(histories[m], captures[m], at*U, *span, a)
                    a["weather"] = describe((day, data[m].get(t))
                                            for t in range(span[0]+H, span[1]+1, H))
            cell["pair"] = compare(*(cell[m] for m in MODELS))
        if key == "p09" and records is not None:
            start, night, end = bounds(day)
            for site in SITES:
                pair = [hourly(captures[m], site) for m in MODELS]
                records[site].extend((day, *(p.get(t) for p in pair)) for t in range(start+H, end+1, H))
            edges = (start, night, civil(day, 0), end)
            row["parts"] = {m: [amount(data[m], a, b)["cm"] for a, b in zip(edges, edges[1:])]
                            for m in MODELS}
        if key == "p16":
            row["context"] = {}
            for m in MODELS:
                a = row["periods"]["night"][m]
                if a["cm"]:
                    start, end = spans["night"]
                    row["context"][m] = describe((day, data[m][t]) for t in range(start+H, end+1, H))
        last = captures
    return rows


def reached(cm, level):
    return cm >= level if level else cm > 0


def summarize(rows, kind):
    cells = [r["periods"][kind] for r in rows]
    result = dict(scheduled=len(cells))
    for m in MODELS:
        totals = [c[m]["cm"] for c in cells if c[m]["cm"] is not None]
        moves = [c[m]["change"] for c in cells if c[m]["change"]]
        result[m] = dict(cm=distribution(totals), changes=change_stats(moves),
                         levels=[sum(reached(x, k) for x in totals) for k in LEVELS],
                         incomplete=sum(r["status"][m] == "ok" and c[m]["cm"] is None
                                        for r, c in zip(rows, cells)),
                         missing=sum(c[m]["missing"] for r, c in zip(rows, cells) if r["status"][m] == "ok"))
    pairs = [c for c in cells if "gap" in c["pair"]]
    gaps = [c["pair"]["gap"] for c in pairs]
    diffs = []
    for c in pairs:
        a, b = (c[m]["change"] for m in MODELS)
        if a and b:
            diffs.append(c["pair"]["gap"]-abs(a["before"]-b["before"]))
    result.update(gap=distribution(gaps), material=sum(g >= 5 for g in gaps),
                  signed=distribution(c["ifs"]["cm"]-c["hrdps"]["cm"] for c in pairs),
                  higher=dict(Counter(c["pair"]["higher"] for c in pairs)),
                  agreement=dict(Counter(c["pair"]["agreement"] for c in cells)),
                  timing=sum(c["pair"]["timing"] for c in pairs),
                  small=sum(max(c[m]["cm"] for m in MODELS) < 5 for c in pairs),
                  splits=[sum(reached(c["ifs"]["cm"], k) != reached(c["hrdps"]["cm"], k)
                              for c in pairs) for k in LEVELS],
                  narrowing=sum(d < 0 for d in diffs), widening=sum(d > 0 for d in diffs),
                  gap_comparisons=len(diffs))
    return result


def context(row):
    """Only paired positive complete nights with every snow endpoint classified."""
    info = row["context"]
    if any(m not in info or info[m]["missing_joint"] for m in MODELS):
        return None
    return tuple((temperature(info[m]["weighted_air"]), wind(info[m]["weighted_wind"]),
                  tier(info[m]["cm"])) for m in MODELS)


def analogues(days, case):
    population = [(day, context(rows["p16"])) for day, rows in days.items()]
    eligible = [(day, p) for day, p in population if p]
    signature = context(case["p16"]) if case else None
    matches = [day for day, p in eligible if day < TARGET and p == signature]
    return dict(eligible=len(eligible), small_cold_light=sum(
        all(a in ("very-cold", "cold") and b == "light" and k == 1 for a, b, k in p)
        for _, p in eligible), prior=sum(d < TARGET for d, _ in eligible),
        signature=signature, matches=matches)


def persistence(days):
    """Adjacent pre-start pairs, including unchanged checks. Break at missing support."""
    out = {}
    eligible = sum(any("gap" in rows[k]["periods"]["night"]["pair"] for k in CHECKS[:6])
                   for rows in days.values())
    for level in LEVELS:
        dates = lasting = 0
        first = Counter()
        for rows in days.values():
            hits = []
            for key in CHECKS[:6]:
                c = rows[key]["periods"]["night"]
                hits.append("gap" in c["pair"] and
                            reached(c["ifs"]["cm"], level) != reached(c["hrdps"]["cm"], level))
            if any(hits):
                dates += 1
                first[CHECKS[hits.index(True)]] += 1
                lasting += any(a and b for a, b in zip(hits, hits[1:]))
        out[level] = dict(dates=dates, lasting=lasting, first=dict(first), eligible=eligible)
    return out


def planning(days, histories):
    """Compare check times with a fixed later reference over exactly its future support."""
    out = {}
    for earlier, end in ((CHECKS[:5], "p16"), (CHECKS[5:9], "00"), (CHECKS[9:12], "06")):
        for m in MODELS:
            common = []
            for day, rows in days.items():
                ref = rows[end]
                span = ref["at"], bounds(day)[2]
                latest = histories[m].choose(span[0]*U)[0]
                new = ref["periods"]["left"][m]
                moves = {k: previous(histories[m].choose(rows[k]["at"]*U)[0], latest, span, new)
                         for k in earlier}
                common.append(moves)
            # HRDPS often cannot reach from 72/48h. Retain those comparisons independently.
            cohort = earlier[2:] if end == "p16" else earlier
            joint = [x for x in common if all(x[k] for k in cohort)]
            if end == "p16":
                out[m, "morning"] = {"p09": change_stats([x["p09"] for x in common if x["p09"]])}
            out[m, end] = {k: change_stats([x[k] for x in (joint if k in cohort else common) if x[k]])
                           for k in earlier}
    return out


def study(series, through):
    histories = {m: History(series[m]) for m in MODELS}
    inventory = {}
    first = None
    for m, history in histories.items():
        rows = history.rows
        require(all(max(c.r, c.w) <= through for c in rows), "future receipt")
        if rows:
            first = min(first or rows[0].r, rows[0].r)
        inventory[m] = dict(captures=len(rows), reused=len(history.reused),
                            first=local(rows[0].r) if rows else None, last=local(rows[-1].r) if rows else None,
                            gaps=getattr(series[m], "gaps", None), clock=sum(c.w < c.r for c in rows),
                            cells=len({str(c.points["lodge"]["returned_point"]) for c in rows}),
                            idle_h=(through-rows[-1].r)/(H*U) if rows else None)
    records = {s: [] for s in SITES}
    days = {}
    if first:
        day = date.fromisoformat(local(first)[:10])+DAY
        require(through-first <= 125*86400*U, "study span")
        while bounds(day)[2]*U <= through:
            days[day] = one_day(day, histories, through, records)
            day += DAY
    case = days.get(TARGET)
    if first and first <= bounds(TARGET)[2]*U and through >= (bounds(TARGET)[2]-72*H)*U and not case:
        case = one_day(TARGET, histories, through)
    groups, statuses = {}, {}
    for key in CHECKS:
        rows = [r[key] for r in days.values()]
        statuses[key] = {m: dict(Counter(r["status"][m] for r in rows)) for m in MODELS}
        for kind in PERIODS:
            if kind in ("day", "night") and key not in CHECKS[:4 if kind == "day" else 6]:
                continue
            groups[key, kind] = summarize(rows, kind)
    parts = {}
    for m in MODELS:
        full = [r["p09"]["parts"][m] for r in days.values() if None not in r["p09"]["parts"][m]]
        parts[m] = [distribution(p[i] for p in full) for i in range(3)]
    return dict(inventory=inventory, through=local(through), days=len(days), first=min(days, default=None),
                last=max(days, default=None), groups=groups, statuses=statuses, case=case,
                weather={s: anchor(records[s]) for s in SITES}, parts=parts,
                analogues=analogues(days, case), persistence=persistence(days), plan=planning(days, histories))
