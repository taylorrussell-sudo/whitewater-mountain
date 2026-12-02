"""Exercise the common theme protocol with isolated browser origins."""

import os
import re
from unittest import TestCase

from playwright.sync_api import expect, sync_playwright

from test_dashboard import ROOT

HOME = "http://127.0.0.1:8123"
OTHER_HOME = "http://localhost:8123"
MOUNTAIN = "http://127.0.0.1:8765"
DASHBOARD = MOUNTAIN + "/index.html"
READY = "russell-wall-theme-ready"
STATE = "russell-wall-theme-state"
STORAGE_KEY = "whitewater-mountain-theme-v1"
MORNING = "2026-07-02T06:59:45-07:00"

SHELL = f"""<!doctype html>
<iframe id="mountain" src="{DASHBOARD}" width="1000" height="750"
        sandbox="allow-same-origin allow-scripts"></iframe>
<iframe id="sibling" srcdoc="<!doctype html><title>Sibling</title>"></iframe>
<script>
  window.readyMessages = [];
  window.addEventListener('message', event => {{
    if (event.origin !== '{MOUNTAIN}' || event.source !== mountain.contentWindow) return;
    if (event.data?.type === '{READY}') readyMessages.push(event.data);
    if (event.data?.fixtureBarrier) window.delivered = event.data.fixtureBarrier;
  }});
</script>"""


