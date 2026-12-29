"""Emit exact candidate HTTP bodies' SHA-256s, without any server or user data."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from mountain_service import api


class Served:
    def __init__(self, enabled):
        self.whitewater_webcams = enabled

    def send_content(self, status, body, mime):
        assert status == 200
        self.body = body

    def get(self, path):
        self.server = self
        self.path = path
        api.Handler.dashboard_route(self)
        return self.body


def page(enabled):
    return Served(enabled).get("/")


def digest(data):
    return hashlib.sha256(data).hexdigest()


script = Served(False).get("/dashboard.js")
start = b"  // Mountain transport v1 " + "· begin".encode()
end = b"  // Mountain transport v1 " + "· end".encode()
assert script.count(start) == script.count(end) == 1
native = script[script.index(start):script.index(end) + len(end)]
manifest = {
    "html_off": digest(page(False)), "html_on": digest(page(True)),
    "dashboard_js": digest(script), "native_block": digest(native),
    "fixture_block": digest((HERE / "authenticated.js.txt").read_bytes().removesuffix(b"\n")),
}
if __name__ == "__main__":
    print(json.dumps(manifest, indent=2))
