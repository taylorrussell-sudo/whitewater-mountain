"""Fresh depth on fixed supplied water. No partition or settlement model."""
from decimal import Decimal as D

from ..snowfall_drivers import classify_difference
from ..snowstudy.ledger import number, require

RATIOS = (7, 10, 12, 15, 20)
LIMITS = {"snow_cm": (0, 500), "solid_mm": (0, 1000), "total_mm": (0, 1000),
          "rain_mm": (0, 1000), "air_c": (-150, 70), "bulb_c": (-150, 70),
          "wind_ms": (0, D(600)/D("3.6"))}


def checked(field, value):
    if value is None:
        return None
    low, high = LIMITS[field]
    x = number(value, signed=low < 0)
    require(low <= x <= high, f"out of range {field}")
    return x


def crocus(air_c, wind_ms):
    """Vionnet 2012 §3.1 eq. 1, kg/m³. 2 m °C and 10 m m/s."""
    t, u = checked("air_c", air_c), checked("wind_ms", wind_ms)
    return max(D(50), 109 + 6*t + 26*u.sqrt())


def anderson(air_c):
    """CLM4.5 eq. 7.21, kg/m³, including its warm plateau."""
    x = min(D(17), max(D(0), checked("air_c", air_c) + 15))
    return 50 + D("1.7")*x*x.sqrt()


def hourly(row):
    raw = {k: checked(k, row.get(k)) for k in LIMITS}
    d, s, p = raw["snow_cm"], raw["solid_mm"], raw["total_mm"]
    rain, t, tw, u = raw["rain_mm"], raw["air_c"], raw["bulb_c"], raw["wind_ms"]
    result = dict(raw=raw, phase="unknown", flag=None)
    if rain is not None and p is not None and rain > p:
        result["rain_warning"] = True
    if p is not None and p > 0 and tw is not None:
        result["near_bulb"] = abs(tw) <= 1
    if s is None:
        return result
    if d is not None:
        result["parity_cm"] = d - D(".7")*s
    if s == 0:
        result.update(crocus_cm=D(0), clm_cm=D(0))
    elif t is not None:
        result["clm_density"] = anderson(t)
        result["clm_cm"] = 100*s/result["clm_density"]
        if u is not None:
            result["outside_figure"] = not (-16 <= t <= 2 and 0 <= u <= 30)
            result["crocus_density"] = crocus(t, u)
            result["crocus_cm"] = 100*s/result["crocus_density"]
    if p is None:
        return result
    if s > p:
        result["phase"] = "inconsistent"
    elif p == 0:
        result.update(phase="dry", low_mm=D(0), high_mm=D(0))
    else:
        result.update(fraction=s/p, phase="solid" if p == s else "liquid" if not s else "mixed")
        if tw is not None:
            if abs(tw) <= 1:
                flag = "near zero"
            elif 0 < s < p:
                flag = "mixed"
            elif (tw < 0) != bool(s):
                flag = "conflict"
            else:
                flag = "cold" if s else "warm"
            uncertain = flag not in ("cold", "warm")
            result.update(flag=flag, low_mm=D(0) if uncertain else s,
                          high_mm=p if uncertain else s)
    return result


def complete(values):
    values = list(values)
    return sum(values, D(0)) if values and None not in values else None


def span(values):
    values = [x for x in values if x is not None]
    return (min(values), max(values)) if values else None


def summarize(rows):
    """Ordered, aligned forecast rows, including {} for every absent timestamp."""
    hours = [hourly(row) for row in rows]
    require(hours, "empty support")
    raw = [h["raw"] for h in hours]
    totals = {k: complete(r[k] for r in raw) for k in ("snow_cm", "total_mm", "solid_mm", "rain_mm")}
    totals.update({k: complete(h.get(k) for h in hours)
                   for k in ("crocus_cm", "clm_cm", "parity_cm", "low_mm", "high_mm")})
    snow = [r for r in raw if r["snow_cm"]]
    wet = [h for h in hours if h["raw"]["total_mm"]]
    flags = {h["flag"] for h in wet}
    if totals["low_mm"] is None:
        regime = "unknown"
    elif not flags:
        regime = "dry"
    elif flags & {"near zero", "mixed", "conflict"}:
        regime = "transition"
    else:
        regime = next(iter(flags)) if len(flags) == 1 else "other"
    s = totals["solid_mm"]
    fixed = {str(r): s*r/10 for r in RATIOS} if s is not None else {}
    return dict(totals, hours=hours, fixed_cm=fixed, regime=regime,
                missing={k: sum(r[k] is None for r in raw) for k in LIMITS},
                extrapolated=sum(bool(h.get("outside_figure")) for h in hours),
                parity_flags=sum(bool(h.get("parity_cm")) for h in hours),
                inconsistent=any(h["phase"] == "inconsistent" for h in hours),
                solid_missing_air=sum(bool(r["solid_mm"]) and r["air_c"] is None for r in raw),
                solid_missing_wind=sum(bool(r["solid_mm"]) and r["wind_ms"] is None for r in raw),
                wet_missing_bulb=sum(h["raw"]["bulb_c"] is None for h in wet),
                snow_air_c=span(r["air_c"] for r in snow),
                snow_wind_ms=span(r["wind_ms"] for r in snow),
                wet_bulb_c=span(h["raw"]["bulb_c"] for h in wet))


def filter_control(grid_m, target_m, grid_c, native_mm):
    """Synthetic finite-input fixed-cell check of the audited raw S path only."""
    dz = number(grid_m, True) - number(target_m, True)
    t = number(grid_c, True) + D(".0065")*dz
    s = number(native_mm)
    return t, D(0) if abs(dz) > 100 and t >= 0 else s


def attribution(a, b):
    """B minus A, partition differences in solid water on aligned wet hours."""
    def fields(h):
        r = h["raw"]
        return r["total_mm"], r["solid_mm"], r["snow_cm"]

    require([h["end"] for h in a] == [h["end"] for h in b], "unmatched hours")
    amount = phase = unassigned = D(0)
    for x, y in zip(a, b):
        left, right = fields(x), fields(y)
        if None in (left[1], right[1]):
            return None
        split = None if None in (left[0], right[0]) else classify_difference(left, right)
        if split is None:
            unassigned += right[1]-left[1]
        else:
            amount += split[0]
            phase += split[1]
    return dict(amount_mm=amount, phase_mm=phase, unassigned_mm=unassigned)
