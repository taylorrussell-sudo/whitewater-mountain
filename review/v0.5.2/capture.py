"""Capture the freezing views with the existing synthetic 96 px dock fixture."""

import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

REVIEW = Path(__file__).resolve().parent
sys.path.insert(0, str(REVIEW.parent / "v0.4.1"))
from capture import allow_only_preview_traffic, loopback_origin, wall_preview

TABS = ("overview", "forecast", "webcams", "avalanche", "sources")


def capture(browser, scenario, filename, theme, height, view):
    with wall_preview(scenario, 0, 0, whitewater_webcams=True) as (weather, wall):
        weather.whitewater_clock_confirmed = scenario == "freezing"
        origins = loopback_origin(weather), loopback_origin(wall)
        page = browser.new_page(viewport={"width": 1920, "height": height},
                                has_touch=True, reduced_motion="reduce")
        try:
            allow_only_preview_traffic(page, *origins)
            page.goto(origins[1])
            frame = page.frame_locator('iframe[title="Whitewater Mountain"]')
            expect(frame.locator("#profile-valid")).to_contain_text(
                "2 levels or intervals" if scenario == "freezing" else "Awaiting station clock confirmation")
            expect(frame.locator("#profile-valid")).to_contain_text("Lowest sample")
            if scenario == "stale":
                expect(frame.locator("#mountain-stations .stale-label")).to_have_count(3)
            frame.locator("#theme").select_option(theme)
            if theme == "light":
                page.add_style_tag(content="body{background:#eaf1f6}#dock{background:#f5fafd;color:#142d43}")
            for tab in TABS:
                frame.locator(f'[data-tab="{tab}"]').click()
                extent = frame.locator("#dashboard-scroll")
                actual = extent.evaluate("node => [node.scrollHeight, node.clientHeight, node.scrollWidth, node.clientWidth]")
                assert actual == [height - 96, height - 96, 1920, 1920], (filename, tab, actual)
            frame.locator(f'[data-tab="{view}"]').click()
            if view == "overview":
                if scenario == "stale":
                    expect(frame.locator("#camhero")).to_contain_text("Image unavailable")
                    expect(frame.locator("#mountain-stations .stale-label")).to_have_count(3)
                else:
                    expect(frame.locator("#camhero img")).to_be_visible()
            else:
                frame.get_by_role("button", name="Freezing outlook").click()
                dialog = frame.locator("#profile-detail")
                expect(dialog).to_be_visible()
                dialog.get_by_text("Stations and brackets").click()
            page.screenshot(path=REVIEW / filename, animations="disabled", quality=91)
            print(f"{filename} · all five tabs fit in {height - 96} px")
        finally:
            page.close()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH")) as browser:
            capture(browser, "freezing", "1080-overview-dark.jpg", "dark", 1080, "overview")
            capture(browser, "fresh", "900-overview-light.jpg", "light", 900, "overview")
            capture(browser, "stale", "900-stale-dark.jpg", "dark", 900, "overview")
            capture(browser, "freezing", "1080-freezing-detail-light.jpg", "light", 1080, "forecast")
