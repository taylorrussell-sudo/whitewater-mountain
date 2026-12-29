"""Fixed labels only. Input is the aggregate owner report, never raw records."""
from study import MODELS, STEPS


def values(seq):
    return "/".join("-" if x is None else str(x) for x in seq)


def render(data):
    lines = [f"Whitewater | detached v1 through {data['through']} | forecasts only",
             "IFS then HRDPS. No observed skill or known initialization. - = unavailable."]
    for name in MODELS:
        m = data["models"][name]
        axis, revised, mask, cell, unknown, shift, identical = m["changes"]
        lines += [
            f"{name.upper()}  {m['utc'][0]} to {m['utc'][1]}  {m['days'][0]} Nelson dates",
            f"  {m['n']} captures, {m['distinct']} unique revisions, {m['reused']} reuses",
            f"  Of {m['n']-1} adjacent pairs, {identical} identical, {axis} axes moved,"
            f" {shift} unchanged on shifted overlap, {revised} with value changes, {unknown} no numeric overlap",
            f"  Changed/common numeric bins across fields {values(m['overlap_changed_common'])},"
            f" mask changes in {mask} pairs, grid changes in {cell}",
            f"  Hours median/p95/max {values(m['interval_h'])}, idle {m['idle_h']},"
            f" gaps >=6h {m['gaps6']}, writer flags {m['writer_flags']}",
            f"  Possible missed 3h checks inside/after history {m['suspect_slots']}/{m['idle_slots']}"
            " (schedule unknown)",
            f"  Snow leading/interior/tail/all-null slots/axis holes"
            f"  Lodge {values(m['snow_nulls']['lodge'])}  Nelson {values(m['snow_nulls']['nelson'])}",
            f"  Lodge consecutive whole snow hours after ingest median/p95/max"
            f" {values(m['lodge_whole_h'])}"
        ]
        if name == "hrdps":
            snow = m["lodge_snow"]
            lines.append(f"  Lodge 40/48 tail-only/all {snow['tail8_only']}/{snow['40of48']},"
                         f" 43/48 tail-only/all {snow['tail5_only']}/{snow['43of48']}")
        if cell:
            lines.append("  Grid changed. Treat differences as mixed-site evidence.")
    lines.append("Lodge snow | tiers >0, >=5/10/15/25/40 cm | end 09 Nelson")
    for key, title in (("overnight", "16 to 09"), ("day24", "09 to 09")):
        r = data[key]
        lines += [
            f"{title}  paired {r['both']}/{r['n']}, single IFS/HRDPS {values(r['only'])}",
            f"  Joint yes {values(r['joint'])}, split {values(r['split'])} on pairs",
            "  Lead to start | both | IFS then HRDPS n/equal/mean absolute change cm"
            " | early >=5 cm n/up/down"
        ]
        for h in STEPS:
            both, *models = r["to_start"][h]
            cells = [values(v[:3]) + " | " + values(v[3:]) if v[0] else "-" for v in models]
            lines.append(f"  {h:2d}h -> 0h      {both:3d}   " + "     ".join(cells))
    lines.append("08-09 snow bin, next 3h update | IFS then HRDPS new sightings/equal/"
                 "mean absolute change cm/reused selection")
    for h, row in data["at09_next3"].items():
        lines.append(f"  {h:2d}h -> {h-3:2d}h   " + "     ".join(values(row[k]) for k in MODELS))
    candidate = data["nelson_candidate"]
    if candidate:
        lines.append(f"Nelson 48h [{candidate['start']}, {candidate['end_exclusive']})"
                     f" 6/12/24h temperature pairs {values(candidate['pair_hours'])} of 48")
    else:
        lines.append("Nelson 48h candidate unavailable")
    lines += ["Revisions and agreement share storms. Neither measures accuracy.",
              "Need matching Nelson CS hourly temperatures or timed fresh Lodge board snow."]
    return "\n".join(lines)


