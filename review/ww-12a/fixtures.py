"""Generate a compact, disconnected snapshot for the proposed view and matching baseline."""
import json
import runpy
import subprocess
from datetime import datetime
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

HERE = Path(__file__).resolve().parent
old = runpy.run_path(str(HERE.parent / 'v0.7.0/capture.py'))
preview = old['preview']
from mountain_service.store import iso

H = 3600
CASES = ['light', 'powder', 'split', 'extended', 'thaw', 'stale', 'final', 'gap', 'remaining']


def weather(base, name):
    kind = {'thaw': 'inversion', 'remaining': 'overnight'}.get(name, name)
    result = old['fixture'](base, kind)
    s = result['sources']
    # Rebase hourly series and timestamps on 16:00 local, except for late checks.
    delta = 0 if name in ('final', 'remaining') else 7 * H
    now = datetime.fromisoformat(result['as_of']).timestamp() + delta
    result['as_of'] = iso(now)
    for item in s.values():
        item.update(checked_at=iso(now-300), last_success_at=iso(now-300),
                    snapshot_retrieved_at=iso(now-300))
    report = s['whitewater']['data']
    report['report_updated_at'] = iso(now - (23 * H if name == 'final' else 31 * H if name == 'gap' else 2700))
    report['values'].update(overnight=19 if name == 'powder' else 3, base_depth=184)
    report['values']['24h'] = 28 if name == 'powder' else 6
    if name == 'gap':
        s['whitewater']['status'] = 'stale'
    stations = s['whitewater_weather']['data']['stations']
    points = [s['nelson_cs']['data'], stations['lodge'], stations['summit']]
    for i, point in enumerate(points):
        minutes = ([5, 172, 185] if name == 'stale' else [5, 10, 15])[i]
        point.update(valid_at=iso(now-60*minutes),
                     temperature_c=([-4, 0.5, -2] if name == 'thaw' else [-2, -6, -9])[i])
    result['measured_inversion'] = None if name == 'stale' else dict(nelson=points[0], lodge=points[1])
    totals = {
        'powder': [[24, 31, 7, 3, 0, 11, 4], [28, 35]],
        'split': [[4, 3, 1, 0, 5, 0.6, 2], [21, 5]],
        'extended': [[1, 4, 7, 2, 22, 9, 0], [2, 3]],
        'remaining': [[7, 3, 0, 4, 0, 0.4, 1], [8, 2]],
        'final': [[0.6, 3, 1, 2, 0, 4, 1], [1, 4]],
    }.get(name, [[2, 8, 4, 0.4, 0, 5, 1], [3, 10]])
    for model, values in zip(('ifs','hrdps'), totals):
        for site, location in s[model]['data']['points'].items():
            times = location['times'] = [t+delta for t in location['times']]
            series = location['values']
            bins = []
            for i, at in enumerate(times):
                day, slot = divmod((at-old['START']) // H - 1, 24)
                # Put each day's amount into its last hours in exact tenths.
                count = 1 if name == 'final' else 10
                amount = values[day] / count if 0 <= day < len(values) and slot >= 24-count else 0
                gap = name == 'gap' and i == 4
                bins.append(None if gap or model == 'hrdps' and i >= 43 else round(amount, 2))
            # Vary the daily temperature envelope. Preserve the two-site contrasts.
            offsets = [0, -2, -3, -1, 0, 1, -2, 0]
            series['temperature_2m'] = [
                round(t + offsets[max(0, (at-old['START']-1)//(24*H))] +
                      (6 if name == 'thaw' else 0), 1)
                for at, t in zip(times, series['temperature_2m'])]
            series['snowfall'] = bins
    profile = s['freezing_profile']['data']
    profile['times'] = [t+delta for t in profile['times']]
    if name == 'gap':
        profile['hourly_coverage'][0] = dict(state='unavailable', intervals=[])
    return result


def baseline(browser, origins, source, width, height, theme, name):
    wall = width == 1920
    page = browser.new_page(viewport=dict(width=width,height=height), has_touch=True,
                            is_mobile=width < 500, reduced_motion='reduce')
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    preview['allow_only_preview_traffic'](page, *origins)
    page.clock.set_fixed_time(datetime.fromisoformat(source['as_of']))
    page.route('**/v1/weather', lambda route: route.fulfill(json=source))
    page.goto(origins[int(wall)])
    f = page.frame_locator('iframe') if wall else page
    f.locator('#theme').select_option(theme)
    expect(f.locator('#overview-week button')).to_have_count(7)
    f.locator('#camchips [data-cam="0"]').click()
    expect(f.locator('#camhero img')).to_be_visible()
    f.locator('#dashboard-scroll').evaluate('e=>{e.scrollTop=0;window.scrollTo(0,0)}')
    page.mouse.move(1,1)
    page.wait_for_timeout(420)
    assert not errors, errors
    expected = f.locator('#overview-week .best').get_attribute('aria-label')
    assert 'Mon, Jan 18' in expected and 'IFS 8 cm' in expected and 'HRDPS 10 cm' in expected, expected
    assert '2–3' in f.locator('#forecast-snow').inner_text()
    assert '14' in f.locator('#storm').inner_text()
    print(name, 'effective camera width', f.locator('#camhero img').evaluate(
        'img => Math.min(img.clientWidth,img.clientHeight*img.naturalWidth/img.naturalHeight)'))
    page.screenshot(path=HERE/'screens'/f'current-{name}.jpg', full_page=not wall, quality=94)
    print(name, f.locator('#forecast-snow').inner_text(), f.locator('#storm').inner_text())
    page.close()


if __name__ == '__main__':
    import os
    with sync_playwright() as pw, preview['wall_preview']('fresh',0,0,whitewater_webcams=True) as hosts:
        origins = [preview['loopback_origin'](h) for h in hosts]
        base = pw.request.new_context().get(origins[0]+'/v1/weather').json()
        cases = {name:weather(base,name) for name in CASES}
        projected = json.loads(subprocess.check_output(['node', HERE/'project.cjs'],input=json.dumps(cases).encode()))
        (HERE/'fixtures.js').write_text('// Synthetic snapshots generated by fixtures.py\nconst snapshots = {\n' +
            ',\n'.join(f'  {key}: '+json.dumps(value,ensure_ascii=False) for key,value in projected.items())+'\n};\n')
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'))
        for width, height, theme, label in [(1920,1080,'light','wall'), (390,844,'dark','phone')]:
            baseline(browser,origins,cases['light'],width,height,theme,label)
        browser.close()
