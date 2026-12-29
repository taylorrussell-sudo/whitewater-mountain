"""Deterministic synthetic input, stress cases and review tables."""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path
from statistics import mean

from .ledger import HOUR, PACIFIC
from .match import MODELS, window
from .study import study

LODGE = "Lodge snow ruler"
SUMMIT = "Summit snow plot"
# Scenario, solid mm by model, total extra liquid mm, air C, wind m/s, observed cm
WEATHER = [
    ("Light", 2, 4, 0, -4, 2, 5.1),
    ("Cold dry", 14, 16, 0, -13, 1, 13.5),
    ("Near zero", 9, 11, 0, -0.2, 3, 4),
    ("Mixed", 7, 13, 14, 1, 4, 4),
    ("Powder", 19, 21, 0, -7, 6, 11),
    ("Major", 50, 60, 0, -10, 8, 35.5),
    ("Dry", 0, 0, 0, 2, 1, 0),
    ("Bounds", 12, 18, 0, -5, 4, (9, 11)),
    ("Trace", 0, 1, 1, 0, 3, "trace"),
    ("Tail", 5, 8, 0, -3, 2, 5),
]


def event(book, at, kind, site=LODGE, **kwargs):
    spec = book["sites"][site]
    row = {k: spec[k] for k in ("instrument", "method", "permission", "source")}
    row.update(id=f'E{len(book["events"])+1}', site=site, at=at.astimezone(PACIFIC).isoformat(),
               zone="America/Vancouver", recorded=(at+HOUR).isoformat(), kind=kind, unit="cm",
               continuous=True, confidence="high", flags=[], notes="synthetic")
    row.update(kwargs)
    book["events"].append(row)
    return row


def example():
    sites = {LODGE: dict(point=[49.443, -117.146, 1630], instrument="L-01"),
             SUMMIT: dict(point=[49.44, -117.15, 1950], instrument="S-01")}
    for spec in sites.values():
        spec.update(source="Practice log", method="Manual board",
                    permission="Synthetic only", qualified=True)
    book = dict(format="board-1", scope="synthetic", sites=sites, events=[])
    specs = dict(point=sites[LODGE]["point"])
    for j, model in enumerate(MODELS):
        specs[model] = dict(version="fixture-1", cell=[49.44, -117.14, 1700+100*j],
                            source="simulator")
    plan = dict(format="forecast-1", scope="synthetic", sites={LODGE: specs},
                tasks=[], forecasts=[])
    for i, (storm, a, b, rain, air, wind, y) in enumerate(WEATHER):
        day = (date(2026, 12, 2)+timedelta(days=i*3)).isoformat()
        task = dict(day=day, site=LODGE, storm=storm, period="night", product="capture", lead=24)
        plan["tasks"].append(task)
        cutoff, start, end = window(day, "night", task["lead"])
        event(book, start, "clear")
        if y == "trace":
            event(book, end, "trace", high=0.2)
        elif y == 0:
            event(book, end, "zero")
        else:
            lo, hi = y if isinstance(y, tuple) else (y, y)
            event(book, end, "depth", low=lo, high=hi)
        for model, amount in zip(MODELS, (a, b)):
            rows = []
            for step in range(1, 18):
                solid = amount/5 if step in range(7, 12) else 0
                liquid = rain/5 if solid else 0
                rows.append(dict(end=(start+step*HOUR).isoformat(), snow_cm=round(solid*.7, 4),
                                 solid_mm=solid, total_mm=round(solid+liquid, 4), air_c=air,
                                 wind_ms=wind))
            if storm == "Tail" and model == "HRDPS":
                rows.pop()
            plan["forecasts"].append(dict(**specs[model], product="capture",
                id=len(plan["forecasts"])+1, model=model, site=LODGE, point=specs["point"],
                init=None, retrieved=(cutoff-HOUR).isoformat(), ingested=(cutoff-HOUR/2).isoformat(),
                published=None, rights="synthetic", water_source="simulated solid water",
                water_kind="independent_solid", hours=rows))
    # Disconnected boards, interruptions, reset ambiguity and contamination.
    for i, kind in enumerate(("unknown", "depth", "depth", "clear", "missed", "depth",
                              "approximate", "obscured", "clear", "clear", "depth", "depth")):
        event(book, start+i*HOUR, kind, SUMMIT, flags=["wind"] if i == 11 else [],
              **(dict(low=i, high=i) if kind == "depth" else {}))
    return plan, book


