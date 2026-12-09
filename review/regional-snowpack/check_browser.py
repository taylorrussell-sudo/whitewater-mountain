"""Test touchscreen layouts and regenerate the snowpack preview screenshots."""

import argparse
import os
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from preview import REVIEW, loopback_origin, preview, wall_fixture

DOCK_HEIGHT = 96
VIEWPORTS = ((1920, 1080), (1920, 900), (390, 844), (320, 680))


def frame_for(page, origins, mode, wall):
    def allow_loopback(route):
        url = urlsplit(route.request.url)
        if f"{url.scheme}://{url.netloc}" in origins:
            route.continue_()
        else:
            route.abort()

    page.route("**/*", allow_loopback)
    page.clock.set_fixed_time(wall_fixture.weather_preview.NOW)
    suffix = "/#snowpack-page" if mode == "page" else "/"
    page.goto(origins[int(wall)] + suffix)
    if wall:
        return page.frame_locator('iframe[title="Whitewater Mountain"]')
    return page


def capture(page, name, enabled, *, full_page=False):
    if enabled:
        page.screenshot(path=REVIEW / (name + ".jpg"), quality=90,
                        full_page=full_page, animations="disabled")


def run_case(browser, origins, width, height, mode, theme, screenshots):
    wall = width == 1920
    page = browser.new_page(viewport={"width": width, "height": height}, is_mobile=not wall,
                            has_touch=True, timezone_id="America/Vancouver", reduced_motion="reduce")
    page_errors = []
    page.on("pageerror", lambda error: page_errors.append(str(error)))
    try:
        target = frame_for(page, origins, mode, wall)
        button = target.get_by_role("button", name="Season detail")
        expect(button).to_be_visible()
        if wall and theme == "light":
            page.add_style_tag(content="body{background:#eaf1f6}#dock{background:#f5fafd;color:#142d43}")
        target.locator("#theme").select_option(theme)
        expect(target.locator("html")).to_have_attribute("data-theme", theme)
        expect(target.locator("#reported-snow")).to_contain_text("Base depth")
        expect(target.locator(".regional-summary")).to_contain_text("B.C. Snow Survey")
        expect(target.locator("nav [data-tab]")).to_have_count(5)
        assert button.bounding_box()["height"] >= 44
        assert_fit(target, height, wall)
        screen = str(height) if wall else "phone"
        if mode == "dialog" and width != 320:
            capture(page, f"{screen}-overview-{theme}", screenshots, full_page=not wall)
        button.tap()
        detail = target.locator("#regional-snowpack")
        expect(detail).to_be_visible()
        expect(target.locator("#regional-title")).to_be_focused()
        expect(detail.locator("#regional-chart .regional-range")).to_have_count(3)
        assert detail.locator("#regional-chart .regional-current").count() >= 2
        expect(detail.locator("#regional-chart .regional-previous")).to_have_count(0)
        expect(detail.locator("#regional-date")).to_have_text("Dec 8 comparison")
        expect(detail.locator("#regional-time")).to_have_text("2026-12-08 · 00:00 UTC")

        metric = detail.get_by_role("button", name="SWE (mm)")
        season = detail.locator("#regional-season")
        slider = detail.get_by_role("slider")
        for control in (metric, season, slider, detail.locator("#regional-close")):
            assert control.bounding_box()["height"] >= 44
        metric.tap()
        expect(metric).to_have_attribute("aria-pressed", "true")
        expect(detail.locator("#regional-values")).to_contain_text("mm")
        season.select_option("0")
        expect(detail.locator("#regional-values")).to_contain_text("2025–26 · outside reference")
        assert detail.locator("#regional-chart .regional-previous").count() > 0
        if wall:
            chart_body = detail.locator(".regional-body").evaluate("node => [node.scrollHeight, node.clientHeight]")
            assert chart_body[0] == chart_body[1], (mode, height, chart_body)
        assert_fit(target, height, wall)
        if width != 320:
            capture(page, f"{screen}-{mode}-{theme}", screenshots, full_page=not wall and mode == "page")

        chart = detail.locator("#regional-chart")
        chart_box = chart.bounding_box()
        chart.tap(position={"x": chart_box["width"] * .75, "y": chart_box["height"] / 2})
        expect(detail.locator("#regional-time")).to_have_text("After fixture cutoff")
        slider.focus()
        slider.press("Home")
        expect(detail.locator("#regional-date")).to_have_text("Oct 1 comparison")
        expect(detail.locator("#regional-values")).to_contain_text("0 mm")
        slider.press("ArrowRight")
        expect(detail.locator("#regional-date")).to_have_text("Oct 2 comparison")
        slider.evaluate("node => { node.value = 41; node.dispatchEvent(new Event('input')); }")
        expect(detail.locator("#regional-time")).to_have_text("Observation missing")
        expect(detail.locator("#regional-dot")).to_be_hidden()
        slider.evaluate("node => { node.value = 151; node.dispatchEvent(new Event('input')); }")
        expect(detail.locator("#regional-time")).to_have_text("No Feb 29 this season")
        expect(detail.locator("#regional-sample")).to_contain_text("Need 10 years for reference")
        detail.locator("#regional-latest").tap()
        expect(detail.locator("#regional-date")).to_have_text("Dec 8 comparison")
        season.select_option("1")
        expect(detail.locator("#regional-values")).to_contain_text("2024–25 · in reference")
        season.select_option("2")
        expect(detail.locator("#regional-values")).to_contain_text("2023–24 · in reference")
        detail.get_by_text("Source and method", exact=True).tap()
        expect(detail.get_by_text("Whitewater’s base depth", exact=False)).to_be_visible()
        if mode == "dialog":
            page.keyboard.press("Escape")
        else:
            detail.locator("#regional-close").tap()
        expect(detail).to_be_hidden()
        expect(button).to_be_focused()
        target.get_by_role("button", name="Forecast", exact=True).tap()
        assert_fit(target, height, wall)
        forecast = target.get_by_role("button", name="Regional snowpack →")
        forecast.tap()
        expect(detail).to_be_visible()
        detail.locator("#regional-close").tap()
        expect(detail).to_be_hidden()
        expect(forecast).to_be_focused()
        assert not page_errors, page_errors
    finally:
        page.close()


