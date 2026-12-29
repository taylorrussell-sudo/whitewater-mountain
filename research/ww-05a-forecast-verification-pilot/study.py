"""Bounded descriptive replay. All times UTC seconds except microsecond sighting keys."""
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from math import ceil, fsum
from statistics import median

H, U, LIMIT = 3600, 10**6, 125
MODELS = ("ifs", "hrdps")
FIELDS = ("temperature_2m", "snowfall", "wind_speed_10m")
SITES = ("lodge", "nelson")
LEADS = (144, 120, 96, 72, 48, 36, 24, 12, 6, 0)
NELSON = timezone(timedelta(hours=-7))  # post March 2026 study only
LEVELS = (0, 5, 10, 15, 25, 40)


def flags(cm):
    return [int(cm > 0 if not level else cm >= level) for level in LEVELS]


def average(a):
    return round(fsum(a) / len(a), 3) if a else None


def distribution(a):
    if not a:
        return [None] * 3
    a = sorted(a)
    return [round(x, 4) for x in (median(a), a[ceil(.95 * len(a)) - 1], a[-1])]


@dataclass
class Capture:
    r: int
    i: int
    w: int
    digest: str
    points: dict

    def field(self, site, name):
        p = self.points[site]
        return dict(zip(p["times"], p["values"][name]))


class Timeline:
    def __init__(self):
        self.rows = []
        self.maximum = self.late = self.gaps = 0

    def add(self, i, r, w, digest, points, gap):
        self.late += r < self.maximum
        self.maximum = max(r, self.maximum)
        self.gaps += gap is not None
        self.rows.append(Capture(r, i, w, digest, points))

    def order(self):
        self.rows.sort(key=lambda c: (c.r, c.i))

    def select(self, cutoff, age=6, strict=True):
        j = bisect_right(self.rows, cutoff * U, key=lambda c: c.r)
        if not j:
            return None, "absent"
        c = self.rows[j - 1]
        if c.r < (cutoff - age * H) * U:
            return None, "old"
        if strict and not c.r <= c.w <= cutoff * U:
            return None, "clock_or_late"
        return c, "ok"


