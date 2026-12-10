"""Browser checks with a cross-origin fixture iframe and a parent navigation dock."""

import os
from functools import partial
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest import TestCase

from playwright.sync_api import expect, sync_playwright

from test_dashboard import QuietHandler, ROOT


class WallShellHandler(QuietHandler):
    def do_GET(self):
        fragment = "#dock-clearance=78" if self.path == "/custom-clearance" else ""
        shell = f"""<!doctype html>
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <style>
              body {{ margin: 0 }}
              iframe {{ display: block; width: 100%; height: 100dvh; border: 0 }}
              nav {{ position: fixed; height: 72px; inset: auto 0 0; background: #253545 }}
            </style>
            <main id="view"></main>
            <nav aria-label="Home Assistant fixture dock">
              <button id="mountain">Mountain</button><button id="home">Home</button>
              <button id="remove">Remove view</button>
            </nav>
            <template id="frame-template">
              <iframe title="Mountain dashboard" src="{self.server.dashboard_url}{fragment}"
                allow="fullscreen"
                sandbox="allow-forms allow-popups allow-pointer-lock allow-same-origin allow-scripts allow-modals allow-downloads"></iframe>
            </template>
            <script>
              const view = document.getElementById('view');
              const template = document.getElementById('frame-template');
              function showMountain() {{
                if (!view.firstElementChild) view.appendChild(template.content.cloneNode(true));
                view.hidden = false;
              }}
              document.getElementById('mountain').onclick = showMountain;
              document.getElementById('home').onclick = () => view.hidden = true;
              document.getElementById('remove').onclick = () => view.replaceChildren();
              showMountain();
            </script>""".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(shell)))
        self.end_headers()
        self.wfile.write(shell)


