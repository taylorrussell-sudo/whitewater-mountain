"""Only fixed labels and derived values for the private terminal."""
from .replay import MODELS, History, TARGET, batch, event, local


def fmt(value):
    return "-" if value is None else f"{value:.2f}"


def compact(case, month, through):
    lines = [f"WW10A | Lodge | through {local(through)} | unscored | Nelson local",
             f"{case['opening']} cm. IFS then HRDPS. got DDTHH:MM day night left change half tier",
             "* retained/mixed  = reused payload  ~ near freezing  - unavailable",
             "left = complete hours within day. change vs prior vintage on same left hours.",
             "half = DDTHH reaching half of left. pair = left agreement, leader, gap."]
    for row in case["decisions"]:
        cells = [row["at"][8:16]]
        for m in MODELS:
            r = row[m]
            if r["status"] != "ok":
                cells.append(r["status"])
                continue
            a = r["remaining"]
            delta = (a["revision"] or {}).get("delta")
            half = local(a["half"]*1000000)[8:13] if a.get("half") else "-"
            fixed = [fmt(r[k]["cm"])+("*" if r[k]["support"] != "future" else "") for k in ("day", "night")]
            cells.append(" ".join([r["retrieved"][8:16]+("=" if r["reused"] else ""), *fixed,
                                  fmt(a["cm"])+("~" if a.get("near") else ""), fmt(delta), half,
                                  str(a.get("tier", "-"))]))
        p = row["pairs"]["remaining"]
        cells.append(" ".join([p["agreement"], p.get("higher", "-"), fmt(p.get("gap"))]))
        lines.append(" | ".join(cells))
    lines.append("08:05 hypothetical prior-day totals ending 06/07/08/09 local, then 16-06 cm (* includes past)")
    for m in MODELS:
        r = case["decisions"][3][m]
        if r["status"] == "ok":
            lines.append(m+" "+" ".join(fmt(r[k]["cm"])+("*" if r[k]["support"] != "future" else "")
                         for k in ("hypothetical_06", "hypothetical_07", "hypothetical_08", "day", "hypothetical_16_06")))
    lines.append("Capture sequence: sightings / selected at ingestion / reused. Largest same-left change cm at ingestion.")
    for m in MODELS:
        rows = [r for r in case["captures"] if r["model"] == m]
        active = [r for r in rows if r.get("selected_at_ingestion")]
        changes = [r for r in active if r["remaining"]["revision"]]
        top = max(changes, key=lambda r: abs(r["remaining"]["revision"]["delta"]), default=None)
        peak = f"{fmt(top['remaining']['revision']['delta'])} at {top['ingested']}" if top else "-"
        lines.append(f"{m} {len(rows)}/{len(active)}/{sum(r.get('reused', False) for r in rows)} {peak}")
    lines.append(month["month"]+" openings | left | lead h, scheduled, IFS/HRDPS complete:up/down/flat:>=15, strong/moderate/split, gap narrower/wider")
    for key, v in month["inventory"].items():
        lines.append(f"{key} month sightings {v['sightings']} reused {v['reused']} first {v['first']} last {v['last']}")
    for lead, group in month["decisions"].items():
        a = group["remaining"]
        parts = []
        for m in MODELS:
            c = a[m]["changes"]
            parts.append(f"{a[m]['complete']}:{c['up']}/{c['down']}/{c['flat']}:{a[m]['at_levels'][3]}")
        pair = "/".join(str(a["agreement"].get(k, 0)) for k in ("strong", "moderate", "split"))
        lines.append(f"{lead/60:.2f} {group['decisions']} {' '.join(parts)} {pair} {a['narrower']}/{a['wider']}")
    if 1440 in month["decisions"]:
        group = month["decisions"][1440]
        for m in MODELS:
            v = group[m]
            lines.append(f"{m} lead 24h complete day/night {group['day'][m]['complete']}/{group['night'][m]['complete']}"
                         f" median day-night {fmt(v['median_difference'])} cm n={v['full_day_minus_night_n']}")
    lines.append("After lead h: openings with crossings / openings with comparisons, by >0 >=5/10/15/25/40 (tiers 1-6)")
    for key, v in sorted(month["after"].items()):
        lines.append(f"{key} {v['any_crossing']}/{v['openings']} " + "/".join(map(str, v["levels"])))
    lines.append("Overlapping targets. No qualified observation or skill estimate. Open-Meteo / ECMWF / ECCC")
    return "\n".join(lines)


def run(series, through, mode="summary", day=TARGET):
    histories = {m: History(series[m]) for m in MODELS}
    if mode == "event":
        return event(histories, through, day)
    if mode == "batch":
        return batch(histories, through, day)
    return compact(event(histories, through, day), batch(histories, through, day), through)
