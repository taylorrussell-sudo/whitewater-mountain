"""Invented weather, board editions and independent wet intervals only."""
from datetime import date, timedelta

from ..snowstudy.demo import event
from ..snowstudy.ledger import HOUR
from ..snowstudy.match import MODELS
from .forecast import opening

SITE = "Practice base"
HIGH = "Practice ridge"
FIRST = date(2027, 1, 2)
# First wet bin: T, speed, bulb, S, P, end-board cm
SCENARIOS = {
    "cold dry powder": (-14, 1, -15, 12, 12, 18),
    "warm dense": (1, 4, 0, 11, 11, 6),
    "high winds": (-6, 25, -7, 12, 12, 7),
    "near freezing": (0, 2, -0.5, 4, 9, 3),
    "rain to snow": (3, 1, 2, 0, 6, 6),
    "dry": (0, 1, -1, 0, 0, 0),
    "missing solid": (-5, 4, -6, 8, 8, 9),
    "missing wind": (-5, None, -6, 8, 8, 8),
    "missing bulb": (-5, 4, None, 8, 8, 7),
    "partial horizon": (-5, 4, -6, 8, 8, 10),
    "unverified reset": (-5, 4, -6, 8, 8, 16),
    "cross elevation": (-5, 4, -6, 8, 8, 12),
}


def fixture(names):
    sites = {SITE: dict(point=[49, -117, 1600], instrument="A"),
             HIGH: dict(point=[49.01, -117, 1900], instrument="B")}
    for spec in sites.values():
        spec.update(source="invented", method="manual clear board",
                    permission="Synthetic only", qualified=True)
    book = dict(format="board-1", scope="synthetic", sites=sites, events=[])
    spec = {k: sites[SITE][k] for k in ("point", "instrument", "method")}
    for i, m in enumerate(MODELS):
        spec[m] = dict(version="practice land 1", cell=[49, -117.01-i*.01, 1600],
                       source="simulator")
    plan = dict(format="forecast-1", edition="ww11b1-1", scope="synthetic",
                sites={SITE: spec}, forecasts=[])
    targets = [opening(FIRST+timedelta(days=i)) for i in range(len(names))]
    weather = {"source": "invented observed periods", "continuous": True, "wet": [],
               "from": (targets[0]["start"]-72*HOUR).isoformat(),
               "to": (targets[-1]["end"]+72*HOUR).isoformat()}
    plan["through"] = book["as_of"] = weather["to"]
    for name, target in zip(names, targets):
        t, u, tw, s, p, y = SCENARIOS[name]
        at, start, end = (target[k] for k in ("at", "start", "end"))
        board = HIGH if name == "cross elevation" else SITE
        event(book, start, "unknown" if name == "unverified reset" else "clear",
              board, direct=True, exact_clock=True)
        event(book, end, "depth" if y else "zero", board, direct=True, exact_clock=True,
              uncertainty_cm=.5, **(dict(low=y, high=y) if y else {}))
        if name != "dry":
            weather["wet"].append([(start+HOUR).isoformat(), (start+3*HOUR).isoformat()])
        for j, m in enumerate(MODELS):
            rows = []
            for i in range(1, 18):
                solid, total = (s, p) if i == 2 else (0, 0)
                if solid:
                    solid, total = solid-j, total-j
                row = dict(end=(start+i*HOUR).isoformat(), air_c=t, bulb_c=tw, wind_ms=u,
                           snow_cm=solid*7/10, total_mm=total, solid_mm=solid, rain_mm=total-solid)
                if name == "missing solid":
                    row["solid_mm"] = None
                if name == "rain to snow" and i == 3:
                    row.update(air_c=-3, bulb_c=-4, solid_mm=6-j, total_mm=6-j, snow_cm=(6-j)*7/10)
                rows.append(row)
            if name == "partial horizon":
                rows.pop()
            plan["forecasts"].append(dict(
                spec[m], site=SITE, point=spec["point"], model=m, product="capture",
                id=len(plan["forecasts"])+1, rights="synthetic", init=None, published=None,
                retrieved=(at-HOUR).isoformat(), ingested=at.isoformat(), hours=rows,
                water_kind="independent_solid", water_source="snowfall_water_equivalent"))
    return plan, book, targets, weather


def january():
    names = []
    for name in list(SCENARIOS)[:5]:
        names.extend([name, "dry"])
    plan, book, targets, weather = fixture(names)
    return dict(plan=plan, book=book, site=SITE, first=FIRST.isoformat(),
                last=(FIRST+timedelta(days=len(targets)-1)).isoformat(), weather=weather)
