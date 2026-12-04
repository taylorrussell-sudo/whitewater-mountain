"""Capture the correction sprint against the isolated synthetic wall fixture."""

import os
from pathlib import Path
import sys

from playwright.sync_api import expect, sync_playwright

REVIEW = Path(__file__).resolve().parent
sys.path.insert(0, str(REVIEW.parent / "v0.4.1"))
from capture import allow_only_preview_traffic, loopback_origin, wall_preview

TABS = ("overview", "forecast", "webcams", "avalanche", "sources")


def capture(browser):
    with wall_preview("fresh", 0, 0, whitewater_webcams=True) as (weather, wall):
        origins = loopback_origin(weather), loopback_origin(wall)
        for height, theme in [(1080, "dark"), (1080, "light"), (900, "dark"), (720, "dark")]:
            page = browser.new_page(viewport={"width": 1920, "height": height},
                                    has_touch=True, reduced_motion="reduce")
            allow_only_preview_traffic(page, *origins)
            page.goto(origins[1])
            mountain = page.frame_locator('iframe[title="Whitewater Mountain"]')
            expect(mountain.locator("#reported-snow dd")).to_have_text(["17 cm", "22 cm", "65 cm"])
            mountain.locator("#theme").select_option(theme)
            if theme == "light":
                page.add_style_tag(content="body{background:#eaf1f6}#dock{background:#f5fafd;color:#142d43}")
            for tab in TABS:
                mountain.locator(f'[data-tab="{tab}"]').click()
                if tab == "webcams":
                    expect(mountain.locator("#gallery-frame img")).to_be_visible()
                if tab == "overview":
                    expect(mountain.locator("#camhero img")).to_be_visible()
                scroller = mountain.locator("#dashboard-scroll")
                width, client_width, content, available = scroller.evaluate(
                    "node => [node.scrollWidth, node.clientWidth, node.scrollHeight, node.clientHeight]")
                assert width == client_width, (height, tab, width, client_width)
                if height >= 900:
                    assert content == available, (height, tab, content, available)
                print(f"{height} {theme} {tab}: {content}/{available} px")
                page.screenshot(path=REVIEW / f"{height}-{tab}-{theme}.jpg", quality=92)
            page.close()

        page = browser.new_page(viewport={"width": 1920, "height": 1080}, reduced_motion="reduce")
        allow_only_preview_traffic(page, *origins)

        def no_crossing(route):
            response = route.fetch()
            payload = response.json()
            payload["sources"]["freezing_profile"]["data"]["crossings"][0] = []
            route.fulfill(response=response, json=payload)

        page.route("**/v1/weather", no_crossing)
        page.goto(origins[1])
        mountain = page.frame_locator('iframe[title="Whitewater Mountain"]')
        mountain.locator("#theme").select_option("dark")
        expect(mountain.locator("#profile .freeze-state")).to_have_text("No crossing detected")
        expect(mountain.locator("#camhero img")).to_be_visible()
        page.screenshot(path=REVIEW / "1080-overview-no-crossing.jpg", quality=92)
        page.close()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH")) as browser:
            capture(browser)
