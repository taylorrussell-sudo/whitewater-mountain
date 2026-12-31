"""Render synthetic forecasts with the existing isolated preview and dock."""
import os
import runpy
from datetime import datetime
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

HERE = Path(__file__).resolve().parent
old = runpy.run_path(str(HERE.parent / "v0.7.0/capture.py"))
preview = old["preview"]
from mountain_service.backcountry import bulletin_view
from mountain_service.store import iso
from mountain_service.tests.test_backcountry import bulletin_fixture


def capture(browser, origins, width, theme, short=False):
    wall = width == 1920
    height = 900 if short else 1080 if wall else 844
    page = browser.new_page(viewport=dict(width=width, height=height),
                            has_touch=True, is_mobile=not wall, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    preview["allow_only_preview_traffic"](page, *origins)
    weather = old["fixture"](page.request.get(origins[0]+"/v1/weather").json(), "overnight")
    dt = datetime.fromisoformat(weather["as_of"])
    now = dt.timestamp()
    page.clock.set_fixed_time(dt)
    page.route("**/v1/weather", lambda route: route.fulfill(json=weather))
    product = bulletin_fixture(now, version=2, delta=-5*3600-600)
    product["report"]["title"] = "Synthetic Ymir area"
    product["report"]["summaries"][1]["content"] = (
        "<p>Saturday night — Snow spreads east after midnight. Heavier bursts possible in the southern Selkirks.</p>"
        "<p>Sunday — Snow eases by noon. Freezing level rises from 1,200 to 1,700 m. Rain may mix in at lower elevations.</p>")
    if short:
        product["report"]["summaries"][1]["content"] += "<p>Later periods remain uncertain.</p>" * 32
    result = dict(status="available", as_of=iso(now), cache_until=iso(now+3600), data=bulletin_view(product))
    page.route("**/v1/backcountry/bulletin", lambda route: route.fulfill(json=result))
    page.goto(origins[int(wall)])
    f = page.frame_locator("iframe") if wall else page
    f.locator("#theme").select_option(theme)
    expect(f.locator("#overview-week button")).to_have_count(7)
    f.locator('#camchips [data-cam="0"]').click()
    expect(f.locator("#camhero img")).to_be_visible()
    f.locator("#dashboard-scroll").evaluate("e=>{e.scrollTop=0;window.scrollTo(0,0)}")

    def shot(name, full=False):
        size = f.locator("#dashboard-scroll").evaluate("e=>[e.scrollWidth,e.scrollHeight,e.clientHeight]")
        print(width, name, size, errors, flush=True)
        assert size[0] <= width and not errors
        if wall:
            assert size[1:] == [height - 96] * 2
        assert f.locator('dialog[open] .detail-body').evaluate_all(
            "nodes=>nodes.every(n=>n.scrollWidth<=n.clientWidth)")
        assert f.locator('[data-open-detail="expert-detail"],#forecast-expert summary,#expert-detail a,#expert-detail button').evaluate_all(
            "nodes=>nodes.filter(n=>n.offsetWidth).every(n=>n.offsetHeight>=44 && n.offsetWidth>=44)")
        if short:
            return
        page.wait_for_timeout(400)  # Let the touch highlight fade.
        page.screenshot(path=HERE/"screens"/f"{width}-{name}.jpg", full_page=full, quality=92)

    assert f.locator("#overview-week button").evaluate_all(
        "days=>new Set(days.map(d=>d.getBoundingClientRect().top)).size===1")
    entry = f.locator(".expert-entry")
    assert entry.bounding_box()["height"] >= 44
    shot("overview", not wall)
    entry.tap()
    expect(f.locator("#expert-detail")).to_contain_text("Snow spreads")
    shot("detail")
    if wall:
        for link in f.locator("#expert-detail a").all():
            link.click()
            expect(f.locator("#external-link-address")).to_have_value(link.get_attribute("href"))
            assert page.context.pages == [page]
            f.locator("#external-link-close").click()
            expect(link).to_be_focused()
    else:
        f.locator("#expert-detail a").last.scroll_into_view_if_needed()
        shot("sources")
    f.locator("#expert-detail button").tap()
    f.locator('[data-tab="forecast"]').tap()
    f.locator("#forecast-expert summary").tap()
    expect(f.locator("#forecast-discussion")).to_contain_text("Snow spreads")
    shot("forecast", not wall)
    f.locator('[data-tab="avalanche"]').tap()
    expect(f.locator("#regional-discussion")).to_contain_text("Snow spreads")
    shot("weather", not wall)
    result.update(status="expired", data=None, cache_until=None)
    f.locator('[data-tab="overview"]').tap()
    entry.tap()
    expect(f.locator("#expert-detail")).to_contain_text("Expired")
    shot("expired")
    page.close()


if __name__ == "__main__":
    with sync_playwright() as pw, preview["wall_preview"]("fresh", 0, 0, whitewater_webcams=True) as hosts:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH", "/usr/bin/chromium"))
        origins = [preview["loopback_origin"](h) for h in hosts]
        for width, theme in [(1920, "dark"), (390, "light"), (320, "dark")]:
            capture(browser, origins, width, theme)
        capture(browser, origins, 1920, "light", short=True)
        browser.close()
