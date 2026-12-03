"""Capture the design review using the existing isolated synthetic wall fixture."""

import os
from pathlib import Path
import sys

from playwright.sync_api import expect, sync_playwright

REVIEW = Path(__file__).resolve().parent
sys.path.insert(0, str(REVIEW.parent / "v0.4.1"))
from capture import allow_only_preview_traffic, loopback_origin, wall_preview


def capture(browser):
    with wall_preview("fresh", 0, 0, whitewater_webcams=True) as (dashboard, wall):
        origins = loopback_origin(dashboard), loopback_origin(wall)
        for width, height, label in [(1920, 1080, "wall"), (1920, 900, "iframe-900"),
                                     (1920, 720, "iframe-720"), (390, 844, "phone")]:
            mobile = label == "phone"
            with browser.new_page(viewport={"width": width, "height": height}, has_touch=True,
                                  is_mobile=mobile, reduced_motion="reduce") as page:
                allow_only_preview_traffic(page, *origins)
                if mobile:
                    page.goto(origins[0])
                    mountain = page
                else:
                    page.goto(origins[1])
                    mountain = page.frame_locator('iframe[title="Whitewater Mountain"]')
                expect(mountain.locator("#reported-snow dd")).to_have_text(["17 cm", "22 cm", "65 cm"])
                expect(mountain.locator("#camhero img")).to_be_visible()
                for theme in ("light", "dark"):
                    mountain.locator("#theme").select_option(theme)
                    if not mobile:
                        page.add_style_tag(content=(
                            "body{background:#eaf1f6}#dock{background:#f5fafd;color:#142d43;border-color:#cfdee8}"
                            "#dock button[aria-current=page]{background:#e1eff8;color:#00658e;border-color:#b1d0e3}"
                            if theme == "light" else
                            "body{background:#0d1b28}#dock{background:#172630;color:#edf5f8;border-color:#425866}"
                            "#dock button[aria-current=page]{background:#2a4554;color:#a6e8fb;border-color:#496976}"
                        ))
                    page.screenshot(path=REVIEW / f"{label}-{theme}.png", full_page=mobile)
                if label in ("wall", "phone"):
                    mountain.get_by_role("button", name="Webcams", exact=True).click()
                    expect(mountain.locator("#gallery-frame img")).to_be_visible()
                    mountain.locator("#gallery-frame [data-enlarge]").click()
                    modal = mountain.locator("#camera-dialog")
                    modal.get_by_role("button", name="Next camera").click()
                    expect(modal.get_by_role("heading", name="Summit")).to_be_visible()
                    expect(modal.locator("img")).to_be_visible()
                    page.screenshot(path=REVIEW / f"{label}-gallery-dark.png")
                    if mobile:
                        page.set_viewport_size({"width": 844, "height": 390})
                        expect(modal.get_by_role("button", name="Close")).to_be_in_viewport()
                        page.screenshot(path=REVIEW / "phone-landscape-gallery-dark.png")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH")) as browser:
            capture(browser)
