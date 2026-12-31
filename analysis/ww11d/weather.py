"""Endpoint conditions. Never infer precipitation water or a new depth."""
from collections import defaultdict
from decimal import Decimal as D
from statistics import median

from ..snowstudy.ledger import require
from ..snowstudy.replay import H, MODELS
from ..ww11b1.forecast import speed_ms
from ..ww11b1.physics import anderson, checked, crocus

AIR = ("very-cold", "cold", "moderate", "near-", "near+", "above")
WIND = ("light", "breeze", "windy", "strong")
UNKNOWN = "unknown"


def temperature(t):
    if t is None:
        return UNKNOWN
    return AIR[0 if t < -10 else 1 if t < -5 else 2 if t < -1 else
               3 if t <= 0 else 4 if t <= 1 else 5]


def wind(u):
    if u is None:
        return UNKNOWN
    return WIND[0 if u < 2 else 1 if u < 5 else 2 if u < 10 else 3]


def distribution(values):
    ordered = sorted(values)
    if not ordered:
        return dict(n=0, mean=None, median=None, p90=None, low=None, high=None)
    n = len(ordered)
    return dict(n=n, mean=sum(ordered, D(0))/n, median=median(ordered),
                p90=ordered[(9*n-1)//10], low=ordered[0], high=ordered[-1])


def weighted(samples):
    """Pairs of observed-in-forecast value and positive delivered depth."""
    return sum(v*d for v, d in samples)/sum(d for _, d in samples) if samples else None


def hourly(capture, site):
    if capture is None:
        return {}
    point = capture.points[site]
    times = point["times"]
    columns = [point["values"][name] for name in ("snowfall", "temperature_2m", "wind_speed_10m")]
    require(times and all(type(t) is int and t % H == 0 for t in times)
            and all(a < b for a, b in zip(times, times[1:]))
            and all(len(col) == len(times) for col in columns), "axis")
    return dict(zip(times, zip(*columns)))


def sample(row):
    depth, t, k = row
    return checked("snow_cm", depth), checked("air_c", t), speed_ms(k)


def density(samples):
    # Samples are (kg/m3, delivered cm). Ratios are per hour, never inverted means.
    ratios = [(1000/rho, d) for rho, d in samples]
    out = dict(rho=distribution(rho for rho, _ in samples),
               ratio=distribution(r for r, _ in ratios), weighted_ratio=weighted(ratios))
    for key, sign in (("light", 1), ("dense", -1)):
        chosen = [d for r, d in ratios if sign*(r-7) >= D("1.4")]
        out[key] = len(chosen)
        out[key+"_share"] = sum(chosen)/sum(d for _, d in ratios) if ratios else None
    return out


def describe(records):
    """One record per expected UTC end, including an absent axis or null depth."""
    groups = defaultdict(list)
    totals = []
    snow = []
    absent = null = 0
    for day, row in records:
        if row is None:
            absent += 1
            continue
        d, t, u = sample(row)
        if d is None:
            null += 1
            continue
        totals.append((day, d, t, u))
        if d:
            snow.append((day, d, t, u))
        a, b = temperature(t), wind(u)
        for key in (a, b if b != UNKNOWN else "wind?", a+"/"+b):
            groups[key].append((day, d))

    cm = sum((d for _, d, _, _ in totals), D(0))
    bins = {}
    for key, members in groups.items():
        total = sum(d for _, d in members)
        bins[key] = dict(hours=len(members), wet=sum(d > 0 for _, d in members),
                         days=len({day for day, d in members if d}), cm=total,
                         share=total/cm if cm else None)
    air = [(t, d) for _, d, t, _ in snow if t is not None]
    speeds = [(u, d) for _, d, _, u in snow if u is not None]
    both = [(t, u, d) for _, d, t, u in snow if None not in (t, u)]
    inside = [(t, u, d) for t, u, d in both if -16 <= t <= 2 and u <= 30]
    # Opportunity counts may overlap within a day. A missing wind is still
    # usable for the near-zero air screen.
    priorities = {
        "near-zero": {day for day, _, t, _ in snow if t is not None and abs(t) <= 1},
        "cold-light": {day for day, _, t, u in snow if None not in (t, u) and t < -5 and u < 2},
        "cold-windy": {day for day, _, t, u in snow if None not in (t, u) and t < -5 and u >= 5},
    }
    return dict(opportunities={k: len(days) for k, days in priorities.items()}, hours=len(totals), absent=absent, null=null, wet=len(snow), cm=cm,
                dates=len({r[0] for r in totals}), snow_dates=len({r[0] for r in snow}),
                bins=bins, air=distribution(t for t, _ in air), wind=distribution(u for u, _ in speeds),
                weighted_air=weighted(air), weighted_wind=weighted(speeds),
                missing_air=len(snow)-len(air), missing_wind=len(snow)-len(speeds),
                missing_joint=len(snow)-len(both), outside=len(both)-len(inside),
                clipped=sum(t < -15 or t > 2 for t, _ in air),
                crocus=density([(crocus(t, u), d) for t, u, d in inside]),
                clm=density([(anderson(t), d) for t, d in air]))


def paired(records):
    """Classify jointly supported hours by the snowier endpoint forecast, IFS on ties."""
    groups = defaultdict(list)
    for day, left, right in records:
        if not left or not right or None in (left[0], right[0]) or max(left[0], right[0]) == 0:
            continue
        a, b = sample(left), sample(right)
        d, t, u = max((a, b), key=lambda x: x[0])
        for key in (temperature(t), wind(u) if u is not None else "wind?",
                    "<0.5" if d < D(".5") else "0.5-1" if d < 1 else "1+"):
            groups[key].append((day, a[0], b[0]))
    return {key: dict(days=len({x[0] for x in values}), n=len(values),
                      ifs=sum(a for _, a, _ in values), hrdps=sum(b for _, _, b in values),
                      gap=distribution(abs(a-b) for _, a, b in values))
            for key, values in groups.items()}


def anchor(records):
    return {**{m: describe((row[0], row[i+1]) for row in records)
               for i, m in enumerate(MODELS)}, "paired": paired(records)}