def day(r):
    return datetime.fromtimestamp(r // U, NELSON).date()


def stamp(r):
    return datetime.fromtimestamp(r // U, timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def null_counts(values):
    indices = [i for i, v in enumerate(values) if v is not None]
    if not indices:
        return [0, len(values), 0, 0, 0, len(values)]
    start, end = indices[0], indices[-1]
    return [len(indices), len(values), start, end-start+1-len(indices), len(values)-end-1, 0]


def compare(a, b, fields):
    axis = value = mask = cell = numeric = False
    for site in SITES:
        left, right = a.points[site], b.points[site]
        axis |= left["times"] != right["times"]
        cell |= left["returned_point"] != right["returned_point"]
        for name in FIELDS:
            x, y = a.field(site, name), b.field(site, name)
            stats = fields[site + "." + name]
            for t in x.keys() & y.keys():
                if x[t] is None or y[t] is None:
                    if x[t] != y[t]:
                        mask = True
                        stats["mask_changes"] += 1
                else:
                    numeric = True
                    stats["common"] += 1
                    if x[t] != y[t]:
                        value = True
                        stats["changed"] += 1
    return [axis, value, mask, cell, not numeric,
            axis and numeric and not (value or mask or cell), a.digest == b.digest]


def describe(line, through, details, owner=False):
    rows = line.rows
    n = len(rows)
    if not n:
        return {"n": 0}
    distinct = len({c.digest for c in rows})
    intervals = [(b.r-a.r)/U/H for a, b in zip(rows, rows[1:])]
    changes = [0]*7
    counts = defaultdict(Counter)
    horizons = defaultdict(list)
    phases = defaultdict(list)
    eligible = []
    whole_hours = []
    for j, c in enumerate(rows):
        if j:
            changes = [x+y for x, y in zip(changes, compare(rows[j-1], c, counts))]
        anchor = c.r // (H*U) * H
        for site, p in c.points.items():
            for name in FIELDS:
                key = site + "." + name
                stats = counts[key]
                values = p["values"][name]
                stats.update(dict(zip(("numeric", "slots", "leading", "inside", "tail", "empty_slots"),
                                      null_counts(values))))
                stats["axis_holes"] += (p["times"][-1]-p["times"][0])//H + 1-len(values)
                series = c.field(site, name)
                # Axis diagnostic from the next endpoint. Whole-window check below skips partial bins.
                first = anchor + H
                while series.get(first) is not None:
                    first += H
                run = (first-anchor)//H-1
                horizons[key].append(run)
                stats["no_next"] += run == 0
                stats["full24"] += run >= 24
                stats["full48"] += run >= 48
                stats["40of48"] += len(values) == 48 and values.count(None) == 8
                stats["tail8_only"] += (len(values) == 48 and values.count(None) == 8
                                        and values[-8:] == [None]*8)
                if owner and key == "lodge.snowfall":
                    stats["43of48"] += len(values) == 48 and values.count(None) == 5
                    stats["tail5_only"] += (len(values) == 48 and values.count(None) == 5
                                             and values[-5:] == [None]*5)
                if key == "lodge.snowfall":
                    phases[str((anchor//H) % 6)].append(run)
                    if owner and c.w >= c.r:
                        # Only full future bins after the ingestion proxy, stop at first hole.
                        boundary = -(-c.w // (H*U)) * H
                        duration = 0
                        while series.get(boundary + (duration+1)*H) is not None:
                            duration += 1
                        whole_hours.append(duration)
                    boundary = -(-c.r // (H*U)) * H
                    if c.w >= c.r and all(series.get(boundary + j*H) is not None for j in range(1,25)):
                        eligible.append(c.r)
    span = (day(rows[-1].r)-day(rows[0].r)).days+1
    terminal = (through-rows[-1].r)/U/H
    response = dict(n=n, distinct=distinct, reused=n-distinct, cycles=None,
                    utc=[stamp(rows[0].r), stamp(rows[-1].r)],
                    whole24_n_utc=[len(eligible), stamp(eligible[0]), stamp(eligible[-1])]
                    if eligible else [0,None,None],
                    days=[len({day(c.r) for c in rows}), span], per_day=round(n/span, 2),
                    interval_h=distribution(intervals), idle_h=round(terminal, 3),
                    suspect_slots=sum(max(0, int((v-.25)//3)) for v in intervals),
                    idle_slots=max(0, int((terminal-.25)//3)),
                    gaps6=sum(v >= 6 for v in intervals), writer_flags=line.gaps,
                    out_of_order=line.late, lag_s=distribution([(c.w-c.r)/U for c in rows]),
                    negative_lag=sum(c.w < c.r for c in rows),
                    lag_gt60=sum(c.w-c.r > 60*U for c in rows), changes=changes,
                    numeric_slots={k:[v["numeric"], v["slots"]] for k,v in counts.items()},
                    lodge_snow=counts["lodge.snowfall"],
                    phase_n_median={k:[len(v), median(v)] for k,v in sorted(phases.items())})
    if owner:
        response["lodge_whole_h"] = distribution(whole_hours)
        response["overlap_changed_common"] = [
            sum(stats[field] for stats in counts.values()) for field in ("changed", "common")]
        response["snow_nulls"] = {
            site: [counts[site+".snowfall"][label] for label in
                   ("leading", "inside", "tail", "empty_slots", "axis_holes")]
            for site in SITES}
    if details:
        response.update(daily_n_distribution=distribution(list(Counter(day(c.r) for c in rows).values())),
                        repeated_times=n-len({c.r for c in rows}), fields=counts, consecutive_next_h={k:distribution(v) for k,v in horizons.items()})
    return response


def accumulation(c, start, end, site="lodge"):
    if c is None or start % H or end % H or end <= start:
        return None
    bins = c.field(site, "snowfall")
    data = [bins.get(t) for t in range(start+H, end+1, H)]
    if None in data:
        return None
    # Compare unrounded decimal representations, including exact tier boundaries.
    total = float(sum(Decimal(str(v)) for v in data))
    centre = fsum((j+.5)*v for j,v in enumerate(data))/total if total else None
    return total, centre


def agreements(pairs):
    both = [(a[0], b[0]) for a,b in pairs if a and b]
    def hits(values):
        return [sum(row[i] for row in values) for i in range(len(LEVELS))]
    return dict(n=len(pairs), both=len(both),
                only=[sum(bool(p[m]) and not p[1-m] for p in pairs) for m in (0,1)],
                abs_cm=average([abs(x-y) for x,y in both]),
                signed_ifs_minus_hrdps=average([x-y for x,y in both]),
                ifs=hits([flags(x) for x,_ in both]), hrdps=hits([flags(y) for _,y in both]),
                joint=hits([flags(min(x,y)) for x,y in both]),
                split=hits([[a^b for a,b in zip(flags(x),flags(y))] for x,y in both]),
                all_available=[hits([flags(p[m][0]) for p in pairs if p[m]]) for m in (0,1)])


def evolution(earlier, later):
    result = {}
    for m, model in enumerate(MODELS):
        overlap = [(a[m], b[m]) for a,b in zip(earlier, later) if a[m] and b[m]]
        delta = [y[0]-x[0] for x,y in overlap]
        shifts = [y[1]-x[1] for x,y in overlap if min(x[0],y[0]) >= 5]
        switches = [[b-a for a,b in zip(flags(x[0]),flags(y[0]))] for x,y in overlap]
        result[model] = dict(n=len(overlap), delta_cm=average(delta),
                             abs_cm=average(list(map(abs, delta))), timed=len(shifts),
                             moved3=sum(abs(x)>=3 for x in shifts), shift_h=average(shifts),
                             up_down=[[sum(r[k]==1 for r in switches),sum(r[k]==-1 for r in switches)]
                                      for k in range(len(LEVELS))])
    d = [abs(b[0][0]-b[1][0])-abs(a[0][0]-a[1][0])
         for a,b in zip(earlier,later) if all(a) and all(b)]
    result["spread"] = [len(d), average(d), sum(x<0 for x in d), sum(x>0 for x in d)]
    return result


STEPS = (6, 12, 24, 36)


def revision_summary(old, new):
    """Same complete interval, same site. The early forecast defines the >=5 cm subset."""
    matched = [(a[0], b[0]) for a, b in zip(old, new) if a and b]
    significant = [(x, y) for x, y in matched if x >= 5]
    return [len(matched), sum(x == y for x, y in matched),
            average([abs(y-x) for x, y in matched]), len(significant),
            sum(y > x for x, y in significant), sum(y < x for x, y in significant)]


def plans(series, targets, width, details, owner=False, summary=False):
    output, previous = {}, None
    # Include 09:00 previous civil day as well as 16:00 for overnight.
    leads = sorted(set(LEADS) | {24-width}, reverse=True) if details else (6, 0)
    prior = {}
    if owner:
        leads = (*reversed(STEPS), 0)
    for h in leads:
        pairs = []
        reasons = {k: Counter() for k in MODELS}
        for end in targets:
            start = end - width*H
            pair = []
            for k in MODELS:
                c, status = series[k].select(start - h*H)
                value = accumulation(c, start, end)
                if c and value is None:
                    times = c.points["lodge"]["times"]
                    status = "short_axis" if end > times[-1] else "hole_or_null"
                reasons[k][status] += 1
                pair.append(value)
            pairs.append(pair)
        if owner and h:
            prior[h] = pairs
        row = agreements(pairs)
        if details:
            row["selection"] = reasons
        if previous is not None:
            row["from_previous"] = evolution(previous, pairs)
        previous = pairs
        if details:
            output[str(h)] = row
        elif h == 0:
            output = {k:row[k] for k in ("n","both","only","abs_cm","ifs","hrdps","joint","split")}
            if owner:
                if summary:
                    output["last_update"] = row["from_previous"]
                output["to_start"] = {
                    h: [sum(all(a) and all(b) for a, b in zip(prior[h], pairs)),
                        *[revision_summary([a[j] for a in prior[h]], [b[j] for b in pairs])
                          for j in range(2)]] for h in STEPS}
            output["last_step_n"] = [row["from_previous"][k]["n"] for k in MODELS]
            output["last_step_flips15"] = [row["from_previous"][k]["up_down"][3] for k in MODELS]
    return output


def hourly(series, targets):
    out = {}
    previous = {}
    for h in LEADS[:-1]:
        counts = defaultdict(lambda:[0,0,0])
        deltas = defaultdict(list)
        states = Counter()
        for t in targets:
            selected = []
            for model in MODELS:
                c, status = series[model].select(t-h*H)
                states[model+"."+status] += 1
                selected.append(c)
            for site in SITES:
                for name in FIELDS:
                    values = [c.field(site, name).get(t) if c else None for c in selected]
                    ok = [x is not None for x in values]
                    for model, x in zip(MODELS, values):
                        key = (site, name, model, t)
                        prior = previous.get(key)
                        if x is not None and prior is not None:
                            deltas[".".join(key[:3])].append(x-prior)
                        previous[key] = x
                    v = counts[site+"."+name]
                    v[0] += ok[0]
                    v[1] += ok[1]
                    v[2] += all(ok)
        out[str(h)] = dict(n=len(targets), selection=states, coverage=counts,
                           revision_n_mean_abs={k:[len(v), average(v), average(list(map(abs, v)))]
                                                for k,v in deltas.items()})
    return out


def endpoint_revisions(series, targets):
    """One fixed Lodge snow hour ending at 09. Recompare three hours later."""
    result = {}
    for h in STEPS:
        rows = {}
        for model in MODELS:
            counts = Counter()
            changes = []
            for end in targets:
                a, b = (series[model].select(end-lead*H)[0] for lead in (h, h-3))
                if a is None or b is None:
                    continue
                x, y = [c.field("lodge", "snowfall").get(end) for c in (a, b)]
                if x is None or y is None:
                    continue
                if a.i == b.i:
                    counts["same"] += 1
                else:
                    changes.append(abs(x-y))
            rows[model] = [len(changes), changes.count(0), average(changes), counts["same"]]
        result[h] = rows
    return result


def nelson_support(series, through):
    """First 48 complete UTC target hours after 24 hours of both histories. No truth."""
    start = max(-(-x.rows[0].r // (H*U)) for x in series.values()) * H + 24*H
    end = start + 48*H
    if end*U > through:
        return None
    counts = []
    for lead in (6, 12, 24):
        n = 0
        for t in range(start, end, H):
            rows = [series[k].select(t - lead*H)[0] for k in MODELS]
            n += all(c and c.field("nelson", "temperature_2m").get(t) is not None for c in rows)
        counts.append(n)
    return {"start": stamp(start*U), "end_exclusive": stamp(end*U), "pair_hours": counts}


def report(series, through, details, owner=False, summary=False, *, mark=lambda _: None):
    mark("ordering")
    for line in series.values():
        line.order()
    models = {}
    for k in MODELS:
        mark("ifs_history" if k == "ifs" else "hrdps_history")
        models[k] = describe(series[k], through, details, owner)
    result = dict(study="WW05A/1", verification="unscored", models=models)
    times = [line.rows[0].r for line in series.values() if line.rows]
    if not times:
        return result
    mark("calendar")
    start = min(times)
    first = datetime.combine(day(start), datetime.min.time(), NELSON).replace(hour=9)
    targets = [int(first.timestamp()) + j*24*H for j in range(LIMIT+2)
               if start <= (int(first.timestamp()) + j*24*H)*U <= through]
    grid = range(ceil(start/(3*H*U))*3*H, through//U+1, 3*H)
    mark("grid")
    for k, line in series.items():
        ready = Counter()
        for decision in grid:
            c, status = line.select(decision)
            ready[status] += 1
            if c:
                for site in SITES:
                    for field in FIELDS:
                        values = c.field(site,field)
                        ready[site+"."+field] += all(values.get(decision+j*H) is not None
                                                     for j in range(1,25))
        models[k]["grid_n_ok_lodge24_late"] = [len(grid), ready["ok"],
                                               ready["lodge.snowfall"], ready["clock_or_late"]]
        if details:
            models[k]["grid"] = ready
    result["days_both"] = len(set.intersection(*[{day(c.r) for c in x.rows} for x in series.values()]))
    mark("overnight")
    result["overnight"] = plans(series, targets, 17, details, owner, summary)
    mark("day24")
    result["day24"] = plans(series, targets, 24, details, owner, summary)
    if owner:
        mark("revisions")
        result.update(study="WW05A/1-owner", through=stamp(through),
                      at09_next3=endpoint_revisions(series, targets))
        mark("nelson")
        result["nelson_candidate"] = nelson_support(series, through)
    if details:
        mark("hourly")
        result["at09"] = hourly(series, targets)
    return result
