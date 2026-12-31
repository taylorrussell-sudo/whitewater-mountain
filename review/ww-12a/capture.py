"""Run from this review directory with Playwright and system Chromium. Local files only."""
import json
import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
CHECK = (HERE/'audit.js').read_text()
SIZES = [(1920,1080), (1440,900), (1366,768), (1024,768), (768,1024),
         (430,932), (390,844), (375,812), (320,640)]
STATES = 'light powder split extended thaw stale expired blocked empty missing partial long gap remaining final'.split()
SHOTS = {
    (1920,'dark','light'):'dark', (390,'dark','light'):'phone-dark',
    (390,'light','light'):'phone-light', (430,'light','light'):'phone-430',
    (430,'dark','powder'):'phone-powder', (320,'dark','light'):'narrow',
    (320,'light','final'):'narrow-final', (768,'light','light'):'tablet',
    (1440,'dark','thaw'):'desktop',
    **{(1920,'light',k):k for k in STATES}
}


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass


def shot(page, name, full=False):
    page.mouse.move(1,1)
    page.screenshot(path=HERE/'screens'/(name+'.jpg'), quality=94, full_page=full, animations='disabled')


def exercise(page, origin, width):
    page.goto(origin+'?case=thaw')
    for selector in ('opening','range'):
        page.locator(f'[data-hour={selector}]').click()
        yield selector, page.evaluate(CHECK)
        if width==1920:
            shot(page,selector)
    slider = page.locator('#slider')
    slider.press('End')
    assert 'Mon 16:00' in slider.get_attribute('aria-valuetext')
    slider.press('Home')
    assert 'Sat 16:00' in slider.get_attribute('aria-valuetext')
    page.locator('[data-hour=now]').click()
    assert slider.is_hidden()
    page.locator('#location').select_option(index=1)
    assert 'summit.webp' in page.locator('#frame img').get_attribute('src')
    page.locator('#frame').click()
    page.locator('[data-slide="1"]').click()
    assert 'Raven' in page.locator('#dialogTitle').inner_text()
    page.keyboard.press('Escape')
    assert page.locator('dialog').is_hidden()
    page.locator('#theme').click()
    assert page.locator('html').get_attribute('data-theme')=='dark'
    for selector in ['#week .day', '#expert button', '#webcam .link', '#mountain .link', '#received button', '#forecast button']:
        page.locator(selector).first.click()
        assert page.locator('dialog').evaluate('e=>e.open && e.scrollWidth<=e.clientWidth')
        page.locator('#close').click()


def capture(browser,origin):
    failures = []
    checks = []
    forbidden = []
    errors = []
    def guard(route):
        if route.request.url.startswith(origin):
            route.continue_()
        else:
            forbidden.append(route.request.url)
            route.abort()

    def record(metrics,mode):
        row = dict(width=w,height=h,theme=theme,case=mode,**metrics)
        checks.append(row)
        if row['issues']:
            failures.append([w,theme,mode,row['issues']])

    for w,h in SIZES:
        page = browser.new_page(viewport={'width':w,'height':h}, is_mobile=w<500, has_touch=True,
                                reduced_motion='reduce', color_scheme='light', service_workers='block')
        page.set_default_timeout(4000)
        page.route('**/*',guard)
        page.on('pageerror',lambda exc:errors.append(str(exc)))
        for theme in ['light','dark']:
            for case in STATES:
                url = f'{origin}?case={case}&theme={theme}'
                page.goto(url)
                record(page.evaluate(CHECK),case)
                if case in ['expired','blocked','missing','empty']:
                    assert not page.locator('#copy').count()
                    assert 'Issued' not in page.locator('#expert').inner_text()
                if case=='long':
                    assert 'Sunday night' in page.locator('#copy').inner_text()
                if case=='stale':
                    assert page.locator('#stations .warn').count()==2
                if case=='gap':
                    assert 'Missing hours' in page.locator('#forecast').inner_text()
                if case=='final':
                    assert 'Previous report' in page.locator('#received').inner_text()
                    assert 'best' not in page.locator('.day').first.get_attribute('class')
                name = SHOTS.get((w,theme,case))
                if name:
                    if w!=1920:
                        shot(page,name+'-viewport')
                        page.goto(url+'&sheet')
                    shot(page,name,w!=1920)
        theme='light'
        for mode,metrics in exercise(page,origin,w):
            record(metrics,mode)
        page.close()
        print(w, 'complete', len(failures), 'failures', flush=True)
    report = dict(browser=browser.version, pageErrors=errors, externalAttempts=forbidden, runs=checks)
    if failures or errors or forbidden:
        print(failures[:12],errors[:3],forbidden[:3])
        raise AssertionError('Check layout or browser issues')
    (HERE/'measurements.json').write_text(json.dumps(report,indent=1)+'\n')


if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(HERE))) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever,daemon=True).start()
        try:
            browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'))
            capture(browser,f'http://127.0.0.1:{server.server_port}/')
            browser.close()
        finally:
            server.shutdown()
