"""Synthetic characterization of d114cfc. Pass means reproduced, including defects."""
import os
import runpy
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright, expect
from mountain_service import api, store
from mountain_service.sources import IFS, profile_coverage
from mountain_service.tests.test_service import forecast

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CAP = runpy.run_path(str(ROOT / "review/v0.6.0/capture.py"))
UTC = timezone.utc
T = 1800000000 // 3600 * 3600


def data_checks():
    cases = [
        ("cold", [-3, -2], [], "all_below_zero"),
        ("warm", [3, 2], [], "all_above_zero"),
        ("crossing", [1, -1], [(1300, 1300)], None),
        ("warm nose", [-2, 2, -2], [(1300, 1300), (1500, 1500)], None),
        ("three", [1, -1, 1, -1], [(1300, 1300), (1500, 1500), (1700, 1700)], None),
        ("zero band", [-1, 0, 0, 1], [(1400, 1600)], None),
        ("gap", [-1, None, 1], None, None),
        ("split", [-1, -2, None, 1, 2], [], None),
        ("missing", [None, None], None, None),
    ]
    profiles = []
    # Same valid endpoints, hypothetical newer provider cycle. The normalizer
    # receives values but cannot establish a run ID from this response contract.
    payload = forecast(T)
    old = IFS.normalize(payload, datetime.fromtimestamp(T, UTC))
    payload[0]["hourly"]["snowfall"][6] = 8.5
    new = IFS.normalize(payload, datetime.fromtimestamp(T+600, UTC))
    assert old != new and new["model_issued_at"] is old["model_issued_at"] is None
    print("simulated new IFS cycle, values revised, both issues unknown")
    for name, temps, expected, sign in cases:
        samples = [(1000, 6)] + [(1200 + 200*i if t is not None else None, t)
                                  for i, t in enumerate(temps)]
        if name == "missing": samples[0] = (None, None)
        features, info = profile_coverage(samples, 1000)
        result = None if features is None else [(f["lower_m"], f["upper_m"]) for f in features]
        assert result == expected and info["below_terrain_hpa"] == ([] if name == "missing" else [1000])
        if sign:
            assert info["intervals"][0]["sampled_temperature_state"] == sign
            assert info["lowest_sampled_m"] == 1200 > 535
        print(name, result, info["state"], len(info["intervals"]))
        profiles.append((features, info))

    for status, skew, eligible in [("fresh", 1800, True), ("fresh", 1801, False), ("stale", 0, False)]:
        sources = {"nelson_cs": {"status": "fresh"}, "whitewater_weather": {"data": {
            "stations": {"lodge": dict(status=status, temperature_c=1, valid_at=store.iso(T-60))}}}}
        valley = [dict(valid_at=store.iso(T-60-skew), temperature_c=-5)]
        assert bool(api.measured_inversion(None, sources, T, valley)) == eligible
        print("pair", status, skew, eligible)

    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"scratch.sqlite"
        store.prepare(path)
        data = IFS.normalize(forecast(T), datetime.fromtimestamp(T, UTC))
        with store.connect(path, write=True) as db:
            for now in (T, T+600):
                store.save(db, IFS, now, data, None, 0, now+IFS.interval)
            view = api.source_view(db, IFS, ["ifs"], T+600)
            assert view["status"] == "fresh" and view["age_seconds"] == 0
            assert view["snapshot_retrieved_at"] == store.iso(T)
            assert view["data"]["model_issued_at"] is None
            print("identical repeat", view["snapshot_retrieved_at"], view["last_success_at"])
    return profiles


