"""Loopback proof of top-level provider tabs from a sandboxed wall iframe."""

import argparse
import os
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event, Thread


REVIEW = Path(__file__).resolve().parent
SANDBOX = "allow-forms allow-popups allow-pointer-lock allow-same-origin allow-scripts allow-modals allow-downloads"
SOURCES = {
    "Official camera still fixture": "/still.jpg",
    "Official gallery fixture": "/gallery",
    "Official bulletin redirect fixture": "/redirect",
    "Provider unavailable fixture": "/unavailable",
}


def origin(server):
    return f"http://127.0.0.1:{server.server_port}"


class FixtureHandler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def send_fixture(self, body, *, status=200, kind="text/html; charset=utf-8", headers=()):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)


class Wall(FixtureHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        self.send_fixture(f"""<!doctype html><title>Home Assistant wall fixture</title>
            <style>
              body {{ font: 18px system-ui; margin: 0; background: #12202c; color: #e5eef7 }}
              iframe {{ display: block; width: 100%; height: calc(100dvh - 70px); border: 0 }}
              nav {{ height: 70px; display: grid; place-items: center; background: #254055 }}
            </style>
            <iframe title="Mountain fixture" src="{self.server.mountain_origin}/" sandbox="{SANDBOX}"></iframe>
            <nav aria-label="Home Assistant fixture dock">Home Assistant wall fixture · Mountain view</nav>""")


class Mountain(FixtureHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        links = "".join(
            f'<li><a href="{self.server.provider_origin}{path}" target="_blank" rel="noopener noreferrer">'
            f'{name}</a></li>' for name, path in SOURCES.items()
        )
        self.send_fixture(f"""<!doctype html><title>Mountain link fixture</title>
            <style>
              html {{ background: #edf5fb; color: #173242; font: 18px system-ui }}
              body {{ max-width: 640px; margin: 32px auto; padding: 0 16px }}
              a {{ min-height: 48px; display: inline-flex; align-items: center; color: #065b85 }}
            </style>
            <h1>Mountain external-link review</h1>
            <p>Open a fixture, then tap the Home Assistant tab in Chromium’s tab bar.</p>
            <ul>{links}</ul>""",
            headers=(("Content-Security-Policy", f"default-src 'none'; style-src 'unsafe-inline'; "
                      f"frame-ancestors {self.server.wall_origin}; base-uri 'none'; form-action 'none'"),))


class Provider(FixtureHandler):
    def do_GET(self):
        headers = (
            ("X-Frame-Options", "DENY"), ("Content-Security-Policy", "frame-ancestors 'none'"),
        )
        if self.path == "/still.jpg":
            self.send_fixture((REVIEW.parent / "v0.4.0" / "road-fixture.jpg").read_bytes(),
                              kind="image/jpeg", headers=headers + (("Cache-Control", "public, max-age=600"),))
        elif self.path == "/redirect":
            self.send_fixture("", status=302, headers=headers + (("Location", "/bulletin"),))
        elif self.path in ("/gallery", "/bulletin", "/unavailable"):
            unavailable = self.path == "/unavailable"
            title = "Provider unavailable" if unavailable else f"Provider {self.path[1:]} fixture"
            self.send_fixture(f"<!doctype html><title>{title}</title><h1>{title}</h1>",
                              status=503 if unavailable else 200, headers=headers)
        else:
            self.send_error(404)


@contextmanager
def fixtures():
    with (
        ThreadingHTTPServer(("127.0.0.1", 0), Wall) as wall,
        ThreadingHTTPServer(("127.0.0.1", 0), Mountain) as mountain,
        ThreadingHTTPServer(("127.0.0.1", 0), Provider) as provider,
    ):
        wall.mountain_origin = origin(mountain)
        mountain.wall_origin = origin(wall)
        mountain.provider_origin = origin(provider)
        servers = (wall, mountain, provider)
        threads = [Thread(target=server.serve_forever, daemon=True) for server in servers]
        for thread in threads:
            thread.start()
        try:
            yield tuple(origin(server) for server in servers)
        finally:
            for server in servers:
                server.shutdown()
            for thread in threads:
                thread.join()


def check(wall, mountain, provider):
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as playwright, playwright.chromium.launch(
        executable_path=os.environ.get("CHROMIUM_PATH")
    ) as browser:
        context = browser.new_context(viewport={"width": 1920, "height": 1080}, has_touch=True)
        context.route("**/*", lambda route: route.continue_()
                      if route.request.url.startswith(tuple(base + "/" for base in (wall, mountain, provider)))
                      else route.abort())
        page = context.new_page()
        page.goto(wall)
        dashboard = page.frame_locator("iframe")
        for name, path in SOURCES.items():
            with context.expect_page() as popup:
                dashboard.get_by_role("link", name=name).tap()
            external = popup.value
            external.wait_for_load_state()
            expect(external).to_have_url(provider + ("/bulletin" if path == "/redirect" else path))
            assert external.evaluate("window.self === window.top && opener === null && document.referrer === ''")
            assert len(external.frames) == 1
            if path == "/still.jpg":
                expect(external.locator("img")).to_be_visible()
            else:
                expect(external.get_by_role("heading")).to_contain_text("Provider")
            external.close()
            expect(page.get_by_role("navigation")).to_be_visible()
            expect(dashboard.get_by_role("link", name=name)).to_be_visible()
        print("Four top-level fixture destinations passed, including redirected and unavailable responses.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="run the Playwright top-level navigation check")
    args = parser.parse_args()
    with fixtures() as endpoints:
        if args.check:
            check(*endpoints)
        else:
            print(f"Wall fixture · {endpoints[0]}/", flush=True)
            try:
                Event().wait()
            except KeyboardInterrupt:
                pass
