"""Serve the prototype over loopback with the existing synthetic dashboard."""

import argparse
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from threading import Event, Thread

REVIEW = Path(__file__).resolve().parent
spec = spec_from_file_location("wall_fixture_preview", REVIEW.parent / "v0.4.1" / "preview.py")
wall_fixture = module_from_spec(spec)
spec.loader.exec_module(wall_fixture)
loopback_origin = wall_fixture.loopback_origin

ASSETS = {"snowpack.js": "text/javascript", "fixture.json": "application/json"}


class PreviewHandler(wall_fixture.DashboardHandler):
    def do_GET(self):
        asset = self.path.removeprefix("/snowpack-preview/")
        if self.path.startswith("/snowpack-preview/") and asset in ASSETS:
            self.send_content(200, (REVIEW / asset).read_bytes(), ASSETS[asset])
        else:
            super().do_GET()

    def send_content(self, status, data, content_type, retry_in=0, cache="no-store"):
        if content_type.startswith("text/html") and self.path in ("/", "/index.html"):
            # Attach the prototype only in this review runner.
            css = b"<style>" + (REVIEW / "snowpack.css").read_bytes() + b"</style>"
            script = b'<script src="/snowpack-preview/snowpack.js"></script>'
            data = data.replace(b"</head>", css + b"</head>", 1).replace(b"</body>", script + b"</body>", 1)
        super().send_content(status, data, content_type, retry_in, cache)


@contextmanager
def preview(dashboard_port=0, wall_port=0):
    with ThreadingHTTPServer(("127.0.0.1", wall_port), wall_fixture.WallHandler) as wall:
        with wall_fixture.weather_preview.preview_server("fresh", dashboard_port,
                                                       handler=PreviewHandler) as dashboard:
            dashboard.wall_origin = loopback_origin(wall)
            dashboard.whitewater_webcams = False
            wall.dashboard_origin = loopback_origin(dashboard)
            wall.wall_markup = (wall_fixture.REVIEW / "wall.html").read_text(encoding="utf-8").replace(
                "views.append(dashboard);",
                "if (location.hash === '#snowpack-page') dashboard.src += location.hash;\n"
                "          views.append(dashboard);",
                1,
            )
            servers = (dashboard, wall)
            threads = [Thread(target=server.serve_forever, daemon=True) for server in servers]
            for thread in threads:
                thread.start()
            try:
                yield dashboard, wall
            finally:
                for server in servers:
                    server.shutdown()
                for thread in threads:
                    thread.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8789)
    parser.add_argument("--wall-port", type=int, default=8790)
    args = parser.parse_args()
    with preview(args.port, args.wall_port) as (dashboard, wall):
        print(f"Dashboard {loopback_origin(dashboard)} · Wall {loopback_origin(wall)}", flush=True)
        try:
            Event().wait()
        except KeyboardInterrupt:
            pass