def assert_fit(target, height, wall):
    if wall:
        extent = target.locator("#dashboard-scroll").evaluate(
            "node => [node.scrollHeight, node.clientHeight, node.scrollWidth, node.clientWidth]")
        assert extent == [height - DOCK_HEIGHT, height - DOCK_HEIGHT, 1920, 1920], extent
    else:
        assert target.evaluate("document.documentElement.scrollWidth <= innerWidth")


def check_wall_theme(browser, dashboard, wall):
    # Intercept the accepted parent origin so a Home Assistant process is unnecessary.
    page = browser.new_page(viewport={"width": 1920, "height": 900}, has_touch=True)
    home = "http://127.0.0.1:8123"
    origin = loopback_origin(dashboard)
    handler = f"""
      <script>
        let session;
        function applyTheme(theme) {{
          const mountain = document.querySelector('iframe');
          mountain.contentWindow.postMessage({{
            type: 'russell-wall-theme-state', version: 1, sessionId: session, effectiveTheme: theme,
          }}, '{origin}');
        }}
        addEventListener('message', event => {{
          if (event.origin !== '{origin}' || event.data?.type !== 'russell-wall-theme-ready') return;
          session = event.data.sessionId;
          applyTheme('dark');
        }});
      </script>
    """
    shell = wall.wall_markup.replace("__DASHBOARD_ORIGIN__", origin).replace("</body>", handler + "</body>")

    def allow_parent(route):
        response = route.fetch()
        headers = response.headers.copy()
        policy = headers["content-security-policy"]
        headers["content-security-policy"] = policy.replace(loopback_origin(wall), home)
        route.fulfill(response=response, headers=headers)

    try:
        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
        page.route(home + "/", lambda route: route.fulfill(body=shell, content_type="text/html"))
        page.route(origin + "/", allow_parent)
        page.goto(home + "/")
        frame = page.frame_locator('iframe[title="Whitewater Mountain"]')
        expect(frame.locator("label[for=theme]")).to_be_hidden()
        frame.get_by_role("button", name="Season detail").tap()
        band = frame.locator(".regional-range").first
        expect(band).to_have_css("fill", "rgb(37, 75, 100)")
        page.evaluate("applyTheme('light')")
        expect(frame.locator("html")).to_have_attribute("data-theme", "light")
        expect(band).to_have_css("fill", "rgb(214, 232, 242)")
        print("PASS wall parent theme changes with detail open", flush=True)
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true", help="Save representative full-size screenshots")
    args = parser.parse_args()
    with preview() as (dashboard, wall), sync_playwright() as playwright, playwright.chromium.launch(
        executable_path=os.environ.get("CHROMIUM_PATH")
    ) as browser:
        check_wall_theme(browser, dashboard, wall)
        origins = loopback_origin(dashboard), loopback_origin(wall)
        for width, height in VIEWPORTS:
            for theme in ("dark", "light"):
                for mode in ("dialog", "page"):
                    run_case(browser, origins, width, height, mode, theme, args.capture)
                    print(f"PASS {width}×{height} {theme} {mode}", flush=True)


if __name__ == "__main__":
    main()
