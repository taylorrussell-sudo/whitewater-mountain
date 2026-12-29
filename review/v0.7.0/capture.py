"""Exercise actual dashboard bindings with synthetic data. Reject non-fixture traffic."""
import math
import os
import runpy
import sys
from copy import deepcopy
from datetime import datetime
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
preview = runpy.run_path(str(HERE.parent / "v0.6.0/capture.py"))
from mountain_service.store import iso

H = 3600
START = int(datetime.fromisoformat("2027-01-16T09:00:00-07:00").timestamp())


def fixture(base, case):
    weather = deepcopy(base)
    now = START + {"overnight": 13*H+600, "partial": 60, "daytime": 60, "final": 23*H+60}.get(case, 0)
    if case == "previous":
        now = START - 3*H - 20*60  # Saturday 05:40 in Nelson
    anchor = now // H * H
    weather.update(as_of=iso(now), measured_inversion=None)
    sources = weather["sources"]
    for item in sources.values():
        item.update(checked_at=iso(now-900), last_success_at=iso(now-900),
                    snapshot_retrieved_at=iso(now-900))
    report = sources["whitewater"]["data"]
    report.update(report_updated_at=iso(now-(17 if case == "stale" else 3)*H))
    report["values"].update(overnight=1 if case == "normal" else 7, base_depth=152)
    report["values"]["24h"] = 2 if case == "normal" else 26 if case == "major" else 11
    if case == "previous":
        report["report_updated_at"] = iso(START - 27*H - 11*60)  # Friday 05:49
        report["values"]["24h"] = 22
    stations = sources["whitewater_weather"]["data"]["stations"]
    for i, key in enumerate(("lodge", "summit")):
        old = case == "stale" or key == "summit" and case == "partial"
        stations[key].update(temperature_c=-6-3*i, valid_at=iso(now-(133 if old else 18)*60-i*900),
                             status="stale" if old else "fresh")
    sources["nelson_cs"]["data"].update(temperature_c=-10 if case == "inversion" else -2, valid_at=iso(now-600))
    if case == "inversion":
        weather["measured_inversion"] = {
            "nelson": {"temperature_c": -10, "valid_at": iso(now-600)},
            "lodge": {"temperature_c": -6, "valid_at": iso(now-1080)}}
    first = {"normal": (2, 3), "major": (28, 35), "split": (10, 30),
             "overnight": (19, 23), "partial": (21, 22)}.get(case, (15, 20))
    for i, (key, count) in enumerate((("ifs", 170), ("hrdps", 48))):
        model = sources[key]["data"]
        times = [anchor+j*H for j in range(count)]
        for site in ("lodge", "nelson"):
            point = model["points"][site]
            point["times"] = times
            point["values"]["temperature_2m"] = [
                round(-6+2.8*math.cos(j/4)+i+(0 if site == "lodge" else -4 if case == "inversion" else 4), 1)
                for j in range(count)]
            point["values"]["wind_speed_10m"] = [12]*count
            if case == "later":
                first = (4, 6)
            totals = [first[i], 1 if case == "normal" else 12, 3, 0, 8, 2, 0]
            if case == "later":
                totals[1] = 34
            snow = []
            for j, at in enumerate(times):
                day, slot = divmod((at-START)//H-1, 24)
                value = totals[day]/10 if 0 <= day < 7 and slot >= 14 else 0
                if case == "previous" and day == -1:
                    value = (0.8, 1.0)[i]
                snow.append(None if i and (j >= 43 or case == "partial" and j == 20) else value)
            point["values"]["snowfall"] = snow
    air = sources["freezing_profile"]["data"]
    air.update(times=[], crossings=[], hourly_coverage=[])
    for j in range(72):
        state = case if j == 0 else ["cold", "single", "inversion", "warm", "cold"][j//6 % 5]
        crossings = {"single": [1720], "inversion": [1510, 1910]}.get(state, [])
        sign = "contains_zero_or_mixed" if crossings else "all_above_zero" if state == "warm" else "all_below_zero"
        air["times"].append(anchor+j*H)
        air["crossings"].append([dict(lower_m=x, upper_m=x) for x in crossings])
        air["hourly_coverage"].append(dict(
            state="crossing" if crossings else "no_crossing_in_sampled_layers", lowest_sampled_m=1430,
            intervals=[dict(lower_m=1430, upper_m=5560, sample_count=8, sampled_temperature_state=sign)]))
    return weather


def render(browser, dashboard, wall, name, case="powder", theme="dark", width=1920, height=1080,
           framed=False, action=None):
    p = browser.new_page(viewport={"width": width, "height": height}, has_touch=True,
                         is_mobile=width < 500, reduced_motion="reduce")
    p.set_default_timeout(6000)
    errors = []
    p.on("pageerror", lambda exc: errors.append(str(exc)))
    preview["allow_only_preview_traffic"](p, dashboard, wall)
    weather = fixture(p.request.get(dashboard+"/v1/weather").json(), case)
    p.clock.set_fixed_time(datetime.fromisoformat(weather["as_of"]))
    p.route("**/v1/weather", lambda r: r.fulfill(json=weather))
    p.goto(wall if framed else dashboard)
    f = p.frame_locator("iframe") if framed else p
    f.locator("#theme").select_option(theme)
    expect(f.locator("#reported-snow dd")).to_have_count(3)
    f.locator('#camchips [data-cam="0"]').click()
    expect(f.locator("#camhero img")).to_be_visible()
    if case == "previous":
        expect(f.locator("#report-tier")).to_have_text("Previous report · Fri Jan 15")
        expect(f.locator("#reported-snow dd").nth(1)).to_have_text("22 cm")
        expect(f.locator("#report-meta")).to_have_text("Updated 05:49 · 23 h ago · Awaiting today’s report")
        expect(f.locator("#powdercards .powder").first).to_have_attribute("data-level", "0")
        expect(f.locator("#opportunity-headline")).to_have_text("Powder day")
        assert f.locator("#metrics .snow-card").first.evaluate("""card => {
          const box = card.getBoundingClientRect()
          return [...card.querySelectorAll("dt, dd, #report-tier, #report-meta")].every(n => {
            const text = document.createRange()
            text.selectNodeContents(n)
            const ink = text.getBoundingClientRect()
            return ink.left >= box.left && ink.right <= box.right && ink.top >= box.top
              && ink.bottom <= box.bottom && n.scrollWidth <= n.clientWidth + 1
              && (getComputedStyle(n).overflowY === "visible" || n.scrollHeight <= n.clientHeight + 1)
          })
        }""")
    if action == "air":
        f.locator('#air-controls [data-air="timeline"]').click()
        f.locator("#air-slider").press("Home")
        for _ in range(12):
            f.locator("#air-slider").press("ArrowRight")
    elif action == "forecast":
        f.locator('[data-tab="forecast"]').click()
    elif action == "detail":
        f.locator('#opportunity button').click()
    elif action == "camera":
        f.locator('#camhero button').first.click()
        expect(f.locator("#dialog-camera-links")).to_contain_text("Time-lapse")
    elif action == "opening":
        f.locator('#air-controls [data-air="opening"]').click()
    else:
        p.mouse.move(1,1)
        f.locator("#dashboard-scroll").evaluate("el=>{el.scrollTop=0; window.scrollTo(0,0)}")
    measure = f.locator("#dashboard-scroll").evaluate("""el=> {
      const rect = q=>document.querySelector(q).getBoundingClientRect()
      return [document.documentElement.scrollWidth,el.scrollHeight,el.clientHeight,
              ...['header','nav','#metrics','.overview-grid','.mountain-card','.preview-card','footer'].map(q=>Math.ceil(rect(q).height))]
    }""")
    print(name, measure, errors, flush=True)
    assert not errors and measure[0] <= width
    if width >= 1900:
        assert measure[1] <= height - (96 if framed else 0), measure
    if not action:
        assert f.locator("#overview-week .day-bars i").evaluate_all(
            "bars=>bars.some(b=>b.getBoundingClientRect().height > 0)")
        issues = f.locator("#overview button,#overview a").evaluate_all("""nodes=>nodes
          .filter(n=>n.offsetWidth && (n.offsetWidth<44 || n.offsetHeight<44))
          .map(n=>[n.textContent,n.offsetWidth,n.offsetHeight])""")
        assert not issues, issues
        if width >= 1900:
            assert f.locator("#opportunity-headline").bounding_box()["height"] > 30
    if action in ("air","detail","camera"):
        body = f.locator("dialog[open]")
        assert body.evaluate("d=>d.scrollWidth<=d.clientWidth")
    if width < 500 and action is None:
        p.screenshot(path=HERE/"screens"/(name+"-full.jpg"), full_page=True, quality=92)
    p.screenshot(path=HERE/"screens"/(name+".jpg"), quality=92)
    if action == "camera":
        f.locator("#dialog-camera-links").get_by_role("link", name="Time-lapse").click()
        expect(f.locator("#external-link-address")).to_have_value(
            "https://webcams.skiwhitewater.com/webcams/time-lapse/lodge.gif")
        p.screenshot(path=HERE/"screens/link.jpg", quality=92)
        f.locator("#external-link-close").click()
        for i, key in enumerate(("lodge", "summit", "raven", "glory", "weatherstick")):
            f.locator(f'[data-dialog-cam="{i}"]').click()
            expect(f.locator("#dialog-camera-links").get_by_role("link", name="Time-lapse")).to_have_attribute(
                "href", f"https://webcams.skiwhitewater.com/webcams/time-lapse/{key}.gif")
    p.close()


if __name__ == "__main__":
    with sync_playwright() as pw, preview["wall_preview"]("fresh", 0, 0, whitewater_webcams=True) as hosts:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH", "/usr/bin/chromium"))
        origins = [preview["loopback_origin"](h) for h in hosts]
        def shot(*args, **kwargs):
            if not sys.argv[1:] or args[0] in sys.argv[1:]:
                render(browser, *origins, *args, **kwargs)
        shot("previous-dark", "previous")
        shot("previous-light", "previous", theme="light")
        shot("previous-phone", "previous", width=390, height=844)
        shot("previous-dock", "previous", framed=True, height=900)
        shot("previous-forecast", "previous", action="forecast", framed=True)
        shot("wall-dark")
        shot("mini", framed=True, height=900)
        shot("wall-light", theme="light")
        shot("ha", framed=True)
        shot("daytime", "daytime")
        shot("later", "later")
        shot("desktop", width=1366, height=768)
        shot("iphone", width=390, height=844)
        shot("narrow", width=320, height=700, theme="light")
        shot("phone-air", "inversion", width=390, height=844, action="air")
        for case in ("major", "split", "normal", "overnight", "partial", "stale", "inversion", "single", "warm", "final"):
            shot(case, case, theme="light" if case in ("major", "normal", "warm") else "dark")
        for action in ("forecast", "air", "detail", "camera", "opening"):
            shot(action, action=action, framed=True)
        browser.close()
