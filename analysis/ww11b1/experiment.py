"""Board qualification and a chronological, descriptive pilot. No fitting."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import mean, median

from ..snowstudy import ledger, study
from ..snowstudy.ledger import HOUR, number, require, stamp
from ..snowstudy.match import MODELS
from .forecast import _forecast, opening, validate


def observation(plan, book, site, target, board=None):
    """Classify an exact board-1 end reading, with explicit optional transfer check."""
    require(book["scope"] == plan["scope"], "scope mismatch")
    board = site if board is None else board
    spec = plan["sites"][site]
    actual = book["sites"].get(board)
    if not actual:
        return dict(reason="missing board")
    as_of = stamp(book["as_of"])
    if target["end"] > as_of:
        return dict(reason="interval unfinished")
    # Never use publication to infer a read or clear. Withhold unverified events
    # before resolving continuity, including intervening webcam estimates.
    events = []
    for row in book["events"]:
        flags = list(row["flags"])
        if row.get("direct") is not True or row.get("exact_clock") is not True:
            flags.append("clock")
        if row.get("published") is not None:
            pub = stamp(row["published"])
            if not stamp(row["at"]) <= pub <= stamp(row["recorded"]):
                flags.append("clock")
        events.append(dict(row, flags=flags))
    checked = dict(book, events=events)
    report = ledger.qualify(checked, as_of)
    rows = [r for r in report if r["site"] == board and stamp(r["end"]) == target["end"]
            and r["kind"] != "clear"]
    if not rows:
        return dict(reason="missing exact read")
    if len(rows) != 1:
        return dict(reason="ambiguous read")
    obs = rows[0]
    entry = next(e for e in events if e["id"] == obs["id"])
    if entry.get("direct") is not True:
        return dict(reason="estimated or unverified ruler")
    if not obs["usable"]:
        return dict(reason=obs["reason"])
    if stamp(obs["start"]) != target["start"]:
        duration = target["end"] - stamp(obs["start"])
        return dict(reason="multi-day carryover" if duration > 25*HOUR else "different clear time")
    if board != site or actual["point"] != spec["point"]:
        return dict(reason="cross-site/elevation only", transfer=obs)
    if any(actual[k] != spec[k] for k in ("instrument", "method")):
        return dict(reason="instrument or method mismatch")
    if obs["kind"] == "trace" or obs["low"] != obs["high"]:
        return dict(reason="censored reading", interval=obs)
    u = entry.get("uncertainty_cm")
    return dict(reason="eligible", obs=obs, uncertainty_cm=None if u is None else number(u))


def case(plan, book, site, target, board=None):
    validate(plan)
    return _case(plan, book, site, target, board)


def _case(plan, book, site, target, board=None):
    result = _forecast(plan, site, target)
    reading = observation(plan, book, site, target, board)
    amount = reading.get("obs", reading.get("transfer"))
    predictions = {}
    for m in MODELS:
        run = result[m]
        raw = run.get("snow_cm")
        if raw is not None:
            predictions[m+".raw"] = raw
            if amount and amount["low"] == amount["high"]:
                key = "error_cm" if "obs" in reading else "cross_site_gap_cm"
                run[key] = raw - amount["low"]
        if (run.get("crocus_cm") is not None and not run["inconsistent"]
                and not run["parity_flags"]):
            predictions[m+".crocus"] = run["crocus_cm"]
    return dict(target=target, result=result, reading=reading,
                obs=reading.get("obs"), predictions=predictions)


def blocks(targets, weather, separation=24):
    """Independent observed wet intervals over continuous, verified coverage.

    Group all target windows touching a system, including its short dry gaps.
    A window spanning two systems joins them. Without continuous evidence
    use a single unresolved block and make no wet-event count.
    """
    require(separation in (24, 48), "separation")
    require(all(a["end"] <= b["start"] for a, b in zip(targets, targets[1:])),
            "overlapping or unordered targets")
    if not weather or weather.get("continuous") is not True:
        return ["unknown"]*len(targets)
    ledger.labels(weather, "source")
    left, right = stamp(weather["from"]), stamp(weather["to"])
    gap = separation*HOUR
    require(left <= targets[0]["start"] - gap and right >= targets[-1]["end"] + gap,
            "need observed buffer on both sides")
    systems = []
    for start, end in sorted((stamp(a), stamp(b)) for a, b in weather["wet"]):
        require(left <= start < end <= right, "invalid observed wet interval")
        if systems and start - systems[-1][1] < gap:
            systems[-1][1] = max(end, systems[-1][1])
        else:
            systems.append([start, end])
    tags = []
    last_seen = None
    dry_until = left
    for target in targets:
        touched = [i for i, (a, b) in enumerate(systems)
                   if target["start"] < b and target["end"] > a]
        if touched:
            first, last = touched[0], touched[-1]
            if first == last_seen:
                tag = tags[-1]
            else:
                tag = f"wet-{first}"
            tags.append(tag)
            dry_until = left
            last_seen = last
        else:
            if target["start"] >= dry_until:
                dry_until = target["start"] + 2*gap
                dry_tag = "quiet-" + str(len(tags))
            tags.append(dry_tag)
            last_seen = None
    return tags


def metrics(rows, name):
    """Raw counts are window descriptions. Weight blocks equally for MAE."""
    summary = study.score(rows, name)
    errors = defaultdict(list)
    dry = []
    matched = [r for r in rows if r["obs"] and name in r["predictions"]]
    for r in matched:
        y = r["obs"]["low"]
        err = r["predictions"][name]-y
        errors[r["storm"]].append(err)
        if y == 0:
            dry.append(err)
    flat = [e for group in errors.values() for e in group]
    # Recompute depth summaries before presentation with Decimal values.
    if flat:
        summary.update(mae=mean(map(abs, flat)), median_ae=median(map(abs, flat)),
                       bias=mean(flat), rmse=mean(e*e for e in flat).sqrt(),
                       storm_mae=mean(mean(map(abs, g)) for g in errors.values()),
                       under_rate=sum(e < 0 for e in flat)/len(flat),
                       over_rate=sum(e > 0 for e in flat)/len(flat))
    summary.update(under=sum(e < 0 for e in flat), over=sum(e > 0 for e in flat),
                   dry=len(dry), dry_false_snow=sum(e > 0 for e in dry),
                   dry_mae=mean(dry) if dry else None,
                   block_bias=mean(map(mean, errors.values())) if errors else None,
                   coverage=summary["available"]/len(rows) if rows else None)
    for key, group in errors.items():
        if len(group) == sum(r["storm"] == key for r in rows):
            summary["by_storm"][key]["sampled_accumulation_error"] = sum(group)
    for k, table in summary["tables"].items():
        table["negative_blocks"] = table["blocks"] - table["positive_blocks"]
        h, m, f, n = (table[key] for key in ("hits", "misses", "false_alarms", "correct_negatives"))
        table["false_positive_rate"] = f/(f+n) if f+n else None
        table["frequency_bias"] = (h+f)/(h+m) if h+m else None
    known = [r for r in matched if r["reading"].get("uncertainty_cm") is not None]
    summary["uncertainty_missing"] = len(matched) - len(known)
    if known:
        endpoints = []
        for sign in (-1, 1):
            adjusted = []
            for r in known:
                y = max(0, r["obs"]["low"] + sign*r["reading"]["uncertainty_cm"])
                adjusted.append(dict(r, obs=dict(r["obs"], low=y, high=y)))
            bounds = study.score(adjusted, name)
            endpoints.append(dict(mae=bounds["mae"], block_mae=bounds["storm_mae"],
                                  tables=bounds["tables"]))
        summary["lower_upper"] = endpoints
        summary["minimum_mae"] = mean(max(0, abs(r["predictions"][name]-r["obs"]["low"])
                                          - r["reading"]["uncertainty_cm"]) for r in known)
        for k, table in summary["tables"].items():
            table["uncertain"] = sum(
                (lo < int(k) <= hi if int(k) else lo <= 0 < hi)
                for lo, hi in ((r["obs"]["low"]-r["reading"]["uncertainty_cm"],
                                r["obs"]["low"]+r["reading"]["uncertainty_cm"]) for r in known))
    return summary


def paired(row, model):
    return bool(row["obs"] and all(model+"."+n in row["predictions"] for n in ("raw", "crocus")))


def pilot(plan, book, site, first, last, weather=None, separation=24):
    """Prior civil 09 decision, full overnight only. Stop at fifth IFS wet block."""
    start, finish = date.fromisoformat(first), date.fromisoformat(last)
    require(start <= finish and (finish-start).days < 366, "calendar")
    targets = [opening(start + timedelta(days=i)) for i in range((finish-start).days+1)]
    require(targets[-1]["end"] <= stamp(book["as_of"]), "unfinished pilot")
    if weather and weather.get("continuous") is True:
        require(stamp(weather["to"]) <= stamp(book["as_of"]), "future event evidence")
    validate(plan)
    primary = blocks(targets, weather)
    tags = blocks(targets, weather, separation)
    rows, wet = [], set()
    for i, (target, tag) in enumerate(zip(targets, tags)):
        # A longer separation must never open additional holdout losses.
        if len(wet) >= 5 and primary[i] != primary[i-1]:
            break
        row = dict(_case(plan, book, site, target), storm=tag)
        rows.append(row)
        if primary[i].startswith("wet-") and paired(row, "IFS"):
            wet.add(primary[i])
    result = dict(separation=separation, planned=len(rows), withheld=len(targets)-len(rows),
                  eligibility=dict(Counter(r["reading"]["reason"] for r in rows)),
                  status="five wet blocks — exploratory only" if len(wet) >= 5 else "collecting",
                  wet=len(wet))
    for m in MODELS:
        raw, alt = m+".raw", m+".crocus"
        common = [r for r in rows if paired(r, m)]
        issues = Counter()
        for row in rows:
            run = row["result"][m]
            if run["status"] != "ok":
                issues[run["status"]] += 1
                continue
            for field in ("snow_cm", "solid_mm", "total_mm"):
                if run[field] is None:
                    issues[field] += 1
            for field in ("parity_flags", "extrapolated", "solid_missing_air", "solid_missing_wind", "wet_missing_bulb"):
                if run[field]:
                    issues[field] += 1
        result[m] = dict(input_issues=dict(issues),
                         crocus_available=sum(m+".crocus" in r["predictions"] for r in rows),
                         baseline=metrics(rows, raw), paired_raw=metrics(common, raw),
                         candidate=metrics(common, alt), change=study.paired_delta(common, alt, raw),
                         wet=len({r["storm"] for r in common if r["storm"].startswith("wet-")}),
                         quiet=len({r["storm"] for r in common if r["storm"].startswith("quiet-")}),
                         by_regime={k: study.paired_delta(
                             [r for r in common if r["result"][m]["regime"] == k], alt, raw)
                             for k in ("cold", "transition", "warm", "other", "dry", "unknown")},
                         regimes=dict(Counter(r["result"][m]["regime"] for r in common)),
                         exclusions=dict(Counter(r["result"][m]["status"] for r in rows
                                                 if r["result"][m]["status"] != "ok")))
    return result