class WallThemeTest(TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        if os.environ.get("WHITEWATER_TEST_WEBKIT") == "1":
            cls.browser = playwright.webkit.launch()
        else:
            cls.browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(timezone_id="America/Vancouver", color_scheme="dark")
        self.addCleanup(self.page.close)
        self.page.clock.install(time="2026-07-02T06:59:30-07:00")
        self.page.clock.pause_at(MORNING)
        self.page.route("**/*", self.route_fixture)
        self.page.add_init_script("""window.addEventListener('message', event => {
          if (event.data?.fixtureBarrier) window.received = event.data.fixtureBarrier;
        });""")

    def route_fixture(self, route):
        url = route.request.url.split("?", 1)[0]
        if url == DASHBOARD:
            route.fulfill(path=ROOT / "index.html", content_type="text/html")
        elif url in (HOME + "/", OTHER_HOME + "/"):
            route.fulfill(body=SHELL, content_type="text/html")
        else:
            route.abort()

    def open_wall(self, origin=HOME):
        self.page.goto(origin)
        return self.page.frame(url=DASHBOARD)

    def ready(self, count):
        self.page.wait_for_function("count => readyMessages.length >= count", arg=count, polling=20)
        messages = self.page.evaluate("readyMessages")
        self.assertEqual(len(messages), count)
        message = messages[-1]
        self.assertEqual(message, {"type": READY, "version": 1, "sessionId": message["sessionId"]})
        self.assertIs(type(message["version"]), int)
        self.assertIsNotNone(re.fullmatch(r"[0-9a-f]{32}", message["sessionId"]))
        return message["sessionId"]

    def state(self, session, theme="light"):
        return {"type": STATE, "version": 1, "sessionId": session,
                "effectiveTheme": theme}

    def send(self, *messages):
        self.page.evaluate(
            """([origin, messages]) => {
                for (const message of messages) mountain.contentWindow.postMessage(message, origin);
            }""", [MOUNTAIN, messages])

    def assert_theme(self, frame, theme, mode=None):
        expect(frame.locator("html")).to_have_attribute("data-theme", theme)
        if mode is None:
            expect(frame.locator("label[for=theme]")).to_be_hidden()
        else:
            expect(frame.locator("label[for=theme]")).to_be_visible()
            expect(frame.locator("#theme")).to_have_value(mode)

    def flush_ready(self, frame, origin=HOME):
        # A second message from the child queues after any immediate protocol response.
        marker = self.page.evaluate("window.delivered ? window.delivered + 1 : 1")
        frame.evaluate(
            "([origin, marker]) => parent.postMessage({fixtureBarrier: marker}, origin)",
            [origin, marker],
        )
        self.page.wait_for_function("marker => window.delivered === marker", arg=marker, polling=20)

    def test_fresh_invalid_and_saved_standalone_modes(self):
        self.page.goto(DASHBOARD)
        self.assert_theme(self.page, "dark", "auto")
        self.assertIsNone(self.page.evaluate("key => localStorage.getItem(key)", STORAGE_KEY))
        self.page.evaluate("key => localStorage.setItem(key, 'sepia')", STORAGE_KEY)
        self.page.reload()
        self.assert_theme(self.page, "dark", "auto")

        for mode, effective in (("light", "light"), ("dark", "dark"), ("auto", "dark")):
            with self.subTest(mode=mode):
                self.page.locator("#theme").select_option(mode)
                self.page.reload()
                self.assert_theme(self.page, effective, mode)
                self.assertEqual(self.page.evaluate("key => localStorage.getItem(key)", STORAGE_KEY), mode)

    def test_standalone_auto_clock_boundaries(self):
        self.page.goto(DASHBOARD)
        self.page.clock.run_for(14_999)
        self.assert_theme(self.page, "dark", "auto")
        self.page.clock.run_for(1)
        self.assert_theme(self.page, "light", "auto")
        self.page.clock.set_system_time("2026-07-02T18:59:45-07:00")
        self.page.clock.run_for(14_999)
        self.assert_theme(self.page, "light", "auto")
        self.page.clock.run_for(1)
        self.assert_theme(self.page, "dark", "auto")

    def test_delayed_home_updates_expiry_recovery_and_no_feedback(self):
        frame = self.open_wall()
        session = self.ready(1)
        frame.locator("#theme").select_option("dark")
        self.page.clock.run_for(15_000)
        self.assertEqual(self.ready(2), session)
        self.assert_theme(frame, "dark", "dark")

        self.send(self.state(session))
        self.assert_theme(frame, "light")
        self.assertEqual(frame.evaluate("key => localStorage.getItem(key)", STORAGE_KEY), "dark")
        self.page.clock.run_for(30_000)
        self.assertEqual(self.ready(4), session)
        self.send(self.state(session, "dark"))
        self.assert_theme(frame, "dark")
        self.flush_ready(frame)
        self.assertEqual(self.ready(4), session)
        self.assertEqual(frame.evaluate("key => localStorage.getItem(key)", STORAGE_KEY), "dark")

        self.page.clock.run_for(59_999)
        self.assertEqual(self.ready(7), session)
        self.assert_theme(frame, "dark")
        self.page.clock.run_for(1)
        self.assertEqual(self.ready(8), session)
        self.assert_theme(frame, "dark", "dark")
        self.send(self.state(session))
        self.assert_theme(frame, "light")

    def test_malformed_messages_and_wrong_source_and_origin(self):
        frame = self.open_wall()
        session = self.ready(1)
        valid = self.state(session)
        invalid = [
            None, [valid], STATE, {**valid, "type": READY},
            {**valid, "version": "1"}, {**valid, "version": 2}, {**valid, "version": True},
            {**valid, "sessionId": session.upper()}, {**valid, "sessionId": "0" * 32},
            {**valid, "sessionId": None}, {**valid, "effectiveTheme": "auto"},
            {**valid, "effectiveTheme": "Light"}, {**valid, "effectiveTheme": None},
        ]
        frame.evaluate("""state => window.dispatchEvent(new MessageEvent('message', {
          origin: 'http://localhost:8123', source: parent, data: state
        }))""", valid)
        sibling = self.page.frame(url="about:srcdoc")
        sibling.evaluate("""([origin, state]) => {
          const child = parent.document.getElementById('mountain').contentWindow;
          child.postMessage(state, origin);
          child.postMessage({fixtureBarrier: 'sibling'}, origin);
        }""", [MOUNTAIN, valid])
        frame.wait_for_function("window.received === 'sibling'", polling=20)
        self.send(*invalid, {"fixtureBarrier": "home"})
        frame.wait_for_function("window.received === 'home'", polling=20)
        self.assert_theme(frame, "dark", "auto")
        self.send(valid)
        self.assert_theme(frame, "light")

    def test_other_origin_receives_no_ready(self):
        frame = self.open_wall(OTHER_HOME)
        self.page.clock.run_for(15_000)
        self.flush_ready(frame, OTHER_HOME)
        self.assertEqual(self.page.evaluate("readyMessages"), [])
        self.assert_theme(frame, "light", "auto")

    def test_iframe_navigation_and_recreation_require_new_session(self):
        frame = self.open_wall()
        previous = self.ready(1)
        self.send(self.state(previous))
        self.assert_theme(frame, "light")

        for count, action, url in (
            (2, "mountain.src += '?navigate'", DASHBOARD + "?navigate"),
            (3, """() => {
                const replacement = mountain.cloneNode();
                replacement.src = mountain.src.split('?')[0];
                mountain.replaceWith(replacement);
            }""", DASHBOARD),
        ):
            with self.subTest(action=action):
                with self.page.expect_event("framenavigated", predicate=lambda frame: frame.url == url):
                    self.page.evaluate(action)
                frame = self.page.frame(url=url)
                current = self.ready(count)
                self.assertNotEqual(current, previous)
                self.send(self.state(previous), {"fixtureBarrier": "stale-session"})
                frame.wait_for_function("window.received === 'stale-session'", polling=20)
                self.assert_theme(frame, "dark", "auto")
                self.send(self.state(current, "dark"))
                self.assert_theme(frame, "dark")
                previous = current

    def test_visibility_and_persisted_pageshow(self):
        frame = self.open_wall()
        session = self.ready(1)
        self.send(self.state(session))
        self.assert_theme(frame, "light")
        frame.evaluate("""() => {
          Object.defineProperty(document, 'hidden', {get: () => window.fixtureHidden});
          window.fixtureHidden = true;
          document.dispatchEvent(new Event('visibilitychange'));
          window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: false}));
        }""")
        self.flush_ready(frame)
        self.assertEqual(self.ready(1), session)
        frame.evaluate("""() => {
          window.fixtureHidden = false;
          document.dispatchEvent(new Event('visibilitychange'));
        }""")
        self.assertEqual(self.ready(2), session)
        # Simulate elapsed time without running suspended interval callbacks.
        frame.evaluate("""() => {
          const resumed = performance.now() + 60_000;
          Object.defineProperty(performance, 'now', {value: () => resumed});
          window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}));
        }""")
        self.assertEqual(self.ready(3), session)
        self.assert_theme(frame, "dark", "auto")
