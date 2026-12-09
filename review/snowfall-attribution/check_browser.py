"""Check the offline Forecast flow and capture wall and mobile review images."""

import os

from playwright.sync_api import expect, sync_playwright

from preview import REVIEW, origin, preview, wall_fixture


def check(browser, app, wall, theme, width, height, *, capture=False):
    embedded = width == 1920
    page = browser.new_page(viewport={"width": width, "height": height}, has_touch=True,
                            is_mobile=not embedded, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    local_origins = {origin(app), origin(wall)}
    page.route("**/*", lambda route: route.continue_() if
               any(route.request.url.startswith(host + "/") for host in local_origins) else route.abort())
    page.clock.set_fixed_time(wall_fixture.weather_preview.NOW)
    try:
        page.goto(origin(wall) if embedded else origin(app))
        target = page.frame_locator("iframe") if embedded else page
        target.locator("#theme").select_option(theme)
        expect(target.locator("html")).to_have_attribute("data-theme", theme)
        expect(target.locator("#overview")).to_be_visible()
        panel = target.locator("#snow-attribution-review")
        expect(panel).to_be_hidden()
        target.get_by_role("button", name="Forecast", exact=True).click()
        opener = target.locator('[data-open-detail="snow-detail"]')
        opener.click()
        dialog = target.locator("#snow-detail")
        expect(panel).to_be_visible()
        select = panel.get_by_label("Example")
        expect(select.locator("option")).to_have_count(7)
        expect(panel).to_contain_text("Mostly precipitation phase")
        expect(panel).to_contain_text("+8.4 cm")
        expect(panel).to_contain_text("near-freezing wet-bulb")
        summary = panel.locator("summary")
        for control in (select, summary, dialog.get_by_role("button", name="Close")):
            assert control.bounding_box()["height"] >= 44
        detail = dialog.locator(".detail-body")
        assert detail.evaluate("el => el.scrollWidth <= el.clientWidth")
        if capture and embedded:
            summary.click()
            expect(panel).to_contain_text("Same-cell elevation test")
            page.screenshot(path=REVIEW / f"wall-{theme}.jpg", quality=90)
        elif capture:
            page.screenshot(path=REVIEW / f"mobile-{theme}.jpg", quality=90)

        for case, indicator in (
            ("cold", "Models broadly agree"),
            ("amount", "Mostly precipitation amount"),
            ("warm", "Mostly precipitation phase"),
            ("conversion", "Several factors"),
            ("missing", "Incomplete snowfall comparison"),
            ("complex", "complex precipitation conditions"),
        ):
            select.select_option(case)
            expect(panel).to_contain_text(indicator)
        summary.focus()
        page.keyboard.press("Enter")
        expect(panel.locator("details")).to_have_attribute("open", "")
        expect(panel).to_contain_text("1850 gpm and 2300 gpm")
        expect(panel).to_contain_text("GFS 0.25° · separate forecast")
        assert detail.evaluate("el => el.scrollWidth <= el.clientWidth")
        page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        expect(opener).to_be_focused()
        assert not errors, errors
    finally:
        page.close()


if __name__ == "__main__":
    with (preview() as (app, wall), sync_playwright() as playwright,
          playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH")) as browser):
        for theme in ("dark", "light"):
            check(browser, app, wall, theme, 1920, 1080, capture=True)
            check(browser, app, wall, theme, 390, 844, capture=True)
        check(browser, app, wall, "dark", 320, 740)
    print("Forecast detail, 7 fixtures, keyboard, themes and responsive checks passed.")
