"""Camera gallery browser checks with bundled synthetic imagery."""

import os
import unittest
from functools import partial
from hashlib import sha256
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from mountain_service import cameras, store
from mountain_service.api import Handler, LocalAPI
from mountain_service.collect import Collector
from mountain_service.tests.test_cameras import jpeg
from mountain_service.tests.test_service import ANCHOR
import test_dashboard
from test_home_assistant_view import WallShellHandler


RESORT_CAMERAS = {
    "Lodge": "lodge",
    "Summit": "summit",
    "Raven": "raven",
    "Glory": "glory",
    "Snow Plot": "weatherstick",
}
FIXTURE_PATH = "/mountain_service/camera_fixtures/"
THIRTY_MINUTES = 30 * 60 * 1000


class MockResortStills(Handler):
    """Serve same-origin synthetic stills with real conditional response handling."""

    protocol_version = "HTTP/1.1"
    fixture_etag = None

    def send_content(self, status, data, content_type, retry_in=0, cache="no-store"):
        self.fixture_etag = None
        if content_type.startswith("text/html"):
            data = data.replace(b"<body data-live", b"<body data-live data-resort-stills-demo", 1)
        elif content_type == "image/webp":
            cache = "private, max-age=600"
            self.fixture_etag = f'"{sha256(data).hexdigest()}"'
            validator = self.headers.get("If-None-Match")
            if self.path in self.server.fixture_failures:
                self.server.fixture_requests.append((self.path, validator, 503))
                self.fixture_etag = None
                super().send_content(503, b"", content_type)
                return
            if validator == self.fixture_etag:
                status = 304
            self.server.fixture_requests.append((self.path, validator, status))
            if status == 304:
                self.send_response(304)
                self.send_header("Cache-Control", cache)
                self.end_headers()
                return
        super().send_content(status, data, content_type, retry_in, cache)

    def send_header(self, keyword, value):
        if keyword.casefold() == "content-security-policy":
            value = value.replace("img-src 'self';", "img-src 'self' blob:;")
        super().send_header(keyword, value)

    def end_headers(self):
        if self.fixture_etag is not None:
            self.send_header("ETag", self.fixture_etag)
        super().end_headers()

    def do_POST(self):
        self.server.fixture_posts.append(self.path)
        super().do_POST()


class CameraGalleryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = partial(test_dashboard.QuietHandler, directory=test_dashboard.ROOT)
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        Thread(target=server.serve_forever, daemon=True).start()
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(server.shutdown)
        cls.origin = f"http://127.0.0.1:{server.server_port}"
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_PATH"),
            args=["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"],
        )
        cls.addClassCleanup(cls.browser.close)

    def open_dashboard(self, width=1920, height=1080, mobile=False):
        page = self.browser.new_page(
            viewport={"width": width, "height": height}, is_mobile=mobile, has_touch=mobile
        )
        self.addCleanup(page.close)
        errors, external, images = [], [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("request", lambda request: images.append(request.url)
                if request.resource_type == "image" else None)

        def same_origin(route):
            if route.request.url.startswith(self.origin + "/"):
                route.continue_()
            else:
                external.append(route.request.url)
                route.abort()

        page.route("**/*", same_origin)
        page.goto(self.origin + "/index.html")
        return page, images, errors, external

    def open_private_dashboard(self, *, stills_demo=False, image_status=None, mobile=False, use_cache=False,
                               wall_shell=False):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "camera.sqlite"
        store.prepare(path)
        image = jpeg()
        frame = cameras.Frame(ANCHOR - 60, False, sha256(image).hexdigest(), image)
        collector = Collector(path, (cameras.DRIVEBC,), lambda: ANCHOR)
        collector.camera_frame = frame
        server = LocalAPI(0, path, {cameras.DRIVEBC.key}, Event(), lambda: ANCHOR, collector)
        if stills_demo:
            server.RequestHandlerClass = MockResortStills
            server.fixture_requests = []
            server.fixture_failures = set()
            server.fixture_posts = []
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        origin = f"http://127.0.0.1:{server.server_port}"
        page_origin = origin
        if wall_shell:
            wall = ThreadingHTTPServer(("127.0.0.1", 0), WallShellHandler)
            wall.dashboard_url = origin + "/index.html"
            page_origin = f"http://127.0.0.1:{wall.server_port}"
            server.frame_parents[origin] = {page_origin}
            Thread(target=wall.serve_forever, daemon=True).start()
            self.addCleanup(wall.server_close)
            self.addCleanup(wall.shutdown)
        width, height = (390, 844) if mobile else (1920, 1080)
        page = self.browser.new_page(viewport={"width": width, "height": height}, has_touch=mobile, is_mobile=mobile)
        self.addCleanup(page.close)
        page.clock.install()
        page.add_init_script("""(() => {
            let browserVisible = true;
            Object.defineProperties(document, {
                hidden: {get: () => !browserVisible},
                visibilityState: {get: () => browserVisible ? 'visible' : 'hidden'}
            });
            window.setTestVisibility = visible => {
                browserVisible = visible;
                document.dispatchEvent(new Event('visibilitychange'));
            };
            if (window !== window.top) {
                document.addEventListener('DOMContentLoaded', () => {
                    const scroller = document.getElementById('dashboard-scroll');
                    new IntersectionObserver(([entry]) => {
                        scroller.dataset.fixtureFrameVisible = String(entry.isIntersecting);
                    }).observe(scroller);
                });
            }
        })()""")
        requests, unexpected, errors, weather_posts = [], [], [], []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def track_request(request):
            if request.url.startswith("blob:" + origin + "/"):
                return
            if not request.url.startswith(origin + "/"):
                if not request.url.startswith(page_origin + "/"):
                    unexpected.append(request.url)
                return
            path = request.url.removeprefix(origin)
            if request.resource_type in ("fetch", "image") and path.startswith(FIXTURE_PATH):
                requests.append(path)
            if request.method == "POST" and path == "/v1/refresh":
                weather_posts.append(path)

        page.on("request", track_request)
        if not use_cache:
            def only_fixture_traffic(route):
                if not route.request.url.startswith(origin + "/"):
                    route.abort()
                    return
                path = route.request.url.removeprefix(origin)
                status = image_status.get(path) if image_status else None
                if status:
                    route.fulfill(status=status)
                else:
                    route.continue_()

            page.route("**/*", only_fixture_traffic)
        page.goto(page_origin)
        return page, requests, unexpected, errors, weather_posts, server

    def test_private_default_keeps_labeled_synthetic_samples_and_official_links(self):
        page, requests, unexpected, errors, weather_posts, _ = self.open_private_dashboard()
        page.get_by_role("button", name="Webcams", exact=True).click()
        gallery = page.locator("#gallery-camera")
        expect(gallery.get_by_role("button", name="Refresh Images")).to_be_disabled()
        expect(gallery.locator("#gallery-mode")).to_have_text("Synthetic samples")
        expect(page.locator("#road-camera img")).to_be_visible()
        for camera, key in RESORT_CAMERAS.items():
            with self.subTest(camera=camera):
                gallery.get_by_role("button", name=camera, exact=True).click()
                expect(gallery.locator("img")).to_be_visible()
                expect(gallery.locator("img")).to_have_attribute("src", (FIXTURE_PATH + key + ".webp").lstrip("/"))
                expect(gallery.locator(".camera-preview-label")).to_have_text(
                    "Synthetic sample · No current conditions"
                )
                link = gallery.get_by_role("link", name=f"{camera} still")
                expect(link).to_have_attribute("aria-current", "true")
                expect(link).to_have_attribute("href", f"https://webcams.skiwhitewater.com/webcams/{key}/current.jpg")
        gallery.get_by_role("button", name="Enlarge Snow Plot sample").click()
        dialog = page.get_by_role("dialog", name="Snow Plot")
        expect(dialog.locator(".camera-preview-label")).to_have_text("Synthetic sample · No current conditions")
        dialog.get_by_role("button", name="Close").click()
        expect(dialog).to_be_hidden()
        before_idle = requests.copy()
        page.clock.fast_forward(THIRTY_MINUTES)
        self.assertEqual(requests, before_idle)
        self.assertEqual(unexpected, [])
        self.assertEqual(weather_posts, [])
        self.assertEqual(errors, [])

    def test_demo_uses_only_selected_fixture_and_enlarges_existing_image(self):
        page, requests, unexpected, errors, weather_posts, _ = self.open_private_dashboard(stills_demo=True)
        page.get_by_role("button", name="Webcams", exact=True).click()
        gallery = page.locator("#gallery-camera")
        image = gallery.locator("img")
        expected_paths = []
        for camera, key in RESORT_CAMERAS.items():
            with self.subTest(camera=camera):
                gallery.get_by_role("button", name=camera, exact=True).click()
                expected_paths.append(FIXTURE_PATH + key + ".webp")
                expect(image).to_be_visible()
                expect(gallery.locator(".camera-check-date")).to_contain_text("Last checked")
                self.assertEqual(requests, expected_paths)
                expect(gallery.locator(".camera-preview-label")).to_have_text(
                    "Synthetic sample · No current conditions"
                )
        expect(gallery.locator("#gallery-mode")).to_have_text("Simulated refresh demo")
        expect(page.locator("#road-camera img")).to_have_attribute(
            "src", page.locator("#camhero img").get_attribute("src")
        )

        gallery.get_by_role("button", name="Lodge", exact=True).click()
        expect(image).to_be_visible()
        expected_paths.append(FIXTURE_PATH + "lodge.webp")
        self.assertEqual(requests, expected_paths)
        image.evaluate("node => { window.selectedFixture = node; }")
        enlarge = gallery.get_by_role("button", name="Enlarge Lodge sample")
        enlarge.click()
        dialog = page.get_by_role("dialog", name="Lodge")
        expect(dialog.locator("img")).to_be_visible()
        self.assertTrue(dialog.locator("img").evaluate("node => node === window.selectedFixture"))
        dialog.get_by_role("button", name="Close").click()
        expect(dialog).to_be_hidden()
        expect(image).to_be_visible()
        expect(enlarge).to_be_focused()
        self.assertEqual(requests, expected_paths)
        self.assertEqual(unexpected, [])
        self.assertEqual(weather_posts, [])
        self.assertEqual(errors, [])

    def test_cross_origin_wall_revalidates_only_the_saved_fixture_and_keeps_last_good(self):
        page, _, unexpected, errors, _, server = self.open_private_dashboard(
            stills_demo=True, use_cache=True, wall_shell=True
        )
        dashboard_url = f"http://127.0.0.1:{server.server_port}/index.html"
        mountain = page.frame(url=dashboard_url)
        self.assertIsNotNone(mountain)
        gallery = mountain.locator("#gallery-camera")
        image = gallery.locator("img")
        summit_button = gallery.get_by_role("button", name="Summit", exact=True)
        lodge = FIXTURE_PATH + "lodge.webp"
        summit = FIXTURE_PATH + "summit.webp"
        mountain.get_by_role("button", name="Webcams", exact=True).click()
        expect(image).to_be_visible()
        self.assertEqual(server.fixture_requests, [(lodge, None, 200)])

        summit_button.click()
        expect(image).to_be_visible()
        expected_requests = [(lodge, None, 200), (summit, None, 200)]
        self.assertEqual(server.fixture_requests, expected_requests)
        checked = gallery.locator(".camera-check-date time")
        captured = gallery.locator(".live-camera-date time").first
        checked_at, captured_at = (stamp.get_attribute("datetime") for stamp in (checked, captured))
        image.evaluate("node => { window.selectedFixture = node; }")

        page.clock.run_for(1000)
        refresh_images = gallery.get_by_role("button", name="Refresh Images")
        refresh_images.click()
        expect(checked).not_to_have_attribute("datetime", checked_at)
        expect(captured).to_have_attribute("datetime", captured_at)
        self.assertTrue(image.evaluate("node => node === window.selectedFixture"))
        validator = server.fixture_requests[-1][1]
        self.assertTrue(validator)
        unchanged = (summit, validator, 304)
        expected_requests.append(unchanged)
        self.assertEqual(server.fixture_requests, expected_requests)
        self.assertEqual(server.fixture_posts, [])
        page.clock.fast_forward(THIRTY_MINUTES)
        self.assertEqual(server.fixture_requests, expected_requests)

        mountain.get_by_role("button", name="Overview", exact=True).click()
        page.get_by_role("button", name="Home", exact=True).click()
        scroller = mountain.locator("#dashboard-scroll")
        expect(scroller).to_have_attribute("data-fixture-frame-visible", "false")
        mountain.evaluate("setTestVisibility(false)")
        page.clock.fast_forward(THIRTY_MINUTES)
        self.assertEqual(server.fixture_requests, expected_requests)

        with page.expect_response(lambda response: response.url.endswith(summit)):
            page.get_by_role("button", name="Mountain", exact=True).click()
            expect(scroller).to_have_attribute("data-fixture-frame-visible", "true")
            mountain.evaluate("""() => {
                setTestVisibility(true);
                window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}));
                document.dispatchEvent(new Event('visibilitychange'));
            }""")
        expected_requests.append(unchanged)
        mountain.get_by_role("button", name="Webcams", exact=True).click()
        expect(summit_button).to_have_attribute("aria-pressed", "true")
        expect(image).to_be_visible()
        self.assertTrue(image.evaluate("node => node === window.selectedFixture"))
        self.assertEqual(server.fixture_requests, expected_requests)

        server.fixture_failures.add(summit)
        refresh_images.click()
        expect(gallery.locator(".camera-check-date")).to_contain_text("Refresh failed")
        expect(gallery.locator(".live-camera-date[data-stale]")).to_contain_text("Stale · Sample capture")
        expect(image).to_be_visible()
        expect(captured).to_have_attribute("datetime", captured_at)
        self.assertTrue(image.evaluate("node => node === window.selectedFixture"))
        expected_requests.append((summit, validator, 503))
        self.assertEqual(server.fixture_requests, expected_requests)

        server.fixture_failures.clear()
        refresh_images.click()
        expect(gallery.locator(".live-camera-date[data-stale]")).to_have_count(0)
        # A failed revalidation can leave the browser without a cached validator.
        recovered = server.fixture_requests[-1]
        self.assertIn(recovered, ((summit, None, 200), unchanged))
        expected_requests.append(recovered)
        self.assertTrue(image.evaluate("node => node === window.selectedFixture"))
        self.assertEqual(server.fixture_requests, expected_requests)
        self.assertEqual(server.fixture_posts, [])

        page.get_by_role("button", name="Remove view", exact=True).click()
        expect(page.locator("iframe")).to_have_count(0)
        with page.expect_response(lambda response: response.url.endswith(summit)):
            page.get_by_role("button", name="Mountain", exact=True).click()
        expected_requests.append(unchanged)
        recreated = page.frame(url=dashboard_url)
        self.assertIsNotNone(recreated)
        self.assertNotEqual(recreated, mountain)
        expect(recreated.get_by_role("button", name="Overview", exact=True)).to_have_attribute("aria-current", "page")
        recreated.get_by_role("button", name="Webcams", exact=True).click()
        expect(recreated.locator("#gallery-camera").get_by_role("button", name="Summit", exact=True)).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(recreated.locator("#gallery-camera img")).to_be_visible()
        self.assertEqual(server.fixture_requests, expected_requests)

        with page.expect_response(lambda response: response.url.endswith("/v1/refresh")
                                  and response.request.method == "POST"):
            recreated.get_by_role("button", name="Refresh Data", exact=True).click()
        page.clock.fast_forward(THIRTY_MINUTES)
        self.assertEqual(server.fixture_requests, expected_requests)
        self.assertEqual(server.fixture_posts, ["/v1/refresh"])
        self.assertEqual(unexpected, [])
        self.assertEqual(errors, [])

    def test_demo_displays_last_good_still_when_refresh_fails_and_recovers_on_phone(self):
        summit = FIXTURE_PATH + "summit.webp"
        image_status = {}
        page, requests, unexpected, errors, weather_posts, _ = self.open_private_dashboard(
            stills_demo=True, mobile=True, image_status=image_status
        )
        page.get_by_role("button", name="Webcams", exact=True).tap()
        gallery = page.locator("#gallery-camera")
        refresh = gallery.get_by_role("button", name="Refresh Images")
        pending = []
        page.route("**/summit.webp", lambda route: pending.append(route))
        gallery.get_by_role("button", name="Summit", exact=True).tap()
        expect(gallery.locator(".camera-empty")).to_have_text("Loading still…")
        pending.pop().fulfill(status=503)
        page.unroute("**/summit.webp")
        expect(gallery.locator(".camera-empty")).to_have_text("Sample image unavailable")
        expect(gallery.get_by_role("link", name="Summit still")).to_be_visible()
        expect(gallery.locator("img")).to_be_hidden()
        self.assertEqual(requests.count(summit), 1)

        refresh.tap()
        expect(gallery.locator("img")).to_be_visible()
        expect(gallery.locator(".camera-check-date")).to_contain_text("Last checked")
        self.assertEqual(requests.count(summit), 2)
        image_status[summit] = 503
        refresh.tap()
        expect(gallery.locator(".camera-check-date")).to_contain_text("Refresh failed")
        expect(gallery.locator(".live-camera-date[data-stale]")).to_contain_text("Stale · Sample capture")
        expect(gallery.locator("img")).to_be_visible()
        self.assertEqual(requests.count(summit), 3)

        image_status.clear()
        refresh.tap()
        expect(gallery.locator(".camera-check-date")).not_to_contain_text("Refresh failed")
        expect(gallery.locator(".live-camera-date[data-stale]")).to_have_count(0)
        self.assertEqual(requests.count(summit), 4)
        self.assertEqual(unexpected, [])
        self.assertEqual(weather_posts, [])
        self.assertEqual(errors, [])

    def test_wall_requests_only_selected_stills_and_shows_stale_capture(self):
        page, images, errors, external = self.open_dashboard()
        expect(page.locator("#camhero img")).to_be_visible()
        self.assertEqual([urlsplit(url).path.rsplit("/", 1)[-1] for url in images], ["lodge.webp"])
        page.get_by_role("button", name="Webcams", exact=True).click()
        gallery = page.locator("#gallery-camera")
        expect(gallery.get_by_role("heading")).to_have_text("Lodge")
        expect(gallery.locator("img")).to_be_visible()
        expect(gallery.locator(".camera-preview-label")).to_have_text("Synthetic sample")
        expect(page.locator("#road-camera img")).to_be_visible()
        self.assertEqual({urlsplit(url).path.rsplit("/", 1)[-1] for url in images},
                         {"lodge.webp", "road.webp"})

        for camera, filename in [
            ("Summit", "summit"), ("Raven", "raven"), ("Glory", "glory"), ("Snow Plot", "weatherstick")
        ]:
            with self.subTest(camera=camera):
                button = gallery.get_by_role("button", name=camera, exact=True)
                button.click()
                expect(button).to_have_attribute("aria-pressed", "true")
                expect(gallery.get_by_role("heading")).to_have_text(camera)
                expect(gallery.locator("img")).to_be_visible()
                self.assertTrue(images[-1].endswith(f"/{filename}.webp"))
                if camera == "Raven":
                    expect(gallery.locator(".live-camera-date")).to_contain_text("Stale · Sample capture")
                    expect(gallery.locator("time")).to_have_attribute("datetime", "2026-01-17T13:35:00Z")
                    enlarge = gallery.get_by_role("button", name="Enlarge Raven sample")
                    enlarge.focus()
                    page.keyboard.press("Enter")
                    dialog = page.get_by_role("dialog", name="Raven")
                    expect(dialog.locator("img")).to_be_visible()
                    expect(dialog.locator(".live-camera-date")).to_contain_text("Stale")
                    page.keyboard.press("Escape")
                    expect(dialog).to_be_hidden()
                    expect(enlarge).to_be_focused()

        page.reload()
        page.get_by_role("button", name="Webcams", exact=True).click()
        expect(gallery.get_by_role("button", name="Snow Plot", exact=True)).to_have_attribute("aria-pressed", "true")
        self.assertEqual(external, [])
        self.assertEqual(errors, [])

    def test_iphone_loading_failure_and_simulated_offline(self):
        page, images, errors, external = self.open_dashboard(width=390, height=844, mobile=True)
        page.get_by_role("button", name="Webcams", exact=True).tap()
        gallery = page.locator("#gallery-camera")
        expect(gallery.locator("img")).to_be_visible()
        targets = gallery.locator("#gallery-chips button, #gallery-links a").all()
        for target in targets:
            bounds = target.bounding_box()
            self.assertGreaterEqual(bounds["width"], 44)
            self.assertGreaterEqual(bounds["height"], 44)

        pending = []
        page.route("**/summit.webp", lambda route: pending.append(route))
        gallery.get_by_role("button", name="Summit", exact=True).tap()
        expect(gallery.get_by_role("status")).to_have_text("Loading still…")
        pending.pop().continue_()
        expect(gallery.locator("img")).to_be_visible()

        page.route("**/glory.webp", lambda route: route.fulfill(status=503))
        gallery.get_by_role("button", name="Glory", exact=True).tap()
        expect(gallery.get_by_role("status")).to_have_text("Sample image unavailable")
        expect(gallery.get_by_role("button", name="Enlarge Glory sample")).to_be_hidden()
        expect(gallery.get_by_role("link", name="Glory still")).to_have_attribute(
            "href", "https://webcams.skiwhitewater.com/webcams/glory/current.jpg"
        )

        page.locator("#scenario").select_option("warm")
        gallery.get_by_role("button", name="Snow Plot", exact=True).tap()
        expect(gallery.get_by_role("status")).to_have_text("Simulated camera offline")
        self.assertFalse(any(url.endswith("/weatherstick.webp") for url in images))
        expect(gallery.get_by_role("link", name="Snow Plot still")).to_be_visible()
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.assertEqual(external, [])
        self.assertEqual(errors, [])
