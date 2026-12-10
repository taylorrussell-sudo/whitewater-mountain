"""Capture the candidate with synthetic weather, bulletin, images and dock."""

import os
import sys
from datetime import datetime
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

REVIEW = Path(__file__).resolve().parent
sys.path.insert(0, str(REVIEW.parent / "v0.4.1"))
from capture import allow_only_preview_traffic, loopback_origin, wall_preview, weather_preview

from mountain_service.backcountry import bulletin_view
from mountain_service.store import iso
from mountain_service.tests.test_backcountry import bulletin_fixture


def install_guidance(page):
    now = weather_preview.NOW.timestamp()
    bulletin = bulletin_fixture(now)
    # Keep the screenshot demo names and amounts distinct from provider content.
    bulletin["report"]["title"] = "Synthetic Kootenay bulletin · Ymir example"
    common = {"status": "available", "as_of": iso(now), "cache_until": iso(now + 3600)}
    image_path = "/v1/backcountry/sherpa/1.png"
    chart = {"cycle_at": iso(now - 6 * 3600), "file_updated_at": iso(now - 90 * 60), "image": image_path}
    page.route("**/v1/backcountry/bulletin",
               lambda route: route.fulfill(json={**common, "data": bulletin_view(bulletin)}))
    page.route("**/v1/backcountry/sherpa", lambda route: route.fulfill(json={**common, "data": chart}))
    page.route("**" + image_path,
               lambda route: route.fulfill(path=REVIEW / "sherpa-synthetic.png", content_type="image/png"))


def install_snow(page, origin):
    weather = page.request.get(origin + "/v1/weather").json()
    start = int(datetime.fromisoformat(weather["as_of"]).timestamp()) // 3600 * 3600
    for key, base in (("ifs", 0.9), ("hrdps", 0.4)):
        point = weather["sources"][key]["data"]["points"]["lodge"]
        point["values"]["snowfall"] = [
            (base if 8 <= (at - start) / 3600 <= 30 else
             0.35 if 47 <= (at - start) / 3600 <= 69 else
             0.2 if 98 <= (at - start) / 3600 <= 104 else 0)
            for at in point["times"]
        ]
        point["values"]["temperature_2m"] = [
            None if value is None else value - (i // 24) / 1.8
            for i, value in enumerate(point["values"]["temperature_2m"])
        ]
    page.route("**/v1/weather", lambda route: route.fulfill(json=weather))


def save(page, name, full_page=False):
    page.screenshot(path=REVIEW / (name + ".jpg"), animations="disabled", quality=90, full_page=full_page)


def wall_captures(browser, dashboard, wall, theme):
    page = browser.new_page(viewport={"width": 1920, "height": 1080}, has_touch=True, reduced_motion="reduce")
    try:
        allow_only_preview_traffic(page, dashboard, wall)
        install_guidance(page)
        install_snow(page, dashboard)
        page.goto(wall)
        frame = page.frame_locator('iframe[title="Whitewater Mountain"]')
        frame.locator("#theme").select_option(theme)
        if theme == "light":
            page.add_style_tag(content="body{background:#eaf1f6}#dock{background:#f5fafd;color:#142d43}")
        expect(frame.locator("#forecast-spread")).to_have_text("Models disagree")
        expect(frame.locator("#camhero img")).to_be_visible()
        for tab in ("overview", "forecast", "avalanche"):
            frame.locator(f'[data-tab="{tab}"]').tap()
            if tab == "avalanche":
                expect(frame.locator(".danger-matrix")).to_be_visible()
            extent = frame.locator("#dashboard-scroll").evaluate(
                "node => [node.scrollHeight, node.clientHeight, node.scrollWidth, node.clientWidth]")
            assert extent == [984, 984, 1920, 1920], (theme, tab, extent)
            save(page, f"wall-{tab}-{theme}")
        if theme == "light":
            frame.locator("#bulletin-more").tap()
            expect(frame.locator("#bulletin-detail")).to_contain_text("Fictional flurries")
            save(page, "wall-bulletin-light")
            frame.locator("#bulletin-detail").get_by_role("button", name="Close").tap()
            frame.locator("#sherpa-open").tap()
            expect(frame.locator("#sherpa-image")).to_be_visible()
            save(page, "wall-sherpa-light")
            frame.locator("#sherpa-detail").get_by_role("button", name="Close").tap()
        frame.locator('[data-tab="overview"]').tap()
        frame.locator('#overview [data-open-detail="profile-detail"]').tap()
        expect(frame.locator("#profile-detail .coverage-crossing")).to_have_count(2)
        save(page, f"wall-atmospheric-{theme}")
    finally:
        page.close()


def phone_captures(browser, dashboard):
    page = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True,
                            is_mobile=True, reduced_motion="reduce")
    try:
        allow_only_preview_traffic(page, dashboard)
        install_guidance(page)
        install_snow(page, dashboard)
        page.goto(dashboard)
        page.locator("#theme").select_option("dark")
        expect(page.locator("#forecast-spread")).to_have_text("Models disagree")
        expect(page.locator("#camhero img")).to_be_visible()
        page.wait_for_function("document.querySelector('#camhero img').naturalWidth > 0")
        save(page, "phone-overview-dark", full_page=True)
        page.locator('[data-tab="avalanche"]').tap()
        expect(page.locator(".danger-matrix")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        save(page, "phone-avalanche-dark", full_page=True)
    finally:
        page.close()


if __name__ == "__main__":
    with sync_playwright() as playwright, wall_preview(
        "fresh", 0, 0, whitewater_webcams=True
    ) as (dashboard, wall), playwright.chromium.launch(
        executable_path=os.environ.get("CHROMIUM_PATH")
    ) as browser:
        for theme in ("dark", "light"):
            wall_captures(browser, loopback_origin(dashboard), loopback_origin(wall), theme)
        phone_captures(browser, loopback_origin(dashboard))
