"""Run against the working tree. Pass before on the unchanged baseline."""
import os
import runpy
import sys
from datetime import datetime
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

here = Path(__file__).resolve().parent
old = runpy.run_path(str(here.parent / "v0.7.0/capture.py"))
preview = old["preview"]
from mountain_service.store import iso

before = "before" in sys.argv
prefix = "before" if before else "after"


def fixture(base, case):
    data = old["fixture"](base, "stale")
    now = int(datetime.fromisoformat("2026-12-29T08:05:00-07:00").timestamp())
    anchor = now - 300
    data["as_of"] = iso(now)
    sources = data["sources"]
    sources["whitewater_weather"]["status"] = "stale"
    for source in sources.values():
        source.update(checked_at=iso(now-900), last_success_at=iso(now-900), snapshot_retrieved_at=iso(now-900))
    sources["whitewater"]["data"]["report_updated_at"] = iso(now-86400)
    sources["nelson_cs"]["data"].update(valid_at=iso(anchor-300), temperature_c=1)
    for i, site in enumerate(("lodge", "summit")):
        station = sources["whitewater_weather"]["data"]["stations"][site]
        station.update(valid_at=iso(anchor-(2+i)*3600), temperature_c=-3.2-i, wind_kmh=None, wind_from=None)
    air = sources["freezing_profile"]["data"]
    air["times"] = [anchor+i*3600 for i in range(len(air["times"]))]
    for i, key in enumerate(("ifs", "hrdps")):
        amounts = [0, (1.3, 3.2)[i], 4.9, 1, 4, .7, .1]
        if case != "quiet":
            amounts = [case] * 7
        for point in sources[key]["data"]["points"].values():
            times = point["times"]
            times[:] = [anchor+j*3600 for j in range(len(times))]
            point["values"]["snowfall"] = [
                None if case is None or (i and j >= 43) else
                amounts[(j-1)//24] + (i*15 if case == 120 else 0) if j%24 == 1 and j <= 145 else 0
                for j in range(len(times))]
            point["values"]["temperature_2m"] = [-32+j%20 for j in range(len(times))]
    return data


def check(browser, origins, width, case="quiet", framed=False, theme="dark", save=None):
    height = 1080 if width == 1920 else 768 if width > 500 else 844
    page = browser.new_page(viewport=dict(width=width, height=height), reduced_motion="reduce",
                            is_mobile=width < 500, has_touch=True)
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    preview["allow_only_preview_traffic"](page, *origins)
    data = fixture(page.request.get(origins[0]+"/v1/weather").json(), case)
    page.clock.set_fixed_time(datetime.fromisoformat(data["as_of"]))
    page.route("**/v1/weather", lambda route: route.fulfill(json=data))
    page.goto(origins[int(framed)])
    if framed and width < 500:
        # Reserve an additional simulated HA header outside the Mountain frame.
        page.add_style_tag(content="#views {top:56px} body::before {content:'Simulated HA header';line-height:56px;padding:16px}")
    f = page.frame_locator("iframe") if framed else page
    f.locator("#theme").select_option(theme)
    expect(f.locator("#overview-week button")).to_have_count(7)
    f.locator('#camchips [data-cam="0"]').click()
    expect(f.locator("#camhero img")).to_be_visible()
    f.locator("#dashboard-scroll").evaluate("e=>{e.scrollTop=0; window.scrollTo(0,0)}")

    def shot(name):
        page.screenshot(path=here/"screens"/f"{prefix}-{name}.jpg", full_page=True, quality=88)

    if save:
        shot(save)
    print(browser.browser_type.name, width, case, framed, theme, flush=True)
    if not before:
        validate(f, width, case)
        if width in (320,390) and not framed:
            for w in (320, 360, 375, 390, 393, 414, 430, width):
                page.set_viewport_size(dict(width=w, height=height))
                validate(f, w, case)
            f.locator("#overview-week button").first.tap()
            expect(f.locator("#snow-evidence")).to_contain_text("Hour in progress")
            f.locator("#snow-detail [data-close-detail]").click()
            f.locator('[data-tab="forecast"]').click()
            assert f.locator("#dashboard-scroll").evaluate("el=>el.scrollWidth<=el.clientWidth")
            assert f.locator("#forecast .powder").evaluate_all(
                "nodes=>nodes.every(n=>n.scrollWidth<=n.clientWidth+1)")
            f.locator('[data-tab="overview"]').click()
        if width == 390:
            link = f.locator('#camlink a[data-lapse]')
            target = "https://webcams.skiwhitewater.com/webcams/time-lapse/lodge.gif"
            expect(link).to_have_attribute("href", target)
            expect(link).to_have_attribute("rel", "noopener noreferrer")
            if framed:
                link.tap()
                expect(f.locator("#external-link-address")).to_have_value(target)
                f.locator("#external-link-close").tap()
                f.locator("#camhero [data-enlarge]").tap()
                for index, key in enumerate(("lodge", "summit", "raven", "glory", "weatherstick")):
                    f.locator(f'[data-dialog-cam="{index}"]').tap()
                    expect(f.locator('#dialog-camera-links a[data-lapse]')).to_have_attribute(
                        "href", target.replace("lodge.gif", key+".gif"))
                f.locator('[data-dialog-cam="0"]').tap()
                f.locator("#camera-dialog [data-close-camera]").tap()
            else:
                # New tabs need a context-wide route before the initiating gesture.
                page.context.route("**/*", lambda r: r.fulfill(content_type="text/plain", body="fixture")
                                   if r.request.url == target else r.abort())
                with page.expect_popup() as popup:
                    link.tap()
                expect(popup.value.locator("body")).to_contain_text("fixture")
                assert popup.value.evaluate("window.opener === null")
                popup.value.close()
                expect(link).to_have_attribute("href", target)
                page.context.unroute("**/*")
            f.locator('[data-tab="webcams"]').click()
            expect(f.locator('#gallery-history a[data-lapse]')).to_have_attribute("href", target)
            f.locator('[data-tab="overview"]').click()
    if save == "phone":
        f.locator('[data-tab="forecast"]').click()
        shot("forecast")
        f.locator('#forecast [data-open-detail="snow-detail"]').click()
        shot("detail")
    assert not errors, errors
    page.close()


def validate(f, width, case):
    layout = f.locator("#dashboard-scroll").evaluate("""el => {
      const days = [...el.querySelectorAll('#overview-week button')];
      const rect = n => n.getBoundingClientRect();
      const issues = days.filter(n => {
        const box = rect(n);
        return box.width < 32 || box.height < 44 || Math.abs(box.width-rect(days[0]).width)>1 ||
          Math.abs(box.top-rect(days[0]).top)>1 ||
          Math.abs(rect(n.querySelector('.day-bars')).bottom-rect(days[0].querySelector('.day-bars')).bottom)>1 ||
          [...n.querySelectorAll('*')].some(k => k.offsetWidth &&
              (rect(k).left < box.left-1 || rect(k).right > box.right+1));
      }).map(n => n.innerText);
      return [el.scrollWidth-el.clientWidth, document.documentElement.scrollWidth-innerWidth,
              el.scrollHeight-el.clientHeight, issues, el.querySelector('#overview-week .model-key').innerText];
    }""")
    assert max(layout[:2]) <= 0 and not layout[3], (width, layout)
    if width == 1920:
        assert layout[2] == 0, layout
    ceiling = {"quiet": 5, None: 1, 0: 1, .4: 1, 3: 3, 14.9: 15, 15: 15, 25: 25, 40: 40, 120: 140}[case]
    assert f"0–{ceiling}" in layout[4]
    values = f.locator("#overview-week .day-bars").evaluate_all("""tracks=>tracks.map(t=>[
        getComputedStyle(t,'::after').content !== 'none',
        ...[...t.children].map(b=>b.getBoundingClientRect().height/t.clientHeight)])""")
    assert all(guide == (ceiling >= 15) and all(0 <= h <= 1.01 for h in bars)
               for guide, *bars in values), values
    if case is None:
        assert all(len(row) == 1 for row in values)
    elif case == "quiet":
        assert abs(values[2][1] - 4.9/5) < .01
    else:
        assert abs(values[0][1] - case/ceiling) < .01
    if case == "quiet":
        assert "0–5" in layout[4]
        expect(f.locator("#forecast-snow dd")).to_have_text("0 cm")
        expect(f.locator("#overview-week .day-models").nth(2)).to_contain_text("<5")
        expect(f.locator("#overview-week button.best")).to_have_count(1)
    print(width, layout, flush=True)


with sync_playwright() as pw, preview["wall_preview"]("fresh", 0, 0, whitewater_webcams=True) as hosts:
    origins = [preview["loopback_origin"](h) for h in hosts]
    for engine in ("chromium", "webkit"):
        if engine == "webkit" and (before or "chrome" in sys.argv):
            break
        if engine == "chromium" and "webkit" in sys.argv:
            continue
        browser = (pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH", "/usr/bin/chromium"))
                   if engine == "chromium" else pw.webkit.launch())
        print(engine, browser.version)
        if "framed" in sys.argv:
            check(browser, origins, 390, framed=True, save="embedded" if engine == "chromium" else None)
            browser.close()
            continue
        check(browser, origins, 390, save="phone" if engine == "chromium" else None)
        check(browser, origins, 430, theme="light", save="light" if engine == "chromium" else None)
        check(browser, origins, 1920, framed=True, save="wall" if engine == "chromium" else None)
        if not before:
            check(browser, origins, 1366)
            check(browser, origins, 390, framed=True)
            for case in (None, 120, 0, .4, 3, 14.9, 15, 25, 40):
                check(browser, origins, 320, case=case, theme="light")
        browser.close()
