"""Serve the synthetic dashboard and a cross-origin Home Assistant wall preview."""

import argparse
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from threading import Event, Thread
from urllib.parse import urlsplit

REVIEW = Path(__file__).resolve().parent
spec = spec_from_file_location("weather_fixture_preview", REVIEW.parent / "v0.4.0" / "preview.py")
weather_preview = module_from_spec(spec)
spec.loader.exec_module(weather_preview)

STILLS_PREVIEW_CSS = b"""
<style>
  #gallery-frame .live-camera:has(img:not([hidden]))::after,
  #camera-dialog .live-camera:has(img:not([hidden]))::after {
    content: 'Synthetic preview image';
    position: absolute;
    inset: auto auto 8px 8px;
    padding: 4px 7px;
    border-radius: 5px;
    background: #172732f5;
    color: #fff;
    font-size: 12px;
    pointer-events: none;
  }
</style>
"""


def loopback_origin(server):
    return f"http://127.0.0.1:{server.server_port}"


class DashboardHandler(weather_preview.PreviewHandler):
    def send_content(self, status, data, content_type, retry_in=0, cache="no-store"):
        if self.server.whitewater_webcams and content_type.startswith("text/html"):
            data = data.replace(b"</head>", STILLS_PREVIEW_CSS + b"</head>", 1)
            data = data.replace(b"<body data-live>", b"<body data-live data-whitewater-webcams>", 1)
        super().send_content(status, data, content_type, retry_in, cache)

    def send_header(self, keyword, value):
        if self.command == "GET" and self.path in ("/", "/index.html"):
            if keyword == "X-Frame-Options":
                return
            if keyword == "Content-Security-Policy":
                value = value.replace("frame-ancestors 'none'",
                                      f"frame-ancestors {self.server.wall_origin}")
        super().send_header(keyword, value)


class WallHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if urlsplit(self.path).path != "/":
            self.send_error(404)
            return
        html = self.server.wall_markup.replace("__DASHBOARD_ORIGIN__", self.server.dashboard_origin)
        body = html.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@contextmanager
def wall_preview(scenario, dashboard_port, wall_port, resort_stills_demo=False, *, whitewater_webcams=False):
    with ThreadingHTTPServer(("127.0.0.1", wall_port), WallHandler) as wall:
        with weather_preview.preview_server(scenario, dashboard_port, resort_stills_demo,
                                            handler=DashboardHandler) as dashboard:
            dashboard.wall_origin = loopback_origin(wall)
            dashboard.whitewater_webcams = whitewater_webcams
            wall.dashboard_origin = loopback_origin(dashboard)
            wall.wall_markup = (REVIEW / "wall.html").read_text(encoding="utf-8")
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
    parser.add_argument("--scenario", choices=weather_preview.SCENARIOS, default="fresh")
    parser.add_argument("--port", type=int, default=8766, help="Dashboard port (default 8766)")
    parser.add_argument("--wall-port", type=int, default=8767, help="Wall parent port (default 8767)")
    parser.add_argument("--resort-stills-demo", action="store_true",
                        help="Enable the event-driven local synthetic webcam demo")
    args = parser.parse_args()
    with wall_preview(args.scenario, args.port, args.wall_port, args.resort_stills_demo) as (dashboard, wall):
        print(f"Synthetic dashboard · {loopback_origin(dashboard)}", flush=True)
        print(f"Synthetic Home Assistant wall · {loopback_origin(wall)}", flush=True)
        try:
            Event().wait()
        except KeyboardInterrupt:
            pass
