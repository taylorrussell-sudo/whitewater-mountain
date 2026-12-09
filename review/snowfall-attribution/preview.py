"""Run the synthetic Forecast attribution review on loopback."""

import argparse
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys
from threading import Event, Thread

REVIEW = Path(__file__).resolve().parent
sys.path.insert(0, str(REVIEW.parents[1]))
from fixtures import review_cases

spec = spec_from_file_location("wall_preview_fixture", REVIEW.parent / "v0.4.1" / "preview.py")
wall_fixture = module_from_spec(spec)
spec.loader.exec_module(wall_fixture)
origin = wall_fixture.loopback_origin


class PreviewHandler(wall_fixture.DashboardHandler):
    def do_GET(self):
        if self.path == "/snowfall-review/fixtures.json":
            self.send_content(200, self.server.cases_json, "application/json")
        elif self.path == "/snowfall-review/detail.js":
            self.send_content(200, (REVIEW / "detail.js").read_bytes(), "text/javascript")
        else:
            super().do_GET()

    def send_content(self, status, data, content_type, retry_in=0, cache="no-store"):
        if content_type.startswith("text/html") and self.path in ("/", "/index.html"):
            css = b"<style>" + (REVIEW / "detail.css").read_bytes() + b"</style>"
            script = b'<script src="/snowfall-review/detail.js"></script>'
            data = data.replace(b"</head>", css + b"</head>", 1).replace(b"</body>", script + b"</body>", 1)
        super().send_content(status, data, content_type, retry_in, cache)


@contextmanager
def preview(dashboard_port=0, wall_port=0):
    with (ThreadingHTTPServer(("127.0.0.1", wall_port), wall_fixture.WallHandler) as wall,
          wall_fixture.weather_preview.preview_server("fresh", dashboard_port, handler=PreviewHandler) as app):
        app.wall_origin = origin(wall)
        app.whitewater_webcams = False
        app.cases_json = json.dumps(dict(review_cases()), allow_nan=False).encode()
        wall.dashboard_origin = origin(app)
        wall.wall_markup = (wall_fixture.REVIEW / "wall.html").read_text(encoding="utf-8")
        threads = [Thread(target=server.serve_forever, daemon=True) for server in (app, wall)]
        for thread in threads:
            thread.start()
        try:
            yield app, wall
        finally:
            for server in (app, wall):
                server.shutdown()
            for thread in threads:
                thread.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8786)
    parser.add_argument("--wall-port", type=int, default=8787)
    args = parser.parse_args()
    with preview(args.port, args.wall_port) as (dashboard, wall):
        print(f"Dashboard {origin(dashboard)} · Wall {origin(wall)}", flush=True)
        try:
            Event().wait()
        except KeyboardInterrupt:
            pass
