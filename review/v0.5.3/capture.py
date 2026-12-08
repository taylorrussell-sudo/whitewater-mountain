"""Capture the candidate with weather and cameras from the existing synthetic fixtures."""

import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

REVIEW = Path(__file__).resolve().parent
sys.path.insert(0, str(REVIEW.parent / "v0.4.1"))
from capture import allow_only_preview_traffic, loopback_origin, wall_preview

TABS = ("overview", "forecast", "webcams", "avalanche", "sources")


def select_theme(target, theme):
    target.locator("#theme").select_option(theme)
    expect(target.locator("html")).to_have_attribute("data-theme", theme)


def save(page, name, *, full_page=False):
    page.screenshot(path=REVIEW / (name + ".jpg"), animations="disabled",
                    quality=92, full_page=full_page)


def wall_captures(browser, origins, height, theme):
    page = browser.new_page(viewport={"width": 1920, "height": height},
                            has_touch=True, reduced_motion="reduce")
    try:
        allow_only_preview_traffic(page, *origins)
        page.goto(origins[1])
        frame = page.frame_locator('iframe[title="Whitewater Mountain"]')
        expect(frame.locator("#forecast-model")).to_contain_text("IFS + HRDPS")
        expect(frame.locator("#camhero img")).to_be_visible()
        select_theme(frame, theme)
        if theme == "light":
            page.add_style_tag(content="body{background:#eaf1f6}#dock{background:#f5fafd;color:#142d43}")
        for tab in TABS:
            frame.locator(f'[data-tab="{tab}"]').click()
            extent = frame.locator("#dashboard-scroll").evaluate(
                "node => [node.scrollHeight, node.clientHeight, node.scrollWidth, node.clientWidth]")
            assert extent == [height - 96, height - 96, 1920, 1920], (height, theme, tab, extent)
            if tab in ("overview", "forecast"):
                save(page, f"{height}-{tab}-{theme}")
    finally:
        page.close()


def phone_captures(browser, origin, theme):
    page = browser.new_page(viewport={"width": 390, "height": 844},
                            has_touch=True, is_mobile=True, reduced_motion="reduce")
    try:
        allow_only_preview_traffic(page, origin)
        page.goto(origin)
        expect(page.locator("#profile .gfs-floor")).to_have_count(1)
        select_theme(page, theme)
        for tab in ("overview", "forecast"):
            page.locator(f'[data-tab="{tab}"]').click()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (theme, tab)
            save(page, f"phone-{tab}-{theme}", full_page=True)
    finally:
        page.close()


if __name__ == "__main__":
    with sync_playwright() as playwright, wall_preview(
        "fresh", 0, 0, whitewater_webcams=True
    ) as (dashboard, wall), playwright.chromium.launch(
        executable_path=os.environ.get("CHROMIUM_PATH")
    ) as browser:
        origins = loopback_origin(dashboard), loopback_origin(wall)
        for theme in ("light", "dark"):
            for height in (1080, 900):
                wall_captures(browser, origins, height, theme)
            phone_captures(browser, origins[0], theme)
