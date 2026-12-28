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