class HomeAssistantViewTest(TestCase):
    @classmethod
    def setUpClass(cls):
        dashboard = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=ROOT))
        wall = ThreadingHTTPServer(("127.0.0.1", 0), WallShellHandler)
        cls.dashboard_url = wall.dashboard_url = f"http://127.0.0.1:{dashboard.server_port}/index.html"
        cls.shell_url = f"http://127.0.0.1:{wall.server_port}"
        for server in (dashboard, wall):
            Thread(target=server.serve_forever, daemon=True).start()
            cls.addClassCleanup(server.server_close)
            cls.addClassCleanup(server.shutdown)
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        if os.environ.get("WHITEWATER_TEST_WEBKIT") == "1":
            cls.browser = playwright.webkit.launch()
        else:
            cls.browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def open_shell(self, width=1920, height=1080, fragment="", is_mobile=False):
        page = self.browser.new_page(viewport={"width": width, "height": height},
                                     has_touch=True, is_mobile=is_mobile)
        self.addCleanup(page.close)
        page.add_init_script("""
            if (location.pathname === '/index.html') {
              window.mountainEntries = 0;
              document.addEventListener('mountain-view-enter', () => window.mountainEntries++);
              document.addEventListener('DOMContentLoaded', () => {
                new IntersectionObserver(([entry]) => {
                  window.fixtureFrameVisible = entry.isIntersecting;
                }).observe(document.getElementById('dashboard-scroll'));
              });
            }
        """)
        page.goto(self.shell_url + ("/custom-clearance" if fragment else "/"))
        frame = page.frame(url=self.dashboard_url + fragment)
        frame.wait_for_function("window.mountainEntries === 1")
        return page, frame

    def test_initial_entry_retained_view_and_recreated_iframe(self):
        page, frame = self.open_shell()
        frame.evaluate("window.testActiveRealm = true")
        page.get_by_role("button", name="Home", exact=True).click()
        # An iframe with display:none can stop scheduling animation-frame callbacks.
        frame.wait_for_function("window.fixtureFrameVisible === false", polling=50)
        self.assertEqual(frame.evaluate("document.visibilityState"), "visible")
        self.assertEqual(frame.evaluate("window.mountainEntries"), 1)

        page.get_by_role("button", name="Mountain").click()
        frame.wait_for_function("window.mountainEntries === 2")
        self.assertTrue(frame.evaluate("window.testActiveRealm"))
        frame.evaluate("window.dispatchEvent(new Event('focus'))")
        self.assertEqual(frame.evaluate("window.mountainEntries"), 2)

        page.get_by_role("button", name="Remove view").click()
        expect(page.locator("iframe")).to_have_count(0)
        with page.expect_event(
            "framenavigated", predicate=lambda candidate: candidate.url == self.dashboard_url
        ) as event:
            page.get_by_role("button", name="Mountain").click()
        new_frame = event.value
        new_frame.wait_for_function("window.mountainEntries === 1")
        self.assertIsNone(new_frame.evaluate("window.testActiveRealm"))

    def test_visibility_and_page_restore_do_not_duplicate_entry(self):
        _, frame = self.open_shell()
        frame.evaluate("""() => {
            Object.defineProperty(document, 'visibilityState', {get: () => window.fixtureVisibility});
            window.fixtureVisibility = 'hidden';
            document.dispatchEvent(new Event('visibilitychange'));
            window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}));
        }""")
        self.assertEqual(frame.evaluate("window.mountainEntries"), 1)
        frame.evaluate("""() => {
            window.fixtureVisibility = 'visible';
            document.dispatchEvent(new Event('visibilitychange'));
            window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}));
        }""")
        self.assertEqual(frame.evaluate("window.mountainEntries"), 2)
        frame.evaluate("""() => {
            window.dispatchEvent(new PageTransitionEvent('pagehide', {persisted: true}));
            window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}));
        }""")
        self.assertEqual(frame.evaluate("window.mountainEntries"), 3)

    def test_wall_external_source_and_dock_remain_in_same_view(self):
        page, frame = self.open_shell()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        frame.get_by_role("button", name="Weather & Avalanche").click()
        source = frame.get_by_role("link", name="Official bulletin")
        source.press("Enter")
        dialog = frame.get_by_role("dialog", name="External source")
        expect(dialog).to_be_visible()
        source_address = "https://avalanche.ca/en/map"
        address = dialog.get_by_role("textbox", name="Source address")
        expect(address).to_have_value(source_address)
        self.assertEqual(page.context.pages, [page])
        self.assertEqual(page.url, self.shell_url + "/")
        self.assertLess(dialog.bounding_box()["y"] + dialog.bounding_box()["height"],
                        page.get_by_role("navigation").bounding_box()["y"])
        dialog.get_by_role("button", name="Copy link").click()
        expect(dialog.get_by_role("status")).to_have_text("Link copied.")
        dialog.get_by_role("button", name="Close").press("Escape")
        expect(dialog).to_be_hidden()
        expect(source).to_be_focused()

        source.click(button="middle")
        expect(dialog).to_be_visible()
        frame.evaluate("""() => {
            Object.defineProperty(navigator, 'clipboard', {value: undefined});
            document.execCommand = () => false;
        }""")
        dialog.get_by_role("button", name="Copy link").click()
        expect(dialog.get_by_role("status")).to_have_text(
            "Address selected. Use your device’s Copy command."
        )
        self.assertEqual(address.evaluate("node => node.selectionEnd"), len(source_address))
        page.get_by_role("button", name="Home", exact=True).click()
        expect(page.locator("#view")).to_be_hidden()
        self.assertEqual(page.context.pages, [page])
        self.assertEqual(errors, [])

    def test_embedded_scroll_clearance_and_mobile_layout(self):
        for width, height, clearance, fragment in ((1920, 1080, 96, ""), (390, 844, 78, "#dock-clearance=78")):
            with self.subTest(width=width):
                page, frame = self.open_shell(width, height, fragment, is_mobile=width < 640)
                frame.locator("#theme").select_option("light")
                expect(frame.locator("html")).to_have_attribute("data-theme", "light")
                frame.get_by_role("button", name="Sources").click()
                scroller = frame.locator("#dashboard-scroll")
                self.assertAlmostEqual(scroller.bounding_box()["height"], height - clearance, delta=1)
                expect(frame.locator("#method-detail")).to_be_hidden()
                frame.get_by_role("button", name="Sources and methodology").click()
                detail = frame.locator("#method-detail .detail-body")
                self.assertTrue(detail.evaluate("node => node.scrollHeight > node.clientHeight"))
                detail.evaluate("node => node.scrollTop = node.scrollHeight")
                frame.locator("#method-detail").get_by_role("button", name="Close").click()
                self.assertTrue(scroller.evaluate("node => node.scrollWidth <= node.clientWidth"))
                scroller.evaluate("node => node.scrollTo(0, node.scrollHeight)")
                footer = frame.locator("footer").bounding_box()
                self.assertLessEqual(footer["y"] + footer["height"], height - clearance + 1)
                self.assertEqual(page.evaluate("window.scrollY"), 0)
                self.assertEqual(frame.evaluate("window.scrollY"), 0)
                frame.evaluate("document.querySelector('[data-tab=overview]').click()")
                self.assertEqual(scroller.evaluate("node => node.scrollTop"), 0)
                page.get_by_role("button", name="Home", exact=True).click()
                expect(page.locator("#view")).to_be_hidden()

    def test_primary_wall_tabs_fit_and_reduced_frames_keep_content_reachable(self):
        for height in (1080, 900, 720):
            page, frame = self.open_shell(1920, height)
            scroller = frame.locator("#dashboard-scroll")
            for tab in ("overview", "forecast", "webcams", "avalanche", "sources"):
                with self.subTest(height=height, tab=tab):
                    frame.locator(f'[data-tab="{tab}"]').click()
                    sizes = scroller.evaluate("node => [node.scrollHeight, node.clientHeight, node.scrollWidth, node.clientWidth]")
                    self.assertLessEqual(sizes[2], sizes[3])
                    if height >= 900:
                        self.assertLessEqual(sizes[0], sizes[1])
                    scroller.evaluate("node => node.scrollTop = node.scrollHeight")
                    footer = frame.locator("footer").bounding_box()
                    self.assertLessEqual(footer["y"] + footer["height"], height - 96 + 1)
                    self.assertEqual(page.evaluate("window.scrollY"), 0)

    def test_enlarged_camera_touch_and_dock_clearance(self):
        for width, height, theme in ((1920, 1080, "dark"), (390, 844, "light"), (844, 390, "dark")):
            with self.subTest(width=width, height=height):
                page, frame = self.open_shell(width, height, is_mobile=width != 1920)
                frame.locator("#theme").select_option(theme)
                expect(frame.locator("html")).to_have_attribute("data-theme", theme)
                frame.get_by_role("button", name="Webcams").tap()

                targets = frame.locator("nav button, #gallery-chips button")
                for button in targets.all():
                    box = button.bounding_box()
                    self.assertGreaterEqual(box["width"], 44)
                    self.assertGreaterEqual(box["height"], 44)
                self.assertGreaterEqual(targets.first.evaluate("button => parseFloat(getComputedStyle(button.parentElement).columnGap)"), 6)
                self.assertGreaterEqual(frame.locator("#gallery-chips").evaluate("group => parseFloat(getComputedStyle(group).gap)"), 8)

                image_button = frame.locator("#gallery-frame [data-enlarge]")
                expect(image_button).to_be_visible()
                image_dimensions = """image => {
                    const fit = Math.min(image.clientWidth / image.naturalWidth,
                                         image.clientHeight / image.naturalHeight);
                    return [image.naturalWidth * fit, image.naturalHeight * fit];
                }"""
                preview_dimensions = image_button.locator("img").evaluate(image_dimensions)
                image_button.tap()
                modal = frame.locator("#camera-dialog")
                expect(modal.locator("img")).to_be_visible()
                self.assertTrue(modal.evaluate("node => node.scrollHeight <= node.clientHeight + 1"))
                for button in modal.locator("button:visible").all():
                    self.assertGreaterEqual(button.bounding_box()["height"], 44)
                if width == 1920:
                    enlarged_dimensions = modal.locator("img").evaluate(image_dimensions)
                    for enlarged, preview in zip(enlarged_dimensions, preview_dimensions):
                        self.assertGreater(enlarged, 1.5 * preview)
                close = modal.get_by_role("button", name="Close")
                close_box = close.bounding_box()
                self.assertGreaterEqual(close_box["width"], 76)
                self.assertGreaterEqual(close_box["height"], 44)
                modal_box = modal.bounding_box()
                self.assertGreaterEqual(modal_box["y"], 0)
                self.assertLessEqual(modal_box["y"] + modal_box["height"], height - 96)
                self.assertEqual(page.evaluate("window.scrollY"), 0)
                close.tap()
                expect(modal).to_be_hidden()
                expect(image_button).to_be_visible()

                image_button.tap()
                page.get_by_role("button", name="Home", exact=True).tap()
                expect(page.locator("#view")).to_be_hidden()
