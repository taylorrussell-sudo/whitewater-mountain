"""Run from repository root with python -m analysis.snowstudy.study PLAN LEDGER."""
import argparse
import json
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from statistics import mean, median

from ..verification_metrics import contingency, error_metrics
from .ledger import HOUR, labels, qualify, require, stamp
from .match import MODELS, candidates, select, validate, window

LEVELS = (0, 5, 10, 15, 25, 40)
NAMES = ("raw", "7:1", "10:1", "15:1", "cold", "crocus")
BASE = ("IFS.raw", "HRDPS.raw", "mean")
ALL = tuple(m+"."+k for m in MODELS for k in NAMES) + ("mean", "shadow")


def truth(report, case):
    rows = [r for r in report if r["site"] == case["site"] and r["usable"]
            and r["start"] == case["start"] and r["end"] == case["end"]]
    require(len(rows) <= 1, "duplicate matched observation")
    return rows[0] if rows else None


def reconstruct(data, task):
    labels(task, "storm site period product")
    if task["period"] == "exact":
        start, end = stamp(task["from"]), stamp(task["to"])
        require(type(task["lead"]) is int and task["lead"] > 0, "bad lead")
        at = end-task["lead"]*HOUR
        require(at <= start < end and all(not (t.minute or t.second or t.microsecond)
                                          for t in (start, end)), "exact whole future hours required")
    else:
        at, start, end = window(task["day"], task["period"], task["lead"])
    case = dict(task, decision=at.isoformat(), start=start.isoformat(), end=end.isoformat(),
                hours=(end-start)//HOUR, predictions={}, audit={})
    raw = case["predictions"]
    for model in MODELS:
        audit, vector = select(data, task, model, at, start, end)
        case["audit"][model] = audit
        if vector:
            for name, value in candidates(vector).items():
                raw[model+"."+name] = value
    if all(k in raw for k in BASE[:2]):
        raw["mean"] = (raw[BASE[0]] + raw[BASE[1]])/2
    return case


def calibrate(cases, book):
    """Train once per storm on earlier, completed blocks. Freeze at first cutoff."""
    blocks = defaultdict(list)
    for case in cases:
        blocks[case["storm"]].append(case)
    for storm, targets in blocks.items():
        cutoff = min(stamp(c["decision"]) for c in targets)
        known = qualify(book, cutoff)
        votes = []
        for key, prior in blocks.items():
            if key == storm or max(stamp(c["end"]) for c in prior) >= cutoff:
                continue
            errors = []
            for c in prior:
                obs = truth(known, c)
                pred = c["predictions"].get("mean")
                if obs and obs["low"] == obs["high"] and pred:
                    errors.append(obs["low"]-pred)
            if errors:
                votes.append(median(errors))
        for c in targets:
            c["training_storms"] = len(votes)
            p = c["predictions"].get("mean")
            if votes and p is not None:
                c["shift"] = median(votes)
                c["predictions"]["shadow"] = max(Decimal(0), p+c["shift"]) if p else p


def crossing(obs, threshold):
    lo, hi = obs["low"], obs["high"]
    if threshold == 0:
        return True if obs["kind"] == "trace" or lo > 0 else False if hi == 0 else None
    if obs["kind"] == "trace":
        return False if hi <= threshold else None
    return True if lo >= threshold else False if hi < threshold else None


def score(cases, name):
    available = [c for c in cases if name in c["predictions"]]
    paired = [c for c in available if c["obs"]]
    result = dict(planned=len(cases), available=len(available), matched=len(paired),
                  excluded=len(cases)-len(paired), tables={})
    errors = []
    storms = defaultdict(list)
    for c in paired:
        y = c["obs"]
        if y["low"] == y["high"]:
            error = float(c["predictions"][name]-y["low"])
            errors.append(error)
            storms[c["storm"]].append(error)
    result.update(error_metrics(errors), exact=len(errors),
                  median_ae=median(map(abs, errors)) if errors else None,
                  storm_count=len(storms),
                  by_storm={s: dict(n=len(v), **error_metrics(v)) for s, v in storms.items()})
    result["storm_mae"] = mean(v["mae"] for v in result["by_storm"].values()) if storms else None
    for k in LEVELS:
        flags, blocks = [], defaultdict(list)
        for c in paired:
            actual = crossing(c["obs"], k)
            p = c["predictions"][name]
            if actual is not None:
                flags.append((actual, p >= k if k else p > 0))
                blocks[c["storm"]].append(flags[-1])
        table = contingency(flags)
        table["blocks"] = len(blocks)
        table["positive_blocks"] = sum(any(y for y, _ in block) for block in blocks.values())
        # Each represented storm contributes one unit of mass.
        table["equal_block"] = {key: sum(contingency(v)[key]/len(v) for v in blocks.values())
                                for key in ("hits", "misses", "false_alarms", "correct_negatives")}
        h, f, m = table["hits"], table["false_alarms"], table["misses"]
        table.update(ambiguous=len(paired)-len(flags), far=f/(h+f) if h+f else None,
                     csi=h/(h+f+m) if h+f+m else None)
        result["tables"][str(k)] = table
    return result


def paired_delta(cases, name, base):
    """Equal-storm MAE difference on exact common support, leave-one-out range."""
    groups = defaultdict(list)
    for c in cases:
        p, y = c["predictions"], c["obs"]
        if name in p and base in p and y and y["low"] == y["high"]:
            groups[c["storm"]].append(abs(p[name]-y["low"])-abs(p[base]-y["low"]))
    differences = list(map(mean, groups.values()))
    n = len(differences)
    jack = [(sum(differences)-x)/(n-1) for x in differences] if n > 1 else []
    return dict(reference=base, storms=n, pairs=sum(map(len, groups.values())),
                delta_mae=mean(differences) if n else None,
                omit_one_range=[min(jack), max(jack)] if jack else None,
                status="no comparable labels" if not n else "single block" if n == 1
                else "exploratory only")


def study(data, book):
    validate(data)
    require(book["scope"] == data["scope"], "scope mismatch")
    ledger = qualify(book)
    groups, seen = defaultdict(list), set()
    for task in data["tasks"]:
        site = task["site"]
        require(data["sites"][site]["point"] == book["sites"][site]["point"], "site mismatch")
        c = reconstruct(data, task)
        key = (site, c["product"], c["decision"], c["start"], c["end"])
        require(key not in seen, "duplicate decision support")
        seen.add(key)
        c["obs"] = truth(ledger, c)
        c["match"] = c["obs"]["id"] if c["obs"] else "no eligible exact interval"
        group = (site, c["product"], c["period"], c["lead"], c["hours"])
        groups[group].append(c)
    output = []
    for group, cases in sorted(groups.items()):
        cases.sort(key=lambda c: c["end"])
        # A later reconstruction has no proven as-of training feature vintage.
        if group[1] == "capture" and group[2] != "exact":
            calibrate(cases, book)
        common = [c for c in cases if c["obs"] and "mean" in c["predictions"]]
        counts = {m: dict(Counter(c["audit"][m]["reason"] for c in cases)) for m in MODELS}
        regimes = {}
        for m in MODELS:
            for field in ("temperature", "phase"):
                buckets = defaultdict(list)
                for c in common:
                    buckets[c["audit"][m].get(field, "unknown")].append(c)
                # Use the same subset for both models, stratified by one model at a time.
                regimes[m+"."+field] = {
                    key: {n: {k: v for k, v in score(subset, n).items()
                              if k in ("exact", "storm_count", "storm_mae", "bias")} for n in BASE}
                    for key, subset in buckets.items()}
        comparisons = {}
        for name in ALL:
            if name in BASE:
                continue
            reference = "mean" if name == "shadow" else name.split(".")[0]+".raw"
            delta = paired_delta(cases, name, reference)
            subset = [c for c in cases if name in c["predictions"]]
            delta["reference_tables"] = score(subset, reference)["tables"]
            comparisons[name] = delta
        output.append(dict(stratum=group, regimes=regimes, cases=cases, coverage=counts,
                           scores={n: score(cases, n) for n in ALL},
                           common={n: score(common, n) for n in BASE},
                           comparisons=comparisons))
    return dict(scope=data["scope"], eligibility=ledger, groups=output)


def load(path):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "duplicate JSON key")
        return obj
    return json.loads(Path(path).read_text(encoding="utf8"), parse_float=Decimal,
                      object_pairs_hook=unique)


def render(value):
    return json.dumps(value, indent=2, default=str, allow_nan=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", nargs="?")
    parser.add_argument("ledger")
    args = parser.parse_args()
    book = load(args.ledger)
    print(render(study(load(args.plan), book) if args.plan else qualify(book)))
