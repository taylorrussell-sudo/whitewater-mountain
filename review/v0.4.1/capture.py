"""Recreate the review PNGs with Chromium and loopback fixtures."""

import os
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from preview import REVIEW, loopback_origin, wall_preview, weather_preview

STILL_FIXTURES = REVIEW.parents[1] / "mountain_service" / "camera_fixtures"
WEBCAM_HOST = "webcams.skiwhitewater.com"
CAMERAS = {"lodge", "summit", "glory", "weatherstick", "raven"}


def capture(page, filename):
    page.screenshot(path=REVIEW / filename, animations="disabled")


def allow_only_preview_traffic(page, *origins):
    def handle(route):
        url = urlsplit(route.request.url)
        parts = url.path.split("/")
        if (url.scheme == "https" and url.netloc == WEBCAM_HOST and len(parts) == 4
                and parts[1] == "webcams" and parts[2] in CAMERAS and parts[3] == "current.jpg"):
            route.fulfill(path=STILL_FIXTURES / (parts[2] + ".webp"), content_type="image/webp")
        elif any(route.request.url.startswith(origin + "/") for origin in origins):
            route.continue_()
        else:
            route.abort()

    page.route("**/*", handle)
    page.clock.set_fixed_time(weather_preview.NOW)


def wall_captures(browser):
    with wall_preview("fresh", 0, 0, whitewater_webcams=True) as (dashboard, wall):
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, reduced_motion="reduce")
        allow_only_preview_traffic(page, loopback_origin(dashboard), loopback_origin(wall))
        page.goto(loopback_origin(wall))
        mountain = page.frame_locator('iframe[title="Whitewater Mountain"]')
        expect(mountain.locator("#powdercards")).to_contain_text("22")
        expect(mountain.locator("#camhero img")).to_be_visible()
        for panel in mountain.locator("#metrics, #overview .card").all():
            expect(panel).to_be_in_viewport(ratio=0.99)
        capture(page, "wall-overview.png")

        mountain.get_by_role("button", name="Webcams", exact=True).click()
        expect(mountain.locator("#refresh-images")).to_be_enabled()
        expect(mountain.locator("#road-frame img")).to_be_visible()
        expect(mountain.locator("#gallery-frame img")).to_be_visible()
        expect(mountain.locator("#gallery-frame .camera-capture-note")).to_contain_text("Capture time unavailable")
        expect(mountain.locator("#gallery-links")).to_be_in_viewport(ratio=0.99)
        capture(page, "wall-webcams.png")

        mountain.locator("#gallery-frame [data-enlarge]").click()
        camera_dialog = mountain.locator("#camera-dialog")
        expect(camera_dialog.locator("img")).to_be_visible()
        capture(page, "wall-enlarged.png")
        camera_dialog.get_by_role("button", name="Close").click()

        mountain.get_by_role("link", name="Open Whitewater webcam gallery").click()
        expect(mountain.get_by_role("dialog")).to_be_visible()
        capture(page, "wall-external-link.png")
        mountain.get_by_role("dialog").get_by_role("button", name="Close").click()

        mountain.get_by_role("button", name="Info", exact=True).click()
        scroll_area = mountain.locator("#dashboard-scroll")
        scroll_area.evaluate("area => { area.scrollTop = area.scrollHeight; }")
        capture(page, "wall-scroll-end.png")
        page.close()


def phone_captures(browser):
    with wall_preview("fresh", 0, 0, whitewater_webcams=True) as (dashboard, _):
        page = browser.new_page(viewport={"width": 430, "height": 932}, reduced_motion="reduce",
                                is_mobile=True, has_touch=True, device_scale_factor=1)
        origin = loopback_origin(dashboard)
        allow_only_preview_traffic(page, origin)
        page.goto(origin)
        # Keep the transient touch highlight out of the review captures.
        page.add_style_tag(content="* { -webkit-tap-highlight-color: transparent; }")
        page.get_by_label("Theme").select_option("light")
        page.get_by_role("button", name="Webcams", exact=True).tap()
        page.locator("#gallery-chips").get_by_role("button", name="Summit", exact=True).tap()
        expect(page.locator("#gallery-frame img")).to_be_visible()
        expect(page.locator("#refresh-images")).to_be_enabled()
        page.locator("#gallery-tools").evaluate(
            "tools => window.scrollBy(0, Math.max(0, tools.getBoundingClientRect().bottom - innerHeight + 16))"
        )
        capture(page, "phone-webcams.png")

        page.locator("#gallery-frame [data-enlarge]").tap()
        camera_dialog = page.locator("#camera-dialog")
        expect(camera_dialog.locator("img")).to_be_visible()
        capture(page, "phone-enlarged.png")
        camera_dialog.get_by_role("button", name="Close").tap()
        page.get_by_label("Theme").select_option("dark")
        page.set_viewport_size({"width": 932, "height": 430})
        page.locator("#gallery-frame [data-enlarge]").tap()
        expect(camera_dialog.get_by_role("button", name="Close")).to_be_in_viewport()
        expect(camera_dialog.get_by_role("link", name="Official camera still")).to_be_in_viewport()
        capture(page, "phone-landscape.png")
        page.close()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        with playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH")) as browser:
            wall_captures(browser)
            phone_captures(browser)
