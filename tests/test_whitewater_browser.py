"""Exercise private direct-image delivery against an offline HTTPS fixture."""

import base64
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Thread
from time import time
from unittest import TestCase, skipUnless

from playwright.sync_api import expect, sync_playwright

from mountain_service import store
from mountain_service.api import LocalAPI
from mountain_service.collect import Collector
from mountain_service.sources import IFS
from test_dashboard import ROOT
from test_home_assistant_view import WallShellHandler


HOST = "webcams.skiwhitewater.com"
LODGE = "/webcams/lodge/current.jpg"
SUMMIT = "/webcams/summit/current.jpg"
RAVEN = "/webcams/raven/current.jpg"
INTERVAL = 600_001


class WebcamFixture(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_args):
        pass

    def do_GET(self):
        data, kind = self.server.frames[self.path]
        etag = '"' + sha256(data).hexdigest() + '"'
        validator = self.headers.get("If-None-Match")
        status = 503 if self.path in self.server.failures else 304 if validator == etag else 200
        self.server.requests.append((self.path, validator, status, self.headers.get("Referer")))
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "public, max-age=600")
        self.send_header("ETag", etag)
        self.send_header("Content-Length", str(len(data) if status == 200 else 0))
        self.end_headers()
        if status == 200:
            self.wfile.write(data)


