"""Deterministic public simulation. No user-supplied files, network or clocks."""
from datetime import datetime, timezone
from hashlib import sha256
from types import SimpleNamespace
import json

from mountain_service.sources import FORECAST_FIELDS, POINTS, IFS, HRDPS
from ..snowstudy.replay import H, U, MODELS


def forecast(model, start, run):
    times = [start+i*H for i in range(model.hours)]
    rows = []
    short = model is HRDPS
    for site, point in POINTS.items():
        values = {field: [] for field in FORECAST_FIELDS}
        for i, t in enumerate(times):
            h = t//H
            air = ((h//7 + run//3 + short*2) % 19) - 15 + 5*(site == "nelson")
            k = (0, 5, 12, 23, 39)[(h//4+run) % 5]
            peak = (h + run % 4 + short*3) % 49
            d = round(max(0, 9-abs(peak-15))*(1+(run+short*3) % 12)/17, 2) if air <= 2 else 0
            tail = short and i >= (34 if run % 5 == 0 else 42)
            values["snowfall"].append(None if tail else d)
            values["temperature_2m"].append(None if tail or h % 79 == 0 else air)
            values["wind_speed_10m"].append(None if tail or h % 53 == 0 else k)
        rows.append(dict(**point, utc_offset_seconds=0,
                         hourly_units=dict(time="unixtime", **FORECAST_FIELDS),
                         hourly=dict(time=times, **values)))
    return model.normalize(rows, datetime.fromtimestamp(start, timezone.utc))


def fixture(days=28):
    end = 1798646400  # invented series ending Dec 30 at 16Z
    series = {m: SimpleNamespace(rows=[], gaps=0, order=lambda: None) for m in MODELS}
    for j in range(days*8):
        start = end-(days*8-j)*3*H
        for index, model in enumerate((IFS, HRDPS)):
            payload = forecast(model, start, j//2)
            r = (start+135+index)*U
            digest = sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
            series[model.key].rows.append(SimpleNamespace(
                i=2*j+index+1, points=payload["points"], digest=digest, r=r, w=r+U))
    return series, end*U