def capture(browser, dashboard, wall):
    for w, h in [(1920, 1080), (1366, 768), (390, 844), (320, 568)]:
        p = browser.new_page(viewport=dict(width=w, height=h), is_mobile=w<500,
                             has_touch=True, reduced_motion="reduce")
        CAP["allow_only_preview_traffic"](p, dashboard, wall)
        CAP["install_snow"](p, dashboard)
        embedded = w == 1920
        p.goto(wall if embedded else dashboard)
        f = p.frames[-1] if embedded else p.main_frame
        expect(f.locator("#forecast-spread")).to_have_text("Models disagree")
        expect(f.locator("#camhero img")).to_be_visible()
        for theme in ("dark", "light"):
            f.locator("#theme").select_option(theme)
            print(w, theme, f.evaluate("""() => {
                let doc=document.documentElement, deck=$('dashboard-scroll');
                const tiny = [...document.querySelectorAll('button,select')].filter(el=>{
                  let r=el.getBoundingClientRect();return r.width && r.height && Math.min(r.width,r.height)<44
                }).map(el=>el.id||el.textContent.trim().slice(0,14));
                return [doc.scrollWidth,doc.scrollHeight,deck.clientHeight,deck.scrollHeight,
                   ...['forecast-spread','profile','camhero'].map(id=>{
                      let el=$(id);return [Math.round(el.getBoundingClientRect().top),getComputedStyle(el).fontSize]
                   }), tiny];
            }"""))
            assert f.evaluate("document.documentElement.scrollWidth<=innerWidth")
            if embedded or (w == 390 and theme=="dark") or (w==320 and theme=="light"):
                p.screenshot(path=HERE/f"{w}-{theme}.jpg", quality=88, animations="disabled")
            if embedded and theme=="light":
                # Number the untouched capture's regions using an overlay in the test host.
                p.evaluate("""() => {
                  for (const [n,x,y] of [[1,680,78],[2,665,273],[3,1370,270],
                     [4,1170,333],[5,382,758],[6,756,576],[7,1616,456]]) {
                    let el=document.createElement('div');
                    el.textContent=n;
                    el.style.cssText='position:fixed;display:grid;place-items:center;width:36px;height:36px;'+
                      'border:3px solid white;border-radius:50%;background:#ae264c;color:white;'+
                      'font:bold 22px system-ui;z-index:9999;box-shadow:0 1px 4px #10203080;'+
                      'left:'+x+'px;top:'+y+'px';
                    document.body.append(el);
                  }
                }""")
                p.screenshot(path=HERE/"key.jpg", quality=90, animations="disabled")
        p.close()


