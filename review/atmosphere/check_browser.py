"""Check both offline atmospheric layouts and capture the fixture review."""

import argparse
import os

from playwright.sync_api import expect, sync_playwright

from preview import REVIEW, origin, preview, wall_fixture


def check(browser, app, wall, theme, size, width, height, capture=False):
    embedded = size != "phone"
    page = browser.new_page(viewport={"width": width, "height": height}, has_touch=True,
                            is_mobile=not embedded, reduced_motion="reduce")
    errors = []
    outside = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    origins = (origin(app) + "/", origin(wall) + "/")
    def intercept(route):
        if route.request.url.startswith(origins):
            route.continue_()
        else:
            outside.append(route.request.url)
            route.abort()

    page.route("**/*", intercept)
    page.clock.set_fixed_time(wall_fixture.weather_preview.NOW)

    def shot(label):
        if capture:
            page.screenshot(path=REVIEW / f"{size}-{label}-{theme}.jpg", quality=86,
                            full_page=not embedded and label == "overview")

    try:
        page.goto(origin(wall) if embedded else origin(app))
        target = page.frame_locator("iframe") if embedded else page
        target.locator("#theme").select_option(theme)
        expect(target.locator("html")).to_have_attribute("data-theme", theme)
        mountain = target.locator("#atmos-mountain")
        expect(mountain).to_contain_text("≈1,668 / ≈2,172 gpm")
        expect(mountain.locator(".station-label")).to_have_count(4)
        expect(target.locator("#atmos-stations")).to_be_visible()
        assert target.locator("nav [data-tab]").count() == 5
        if embedded:
            actual = target.locator("#dashboard-scroll").evaluate("el => el.scrollHeight - el.clientHeight")
            assert actual <= 2, f"Overview scrolls {actual}px at {size}"
        assert target.locator("body").evaluate("el => el.scrollWidth <= el.clientWidth")
        shot("overview")

        opener = target.locator("#overview button[data-open-detail='profile-detail']")
        opener.tap()
        dialog = target.locator("#profile-detail")
        expect(dialog).to_be_visible()
        expect(dialog.get_by_role("heading", name="Atmospheric detail")).to_be_visible()
        chart = dialog.locator("#atmos-chart-area")
        expect(chart).to_contain_text("warm layer sits between colder layers")
        expect(chart.locator(".atmos-root-line")).to_have_count(2)
        expect(dialog.locator("#atmos-surface")).to_contain_text("Near freezing (dry-bulb and wet-bulb)")
        expect(dialog.locator("#atmos-surface")).to_contain_text("the station-based 0°C estimate is disabled")
        body = dialog.locator(".detail-body")
        assert body.evaluate("el => el.scrollWidth <= el.clientWidth")
        if embedded:
            # 900p and 1080p detail can scroll internally and must clear the dock.
            dialog_box = dialog.bounding_box()
            assert dialog_box["y"] + dialog_box["height"] <= height - 96 + 2
        shot("shared")

        next_button = dialog.get_by_role("button", name="Next valid hour")
        previous_button = dialog.get_by_role("button", name="Previous valid hour")
        hour = dialog.locator("#atmos-hour")
        example = dialog.get_by_label("Example")
        for control in (next_button, previous_button, hour, example, dialog.locator(".atmos-evidence summary"),
                        dialog.get_by_label("Review layout"), dialog.get_by_role("button", name="Close")):
            bounds = control.bounding_box()
            assert bounds["height"] >= 44 and bounds["width"] >= 44
        next_button.tap()
        expect(hour).to_have_value("1")
        expect(chart).to_contain_text("18:00 UTC")
        previous_button.tap()
        expect(hour).to_have_value("0")

        for fixture, label in (
            ("single", "resolves a 0°C feature"),
            ("multiple", "more than once"),
            ("cold", "Sampled air below 0°C"),
            ("warm", "Sampled air above 0°C"),
            ("subzero", "Subzero inversion"),
            ("gap", "Gaps within range"),
            ("terrain", "1,750–5,650 gpm"),
            ("lower", "2,280–5,650 gpm"),
            ("zero", "1,750–2,010 gpm"),
            ("stations", "Atmospheric profile unavailable"),
            ("stale", "warm layer sits between colder layers"),
            ("timing", "warm layer sits between colder layers"),
        ):
            example.select_option(fixture)
            expect(chart).to_contain_text(label)
            surface = dialog.locator("#atmos-surface")
            if fixture == "stations":
                expect(surface).to_contain_text("Provisional positive mountain–valley contrast")
                expect(chart.locator(".atmos-trace")).to_have_count(0)
            if fixture == "stale":
                expect(surface).to_contain_text("comparison withheld · stale")
            if fixture == "timing":
                expect(surface).to_contain_text("more than 30 min apart")

        example.select_option("gap")
        expect(chart.locator(".atmos-trace")).to_have_count(2)
        expect(chart.locator(".atmos-root-line")).to_have_count(1)
        dialog.get_by_label("Review layout").select_option("separate")
        expect(dialog.get_by_role("heading", name="Freezing-level outlook")).to_be_visible()
        expect(dialog.locator("#atmos-surface")).to_have_count(0)
        body.evaluate("el => el.scrollTo(0, 0)")
        shot("separate")
        supporting = dialog.locator(".atmos-evidence summary")
        supporting.focus()
        page.keyboard.press("Enter")
        expect(dialog.locator(".atmos-evidence")).to_have_attribute("open", "")
        expect(dialog.locator("#atmos-evidence")).to_contain_text("Missing samples · 800 hPa")
        dialog.get_by_role("button", name="Surface temperatures").tap()
        separate = target.locator("#inversion-detail")
        expect(separate).to_be_visible()
        expect(separate.locator("#atmos-surface")).to_contain_text("Canadian HRDPS")
        shot("surface")
        separate.get_by_role("button", name="Close").tap()
        expect(dialog).to_be_visible()
        expect(dialog.get_by_role("button", name="Surface temperatures")).to_be_focused()
        page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        expect(opener).to_be_focused()
        target.get_by_role("button", name="Forecast", exact=True).tap()
        target.locator("#forecast [data-open-detail='inversion-detail']").tap()
        expect(separate).to_be_visible()
        separate.get_by_role("button", name="Close").tap()
        expect(dialog).to_be_hidden()
        assert not errors, errors
        assert not outside, outside
    finally:
        page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true")
    args = parser.parse_args()
    with (preview() as (app, wall), sync_playwright() as playwright,
          playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH")) as browser):
        for theme in ("dark", "light"):
            for size, width, height in (("1080", 1920, 1080), ("900", 1920, 900), ("phone", 390, 844)):
                check(browser, app, wall, theme, size, width, height, capture=args.capture)
        check(browser, app, wall, "dark", "phone", 320, 740)
    print("Atmospheric fixtures, both layouts, touch, keyboard, themes and viewport checks passed.")
