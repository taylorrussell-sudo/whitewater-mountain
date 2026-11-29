"""Chromium coverage of the private dashboard's Home Assistant frame policy."""

import os
import socket
import tempfile
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread

from playwright.sync_api import expect, sync_playwright

from mountain_service import store
from mountain_service.api import LocalAPI


class PrivateFramingTest(unittest.TestCase):
    def start_fixture(self, server):
        self.addCleanup(server.server_close)
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(worker.join)
        self.addCleanup(server.shutdown)

    def test_approved_ancestor_can_render_the_dashboard_and_unrelated_parent_is_blocked(self):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        dashboard = f"http://127.0.0.1:{port}"

        class Shell(BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_GET(self):
                content = f'<iframe title="Mountain dashboard" src="{dashboard}/"></iframe>'.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)

        approved = ThreadingHTTPServer(("127.0.0.1", 0), Shell)
        self.start_fixture(approved)
        approved_origin = f"http://127.0.0.1:{approved.server_port}"
        unrelated = ThreadingHTTPServer(("127.0.0.1", 0), Shell)
        self.start_fixture(unrelated)
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        path = Path(work.name) / "mountain.sqlite"
        store.prepare(path)
        self.start_fixture(LocalAPI(port, path, set(), Event(), time.time,
                                    frame_origins=[(dashboard, approved_origin)]))

        playwright = sync_playwright().start()
        self.addCleanup(playwright.stop)
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        self.addCleanup(browser.close)
        page = browser.new_page()
        page.goto(approved_origin)
        frame = page.frame_locator("iframe")
        expect(frame.get_by_role("button", name="Webcams")).to_be_attached()

        # JavaScript inside the permitted frame can still access its own service.
        response = frame.locator("body").evaluate("""async () => (
            await fetch('/v1/refresh', {method: 'POST', headers: {'X-Mountain-Refresh': '1'}})
        ).status""")
        self.assertEqual(response, 503)  # No collector in this fixture.
        with page.expect_console_message(predicate=lambda message: "frame-ancestors" in message.text):
            page.goto(f"http://127.0.0.1:{unrelated.server_port}")
        expect(page.frame_locator("iframe").get_by_role("button", name="Webcams")).to_have_count(0)
