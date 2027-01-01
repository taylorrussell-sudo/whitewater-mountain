"""Check the live renderer with the approved synthetic WW-12A inputs and a fixed dock."""
import json
import os
import re
import runpy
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


from mountain_service.backcountry import bulletin_view
from mountain_service.tests.test_backcountry import bulletin_fixture


def render(browser, origins, base, case, wall):
    source = weather(base,case)
    source['automatic_bulletin'] = True
    now = datetime.fromisoformat(source['as_of']).timestamp()
    issue = old['START']+6*H
    report = bulletin_fixture(issue+H)
    report['report']['title']='Ymir area'
    report['report']['summaries'][1]['content'] = """Saturday Night
Cloudy, 1–3 cm of snow. Southwest ridge wind 30 km/h. Treeline temperature near −6°C.
Sunday
Mostly cloudy with 0 to 1 cm of snow.
Monday
Additional forecast discussion."""
    reply = dict(status='available',as_of=iso(now),checking=False,next_check_at=iso(now+7200),
                 cache_until=iso(now+7230),data=bulletin_view(report))
    sizes = [(1920,1080)] if wall else [(1440,900),(1024,768),(768,1024),(430,932),(390,844),(320,640)]
    page=browser.new_page(viewport=dict(width=sizes[0][0],height=sizes[0][1]),has_touch=True,
                          reduced_motion='reduce')
    page.set_default_timeout(5000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    preview['allow_only_preview_traffic'](page,*origins)
    page.clock.set_fixed_time(datetime.fromisoformat(source['as_of']))
    page.route('**/v1/weather',lambda route:route.fulfill(json=source))
    page.route('**/v1/backcountry/bulletin',lambda route:route.fulfill(json=reply))
    page.goto(origins[int(wall)])
    f=page.frame_locator('iframe') if wall else page
    f.locator('#camera-select').select_option('0')
    expect(f.locator('#camhero img')).to_be_visible()
    expect(f.locator('#regional-copy')).to_contain_text('Cloudy')
    assert f.locator('#regional-copy').text_content() == reply['data']['weather']
    if case=='light':
        expect(f.locator('#forecast-snow dd')).to_have_text('2–3 cm')
        expect(f.locator('#storm strong')).to_have_text('14 cm')
        expect(f.locator('#overview-week .best')).to_have_accessible_name(
            re.compile('Mon, Jan 18.*IFS 8 cm.*HRDPS 10 cm'))
    if case=='final':
        expect(f.locator('#forecast-snow dd')).to_have_text('Up to 1 cm')
        expect(f.locator('#regional-title')).to_contain_text('Sunday section')
    f.locator('footer span').first.evaluate("e=>e.textContent='Independent household dashboard · Synthetic data and imagery'")
    for width, height in sizes:
        page.set_viewport_size(dict(width=width,height=height))
        for theme in ['light','dark']:
            f.locator('#theme').select_option(theme)
            f.locator('#dashboard-scroll').evaluate('e=>{e.scrollTop=0;window.scrollTo(0,0)}')
            page.mouse.move(1,1)
            page.wait_for_timeout(65)
            name=f'{width}-{theme}-{case}'
            stats=f.locator('#overview').evaluate((HERE/'audit.js').read_text())
            metrics[name]=stats
            if stats['issues']:
                print(name,stats['issues'])
            if case=='light' and width in (1920,390,320,430,1440) or (
                    wall and theme=='dark' and case in ('final','powder','gap','split','stale','remaining')):
                page.screenshot(path=HERE/'screens'/f'{name}.jpg',full_page=not wall,quality=93)
    if wall and case=='light':
        f.locator('#air-controls [data-air=timeline]').click()
        f.locator('#overview-hour').press('End')
        expect(f.locator('#overview-hour')).to_have_value('48')
        assert f.locator('#dashboard-scroll').evaluate('e=>e.scrollHeight<=e.clientHeight')
        # The intercepted still is the only media used. Check five explicit
        # destinations via the existing embedded fallback without navigating.
        for i, key in enumerate(['lodge','summit','raven','glory','weatherstick']):
            f.locator('#camera-select').select_option(str(i))
            lapse = f.locator('#camlink [data-lapse]')
            lapse.press('Enter')
            expect(f.locator('#external-link-address')).to_have_value(
                f'https://webcams.skiwhitewater.com/webcams/time-lapse/{key}.gif')
            page.keyboard.press('Escape')
            expect(lapse).to_be_focused()
        f.locator('#camera-select').select_option('5')
        expect(f.locator('#camlink [data-lapse]')).to_have_count(0)
    assert not errors,errors
    page.close()


if __name__=='__main__':
    metrics={}
    with sync_playwright() as pw, preview['wall_preview']('fresh',0,0,whitewater_webcams=True) as hosts:
        origins = [preview['loopback_origin'](h) for h in hosts]
        base = pw.request.new_context().get(origins[0]+'/v1/weather').json()
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'))
        for case in CASES:
            for wall in (True,False):
                render(browser,origins,base,case,wall)
        browser.close()
    (HERE/'measurements.json').write_text(json.dumps(metrics,indent=2)+'\n')
    assert not any(m['issues'] for m in metrics.values())
    print(len(metrics),'checks passed')
