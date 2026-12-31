"""Run invented cases, or a detached, permissioned pilot JSON."""
import argparse
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from ..snowstudy.match import MODELS
from ..snowstudy.study import load, render
from .demo import HIGH, SCENARIOS, SITE, fixture, january
from .experiment import case, pilot
from .forecast import opening
from .physics import RATIOS


def fmt(value, technical=False, guard=False):
    if value is None:
        return "–"
    x = Decimal(str(value)).quantize(Decimal(".001" if technical else "1"), rounding=ROUND_HALF_UP)
    if guard and not technical:
        for tier in (1, 5, 10, 15, 25, 40):
            if 0 < value < tier and (tier == 1 or x >= tier):
                return f"<{tier}"
    return str(x if x else abs(x))


def describe(name, row, technical=False):
    def cm(x):
        return fmt(x, technical, guard=True)

    reading = row["reading"]
    amount = reading.get("obs") or reading.get("transfer")
    label = reading["reason"]
    if amount:
        label += " " + cm(amount["low"]) + " cm"
    lines = [f"{name} | {label}"]
    for m in MODELS:
        r = row["result"][m]
        if r["status"] != "ok":
            lines.append(f"  {m} {r['status']}")
            continue
        raw = cm(r["snow_cm"])
        diff = fmt(r.get("error_cm", r.get("cross_site_gap_cm")), technical)
        fixed = "/".join(cm(r["fixed_cm"].get(str(k))) for k in RATIOS)
        phase = r["regime"]
        if r["low_mm"] is not None:
            phase += f" {r['low_mm']}–{r['high_mm']} mm"
        context = []
        for field, unit in (("snow_air_c", "°C"), ("snow_wind_ms", "m/s"), ("wet_bulb_c", "°C Tw")):
            if r[field]:
                context.append("…".join(str(x) for x in dict.fromkeys(r[field]))+" "+unit)
        for field, why in (("solid_missing_wind", "no wind"), ("solid_missing_air", "no air"),
                           ("extrapolated", "Crocus extrapolation"),
                           ("wet_missing_bulb", "no bulb"), ("parity_flags", "check parity")):
            if r[field]:
                context.append(why)
        if r["timing"]["missing"]:
            context.append(f"{r['timing']['missing']} missing depth bins")
        lines.append(f"  {m:5} raw {raw} Δ {diff} | Crocus {cm(r['crocus_cm'])}"
                     f" CLM {cm(r['clm_cm'])} | fixed {fixed}")
        solid = r["solid_mm"]
        lines.append(f"        S {solid if solid is not None else '–'} mm | {phase}"
                     + (" | " + ", ".join(context) if context else ""))
    return "\n".join(lines)


def checkpoint(report, technical=False):
    lines = [f"{report['status']} | primary IFS wet {report['wet']}/5 | "
             f"{report['planned']} openings | {report['withheld']} withheld"]
    for model in MODELS:
        r = report[model]
        raw, alt = r["paired_raw"], r["candidate"]
        lines.append(f"{model} raw {r['baseline']['available']}/{report['planned']}"
                     f" Crocus {r['crocus_available']}/{report['planned']}"
                     f" | paired {alt['exact']} in {alt['storm_count']} blocks"
                     f" | wet {r['wet']} quiet {r['quiet']}")
        base = r["baseline"]
        lines.append(f"  Raw matched {base['exact']} | MAE {fmt(base['mae'], technical)}"
                     f" cm | bias {fmt(base['bias'], technical)} cm")
        if r["input_issues"]:
            lines.append(f"  Input issues {r['input_issues']}")
        if not alt["exact"]:
            lines.append("  No eligible Crocus pairs")
            continue
        lines.append("  Paired block MAE cm, raw → Crocus: " +
                     " → ".join(fmt(x["storm_mae"], technical) for x in (raw, alt)) +
                     " | ≥15 misses/false: " + " → ".join(
                         f"{x['tables']['15']['misses']}/{x['tables']['15']['false_alarms']}"
                         for x in (raw, alt)))
        lines.append(f"  Regimes {r['regimes']}")
    lines.append(f"Board eligibility {report['eligibility']}")
    lines.append("Descriptive only. No selection or production recommendation.")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--technical", action="store_true")
    parser.add_argument("--pilot", help="detached WW-11B.1 pilot JSON")
    parser.add_argument("--metrics", action="store_true", help="full pilot tables")
    args = parser.parse_args()
    data = load(args.pilot) if args.pilot else january()
    report = pilot(**data)
    print(data["plan"]["scope"].upper(), "· offline WW-11B.1")
    if args.metrics:
        print(render(report))
        return
    if not args.pilot:
        print("Depth cm. Δ raw minus board. Fixed 7/10/12/15/20. – unavailable.")
        print("S solid water. Phase span holds total water fixed.")
        for name in SCENARIOS:
            plan, book, targets, _ = fixture([name])
            board = HIGH if name == "cross elevation" else SITE
            print(describe(name, case(plan, book, SITE, targets[0], board), args.technical))
        print("\nSeparate synthetic January pilot")
    else:
        day = date.fromisoformat(data["first"]) + timedelta(days=report["planned"]-1)
        row = case(data["plan"], data["book"], data["site"], opening(day))
        print("Last pilot opening · prior 09 decision · 16–09 Nelson · cm")
        print("Δ raw minus board. Fixed 7/10/12/15/20. – unavailable.")
        print(describe(day.isoformat(), row, args.technical))
    print(checkpoint(report, args.technical))


if __name__ == "__main__":
    main()