def brief(data, expanded=False, *, mark=lambda _: None):
    mark("format_header")
    lines = [f"Whitewater | archived through {data['through']} | {data['days_both']} shared Nelson dates",
             "Retrieval times UTC. Model run times unknown. A gap does not identify its cause."]
    for k in MODELS:
        mark("format_ifs" if k == "ifs" else "format_hrdps")
        m = data["models"][k]
        axis, changed, mask, grid, unknown, shifted, identical = m["changes"]
        median, p95, maximum = m["interval_h"]
        count, total = m["overlap_changed_common"]
        horizon = m["lodge_whole_h"]
        lines += [
            f"{k.upper()} {m['utc'][0]} to {m['utc'][1]} ({m['days'][0]} dates)",
            f"  {m['n']} captures, {m['distinct']} unique payloads, {m['reused']} reuses, {identical} adjacent repeats",
            f"  Interval h median {median}, p95 {p95}, max {maximum}. Gaps >=6h {m['gaps6']}, writer flags {m['writer_flags']}",
            f"  Possible missed 3h checks inside history {m['suspect_slots']}, after last {m['idle_slots']}",
            f"  Adjacent pairs with revised values {changed}, axes moved {axis}, unchanged shifted overlaps {shifted}",
            f"  Changed numeric bins {count} of {total} comparable across fields. Missingness changed in {mask} pairs",
            f"  Whole Lodge snow hours after ingest median {horizon[0]}, p95 {horizon[1]}, max {horizon[2]}",
        ]
        if grid or unknown:
            lines.append(f"  Caution. Grid changed in {grid} pairs, no comparable values in {unknown}.")
        for site in ("lodge", "nelson"):
            mark("format_coverage")
            numeric, slots = m["numeric_slots"][site+".snowfall"]
            lead, inner, tail, empty, holes = m["snow_nulls"][site]
            lines.append(f"  {site.title()} snow {numeric}/{slots} numeric. Nulls leading {lead}, interior {inner},"
                         f" trailing {tail}, all-null slots {empty}, axis holes {holes}")
            if expanded:
                mark("expanded_fields")
                for variable in ("temperature_2m", "wind_speed_10m"):
                    lines.append(f"    {variable} numeric/total {values(m['numeric_slots'][site+'.'+variable])}")
        mark("format_coverage")
        if k == "hrdps":
            s = m["lodge_snow"]
            lines.append(f"  Lodge tail-only cases among 40/48 rows {s['tail8_only']}/{s['40of48']}"
                         f" and 43/48 rows {s['tail5_only']}/{s['43of48']}")
    lines += ["Lodge snow by 09 Nelson. Complete windows at start. Tiers in cm >0, >=5, 10, 15, 25, 40.",
              "Revisions from hours before start to start. Each model uses its own eligible pairs.",
              "Each cell gives unchanged/eligible, mean absolute change in cm, then rises/falls if initially >=5 cm."]
    for key, label in (("overnight", "16 to 09"), ("day24", "09 to 09")):
        mark("format_overnight" if key == "overnight" else "format_day24")
        r = data[key]
        lines += [f"{label} paired {r['both']}/{r['n']}, IFS only {r['only'][0]}, HRDPS only {r['only'][1]},"
                  f" mean absolute model difference {r['abs_cm']} cm",
                  f"  Both meet tier {values(r['joint'])}   Split {values(r['split'])}"]
        for h in STEPS:
            shared, *rows = r["to_start"][h]
            cells = []
            for model, (n, equal, change, events, up, down) in zip(MODELS, rows):
                text = f"{equal}/{n}, {change} cm, {up}/{down} of {events}" if n else "unavailable"
                cells.append(f"{model.upper()} {text}")
            lines.append(f"  {h:2}h shared {shared}  " + "   ".join(cells))
        for k in MODELS:
            mark("format_change")
            s = r["last_update"][k]
            lines.append(f"  {k.upper()} 6h to start, crossed 15 cm up/down {values(s['up_down'][3])} of {s['n']},"
                         f" centre moved >=3h {s['moved3']}/{s['timed']} (both >=5 cm)")
            if expanded:
                mark("expanded_tiers")
                lines.append("    All tier crossings up/down  " + "  ".join(map(values, s["up_down"])))
    if expanded:
        mark("expanded_hourly")
        lines.append("08-09 snow bin, next 3h decision. New selections/equal/mean absolute change cm/reused.")
        for h, row in data["at09_next3"].items():
            lines.append(f"  {h}h before 09  IFS {values(row['ifs'])}  HRDPS {values(row['hrdps'])}")
    mark("format_nelson")
    c = data["nelson_candidate"]
    lines.append(f"Nelson temperature [{c['start']}, {c['end_exclusive']}) paired hours at 6/12/24h"
                 f" {values(c['pair_hours'])} of 48." if c else "No 48h Nelson candidate.")
    lines += ["Dependent forecasts only. Agreement and stability do not measure skill.",
              "Accuracy unscored. Need qualified Nelson CS hourly temperatures and timed Lodge fresh board snow."]
    return "\n".join(lines)
