"""Bounded, printable summaries. No passthrough of archive strings."""
from decimal import Decimal as D, ROUND_HALF_UP

from ..snowstudy.replay import LEVELS, MODELS, TARGET, U, local
from .history import CHECKS, study
from .weather import AIR, WIND


def join(values):
    return "/".join(map(str, values))


def fmt(x, places=1):
    return "-" if x is None else f"{x:.{places}f}"


def cm(value, detail=False):
    if value is None:
        return "-"
    x = D(value)
    if detail:
        return str(x) if len(str(x)) <= 10 else f"{x:.4g}"
    if x < 0:
        return "-"+cm(-x)
    if 0 < x < 1:
        return "<1"
    n = int(x.to_integral_value(rounding=ROUND_HALF_UP))
    return ("<" if n in LEVELS and n > x else "")+str(n)


def span(dist):
    return join(fmt(dist[k]) for k in ("low", "median", "high"))


def divided(w, keys, field, empty=0):
    return [w["bins"].get(k, {}).get(field, empty) for k in keys]


def percentages(w, keys):
    return join(fmt(x*100, 0) if w["cm"] else "-" for x in divided(w, keys, "share"))


def label(m):
    return m[0].upper()


def environment(result, detail):
    yield "Prior 09 -> 09 Lodge | snow hours only for air C and wind m/s"
    yield "Air < -10, -10..<-5, -5..<-1, -1..0, >0..1, >1 | wind <2, 2..<5, 5..<10, 10+"
    for m in MODELS:
        w = result["weather"]["lodge"][m]
        yield (f"{m.upper()} days {w['dates']} snow days {w['snow_dates']} | snow/valid h {w['wet']}/{w['hours']} "
               f"| no axis or check/null {w['absent']}/{w['null']} | missing snow T/U {w['missing_air']}/{w['missing_wind']}")
        for name, keys, key in (("air", AIR, "air"), ("wind", WIND, "wind")):
            yield (f"  {name} h {join(divided(w, keys, 'wet'))} | depth % {percentages(w, keys)} "
                   f"| mean/depth-weighted {fmt(w[key]['mean'])}/{fmt(w['weighted_'+key])}")
            if detail:
                yield (f"    eligible {join(divided(w, keys, 'hours'))} | snow dates {join(divided(w, keys, 'days'))} "
                       f"| cm {join(cm(x, True) for x in divided(w, keys, 'cm'))} | min/med/max {span(w[key])}")
        if detail:
            yield "  Joint snow h by wind | "+" ".join(a+" "+join(divided(w, [a+"/"+b for b in WIND], "wet"))
                                                       for a in AIR)
            v = result["weather"]["nelson"][m]
            yield (f"  Nelson only snow/valid {v['wet']}/{v['hours']} h | T/U medians "
                   f"{fmt(v['air']['median'])}/{fmt(v['wind']['median'])} | air % {percentages(v, AIR)}")
        for method in ("crocus", "clm"):
            a = w[method]
            flags = f"outside {w['outside']} missing {w['missing_joint']}" if method == "crocus" else f"clipped {w['clipped']}"
            yield (f"  {method} n={a['rho']['n']} kg/m3 median {fmt(a['rho']['median'], 0)} "
                   f"ratio min/med/max {span(a['ratio'])} | >=8.4/<=5.6 h {a['light']}/{a['dense']} | {flags}")
            if detail:
                yield (f"    density {span(a['rho'])} | weighted ratio {fmt(a['weighted_ratio'])} "
                       f"| high/low % depth {join(fmt(a[k]*100, 1) if a[k] is not None else '-' for k in ('light_share','dense_share'))}")
        parts = result["parts"][m]
        yield (f"  Mean cm on {parts[0]['n']} full days | 09-16 / 16-00 / 00-09 "
               +join(cm(x["mean"]) for x in parts))
    yield "Density potential only. No water, phase, corrected depth or preferred ratio."
    if detail:
        yield "Common snow hours | group by snowier model (I on tie) | hours, days, mean gap cm/h, total I/H cm"
        paired = result["weather"]["lodge"]["paired"]
        for k in (*AIR, *WIND, "<0.5", "0.5-1", "1+", "unknown", "wind?"):
            if k in paired:
                g = paired[k]
                yield f"  {k:<10} {g['n']} {g['days']} {fmt(g['gap']['mean'], 3)} {cm(g['ifs'], True)}/{cm(g['hrdps'], True)}"


