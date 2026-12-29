"""One bounded manual replay. No disk cache. See evidence.md before any request."""
import json
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from urllib.parse import urlencode
from urllib.request import urlopen

MODELS = ('ecmwf_ifs', 'gem_hrdps_continental')
FIELDS = 'snowfall,snowfall_water_equivalent,precipitation,temperature_2m'


def fetch(url, **params):
    uri = url + '?' + urlencode(params, safe=',:')
    print(datetime.now(timezone.utc).isoformat(), uri, flush=True)
    with urlopen(uri, timeout=30) as response:
        body = response.read(250001)
        if len(body) > 250000:
            raise ValueError('size cap')
        print(response.status, len(body))
        return json.loads(body)


def previous(model):
    return fetch('https://previous-runs-api.open-meteo.com/v1/forecast',
                 latitude=49.51233, longitude=-117.39881, elevation=760, models=model,
                 start_date='2026-01-31', end_date='2026-03-02', timezone='GMT',
                 hourly='snowfall_previous_day1')


def single(model, nearest=False):
    return fetch('https://single-runs-api.open-meteo.com/v1/forecast',
                 latitude='49.443,49.443,49.41778', longitude='-117.146,-117.146,-117.16111',
                 elevation='1630,1950,1950', models=model, run='2026-12-08T00:00',
                 forecast_hours=49, timezone='GMT', hourly=FIELDS, **({'cell_selection': 'nearest'} if nearest else {}))


def summarize(points):
    from analysis.snowfall_attribution import point_series
    if len(points) != 3:
        raise ValueError('three points expected')
    for i, p in enumerate(points):
        if p['elevation'] != (1630, 1950, 1950)[i] or p.get('location_id', 0) != i:
            raise ValueError('point order')
        series = point_series(p)
        if list(series) != [datetime(2026, 12, 8) + timedelta(hours=j) for j in range(49)]:
            raise ValueError('run axis')
        print(p['latitude'], p['longitude'], p['elevation'])
        for first, last in [(1, 48), (6, 47), (17, 40), (24, 40)]:
            rows = list(series.values())[first:last+1]
            snow, water, precip, temp = [[r[k] for r in rows] for k in FIELDS.split(',')]
            print(first, last, *(round(v, 5) for v in (
                sum(snow), sum(water), sum(precip), min(temp), max(temp),
                max(abs(s-.7*w) for s, w in zip(snow, water)))))


def amounts(p, elevation=760):
    key = 'snowfall_previous_day1'
    times = p['hourly']['time']
    expected = [(datetime(2026, 1, 31) + timedelta(hours=i)).isoformat(timespec='minutes')
                for i in range(31 * 24)]
    values = p['hourly'][key]
    if (p['utc_offset_seconds'] or times != expected or p['hourly_units'][key] != 'cm'
            or len(values) != len(expected) or p['elevation'] != elevation):
        raise ValueError('axis, elevation or units')
    print(p['latitude'], p['longitude'], sum(v is not None for v in values))
    if any(type(v) not in (float, int) or not 0 <= v < float('inf') for v in values):
        raise ValueError('incomplete series')
    return [Decimal(str(v)) for v in values]


def totals(values, hour):
    # Daily label D. End at D+1 00:00 local standard plus hour, UTC-8.
    ends = [48 + 8 + hour + 24*d for d in range(29)]
    if ends[-1] >= len(values) or ends[0] < 24:
        raise ValueError('missing edge')
    return [sum(values[i-23:i+1]) for i in ends]


def bounds(n, predicted, observed):
    # Sharp bounds on false alarms and misses from marginals alone.
    lo, hi = max(0, predicted + observed - n), min(predicted, observed)
    return (predicted-hi, predicted-lo), (observed-hi, observed-lo)


def screen():
    a, b = [amounts(previous(m)) for m in MODELS]
    for name, values in [('IFS', a), ('HRDPS', b), ('mean', [(x+y)/2 for x,y in zip(a,b)])]:
        days = [totals(values, h) for h in (0, 6, 7, 8, 9)]
        print(name, 'period sum', [float(sum(d)) for d in days])
        for threshold, observed in [(5, 2), (10, 1), (15, 1), (20, 0)]:
            counts = [sum(x >= threshold for x in d) for d in days]
            unstable = sum(min(row) < threshold <= max(row) for row in zip(*days))
            print(threshold, counts, 'switches', unstable, 'FA/miss bounds at 08',
                  bounds(29, counts[3], observed))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('manual_public_sample', choices=['december', 'rixen'])
    if parser.parse_args().manual_public_sample == 'rixen':
        screen()
    else:
        for nearest in (False, True):
            for model in MODELS:
                summarize(single(model, nearest))
