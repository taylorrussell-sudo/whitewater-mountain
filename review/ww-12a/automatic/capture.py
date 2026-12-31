"""Offline browser replay, including three real JS clients of one injected feed."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from unittest.mock import patch
import json
import os

from playwright.sync_api import sync_playwright, expect

from examples import day, corrected
from lifecycle import HERE, H, START, Lab, bc, edition, FetchError

AUDIT = (HERE.parent/'audit.js').read_text()
SIZES = [(1920,1080),(1440,900),(1024,768),(768,1024),(430,932),(390,844),(320,640)]
SCENES = 'day night ordinary future rain corrected updated unclear expiry checking failed blocked'.split()
SHOTS = {
    (1920,'light','day'):'day', (1920,'dark','night'):'night',
    (1920,'light','ordinary'):'weekday', (1920,'dark','rain'):'transition',
    (1920,'light','future'):'next', (1920,'light','unclear'):'ambiguous',
    (1920,'light','corrected'):'correction', (1920,'light','expiry'):'expired',
    (1920,'dark','failed'):'unavailable', (390,'dark','day'):'phone',
    (430,'light','corrected'):'phone-correction', (320,'dark','night'):'narrow',
    (390,'light','updated'):'phone-update'
}
ANCHORS = dict(day=2,night=1,rain=1,future=1,ordinary=1,corrected=2,updated=0,unclear=0)
UNCHANGED = """()=>['received','forecast','week','mountain','webcam'].map(
  id=>document.getElementById(id).innerHTML)"""
MEASURE = """()=>{
  const box=document.getElementById('copy');
  const index=+box.dataset.anchor;
  const node=box.children[index], r=document.createRange();
  r.selectNodeContents(node);
  const outer=box.getBoundingClientRect();
  return {index, top:node.getBoundingClientRect().top-outer.top,
    fits:r.getBoundingClientRect().bottom<=outer.bottom+1, font:parseFloat(getComputedStyle(box).fontSize),
    intact:box.textContent===examples[params.get('auto')].data.weather};
}"""


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass


def freeze(page):
    page.clock.install(time='2027-01-17T15:00:00Z')
    page.clock.pause_at('2027-01-17T15:01:00Z')


def shot(page,name):
    page.screenshot(path=HERE/'screens'/(name+'.jpg'),quality=94,animations='disabled')


def grid(browser, origin, new):
    rows=[]
    for w,h in SIZES:
        page=new(w,h)
        freeze(page)
        for theme in ('light','dark'):
            baseline={}
            for scene in ('light','thaw','remaining','final'):
                page.goto(f'{origin}?case={scene}&theme={theme}')
                baseline[scene]=page.evaluate(UNCHANGED)
            for mode in SCENES:
                page.goto(f'{origin}?auto={mode}&theme={theme}')
                page.clock.run_for(710)
                scene=page.evaluate('automatic.scene')
                assert page.evaluate(UNCHANGED)==baseline[scene]
                name=SHOTS.get((w,theme,mode))
                anchor=None
                if mode=='expiry':
                    page.locator('#expert button').evaluate('b=>b.click()')
                    assert page.locator('#content p').nth(1).text_content()==day
                    page.clock.run_for(3300)
                    assert page.locator('#copy').count()==0 and 'expired' in page.locator('#content').inner_text()
                    assert 'Treeline' not in page.locator('#content').inner_text()
                    page.evaluate("dialog.close(); $('view').scrollTop=0")
                elif mode in ANCHORS:
                    anchor=page.evaluate(MEASURE)
                    assert anchor['intact'] and anchor['index']==ANCHORS[mode] and abs(anchor['top'])<=1, (w,mode,anchor)
                else:
                    assert not page.locator('#copy').count()
                metrics=page.evaluate(AUDIT)
                rows.append(dict(width=w,height=h,theme=theme,case=mode,anchor=anchor,**metrics))
                if metrics['issues']:
                    print(w,theme,mode,metrics['issues'])
                if name:
                    if w<500:
                        if mode=='day':
                            shot(page,'phone-entry')
                        page.evaluate("$('expert').scrollIntoView({block:'center'})")
                    shot(page,name)
                if anchor:
                    page.locator('#expert button').evaluate('b=>b.click()')
                    assert page.evaluate("""()=>dialog.open && dialog.scrollWidth<=dialog.clientWidth &&
                      $('content').children[1].textContent===examples[params.get('auto')].data.weather""")
                    if name=='phone':
                        shot(page,'discussion')
        page.close()
    assert not any(row['issues'] for row in rows)
    return rows


def connected(origin,new):
    lab=Lab()
    lab.now=START+16*H+60
    lab.outcome=edition(text=day)
    clients=[new(*size) for size in [SIZES[0],SIZES[1],SIZES[-2]]]
    for p in clients:
        freeze(p)
        p.expose_function('reviewRead',lab.read)
        p.goto(origin+'?auto=day')
        expect(p.locator('#expert')).to_contain_text('Checking regional')
    assert lab.arrived.wait(2) and lab.local==3 and len(lab.starts)==1
    lab.finish(.45)
    lab.now+=.25
    def settle(text):
        for p in clients:
            p.clock.run_for(705)
            expect(p.locator('#copy')).to_have_text(text)
    settle(day)
    assert lab.local==6
    clients[0].evaluate('automatic.discussion()')
    lab.outcome=edition(version=2,text=corrected)
    lab.now=lab.starts[0]+2*H
    for p in clients:
        p.clock.fast_forward(7200000)
        expect(p.locator('#copy')).to_have_count(0)
    assert lab.arrived.wait(2) and len(lab.starts)==2 and lab.local==9
    lab.finish(.45)
    lab.now+=.25
    settle(corrected)
    assert clients[0].locator('#content p').nth(1).text_content()==corrected
    assert lab.local==12
    for p in clients:
        p.evaluate("window.dispatchEvent(new Event('pagehide'))")
        assert not p.locator('#copy,#content p').count()
        p.clock.fast_forward(10*H*1000)
    assert lab.local==12 and len(lab.starts)==2
    lab.now+=10*H
    lab.outcome=edition(lab.now,text='New issue.')
    for p in clients:
        p.evaluate("for (const event of ['pageshow','online','online']) dispatchEvent(new Event(event))")
        expect(p.locator('#expert')).to_contain_text('Checking regional')
    assert lab.arrived.wait(2) and len(lab.starts)==3 and lab.local==15
    lab.finish()
    settle('New issue.')
    assert lab.local==18
    # A provider cooldown outlasts the normal 2 h interval. Nothing stale may remain.
    lab.now+=2*H
    lab.outcome=FetchError('http_429','provider_wait','10800')
    for p in clients:
        p.clock.fast_forward(7200000)
        expect(p.locator('#expert')).to_contain_text('Checking regional')
    assert lab.arrived.wait(2) and len(lab.starts)==4 and lab.local==21
    lab.finish()
    for p in clients:
        p.clock.run_for(705)
        expect(p.locator('#expert')).to_contain_text('Weather unavailable')
        p.clock.fast_forward(3*H*1000-1000)
    assert lab.local==24 and len(lab.starts)==4
    lab.now+=3*H
    lab.outcome=edition(lab.now,text='Recovered.')
    for p in clients:
        p.clock.run_for(1000)
    assert lab.arrived.wait(2) and len(lab.starts)==5 and lab.local==27
    lab.finish()
    settle('Recovered.')
    assert lab.local==30
    for p in clients:
        p.close()
    return dict(local_reads=lab.local,provider_starts=len(lab.starts),clients=3)


def guards(origin,new):
    p=new(390,844)
    freeze(p)
    p.goto(origin+'?auto=day')
    p.clock.run_for(701)
    assert p.evaluate("""()=>{
      const d=examples.day.data, now=Date.parse(examples.day.as_of), lines=d.weather.split('\\n');
      const cases=[lines.slice().reverse(),[lines[0],...lines],['Only above treeline.',...lines],
        [lines[0],lines[1].replace('22:00','21:00'),lines[2]],['Saturday night — Snow','Sunday — Rain','Sunday — Dry']];
      return cases.every(a=>automatic.position({...d,weather:a.join('\\n')},now).cue==='Read in order')
        && automatic.position({...d,timezone:'UTC'},now).cue==='Read in order'
        && automatic.position(d,Date.parse('2027-01-17T13:00Z')).index===2;
    }""")
    def inject(expr):
        p.evaluate("""()=>{automatic.stop();window.reviewRead=()=>("""+expr+""");automatic.wake()}""")
    for change in ["version:0","url:'https://invalid.example/'","issued_at:'2028-01-01T00:00Z'",
                   "valid_until:'2027-01-17T15:02Z'", "weather:''"]:
        inject("{...examples.day,data:{...examples.day.data,"+change+"}}")
        assert not p.locator('#copy').count()
    inject("{...examples.day,data:{...examples.day.data,weather:'<b>literal</b>'}}")
    assert p.locator('#copy').text_content()=='<b>literal</b>' and not p.locator('#copy b').count()
    inject("new Promise(resolve=>window.late=resolve)")
    p.evaluate('automatic.stop();late(examples.day)')
    assert not p.locator('#copy').count()
    inject("new Promise(resolve=>window.late=resolve)")
    p.clock.run_for(4100)
    p.evaluate('late(examples.expiry)')
    assert not p.locator('#copy').count()
    inject("examples.corrected")
    assert p.locator('#copy').text_content()==corrected
    p.evaluate("window.reviewRead=()=>examples.day")
    p.clock.fast_forward(7200000)
    expect(p.locator('#expert')).to_contain_text('could not be verified')
    # Cross an explicit period boundary with no read, then verify a long, unclocked body.
    inject("{...examples.day,as_of:'2027-01-17T12:59:59Z',cache_until:'2027-01-17T13:30Z'}")
    assert p.locator('#copy').get_attribute('data-anchor')=='1'
    count=p.evaluate('automatic.reads()')
    p.clock.run_for(1100)
    assert p.locator('#copy').get_attribute('data-anchor')=='2' and p.evaluate('automatic.reads()')==count
    inject("{...examples.day,data:{...examples.day.data,weather:examples.unclear.data.weather.repeat(8)}}")
    assert p.evaluate("()=>{const box=$('copy');box.scrollTop=box.scrollHeight;return box.scrollTop>0 && box.textContent===examples.unclear.data.weather.repeat(8)}")
    inject("{status:'blocked'}")
    count=p.evaluate('automatic.reads()')
    p.clock.fast_forward(86400000)
    assert p.evaluate('automatic.reads()')==count
    inject("{status:'checking',checking:true}")
    count=p.evaluate('automatic.reads()')
    p.clock.run_for(30000)
    assert p.evaluate('automatic.reads()')==count+10
    expect(p.locator('#expert')).to_contain_text('Weather unavailable')
    p.close()


def main():
    violations=[]
    def guard(route):
        if route.request.url.startswith(origin):
            route.continue_()
        else:
            violations.append('external request')
            route.abort()
    def new(w,h):
        p=browser.new_page(viewport={'width':w,'height':h},has_touch=True,reduced_motion='reduce')
        p.set_default_timeout(3000)
        p.route('**/*',guard)
        p.on('pageerror',lambda e:violations.append(str(e)))
        return p
    with ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(HERE.parent))) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever,daemon=True).start()
        origin=f'http://127.0.0.1:{server.server_port}/'
        browser=pw.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'))
        with patch.object(bc,'Timer'):
            run=connected(origin,new)
        print(run)
        guards(origin,new)
        print('guards passed')
        rows=grid(browser,origin,new)
        assert not violations, violations
        evidence=dict(chromium=browser.version,connected=run,errors=violations,layouts=rows)
        (HERE/'metrics.json').write_text(json.dumps(evidence,indent=2)+'\n')
        print(len(rows),'layouts',sum(1 for r in rows if r['anchor'] and not r['anchor']['fits']),'scroll')
        browser.close()
        server.shutdown()


if __name__=='__main__':
    main()