def evolution(result, detail):
    yield "Lodge night to 09 | p = previous day | after p16 remaining only | IFS then HRDPS"
    yield "Time   complete,median cm  change n,up,down,median abs cm     paired n,median gap cm,>=5 gap"
    for key in CHECKS:
        g = result["groups"][key, "left"]
        cells = []
        for m in MODELS:
            v, d = g[m]["cm"], g[m]["changes"]
            cells.append(f"{v['n']},{cm(v['median'])}  {d['n']},{d['up']},{d['down']},{cm(d['absolute']['median'])}")
        yield f"{key:4} {cells[0]:24} {cells[1]:24} {g['gap']['n']},{cm(g['gap']['median'])},{g['material']}"
    yield "Changes from preceding check on identical future hours. Repeats included."
    for key, kind in (("p09", "day"), ("p16", "night")):
        g = result["groups"][key, kind]
        yield (f"{key} full {kind} median cm I/H "+join(cm(g[m]["cm"]["median"]) for m in MODELS)
               +f" | higher I/H/tie {join(g['higher'].get(m, 0) for m in (*MODELS,'tie'))} "
               +f"| both <5 {g['small']}/{g['gap']['n']} | half split >=3h (both >=5) {g['timing']}")
    yield "Stability vs later check on its fixed hours | comparable n, mean absolute cm, tier changes"
    for (m, end), group in result["plan"].items():
        if end == "morning":
            continue
        yield f"{label(m)} to {end}  "+"  ".join(
            f"{key} {d['n']},{cm(d['absolute']['mean'], detail)},{d['any_cross']}" for key, d in group.items())
    yield "Compare within rows only. 72/48h have separate samples. Repeated checks can look stable."
    if not detail:
        return
    yield "Left diagnostics | absent/late/stale, incomplete/bins | same receipt/payload, new n/abs mean"
    yield "  signed mean, abs mean/median/p90 cm | >=3h shift/timed | up/down crossings in threshold order"
    for key in CHECKS:
        g = result["groups"][key, "left"]
        for m in MODELS:
            r = g[m]
            d = r["changes"]
            status = result["statuses"][key][m]
            yield (f"{key} {label(m)} {join(status.get(s, 0) for s in ('absent','late_or_clock','stale'))} "
                   f"{r['incomplete']}/{r['missing']} | {d['same']}/{d['repeated']} "
                   f"{d['new_abs']['n']}/{fmt(d['new_abs']['mean'],2)} | {fmt(d['signed']['mean'],2)} "
                   f"{join(fmt(d['absolute'][k],2) for k in ('mean','median','p90'))} | "
                   f"{d['shifted']}/{d['shifts']['n']} | {join(d['upward'])} {join(d['downward'])}")
    yield "Other periods | full day, all to open, next 24h | I then H complete/mean cm, change n/mean abs"
    yield "Last column = night left gap narrowed/widened/compared"
    for k in CHECKS:
        cells = []
        for kind in ("day", "to_open", "next24"):
            g = result["groups"].get((k, kind))
            if not g:
                cells.append("-")
                continue
            cells.append(" ".join(f"{g[m]['cm']['n']}/{fmt(g[m]['cm']['mean'])},"
                                  f"{g[m]['changes']['n']}/{fmt(g[m]['changes']['absolute']['mean'])}" for m in MODELS))
        g = result["groups"][k, "left"]
        yield f"{k} "+" | ".join(cells)+f" | {g['narrowing']}/{g['widening']}/{g['gap_comparisons']}"


def levels(result, detail):
    yield "Thresholds cm >0 / >=5 / 10 / 15 / 25 / 40 | full night at p16, changes from p12"
    g = result["groups"]["p16", "night"]
    for m in MODELS:
        r, d = g[m], g[m]["changes"]
        yield (f"{label(m)} reached {join(r['levels'])} of {r['cm']['n']} | up {join(d['upward'])} "
               f"down {join(d['downward'])} of {d['n']}")
        yield (f"  From {d['small']} below 5, gained >=5 on {d['grew']}, reached 5/10 on "
               f"{d['to5']}/{d['to10']} | lost powder {d['lost']}/{d['powder']}")
        early = result["plan"][m, "morning"]["p09"]
        yield (f"  p09 to p16 | {early['n']} matched, {early['small']} below 5 then reached 5/10 on "
               f"{early['to5']}/{early['to10']} | lost powder {early['lost']}/{early['powder']}")
    p = result["persistence"]
    yield (f"One model only {join(g['splits'])} of {g['gap']['n']} | split dates of {p[0]['eligible']} "
           f"{join(p[k]['dates'] for k in LEVELS)} | consecutive {join(p[k]['lasting'] for k in LEVELS)}")
    if detail:
        yield "First full-night split dates by check | reached I, H and split counts on night left"
        for key in CHECKS:
            g = result["groups"][key, "left"]
            first = join(p[k]["first"].get(key, 0) for k in LEVELS) if key in CHECKS[:6] else "-"
            yield f"{key} {first} | {join(g['ifs']['levels'])} {join(g['hrdps']['levels'])} {join(g['splits'])}"


