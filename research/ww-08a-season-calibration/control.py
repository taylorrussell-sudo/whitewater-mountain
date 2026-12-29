"""Exploratory follow-up to the Rixen screen. Two manual public calls."""
from sample import MODELS, amounts, fetch, totals


def compare(model, lat, lon):
    keys = ['snowfall_previous_day1', 'precipitation_previous_day1', 'temperature_2m_previous_day1']
    site, grid = fetch('https://previous-runs-api.open-meteo.com/v1/forecast',
                       latitude=f'{lat},{lat}', longitude=f'{lon},{lon}',
                       elevation='760,nan', cell_selection='nearest', models=model,
                       start_date='2026-01-31', end_date='2026-03-02', timezone='GMT',
                       hourly=','.join(keys))
    for p in (site, grid):
        print('elevation', p['elevation'])
        if abs(p['latitude'] - lat) > .00001 or abs(p['longitude'] - lon) > .00001:
            raise ValueError('cell changed')
        snow = amounts(p, p['elevation'])
        print('sum and counts at 08', sum(totals(snow, 8)),
              [sum(v >= t for v in totals(snow, 8)) for t in (5, 10, 15)])
        print('max rolling', max(sum(snow[j-24:j]) for j in range(24, len(snow)+1)))
    for p in (site, grid):
        for key, unit in zip(keys[1:], ('mm', '°C')):
            if p['hourly_units'][key] != unit or len(p['hourly'][key]) != 744:
                raise ValueError('support')
        print('finite counts', [sum(v is not None for v in p['hourly'][k]) for k in keys])
        print('water 00', round(sum(p['hourly'][keys[1]][33:729]), 2))
    if site['elevation'] != 760 or site['hourly'][keys[1]] != grid['hourly'][keys[1]]:
        raise ValueError('uncontrolled comparison')
    pairs = list(zip(site['hourly'][keys[0]], grid['hourly'][keys[0]], site['hourly'][keys[2]]))
    print('decreases, increases, removed with nonnegative T',
          sum(a < b for a,b,t in pairs), sum(a > b for a,b,t in pairs),
          sum(a == 0 < b and t >= 0 for a,b,t in pairs))


if __name__ == '__main__':
    compare(MODELS[0], 49.525482, -117.46553)
    compare(MODELS[1], 49.495014, -117.41443)
