"""WW-11B synthetic thought experiments. No file, archive or network input."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal as D

from analysis.snowstudy.ledger import HOUR, number
from analysis.snowstudy.match import candidates, window


@dataclass(frozen=True)
class Hour:
    # Accumulations ending at the UTC key. Weather sampled at that endpoint.
    cm: float | None
    solid: float | None
    total: float | None
    air: float | None
    bulb: float | None
    kmh: float | None


@dataclass(frozen=True)
class Target:
    site: str  # Includes instrument/location edition
    metres: int
    start: datetime
    end: datetime

    def matches(self, site, metres, cleared, read):
        return (self.site, self.metres, self.start, self.end) == (site, metres, cleared, read)


def fixed_cell(grid_m, target_m, grid_air, native_solid):
    """Isolate the inspected provider phase rule on finite synthetic inputs."""
    delta = number(grid_m, signed=True) - number(target_m, signed=True)
    air = number(grid_air, signed=True) + D(".0065") * delta
    water = number(native_solid)
    return air, D(0) if abs(delta) > 100 and air >= 0 else water


def evaluate(target, hours):
    """One synthetic model, site and vintage. Absent outputs are unavailable."""
    start, end = target.start, target.end
    if any(t.utcoffset() != 0 * HOUR or t.minute or t.second or t.microsecond
           for t in (start, end, *hours)) or end <= start:
        raise ValueError("need ordered whole UTC hour bounds and UTC bins")
    count = (end - start) // HOUR
    rows = [hours.get(start + i * HOUR) for i in range(1, count + 1)]
    valid = [r for r in rows if r is not None and r.cm is not None]
    out = {"support": (len(valid), count), "raw": None}
    if len(valid) != count:
        return out
    out["raw"] = sum(number(r.cm) for r in rows)
    if any(r.solid is None for r in rows):
        return out
    inputs = [dict(snow_cm=r.cm, solid_mm=number(r.solid),
                   air_c=None if r.air is None else number(r.air, signed=True),
                   wind_ms=None if r.kmh is None else number(r.kmh) / D("3.6")) for r in rows]
    estimates = candidates(inputs)
    del estimates["raw"]
    solid = sum(x["solid_mm"] for x in inputs)
    for ratio in (12, 20):
        estimates[f"{ratio}:1"] = solid * ratio / 10
    out["density_cm"] = estimates
    out["conversion_residual_cm"] = out["raw"] - estimates["7:1"]
    out["fixed_span_cm"] = estimates["7:1"], estimates["20:1"]
    if any(r.total is None for r in rows):
        return out
    if any(number(r.total) < number(r.solid) for r in rows):
        out["phase"] = "inconsistent water"
        return out

    # Stress test the partition separately from the fixed 10:1 conversion.
    low = high = gated = D(0)
    uncertain = 0
    for r in rows:
        if not r.total:
            continue
        if r.bulb is None:
            out["phase"] = "unknown wet bulb"
            return out
        bulb = number(r.bulb, signed=True)
        mixed = 0 < r.solid < r.total
        conflict = (bulb < -1 and r.solid < r.total) or (bulb > 1 and r.solid > 0)
        if mixed or abs(bulb) <= 1 or conflict:
            high += number(r.total)
            uncertain += 1
        else:
            low += number(r.solid)
            high += number(r.solid)
        # Hypothetical ratio ramp on delivered solid only, no phase override.
        gated += number(r.solid) * (7 + min(5, max(0, -bulb))) / 10
    out.update(wet_bulb_cm=gated, uncertain_hours=uncertain,
               phase_span_at_10_cm=(low, high))
    return out


def example():
    _, start, end = window("2027-01-01", "night", 24)
    dry = Hour(0, 0, 0, -4, -5, 9)
    hours = {start + i * HOUR: dry for i in range(1, 18)}
    for site, height, cell, event in (
        ("valley", 1500, "X", Hour(0, 0, 3, 1, 0.5, 9)),
        ("board", 1900, "X", Hour(2.1, 3, 3, -1.6, -2, 9)),
        ("ridge", 1900, "Y", Hour(1.4, 2, 2, -3, -4, 36)),
    ):
        print(site, height, cell, evaluate(Target(site, height, start, end),
                                          {**hours, end: event}))


if __name__ == "__main__":
    example()