def investigation(result, detail):
    case, a = result["case"], result["analogues"]
    yield f"Cold light-wind and both 0<cm<5 at p16 | {a['small_cold_light']}/{a['eligible']} classifiable snowy pairs"
    if not case:
        yield f"{TARGET} unavailable | no analogue query"
        return
    yield f"{TARGET} | overnight then remainder, cm I/H | half by local day-hour"
    day = case["p09"]["periods"]["day"]
    yield "p09 full day I/H cm "+join(cm(day[m]["cm"], detail) for m in MODELS)
    if detail:
        yield "Following each amount | half, prior vintage delta, mean snow C and m/s, near/cold cm, Crocus/CLM median ratio"
    else:
        yield "p16 d = prior vintage change, T/U = snow C and m/s, R = Crocus/CLM ratios"
    for key in CHECKS:
        pair = case[key]["periods"]["left"]
        cells = []
        for m in MODELS:
            r = pair[m]
            if r["cm"] is None:
                cells.append("partial" if case[key]["status"][m] == "ok" else case[key]["status"][m])
                continue
            half = local(r["half"]*U)[8:13] if r["half"] else "-"
            cell = f"{cm(r['cm'], detail)} @{half}"
            if detail or key == "p16":
                w = r["weather"]
                delta = (r["vintage"] or {}).get("delta")
                near, cold = (sum(divided(w, keys, "cm")) for keys in (AIR[3:5], AIR[:2]))
                cell += (f" d{cm(delta, detail)} T{fmt(w['air']['mean'])} U{fmt(w['wind']['mean'])} "
                         f"near/cold {cm(near, detail)}/{cm(cold, detail)} "
                         f"R {fmt(w['crocus']['ratio']['median'])}/{fmt(w['clm']['ratio']['median'])}")
            cells.append(cell)
        if detail or key in ("72h", "48h", "36h", "p09", "p16", "p22", "03", "06", "08"):
            yield f"{key:4} "+" | ".join(cells)+f" | {pair['pair']['agreement']}"
    if a["signature"]:
        yield (f"Earlier same paired T/wind/amount bands {len(a['matches'])}/{a['prior']} | "
               +(" ".join(map(str, a["matches"][-3:])) or "none"))
    else:
        yield "No comparable signature (need paired p16 snow with complete weather)."
    yield "Lodge and Summit differ. Clear/read times unknown. Overnight and 24h are separate."


def render(result, detail=False, synthetic=True):
    scope = "SYNTHETIC" if synthetic else "PRIVATE"
    lines = [f"WW11D | {scope} | Nelson local through {result['through']} | forecast behaviour only",
             f"{result['days']} closed openings {result['first']} to {result['last']} | - unavailable"]
    for m, inv in result["inventory"].items():
        lines.append(f"{m.upper()} captures {inv['captures']} reused {inv['reused']} gaps {inv['gaps']} "
                     f"clock reversals {inv['clock']} cells {inv['cells']} idle h {fmt(inv['idle_h'])} | "
                     f"{(inv['first'] or '-')[:16]} to {(inv['last'] or '-')[:16]}")
    for section in (environment, evolution, levels, investigation):
        lines.extend(section(result, detail))
    for m in MODELS:
        counts = result["weather"]["lodge"][m]["opportunities"]
        ranked = sorted(counts, key=counts.get, reverse=True)
        lines.append(f"{label(m)} January sampling opportunities by snow dates | "
                     +"  ".join(f"{k} {counts[k]}" for k in ranked))
    lines.extend(["January | audit changed guidance and near-zero hours. Pair clear/read logs with fresh cores.",
                  "Test cold calm vs windy layers, then phase with independent water and observed type.",
                  "Small dependent samples. Shared nominal 7:1. No measured skill, safety or site correction.",
                  "Adapted forecasts | https://open-meteo.com/en/licence | ECMWF / ECCC"])
    text = "\n".join(lines)
    # Never overflow the inherited cap or silently cut off a detail report.
    if detail and len(text.encode("ascii")) >= 16384:
        return render(result, False, synthetic).replace(
            "forecast behaviour only", "detail exceeds cap, summary only | forecast behaviour only")
    return text


def run(series, through, detail=False):
    """Called only inside the independently verified detached-data envelope."""
    return render(study(series, through), detail, synthetic=False)
