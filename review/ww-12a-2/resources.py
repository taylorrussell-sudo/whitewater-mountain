"""Offline Linux comparison. No camera, host app or third-party connections."""
import json
import os
import runpy
import subprocess
import tracemalloc
from datetime import datetime
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
BASE = '8372fae4fe0b5f3dc18926e482027d709ab70fa0'
cap = runpy.run_path(str(HERE/'capture.py'))
preview = cap['preview']
from mountain_service import backcountry
from mountain_service.store import iso


def sample(browser, session):
    session.send('HeapProfiler.collectGarbage')
    processes = browser.new_browser_cdp_session()
    pids = [p['id'] for p in processes.send('SystemInfo.getProcessInfo')['processInfo']
            if p['type'] == 'renderer']
    processes.detach()
    assert pids
    rss = sum(int(line.split()[1]) for pid in pids
              for line in Path(f'/proc/{pid}/status').read_text().splitlines()
              if line.startswith('VmRSS:'))
    return dict(renderer_count=len(pids), renderer_rss_KiB=rss,
                js_used_bytes=session.send('Runtime.getHeapUsage')['usedSize'],
                **session.send('Memory.getDOMCounters'))


def measure(pw, candidate, weather, edition):
    def read(path):
        if candidate:
            return (HERE.parents[1]/path).read_text()
        return subprocess.check_output(['git','-C',HERE,'show',BASE+':'+path],text=True)
    html = read('index.html').replace('<body>', '<body data-live>', 1).replace(
        '</body>', '<script src="/dashboard.js"></script></body>', 1)
    js = read('mountain_service/dashboard.js')
    browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH','/usr/bin/chromium'))
    page = browser.new_page(viewport=dict(width=1920,height=1080))
    page.set_default_timeout(5000)
    session = page.context.new_cdp_session(page)
    prefix = 'http://fixture.test'
    calls = []
    def respond(route):
        url = route.request.url
        calls.append(url)
        if url == prefix+'/':
            route.fulfill(body=html,content_type='text/html')
        elif url == prefix+'/dashboard.js':
            route.fulfill(body=js,content_type='text/javascript')
        elif url == prefix+'/v1/weather':
            route.fulfill(json=dict(weather, automatic_bulletin=True) if candidate else weather)
        elif url == prefix+'/v1/refresh':
            route.fulfill(json=dict(state='idle',retry_in=0,outcomes={}))
        elif url == prefix+'/v1/backcountry/bulletin':
            route.fulfill(json=edition)
        else:
            route.abort()
    page.route('**/*',respond)
    page.goto(prefix)
    result = dict(asset_bytes=len(html.encode())+len(js.encode()))
    for i in range(6):
        if i:
            page.evaluate("""() => ['leave','enter'].forEach(k=>
                document.dispatchEvent(new Event('mountain-view-'+k)))""")
        page.wait_for_function("document.querySelector('#reported-snow')?.textContent.includes('3 cm')")
        if candidate:
            page.wait_for_function("document.querySelector('#regional-copy')?.textContent.includes('Synthetic')")
        page.wait_for_timeout(250)
        if i in (0,5):
            result['cold' if not i else 'after_5_returns'] = sample(browser,session)
    browser.close()
    assert all(url.startswith(prefix+'/') for url in calls)
    result['local_bulletin_reads'] = calls.count(prefix+'/v1/backcountry/bulletin')
    return result


if __name__ == '__main__':
    with sync_playwright() as pw, preview['wall_preview']('fresh',0,0,whitewater_webcams=False) as hosts:
        base = pw.request.new_context().get(preview['loopback_origin'](hosts[0])+'/v1/weather').json()
        weather = cap['weather'](base,'light')
        weather['camera'] = None
        now = datetime.fromisoformat(weather['as_of']).timestamp()
        product = cap['bulletin_fixture'](now)
        product['report']['summaries'][1]['content'] = 'Saturday\nSynthetic discussion.'
        raw = json.dumps(product).encode()
        payload = raw.ljust(100_000)
        tracemalloc.start()
        feeds = backcountry.Backcountry(lambda:now,bulletins=True,automatic=True,
                                       fetch=lambda *args:(payload,None))
        feeds.bulletin._check(now)
        edition = feeds.status('bulletin')
        assert edition['status'] == 'available'
        retained,peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        result = dict(feed_allocation_bytes=dict(retained=retained,peak=peak),
                      baseline=measure(pw,False,weather,edition),
                      candidate=measure(pw,True,weather,edition))
        print(json.dumps(result,indent=2))