@skipUnless(shutil.which("openssl"), "openssl is required for the local HTTPS fixture")
class WhitewaterBrowserTest(TestCase):
    def test_private_browser_checks_only_the_selected_still_and_retains_last_good(self):
        with TemporaryDirectory() as scratch:
            self.exercise_dashboard(Path(scratch))

    def exercise_dashboard(self, scratch):
        cert, key = scratch / "certificate.pem", scratch / "key.pem"
        subprocess.run(
            ["openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
             "-nodes", "-days", "1", "-subj", f"/CN={HOST}", "-addext", f"subjectAltName=DNS:{HOST}",
             "-keyout", str(key), "-out", str(cert)],
            check=True, capture_output=True, timeout=10,
        )
        pem = subprocess.check_output(["openssl", "x509", "-in", str(cert), "-pubkey", "-noout"], timeout=10)
        public_key = subprocess.check_output(["openssl", "pkey", "-pubin", "-outform", "DER"], input=pem, timeout=10)
        pin = base64.b64encode(sha256(public_key).digest()).decode()
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(cert, key)

        db = scratch / "mountain.sqlite"
        store.prepare(db)
        with (
            LocalAPI(0, db, {IFS.key}, Event(), time, collector=Collector(db, (IFS,)), whitewater_webcams=True) as api,
            ThreadingHTTPServer(("127.0.0.1", 0), WallShellHandler) as wall,
            ThreadingHTTPServer(("127.0.0.1", 0), WebcamFixture) as provider,
        ):
            origin = f"http://127.0.0.1:{api.server_port}"
            home = f"http://127.0.0.1:{wall.server_port}"
            api.frame_parents[origin] = {home}
            wall.dashboard_url = origin + "/index.html"
            provider.socket = tls.wrap_socket(provider.socket, server_side=True)
            initial = (ROOT / "review/v0.4.0/road-fixture.jpg").read_bytes()
            provider.frames = {url: (initial, "image/jpeg") for url in (LODGE, SUMMIT, RAVEN)}
            provider.failures = set()
            provider.requests = []
            servers = (provider, api, wall)
            for server in servers:
                Thread(target=server.serve_forever, daemon=True).start()
            try:
                self.check_browser(home, wall.dashboard_url, provider, pin)
            finally:
                for server in servers:
                    server.shutdown()

    def check_browser(self, home, dashboard, provider, pin):
        resolver = f"MAP {HOST} 127.0.0.1:{provider.server_port}, MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"
        with sync_playwright() as playwright, playwright.chromium.launch(
            executable_path=os.environ.get("CHROMIUM_PATH"),
            args=[f"--host-resolver-rules={resolver}", f"--ignore-certificate-errors-spki-list={pin}",
                  "--no-proxy-server"],
        ) as browser:
            page = browser.new_page(viewport={"width": 1920, "height": 1080}, has_touch=True)
            page.clock.install()
            page.goto(home)
            frame = page.frame(url=dashboard)
            frame.get_by_role("button", name="Webcams", exact=True).click()
            image = frame.locator("#gallery-frame img")
            status = frame.locator("#gallery-frame .camera-check-date")
            checked = status.locator("time")
            expect(image).to_be_visible()
            self.assertEqual([(LODGE, None, 200, None)], provider.requests)
            expect(frame.locator("#gallery-frame .camera-capture-note")).to_have_text(" · Capture time unavailable")

            frame.get_by_role("button", name="Summit", exact=True).click()
            expect(image).to_have_attribute("src", f"https://{HOST}{SUMMIT}")
            expect(image).to_be_visible()
            self.assertEqual([(x[0], x[2]) for x in provider.requests], [(LODGE, 200), (SUMMIT, 200)])
            dimensions = image.evaluate("image => [image.naturalWidth, image.naturalHeight]")
            previous_check = checked.get_attribute("datetime")

            with page.expect_response(lambda response: response.url.endswith("/v1/refresh")
                                      and response.request.method == "POST"):
                frame.locator("#refresh-button").click()
            frame.locator("#refresh-images").click()
            expect(checked).to_have_attribute("datetime", previous_check)
            self.assertEqual(len(provider.requests), 2)

            page.get_by_role("button", name="Home", exact=True).click()
            page.clock.fast_forward(INTERVAL)
            self.assertEqual(len(provider.requests), 2)
            page.get_by_role("button", name="Mountain", exact=True).click()
            expect(checked).not_to_have_attribute("datetime", previous_check)
            self.assertEqual([(x[0], x[2]) for x in provider.requests],
                             [(LODGE, 200), (SUMMIT, 200), (SUMMIT, 304)])
            self.assertTrue(provider.requests[-1][1])

            replacement = (ROOT / "mountain_service/camera_fixtures/lodge.webp").read_bytes()
            provider.frames[SUMMIT] = (replacement, "image/webp")
            previous_check = checked.get_attribute("datetime")
            page.clock.fast_forward(INTERVAL)
            with page.expect_request(lambda request: request.url.endswith(SUMMIT)) as refresh:
                frame.locator("#refresh-images").click()
            self.assertEqual(refresh.value.method, "GET")
            expect(checked).not_to_have_attribute("datetime", previous_check)
            expect(image).to_be_visible()
            self.assertNotEqual(image.evaluate("image => [image.naturalWidth, image.naturalHeight]"), dimensions)
            self.assertEqual(provider.requests[-1][2], 200)
            self.assertEqual(len(provider.requests), 4)

            image.evaluate("image => { window.lastGoodImage = image; }")
            provider.failures.add(SUMMIT)
            page.clock.fast_forward(INTERVAL)
            frame.locator("#refresh-images").click()
            expect(status).to_contain_text("Refresh failed")
            expect(frame.locator("#gallery-frame .live-camera-date[data-stale]")).to_contain_text("Stale")
            self.assertTrue(image.evaluate("image => image === window.lastGoodImage"))
            self.assertEqual(provider.requests[-1][2], 503)
            count = len(provider.requests)
            frame.locator("#gallery-frame [data-enlarge]").click()
            dialog = frame.locator("#camera-dialog")
            history = dialog.get_by_role("link", name="Time-lapse")
            official = f"https://{HOST}/webcams/time-lapse/summit.gif"
            expect(history).to_have_attribute("href", official)
            expect(history).to_have_attribute("rel", "noopener noreferrer")
            history.tap()
            expect(frame.locator("#external-link-address")).to_have_value(official)
            expect(frame.locator("#external-link-title")).to_have_text("Summit · Time-lapse GIF")
            frame.locator("#external-link-close").tap()
            expect(history).to_be_focused()
            expect(dialog.get_by_role("heading", name="Summit")).to_be_visible()
            self.assertFalse(any(".gif" in path for path, *_ in provider.requests))
            expect(dialog.locator("img")).to_be_visible()
            dialog.get_by_role("button", name="Close").click()
            expect(image).to_be_visible()
            self.assertEqual(len(provider.requests), count)

            provider.failures.clear()
            page.get_by_role("button", name="Remove view").click()
            expect(page.locator("iframe")).to_have_count(0)
            page.clock.fast_forward(INTERVAL)
            with page.expect_request(lambda request: request.url.endswith(SUMMIT)):
                page.get_by_role("button", name="Mountain", exact=True).click()
            recreated = page.frame(url=dashboard)
            recreated.get_by_role("button", name="Webcams", exact=True).click()
            expect(recreated.locator("#gallery-frame img")).to_be_visible()
            expect(recreated.get_by_role("button", name="Summit", exact=True)).to_have_attribute("aria-pressed", "true")
            self.assertTrue(all(path == SUMMIT for path, *_ in provider.requests[1:]))
            self.assertTrue(all(referer is None for _, _, _, referer in provider.requests))
            count = len(provider.requests)
            page.clock.fast_forward(INTERVAL * 2)
            expect(recreated.locator("#gallery-frame .live-camera-date[data-stale]")).to_contain_text("Stale display")
            self.assertEqual(len(provider.requests), count)

            # Exercise a real browser touch sequence while the selected fixture stays enlarged.
            recreated.locator("#gallery-frame [data-enlarge]").tap()
            modal = recreated.locator("#camera-dialog")
            expect(modal.get_by_role("heading", name="Summit")).to_be_visible()
            bounds = modal.locator("img").bounding_box()
            x = bounds["x"] + bounds["width"] * 0.65
            y = bounds["y"] + bounds["height"] * 0.5
            touch = page.context.new_cdp_session(page)
            touch.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
            for step in range(1, 6):
                touch.send("Input.dispatchTouchEvent",
                           {"type": "touchMove", "touchPoints": [{"x": x - step * 22, "y": y + 2}]})
            touch.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            expect(modal.get_by_role("heading", name="Raven")).to_be_visible()
            expect(modal.locator("img")).to_be_visible()
            self.assertEqual([(RAVEN, 200)], [(path, code) for path, _, code, _ in provider.requests[count:]])

            modal.locator("#dialog-refresh").tap()
            self.assertEqual(len(provider.requests), count + 1)
            modal.get_by_role("button", name="Previous camera").tap()
            expect(modal.get_by_role("heading", name="Summit")).to_be_visible()
            expect(modal.locator("img")).to_be_visible()
            modal.get_by_role("button", name="Next camera").tap()
            expect(modal.get_by_role("heading", name="Raven")).to_be_visible()
            modal.get_by_role("button", name="Raven", exact=True).press("ArrowLeft")
            expect(modal.get_by_role("heading", name="Summit")).to_be_visible()
            modal.get_by_role("button", name="Raven", exact=True).tap()
            expect(modal.get_by_role("button", name="Raven", exact=True)).to_have_attribute("aria-pressed", "true")
            expect(modal.locator("img")).to_be_visible()
            expect(modal.get_by_role("link", name="Official camera still")).to_have_attribute(
                "href", f"https://{HOST}{RAVEN}")
            self.assertTrue(all(path in (RAVEN, SUMMIT) for path, *_ in provider.requests[count:]))
            self.assertEqual([200], [code for path, _, code, _ in provider.requests[count:] if path == RAVEN])
            scroll_height, client_height = modal.evaluate("node => [node.scrollHeight, node.clientHeight]")
            self.assertLessEqual(scroll_height, client_height + 1)
            modal.get_by_role("button", name="Close").tap()
            expect(modal).to_be_hidden()
            expect(recreated.locator("#gallery-frame [data-enlarge]")).to_be_focused()
            expect(recreated.locator("#gallery-camera-title")).to_have_text("Raven")