def exercise(browser, dashboard, profiles):
    p = browser.new_page()
    CAP["allow_only_preview_traffic"](p, dashboard)
    errors = []
    p.on("pageerror", lambda err: errors.append(str(err)))
    # Expose existing closure functions only in this page. Hold scheduled polls for explicit stepping.
    js = (ROOT/"mountain_service/dashboard.js").read_text()
    assert js.count("  poll();\n})();") == 1
    p.route("**/dashboard.js", lambda r: r.fulfill(content_type="text/javascript", body=js.replace(
        "  poll();\n})();", """  window.lab={lodgeSnowWindows,snowTotal,snowGuidance,inversion,
        renderFreezing,renderSherpa,poll,renderPowder,renderWeather,snowDays};
      poll();
    })();""")))
    p.add_init_script("""const originalTimer=window.setTimeout;
    window.setTimeout=(fn,ms,...args)=>fn.name==='poll' ? 0 : originalTimer(fn,ms,...args);""")
    base = p.request.get(dashboard+"/v1/weather").json()
    checks = []
    def weather(route):
        checks.append(1)
        route.fulfill(json=base)
    p.route("**/v1/weather", weather)
    p.goto(dashboard)
    expect(p.locator("#metrics")).not_to_have_attribute("aria-busy", "true")
    result = p.evaluate("""() => {
      const times=['2026-12-10T16:00','2026-12-10T22:10','2026-12-11T00:00',
        '2026-12-11T06:15','2026-12-11T08:01','2026-12-11T09:00','2025-03-08T16:00',
        '2025-11-01T16:00','2026-03-07T16:00','2026-10-31T16:00'];
      return times.map((t,i)=>{
        let a=Date.parse(t+([6,8].includes(i)?'-08:00':'-07:00'))/1000;
        let start=Math.floor(a/3600)*3600;
        let point={times:Array.from({length:100},(_,i)=>start+3600*i),values:{snowfall:Array(100).fill(1)}};
        point.values.snowfall[0]=99;
        let win=lab.lodgeSnowWindows(a,point,null);
        return [t,...win.map(w=>w.totals[0])];
      })
    }""")
    assert [r[1] for r in result] == [17,10,9,2,None,17,16,18,16,17]
    for row in result:
        assert row[2:] == [24,48,72]
        print(*row)
    assert p.evaluate("""()=>[[],[[3600,null]],[[3600,0]],[[3600,3]]].map(x=>
      lab.snowTotal(new Map(x),0,3600))""") == [None,None,0,3]
    print("spreads",p.evaluate("""()=>[[0,5],[2,7],[9,13],[14,16],[15,20],[25,30],[35,40],
      [10,30],[null,10],[null,null]].map(totals=>lab.snowGuidance({totals}).caption)"""))
    rounding = p.evaluate("""()=>[4,14].map(v=>{
      let n=lab.snowTotal(new Map([v,...Array(10).fill(.1)].map((a,i)=>[3600*(i+1),a])),0,39600);
      return [n,level(n),lab.snowGuidance({totals:[0,n]}).caption]})""")
    print("threshold drift",rounding)
    exhaustion = p.evaluate("""()=>[0,1,2].map(i=>{
      let point={times:Array.from({length:170},(_,k)=>k*3600),values:{snowfall:Array(170).fill(1)}};
      return lab.snowDays(point,i*3600)[6]
    })""")
    assert exhaustion == [24,24,None]
    print("seventh block by start offset", exhaustion)
    labels = p.evaluate("""()=>{
      let pt=(n)=>({times:Array.from({length:73},(_,i)=>i*3600),
        values:{snowfall:Array.from({length:73},(_,i)=>i===1?n:0)}});
      lab.renderPowder(22,'fresh',pt(10),pt(30),0);
      let tier=document.querySelector('#powdercards .pred').dataset.level;
      let next=pt(12);
      next.times.length=48; next.values.snowfall.fill(null,45);
      let long=pt(0);long.values.snowfall[24]=long.values.snowfall[47]=20;
      lab.renderPowder(null,'stale',long,next,0);
      return [tier,$('timing').textContent,$('extended-powder').textContent]
    }""")
    assert labels[0]=='4' and "20 cm" in labels[2]
    print("10/30 tier and null-tail omission (48-slot short axis)",labels)
    assert rounding[0][1]==0 and rounding[1][1]==2
    peak = p.evaluate("""()=>{let pt=val=>({times:[0,3600,144*3600],values:{temperature_2m:val}});
      return lab.inversion({status:'fresh',data:{points:{lodge:pt([-4,-2,4]),nelson:pt([0,0,-4])}}},0).pair}""")
    assert peak["hour"]==144 and peak["delta"]==8
    print("peak vs current -4",peak)
    same = p.evaluate("""([cold,warm])=>{
      const data={times:[0,3600],crossings:[cold[0],warm[0]],hourly_coverage:[cold[1],warm[1]]};
      return data.times.map(at=>{
        lab.renderFreezing({data,status:'fresh'},at);
        return [$('profile').innerHTML,$('profile-valid').innerText,$('freezechart').textContent.split('Hourly')[0]];
      })}""",profiles[:2])
    assert same[0][0]==same[1][0] and same[0][1]!=same[1][1] and same[0][2]!=same[1][2]
    print("same SVG, valid hour and detail changed")
    before = len(checks)
    base["as_of"] = store.iso(datetime.fromisoformat(base["as_of"]).timestamp()+4*3600)
    p.evaluate("""()=>{window.dispatchEvent(new PageTransitionEvent('pagehide',{persisted:true}));
      window.dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true}));
      document.dispatchEvent(new Event('visibilitychange'))}""")
    p.wait_for_timeout(150)
    assert len(checks)==before
    p.evaluate("()=>lab.poll()")
    assert len(checks)==before+1
    print("4 h as-of advance, resume events 0 reads, stepped poll 1 read")
    p.route("**/v1/weather", lambda r:r.fulfill(status=503,body=""), times=1)
    p.evaluate("()=>lab.poll()")
    expect(p.locator("#live-summary-compact")).to_contain_text("unavailable")
    p.evaluate("()=>lab.poll()")
    expect(p.locator("#live-summary-compact")).to_contain_text("fresh")
    print("503 then recovery")
    attempts = []
    def png(route):
        attempts.append(1)
        if len(attempts)==1:
            route.fulfill(status=503,body="")
        else:
            route.fulfill(path=ROOT/"review/v0.6.0/sherpa-synthetic.png",content_type="image/png")
    p.route("**/v1/backcountry/sherpa/*.png", png)
    def publish(slot):
        p.evaluate("""slot=>lab.renderSherpa({data:{cycle_at:new Date(slot*43200000).toISOString(),
          file_updated_at:new Date(slot*43200000+18000000).toISOString(),
          image:'/v1/backcountry/sherpa/'+slot+'.png'}})""",slot)
    publish(1)
    expect(p.locator("#sherpa-status")).to_contain_text("Unavailable")
    publish(1)
    p.wait_for_timeout(150)
    assert len(attempts)==1 and p.locator("#sherpa-image").evaluate("el=>el.hidden")
    publish(2)
    expect(p.locator("#sherpa-image")).to_have_js_property("hidden", False)
    assert len(attempts)==2
    print("failed PNG, same cycle no retry, next cycle loaded")
    assert not errors, errors
    p.close()


if __name__ == "__main__":
    assert subprocess.call(["git","diff","--quiet","d114cfc567e660edf4edf35c2a7982280dad5a2c",
                            "--","index.html","mountain_service","poc","review"])==0
    profiles = data_checks()
    with sync_playwright() as pw, CAP["wall_preview"]("fresh",0,0,whitewater_webcams=True) as hosts, \
            pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"]) as browser:
        dashboard,wall = map(CAP["loopback_origin"],hosts)
        capture(browser,dashboard,wall)
        exercise(browser,dashboard,profiles)
    print("PASS synthetic characterization")