def historical():
    """A five-hour remainder, retrospective vintage only, no publication proof."""
    plan, book = example()
    task = plan["tasks"][0]
    task.update(product="run", run="2026-12-02T06:00Z", lead=5)
    plan["tasks"] = [task]
    plan["forecasts"] = plan["forecasts"][:2]
    for row in plan["forecasts"]:
        row.update(product="run", init=task["run"], retrieved="2026-12-29T15:00Z",
                   ingested=None, hours=row["hours"][-5:])
    book["events"] = []
    _, start, end = window(task["day"], "night", task["lead"])
    event(book, start, "clear")
    event(book, end, "zero")
    return plan, book


def fmt(v):
    return "—" if v is None else f"{v:.2f}"


def summary(plan, book):
    report = study(plan, book)
    g, = report["groups"]
    print("# Synthetic demonstration · no measured skill\n")
    print("Overnight cm at 24 h decision lead. Dash means unavailable.\n")
    print("|Scenario|IFS|HRDPS|Mean|IFS 7:1|10:1|15:1|Cold|Crocus|Shadow|")
    print("|---|"+"---:|"*9)
    for c in g["cases"]:
        columns = ("IFS.raw", "HRDPS.raw", "mean", "IFS.7:1", "IFS.10:1", "IFS.15:1",
                   "IFS.cold", "IFS.crocus", "shadow")
        print("|"+c["storm"]+"|"+"|".join(fmt(c["predictions"].get(k)) for k in columns)+"|")
    print("\n## Availability and exact errors\n")
    print("|Candidate|Available / planned|Exact blocks|Bias|MAE|Median AE|RMSE|15 cm H/M/F/N|")
    print("|---|"+"---:|"*7)
    for name, s in g["scores"].items():
        t = s["tables"]["15"]
        values = [fmt(s[k]) for k in ("bias", "mae", "median_ae", "rmse")]
        counts = [str(t[k]) for k in ("hits", "misses", "false_alarms", "correct_negatives")]
        print(f'|{name}|{s["available"]}/{s["planned"]}|{s["storm_count"]}|'
              + "|".join(values)+"|"+"/".join(counts)+"|")
    print("\nDenominators differ. Use common support in the JSON report.\n")
    delta = g["comparisons"]["shadow"]
    lo, hi = delta["omit_one_range"]
    print(f'On {delta["storms"]} exact common blocks the rolling shadow minus mean MAE '
          f'is {fmt(delta["delta_mae"])} cm. Omitting one block gives {fmt(lo)} to {fmt(hi)} cm.\n')
    print("## Deliberate failure under a regime change\n")
    cases = g["cases"]
    for label, group in [("Fit", cases[:2]), ("Held out", cases[2:6])]:
        errors = [c["predictions"]["mean"]-c["obs"]["low"] for c in group]
        if label == "Fit":
            shift = -mean(errors)
        print(f'{label} MAE with a frozen {shift:+.1f} cm correction changes from '
              f'{mean(map(abs, errors)):.2f} to {mean(abs(e+shift) for e in errors):.2f} cm.\n')
    print("This two-block fit is distinct from the expanding shadow column.\n")
    print("## Eligibility\n\n|Entry|Board|Event|Decision|\n|---|---|---|---|")
    for r in report["eligibility"]:
        print(f'|{r["id"]}|{r["site"]}|{r["kind"]}|{r["reason"]}|')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", type=Path, help="create a new synthetic fixture directory")
    args = parser.parse_args()
    plan, book = example()
    if args.write:
        args.write.mkdir(mode=0o700)
        runs, remainder = historical()
        for name, data in (("plan", plan), ("ledger", book), ("runs", runs), ("remainder", remainder)):
            (args.write/(name+".json")).write_text(json.dumps(data, indent=2))
    summary(plan, book)
