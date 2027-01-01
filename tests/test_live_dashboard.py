"""Chromium tests of the private dashboard served by the real scheduler and API."""

from copy import deepcopy
from itertools import product
import os
import re
import tempfile
import time
import unittest
from datetime import datetime, timezone
from email.utils import formatdate
import json
from pathlib import Path
from threading import Event, Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from mountain_service import backcountry, cameras, store
from mountain_service.api import LocalAPI
from mountain_service.collect import Collector, FetchError
from mountain_service.sources import RESORT_SNOW, RESORT_SOURCES, RESORT_WEATHER, SOURCES
from mountain_service.tests.test_backcountry import bulletin_fixture
from mountain_service.tests.test_cameras import jpeg, metadata
from mountain_service.tests.test_service import ANCHOR, forecast, profile
from mountain_service.tests.test_whitewater import NOW as RESORT_NOW, snow_html, station_html
from poc.synthetic import valley_fixture


class LiveDashboardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def start(self, resort=False, hold_initial_weather=False, *, clock_confirmed=False, guidance=False, automatic=False):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "mountain.sqlite"
        store.prepare(path)
        self.now = int(RESORT_NOW.timestamp()) if resort else ANCHOR
        self.gate = Event()
        self.gate.set()
        self.ifs_error = None
        self.calls = []
        self.stale_nelson = False
        self.camera_frame_number = 0
        self.camera_offline = False
        self.resort_unavailable = False
        self.clock_confirmed = clock_confirmed
        configured = tuple(source for source in SOURCES.values() if resort or source not in RESORT_SOURCES)
        if resort:
            Collector(path, (RESORT_SNOW,), lambda: self.now - 10, fetch_resort=self.fetch_resort).cycle()
        collector = Collector(path, (*configured, cameras.DRIVEBC), lambda: self.now, self.fetch,
                              lambda: self.now, self.fetch_image, fetch_resort=self.fetch_resort)
        collector.cycle()
        stop = Event()
        failed = Event()
        self.guidance_calls = []
        feeds = backcountry.Backcountry(lambda: self.now, bulletins=guidance, sherpa=guidance, automatic=automatic,
                                        fetch=self.fetch_guidance)
        api = LocalAPI(0, path, {s.key for s in collector.sources}, failed, lambda: self.now, collector,
                       whitewater_clock_confirmed=clock_confirmed, backcountry=feeds)
        self.origin = f"http://127.0.0.1:{api.server_port}"
        self.api = api
        http = Thread(target=api.serve_forever, daemon=True)
        http.start()
        self.addCleanup(api.server_close)
        self.addCleanup(http.join, 5)
        self.addCleanup(api.shutdown)
        worker = Thread(target=collector.run, args=(stop, failed), daemon=True)
        worker.start()

        def stop_worker():
            stop.set()
            self.gate.set()
            collector.wake.set()
            worker.join(5)

        self.addCleanup(stop_worker)
        self.page = self.browser.new_page(viewport={"width": 1920, "height": 1080}, has_touch=guidance)
        self.addCleanup(self.page.close)
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.requests = []
        self.page.on("request", lambda request: self.requests.append(request.url))
        if hold_initial_weather:
            self.initial_weather = []
            self.page.route("**/v1/weather", lambda route: self.initial_weather.append(route), times=1)
        self.page.goto(self.origin)
        if not hold_initial_weather:
            expect(self.page.locator("#live-summary")).to_contain_text("ECMWF IFS HRES fresh")

    def tearDown(self):
        self.assertEqual(self.errors, [])
        self.assertTrue(all(url.startswith(self.origin + "/") for url in self.requests))

    def fetch_resort(self, url):
        if self.resort_unavailable:
            raise FetchError("http_503", "interval")
        if url == RESORT_SNOW.link:
            return snow_html(self.now - 3600)
        self.assertEqual(url, RESORT_WEATHER.link)
        return (station_html(self.now, lodge=2, summit=-2, summit_lag=900)
                if self.clock_confirmed else station_html(self.now))

    def fetch_guidance(self, url, types, limit):
        self.guidance_calls.append(url)
        if url == backcountry.POINT_URL:
            return json.dumps(bulletin_fixture(self.now)).encode(), None
        cycle = backcountry.sherpa_cycle(self.now)
        if url == backcountry.SHERPA_URL.format(hour=cycle.hour):
            chart = Path(__file__).resolve().parents[1] / "review" / "v0.6.0" / "sherpa-synthetic.png"
            return chart.read_bytes(), formatdate(cycle.timestamp() + 3600, usegmt=True)
        raise AssertionError("Unexpected source request")

    def fetch_image(self, url):
        self.assertEqual(url, cameras.IMAGE_URL)
        self.camera_frame_number += 1
        return jpeg(self.camera_frame_number)

    def fetch(self, url):
        if url == cameras.METADATA_URL:
            return metadata(self.now - 60, is_on=not self.camera_offline)
        model = parse_qs(urlsplit(url).query).get("models", ["nelson"])[0]
        self.calls.append(model)
        anchor = self.now // 3600 * 3600
        if model == "nelson":
            payload = valley_fixture()
            valid = self.now - (10800 if self.stale_nelson else 600)
            payload["features"][0]["properties"]["obs_date_tm"] = datetime.fromtimestamp(
                valid, timezone.utc).isoformat()
            return payload
        if model == "gfs025":
            payload = profile([anchor + i * 3600 for i in range(3)])
            payload["hourly"]["temperature_850hPa"][1] = -2
            for name, series in payload["hourly"].items():
                if name != "time":
                    series[2] = None
            return payload
        if model == "ecmwf_ifs":
            if not self.gate.wait(8):
                raise AssertionError("Timed out waiting for fixture")
            if self.ifs_error:
                raise self.ifs_error
            payload = forecast(self.now, 169)
            payload[1]["hourly"]["temperature_2m"][:4] = [-1, -8, -10, -1]
            return payload
        payload = forecast(self.now, 45)
        payload[0]["hourly"]["snowfall"] = [0.25] * 45
        return payload

    def test_resume_coalesces_discards_late_weather_and_recovers_without_post(self):
        self.start(resort=True, hold_initial_weather=True)
        page = self.page
        weather = page.request.get(self.origin + "/v1/weather").json()
        stale = deepcopy(weather)
        stale["sources"]["whitewater"]["data"]["values"]["24h"] = 99
        reads = []
        def respond(route):
            reads.append(route.request.method)
            if len(reads) == 2:
                route.fulfill(status=503)
            elif len(reads) == 4:
                route.fulfill(json={**stale, "as_of": store.iso(self.now-1)})
            else:
                route.fulfill(json=weather)
        page.route("**/v1/weather", respond)
        posts = []
        page.on("request", lambda r: posts.append(r.url) if r.method == "POST" else None)

        def resume():
            page.evaluate("""() => {
              window.dispatchEvent(new PageTransitionEvent('pagehide', {persisted:true}));
              window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted:true}));
              document.dispatchEvent(new Event('resume'));
              window.dispatchEvent(new Event('online'));
            }""")
            page.wait_for_timeout(450)

        snow = page.locator("#reported-snow dd").nth(1)
        resume()
        expect(snow).to_have_text("22 cm")
        self.assertEqual(reads, ["GET"])
        self.initial_weather[0].fulfill(json=stale)
        page.wait_for_timeout(150)
        expect(snow).to_have_text("22 cm")
        resume()
        expect(page.locator("#live-summary")).to_contain_text("unavailable")
        resume()
        expect(snow).to_have_text("22 cm")
        resume()
        expect(snow).to_have_text("Unavailable")
        resume()
        expect(snow).to_have_text("22 cm")
        self.assertEqual(reads, ["GET"] * 5)
        self.assertFalse(posts)

    def test_visibility_restores_without_upstream_refresh_and_updates_time_selection(self):
        self.start(resort=True)
        page = self.page
        view = page.locator("#profile-valid")
        expect(view).to_contain_text("Multiple freezing layers")
        page.locator('#air-controls [data-air="timeline"]').click()
        slider = page.locator("#overview-hour")
        slider.press("ArrowRight")
        expect(view).to_contain_text("Below freezing")
        expect(page.locator("#air-large .cold")).to_have_count(1)
        slider.press("ArrowRight")
        expect(view).to_contain_text("Forecast unavailable")
        page.keyboard.press("Escape")
        page.locator('#air-controls [data-air="now"]').click()
        expect(view).to_contain_text("Multiple freezing layers")
        page.locator('#air-controls [data-air="opening"]').click()
        expect(view).to_contain_text("Forecast unavailable")
        calls = list(self.calls)
        self.requests.clear()
        page.evaluate("""() => {
          let hidden = true
          Object.defineProperties(document, {
            hidden: {get:()=>hidden},
            visibilityState: {get:()=>hidden?'hidden':'visible'}
          })
          document.dispatchEvent(new Event('visibilitychange'))
          hidden=false
          document.dispatchEvent(new Event('visibilitychange'))
          document.dispatchEvent(new Event('visibilitychange'))
        }""")
        page.wait_for_timeout(500)
        self.assertEqual(self.requests.count(self.origin+"/v1/weather"), 1)
        self.assertEqual(self.calls, calls)

    def test_sherpa_retries_same_cycle_corrects_and_expires(self):
        self.start(resort=True, guidance=True)
        page = self.page
        page.clock.install()
        path = self.origin + "/v1/backcountry/sherpa"
        data = page.request.get(path, headers={"X-Mountain-Guidance": "1"}).json()
        if data["status"] == "checking":
            page.wait_for_timeout(400)
            data = page.request.get(path, headers={"X-Mountain-Guidance": "1"}).json()
        self.assertIn("image", data["data"])
        image = data["data"]["image"]
        data["cache_until"] = store.iso(self.now + 120)
        page.route(path, lambda route: route.fulfill(json=data))
        calls = []
        def png(route):
            calls.append(route.request.url)
            if len(calls) == 1:
                route.fulfill(status=503)
            else:
                route.continue_()
        page.route(self.origin + image, png)
        page.locator('[data-tab="avalanche"]').click()
        page.locator("#sherpa-open").click()
        canvas = page.locator("#sherpa-image")
        expect(page.locator("#sherpa-status")).to_contain_text("Retrying")
        page.clock.fast_forward(16000)
        expect(canvas).to_be_visible()
        self.assertEqual(len(calls), 2)
        page.clock.fast_forward(16000)
        page.wait_for_timeout(200)
        self.assertEqual(len(calls), 2)
        data["data"]["file_updated_at"] = store.iso(self.now-30)
        data["cache_until"] = store.iso(self.now+5)
        page.clock.fast_forward(16000)
        page.wait_for_timeout(500)
        expect(canvas).to_be_visible()
        self.assertEqual(len(calls), 3)
        page.clock.fast_forward(5100)
        expect(canvas).to_be_hidden()
        expect(canvas).to_have_attribute("width", "0")
        expect(page.locator("#sherpa-status")).to_contain_text("Expired")

    def test_close_during_decode_cannot_resurrect_sherpa(self):
        self.start(resort=True, guidance=True)
        page = self.page
        page.evaluate("""() => {
          const decode = window.createImageBitmap
          window.createImageBitmap = blob => new Promise(resolve => {
            window.finish = () => resolve(decode(blob))
            document.body.dataset.decoding = "pending"
          })
        }""")
        page.locator('[data-tab="avalanche"]').click()
        page.locator("#sherpa-open").click()
        expect(page.locator("body")).to_have_attribute("data-decoding", "pending")
        page.keyboard.press("Escape")
        page.evaluate("window.finish()")
        page.wait_for_timeout(200)
        expect(page.locator("#sherpa-image")).to_have_attribute("width", "0")
        expect(page.locator("#sherpa-image")).to_be_hidden()


    def test_initial_loading_transitions_to_fresh_data_on_phone(self):
        self.start(hold_initial_weather=True)
        page = self.page
        page.set_viewport_size({"width": 390, "height": 844})
        expect(page.locator("#live-summary-compact")).to_have_text("Loading weather…")
        expect(page.locator("#metrics")).to_have_attribute("aria-busy", "true")
        expect(page.locator("#refresh-button")).to_be_disabled()
        self.assertEqual(len(self.initial_weather), 1)
        self.initial_weather[0].continue_()
        expect(page.locator("#live-summary-compact")).not_to_have_text("Loading weather…")
        expect(page.locator("#metrics")).not_to_have_attribute("aria-busy", "true")
        expect(page.locator("#metrics dd")).to_have_count(4)
        expect(page.locator("#refresh-button")).to_be_enabled()

    def test_live_sources_layout_and_multiple_crossings(self):
        self.start()
        page = self.page
        expect(page.locator("#scenario")).to_be_hidden()
        expect(page.locator("#forecast-reference")).to_contain_text("-6.1°C")
        expect(page.locator("#reported-snow dd")).to_have_text(["Unavailable"] * 3)
        expect(page.locator("#forecast-snow dd")).to_have_text("0–4 cm")
        expect(page.locator("#dangerDetail .danger")).to_have_count(0)
        expect(page.locator("#hrdps-summary")).to_contain_text("Next 24 h snow 6 cm")
        expect(page.locator("#powdercards .pred strong")).to_have_text("6–13 cm")
        expect(page.locator("#extended-powder")).to_contain_text("Extended outlook · IFS only · 22 cm")
        expect(page.locator("#powdercards .powder").first).to_contain_text("Unavailable")
        expect(page.locator("#profile .freeze")).to_have_count(2)
        expect(page.locator("#profile-valid")).to_contain_text("1,300 m · 1,533 m")
        expect(page.locator("#profile-valid")).to_contain_text("Valid Jan 15")
        expect(page.locator("#inversion-comparison")).to_contain_text("+5.5°C · Notable")
        expect(page.locator("#inversion-timing")).to_contain_text("Duration 1–3 h")
        self.assertTrue(page.evaluate("document.documentElement.scrollHeight <= innerHeight"))
        page.locator('[data-tab="forecast"]').click()
        expect(page.locator("#model-comparison tr:nth-last-child(-n+3) td:nth-child(2)")).to_have_text(["0 cm", "16 cm", "22 cm"])
        expect(page.locator("#model-comparison tr").filter(has_text="Next 24 h").locator("td")).to_have_text(["0 cm", "6 cm"])
        page.get_by_role("button", name="Hourly guidance").click()
        page.locator("#hrdps-hourly summary").click()
        expect(page.locator("#hrdps-hourly tbody tr")).to_have_count(45)
        page.locator("#model-detail").get_by_role("button", name="Close").click()
        page.get_by_role("button", name="Atmospheric detail").click()
        page.locator("#freezechart summary").click()
        expect(page.locator("#freezechart tbody")).to_contain_text("Below freezing at all samples")
        expect(page.locator("#freezechart tbody")).to_contain_text("Forecast unavailable")
        page.locator("#profile-detail").get_by_role("button", name="Close").click()
        for width in (320, 390, 768):
            page.set_viewport_size({"width": width, "height": 844})
            for tab in ("overview", "forecast", "webcams", "avalanche", "sources"):
                with self.subTest(width=width, tab=tab):
                    page.locator(f'[data-tab="{tab}"]').click()
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        expect(page.locator("#live-sources")).to_contain_text("Last checked")
        expect(page.locator("#live-sources")).to_contain_text("Last successful check")
        expect(page.locator("#live-sources")).to_contain_text("Valid")
        expect(page.locator("#live-sources")).to_contain_text("Southridge")
        expect(page.locator("#live-sources")).to_contain_text("Unavailable · collection disabled")
        page.locator("#theme").select_option("light")
        expect(page.locator("html")).to_have_attribute("data-theme", "light")

    def test_visible_overview_cold_shared_wake_and_restart(self):
        self.start(resort=True, guidance=True, automatic=True)
        page = self.page
        path = self.origin + "/v1/backcountry/bulletin"
        copy = page.locator("#regional-copy")
        expect(copy).to_contain_text("Fictional flurries")
        self.assertEqual(self.guidance_calls, [backcountry.POINT_URL])
        reads = self.requests.count(path)
        page.locator(".expert-entry").tap()
        expect(page.locator("#expert-discussion")).to_contain_text("Fictional flurries")
        page.keyboard.press("Escape")
        self.assertEqual(self.requests.count(path), reads)
        other = self.browser.new_page()
        self.addCleanup(other.close)
        other.goto(self.origin)
        expect(other.locator("#regional-copy")).to_contain_text("Fictional flurries")
        self.assertEqual(len(self.guidance_calls), 1)
        other.close()
        page.evaluate("window.dispatchEvent(new PageTransitionEvent('pagehide'))")
        expect(page.locator("body")).not_to_contain_text("Fictional flurries")
        self.now += 10*3600
        page.evaluate("""() => {
            dispatchEvent(new PageTransitionEvent('pageshow'))
            dispatchEvent(new Event('online'))
            dispatchEvent(new Event('online'))
        }""")
        expect(copy).to_contain_text("Fictional flurries")
        self.assertEqual(self.requests.count(path), reads+2)
        self.assertEqual(len(self.guidance_calls), 2)
        # Replacing the service loses its RAM edition and budget. Re-entry
        # shares one new start even though the previous process just checked.
        self.api.backcountry = backcountry.Backcountry(lambda: self.now, bulletins=True,
            automatic=True, fetch=self.fetch_guidance)
        page.reload()
        expect(copy).to_contain_text("Fictional flurries")
        self.assertEqual(self.guidance_calls, [backcountry.POINT_URL]*3)

    def test_automatic_due_correction_expiry_and_backoff(self):
        self.start(resort=True, guidance=True)
        page = self.page
        source = page.request.get(self.origin+"/v1/weather").json()
        source["automatic_bulletin"] = True
        page.route("**/v1/weather", lambda route: route.fulfill(json=source))
        now = datetime.fromisoformat("2026-12-31T09:00:00-07:00").timestamp()
        report = backcountry.bulletin_view(bulletin_fixture(now-15*3600))
        report["weather"] = "Wednesday Night\nSnow.\nThursday:\nLittle in the west.\nFriday — Clearing."
        data = dict(as_of=store.iso(now), cache_until=store.iso(now+30),
                    status="available", checking=False, next_check_at=store.iso(now+2), data=report)
        reads = []

        def respond(route):
            reads.append(route.request.url)
            route.fulfill(json=data)

        page.route("**/v1/backcountry/bulletin", respond)
        page.clock.install()
        page.reload()
        copy = page.locator("#regional-copy")
        expect(copy).to_have_text(report["weather"])
        expect(page.locator("#regional-title")).to_contain_text("Thursday section")
        self.assertTrue(copy.evaluate("el=>el.scrollTop>0"))
        page.locator(".expert-entry").click()
        discussion = page.locator("#expert-discussion")
        expect(discussion).to_contain_text("Little in the west.")
        report.update(version=2, weather="Correction. Snow in the east, not the west.")
        data.update(cache_until=store.iso(now+3), next_check_at=store.iso(now+10800))
        page.clock.fast_forward(2100)
        expect(discussion).to_contain_text("Correction.")
        expect(copy).to_contain_text("Correction.")
        page.clock.fast_forward(3100)
        expect(discussion).to_contain_text("Expired")
        expect(page.locator("body")).not_to_contain_text("Correction.")
        expect(page.locator("#expert-bulletin")).to_have_attribute("href", "https://avalanche.ca/en/map")
        page.clock.fast_forward(16000)
        self.assertEqual(len(reads), 2)
        page.keyboard.press("Escape")
        data.update(status="unavailable", data=None)
        page.reload()
        expect(copy).to_contain_text("Unavailable")
        page.clock.fast_forward(16000)
        self.assertEqual(len(reads), 3)

    def test_automatic_legacy_response_and_late_generation(self):
        self.start(resort=True, guidance=True)
        page = self.page
        source = page.request.get(self.origin+"/v1/weather").json()
        source["automatic_bulletin"] = True
        page.route("**/v1/weather", lambda route: route.fulfill(json=source))
        pending = []
        path = "**/v1/backcountry/bulletin"
        report = backcountry.bulletin_view(bulletin_fixture(self.now))
        old = dict(status="available", data=report, as_of=store.iso(self.now),
                   cache_until=store.iso(self.now+600))
        page.route(path, lambda route: route.fulfill(json=old))
        page.route(path, lambda route: pending.append(route), times=1)
        with page.expect_request(path):
            page.reload()
        page.locator('[data-tab="sources"]').click()
        pending[0].fulfill(json={**old, "checking": False, "next_check_at": store.iso(self.now+7200)})
        expect(page.locator("body")).not_to_contain_text("Fictional flurries")
        page.locator('[data-tab="overview"]').click()
        expect(page.locator("#regional-copy")).to_contain_text("Open Discussion")
        page.locator(".expert-entry").click()
        expect(page.locator("#expert-discussion")).to_contain_text("Fictional flurries")

    def test_expert_weather_demand_only_and_shared_budget(self):
        self.start(resort=True, guidance=True)
        page = self.page
        calls = []
        feed = self.api.backcountry.bulletin

        def fetch(*args):
            calls.append(args[0])
            return self.fetch_guidance(*args)

        feed.fetch = fetch
        for tab in ("forecast", "overview", "forecast"):
            page.locator(f'[data-tab="{tab}"]').tap()
        self.assertFalse(any("/backcountry/" in url for url in self.requests))
        page.locator("#forecast-expert summary").tap()
        expect(page.locator("#forecast-discussion")).to_contain_text("Fictional flurries")
        expect(page.locator("#bulletin-discussion")).to_be_empty()
        page.locator('[data-tab="overview"]').tap()
        expect(page.locator("#forecast-discussion")).to_be_empty()
        page.locator(".expert-entry").press("Enter")
        discussion = page.locator("#expert-discussion")
        expect(discussion).to_contain_text("Fictional flurries")
        expect(page.locator("#expert-target")).to_contain_text("HRDPS")
        other = self.browser.new_page()
        self.addCleanup(other.close)
        other.goto(self.origin)
        other.locator('[data-tab="avalanche"]').click()
        expect(other.locator("#regional-discussion")).to_contain_text("Fictional flurries")
        other.close()
        page.evaluate("document.dispatchEvent(new Event('mountain-view-leave'))")
        expect(discussion).to_be_empty()
        expect(page.locator("#expert-bulletin")).to_have_attribute("href", "https://avalanche.ca/en/map")
        page.evaluate("document.dispatchEvent(new Event('mountain-view-enter'))")
        expect(discussion).to_contain_text("Fictional flurries")
        page.keyboard.press("Escape")
        expect(discussion).to_be_empty()
        expect(page.locator(".expert-entry")).to_be_focused()
        page.locator("#overview-week button").nth(2).tap()
        page.locator('#snow-evidence [data-open-detail="expert-detail"]').tap()
        expect(discussion).to_contain_text("Fictional flurries")
        hours = page.locator("#snow-evidence .evidence p").first.inner_text().split(" · ")[0]
        expect(page.locator("#expert-target")).to_contain_text(hours)
        self.assertEqual(calls, [backcountry.POINT_URL])
        self.assertFalse(any("/sherpa" in url for url in self.requests))

    def test_expert_weather_preserves_qualifiers_revisions_and_missing_periods(self):
        self.start(resort=True, guidance=True)
        page = self.page
        weather = page.request.get(self.origin + "/v1/weather").json()
        for key, rate in (("ifs", 0), ("hrdps", 3)):
            amounts = weather["sources"][key]["data"]["points"]["lodge"]["values"]["snowfall"]
            amounts[:] = [rate] * len(amounts)
        page.route("**/v1/weather", lambda r: r.fulfill(json=weather))
        page.reload()
        expect(page.locator("#forecast-spread")).to_contain_text("Models split")
        before = page.locator("#metrics").inner_text()
        report = backcountry.bulletin_view(bulletin_fixture(self.now))
        result = dict(status="available", as_of=store.iso(self.now),
                      cache_until=store.iso(self.now + 600), data=report)
        page.route("**/v1/backcountry/bulletin", lambda r: r.fulfill(json=result))
        discussion = page.locator("#expert-discussion")
        for version, wording in enumerate((
            "Heavy snow developing overnight. Freezing level falling to 900 m.",
            "Light snow ending at noon. Freezing level rising to 2,000 m.",
            "Dry tonight. No snow expected in the southern Selkirks.",
            "Rain changing to mixed rain and snow if the front passes. Timing uncertain.",
            "Heavy snow near Fernie only. Light flurries in the Selkirks.",
            "05:00–17:00 only. No overnight forecast.",
            "Snow possible. " * 60 + "\nExcept in Ymir.",
            '<img src=x onerror=alert(1)> <a href="https://example.invalid">rain</a>',
        ), 1):
            with self.subTest(version=version):
                report.update(weather=wording, version=version)
                page.locator(".expert-entry").tap()
                expect(discussion.locator(".bulletin-copy")).to_have_text(wording)
                expect(discussion).to_contain_text(f"v{version}")
                expect(discussion.locator("a,img,script")).to_have_count(0)
                expect(page.locator("#expert-target")).to_contain_text("Regional only")
                page.keyboard.press("Escape")
                expect(discussion).to_be_empty()
                self.assertEqual(before, page.locator("#metrics").inner_text())

    def test_expert_weather_fail_closed_and_clear_on_expiry(self):
        self.start(resort=True, guidance=True)
        page = self.page
        report = backcountry.bulletin_view(bulletin_fixture(self.now))
        common = dict(status="available", as_of=store.iso(self.now), cache_until=store.iso(self.now+600))
        result = {}
        page.route("**/v1/backcountry/bulletin", lambda r: r.fulfill(json=result))
        discussion = page.locator("#expert-discussion")
        before = page.locator("#forecast-snow").inner_text()
        for change, expected in (
            (dict(weather=None), "discussion unavailable"),
            (dict(weather={"new": "format"}), "discussion unavailable"),
            (dict(issued_at=store.iso(self.now+60)), "could not be verified"),
            (dict(url="https://avalanche.ca.example.invalid/forecasts/x"), "could not be verified"),
            (dict(valid_until=store.iso(self.now-1)), "could not be verified"),
        ):
            result = dict(common, data=dict(report, **change))
            page.locator(".expert-entry").click()
            expect(discussion).to_contain_text(expected)
            expect(discussion).not_to_contain_text("Fictional")
            if "url" in change:
                expect(page.locator("#expert-bulletin")).to_have_attribute("href", "https://avalanche.ca/en/map")
            page.keyboard.press("Escape")
        result = dict(common, data=report, cache_until=store.iso(self.now+1))
        page.locator(".expert-entry").click()
        expect(discussion).to_contain_text("Fictional")
        expect(discussion).to_contain_text("Expired")
        expect(discussion).not_to_contain_text("Fictional")
        page.keyboard.press("Escape")
        page.route("**/v1/backcountry/bulletin", lambda r: r.fulfill(status=503))
        page.locator(".expert-entry").click()
        expect(discussion).to_contain_text("Unavailable")
        expect(page.locator('#expert-detail a').last).to_have_attribute("href", "https://avalanche.ca/weather/forecast")
        self.assertEqual(before, page.locator("#forecast-snow").inner_text())

    def test_backcountry_guidance_touch_display_and_failure(self):
        self.start(resort=True, guidance=True)
        page = self.page
        page.set_viewport_size({"width": 320, "height": 844})
        path = self.origin + "/v1/backcountry/bulletin"
        self.assertEqual(page.request.get(path).status, 403)
        self.assertEqual(page.request.get(path, headers={"X-Mountain-Guidance": "1",
                                                         "Origin": "http://unapproved.invalid"}).status, 403)
        self.assertFalse(any("/backcountry/" in url for url in self.requests))
        page.locator('[data-tab="avalanche"]').tap()
        matrix = page.locator(".danger-matrix")
        expect(matrix.locator("tbody tr").first.locator("td")).to_have_text(
            ["3Considerable", "4High", "2Moderate"])
        expect(matrix.locator("tbody tr").last.locator("td").last).to_have_text("No rating")
        expect(page.locator("#bulletin-summary")).to_contain_text("Valid until")
        expect(page.locator("#bulletin-summary")).to_contain_text("Official forecast confidence: Moderate")
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        expert = page.get_by_role("link", name="Read official outlook")
        expect(expert).to_have_attribute("href", "https://avalanche.ca/weather/forecast")

        more = page.locator("#bulletin-more")
        more.tap()
        discussion = page.locator("#bulletin-detail")
        expect(discussion).to_contain_text("Alpine · N, NE")
        expect(discussion).to_contain_text("Treeline · E")
        expect(discussion).to_contain_text("Fictional flurries overnight")
        expect(discussion).not_to_contain_text("discard()")
        discussion.get_by_role("button", name="Close").press("Escape")
        expect(more).to_be_focused()

        sherpa = page.locator("#sherpa-open")
        self.assertFalse(any("/backcountry/sherpa" in url for url in self.requests))
        self.assertGreaterEqual(sherpa.bounding_box()["height"], 44)
        sherpa.tap()
        dialog = page.locator("#sherpa-detail")
        expect(dialog.locator("canvas")).to_be_visible()
        image = next(url for url in self.requests if "/backcountry/sherpa/" in url)
        self.assertEqual(page.request.get(image).headers.get("cache-control"), "no-store")
        expect(dialog).to_contain_text("Expected cycle")
        expect(dialog).to_contain_text("File updated")
        dialog.get_by_role("button", name="Close").tap()
        expect(dialog.locator("canvas")).to_have_attribute("width", "0")
        page.route("**/v1/backcountry/sherpa", lambda route: route.fulfill(status=503))
        sherpa.tap()
        expect(dialog).to_contain_text("Unavailable")
        expect(dialog.locator("canvas")).to_be_hidden()
        expect(dialog.get_by_role("link", name="Open official viewer")).to_be_visible()
        dialog.get_by_role("button", name="Close").tap()

        result = page.request.get(path, headers={"X-Mountain-Guidance": "1"}).json()
        result["cache_until"] = store.iso(self.now + 1)
        page.route("**/v1/backcountry/bulletin", lambda route: route.fulfill(json=result))
        page.locator('[data-tab="forecast"]').tap()
        page.locator('[data-tab="avalanche"]').tap()
        expect(matrix).to_be_visible()
        expect(page.locator("#bulletin-summary")).to_contain_text("Expired")
        expect(matrix).to_have_count(0)
        expect(more).to_be_hidden()
        expect(page.locator("#bulletin-link")).to_have_attribute("href", "https://avalanche.ca/en/map")

    def test_summit_report_rollover_and_republication_on_normal_poll(self):
        self.start(resort=True)
        page = self.page
        base = page.request.get(self.origin + "/v1/weather").json()
        page.clock.install()
        checks = []

        def report_at(checked, published, amount):
            snapshot = self.snow_fixture(base, checked)
            data = snapshot["sources"]["whitewater"]["data"]
            data["report_updated_at"] = published
            data["values"].update({"24h": amount, "overnight": min(amount, 8)})
            return snapshot

        day_one = "2027-01-15T05:49:00-07:00"
        evening = "2027-01-15T22:55:00-07:00"
        weather = report_at(evening, day_one, 27)

        def serve(route):
            checks.append(route.request.method)
            route.fulfill(json=weather)

        page.route("**/v1/weather", serve)
        page.reload()
        title = page.locator("#report-tier")
        meta = page.locator("#report-meta")
        received = page.locator("#reported-snow dd").nth(1)
        metric = page.locator("#powdercards .powder").first
        expect(title).to_have_text("Major powder day")
        expect(meta).to_contain_text("17 h ago")
        expect(metric).to_have_attribute("data-level", "4")
        expect(received).to_have_text("27 cm")

        def poll():
            with page.expect_response("**/v1/weather"):
                page.clock.fast_forward(15100)

        for checked in ("2027-01-16T00:00:00-07:00", "2027-01-16T05:40:00-07:00",
                        "2027-01-16T05:52:00-07:00"):
            weather = report_at(checked, day_one, 27)
            poll()
            expect(title).to_have_text("Previous report · Fri Jan 15")
            expect(meta).to_contain_text("Updated 05:49")
            expect(page.locator("#resort-report")).to_contain_text("Awaiting today’s report")
            expect(received).to_have_text("27 cm")
            expect(metric).to_have_attribute("data-level", "0")
            expect(metric).to_contain_text("Previous report")
            expect(metric).not_to_contain_text("powder", ignore_case=True)
            expect(page.locator("#resort-report")).to_contain_text("Previous report")
            expect(page.locator("#live-sources")).to_contain_text("Previous report")
            expect(page.locator("#opportunity-headline")).to_have_text("Powder day")
        expect(meta).to_contain_text("24 h ago")
        expect(page.get_by_role("button", name="Open Summit snow report")).to_have_accessible_description(
            re.compile("Previous report.*27 cm.*24 h ago"))
        opportunity = page.locator("#opportunity").inner_text()
        weather = report_at("2027-01-16T05:57:00-07:00", "2027-01-16T05:50:00-07:00", 0)
        poll()
        expect(title).to_have_text("Normal conditions")
        expect(meta).to_contain_text("7 min ago")
        expect(received).to_have_text("0 cm")
        expect(metric).not_to_contain_text("Previous report")
        expect(page.locator("#resort-report")).not_to_contain_text("Previous report")
        self.assertEqual(page.locator("#opportunity").inner_text(), opportunity)
        self.assertEqual(checks, ["GET"] * 5)

    def test_summit_unusable_times_do_not_break_forecast_or_sources(self):
        self.start(resort=True)
        page = self.page
        base = page.request.get(self.origin + "/v1/weather").json()
        now = "2027-01-16T05:30:00-07:00"
        weather = self.snow_fixture(base, now)
        page.route("**/v1/weather", lambda r: r.fulfill(json=weather))
        for stamp, status, label in [
            ("2027-01-16T12:30:01Z", "unavailable", "Future report time"),
            ("invalid", "fresh", "Invalid report time"),
            ("2026-02-30T12:00:00Z", "fresh", "Invalid report time"),
            (None, "fresh", "Invalid report time"),
            ("2027-01-15T05:00:00Z", "stale", "Stale report"),
            (None, "unavailable", "Report unavailable"),
        ]:
            with self.subTest(stamp=stamp, status=status):
                source = weather["sources"]["whitewater"]
                source["status"] = status
                if label == "Report unavailable":
                    source["data"] = None
                else:
                    source["data"]["report_updated_at"] = stamp
                page.reload()
                expect(page.locator("#report-tier")).to_have_text(label)
                expect(page.locator("#reported-snow dd")).to_have_text(["Unavailable"]*3)
                expect(page.locator("#powdercards .powder").first).to_have_attribute("data-level", "0")
                expect(page.locator("#resort-report")).to_contain_text(label)
                expect(page.locator("#live-sources")).to_contain_text(label)
                expect(page.locator("#opportunity-headline")).to_have_text("Powder day")
                expect(page.locator("#live-summary")).to_contain_text("ECMWF IFS HRES fresh")

    def test_snow_windows_match_bins_without_using_report_cutoff(self):
        self.start(resort=True)
        page = self.page
        base = page.request.get(self.origin + "/v1/weather").json()
        weather = base
        page.route("**/v1/weather", lambda route: route.fulfill(json=weather))
        for as_of, amount, expected_start in (
            ("2026-11-27T01:00:00Z", "15–30 cm", "18:00 → Fri"),
            ("2026-11-27T01:30:00Z", "14–28 cm", "19:00 → Fri"),
            ("2026-11-27T15:30:00Z", "1–2 cm", "08:00–09:00 hour in progress"),
            ("2026-11-27T16:00:00Z", "17–34 cm", "16:00 → Sat"),
            ("2025-03-09T00:00:00Z", "16–32 cm", "16:00 → Sun"),
            ("2025-11-01T23:00:00Z", "18–36 cm", "16:00 → Sun"),
            ("2026-03-08T00:00:00Z", "16–32 cm", "16:00 → Sun"),
            ("2026-11-01T23:00:00Z", "17–34 cm", "16:00 → Mon"),
        ):
            with self.subTest(as_of=as_of):
                weather = self.snow_fixture(base, as_of)
                page.reload()
                expect(page.locator("#forecast-snow dd")).to_have_text(amount)
                expect(page.locator("#forecast-snow dt")).to_contain_text(expected_start)
                expect(page.locator("#reported-snow dd")).to_have_text(["17 cm", "22 cm", "65 cm"])

    @staticmethod
    def snow_fixture(base, as_of):
        weather = deepcopy(base)
        weather["as_of"] = as_of
        # Move the synthetic report along with historical test clocks.
        weather["sources"]["whitewater"]["data"]["report_updated_at"] = store.iso(
            int(datetime.fromisoformat(as_of).timestamp()) - 3600)
        anchor = int(datetime.fromisoformat(as_of).timestamp()) // 3600 * 3600
        for key, cm in (("ifs", 1), ("hrdps", 2)):
            point = weather["sources"][key]["data"]["points"]["lodge"]
            point["times"] = [anchor + i * 3600 for i in range(75)]
            point["values"]["snowfall"] = [cm] * 75
        return weather

    def test_december_final_hour_and_whole_snow_display(self):
        self.start(resort=True)
        page = self.page
        page.set_viewport_size({"width": 320, "height": 700})
        base = page.request.get(self.origin + "/v1/weather").json()
        weather = self.snow_fixture(base, "2026-12-29T08:05:00-07:00")
        page.route("**/v1/weather", lambda route: route.fulfill(json=weather))
        report = weather["sources"]["whitewater"]["data"]["values"]
        report.update(overnight=.01)
        report["24h"] = 14.99
        for a, b, label, status in (
            (0, 0, "0 cm", "Strong agreement"), (.35, 1, "Up to 1 cm", "Strong agreement"), (.35, 4.98, "<1–<5 cm", "Strong agreement"),
            (.35, 5.1, "<1–5 cm", "Models split"),
            (1.7, 2.1, "2 cm", "Strong agreement"), (None, 3.1, "3 cm", "HRDPS only"),
            (None, None, "Unavailable", "Insufficient data"),
        ):
            with self.subTest(ifs=a, hrdps=b):
                for key, value in (("ifs", a), ("hrdps", b)):
                    values = weather["sources"][key]["data"]["points"]["lodge"]["values"]
                    values["snowfall"][1] = value
                    values["temperature_2m"][1] = -5
                page.reload()
                expect(page.locator("#forecast-snow dd")).to_have_text(label)
                expect(page.locator("#forecast-snow")).to_contain_text("in progress")
                expect(page.locator("#forecast-spread")).to_contain_text(status)
                expect(page.locator("#reported-snow dd").first).to_have_text("<1 cm")
                expect(page.locator("#reported-snow dd").nth(1)).to_have_text("<15 cm")
                expect(page.locator("#model-comparison")).to_contain_text("Full hour in progress")
                expect(page.locator("#overview-week button").first).to_have_accessible_name(
                    re.compile("Full 08:00–09:00 hour in progress"))
                page.locator('[data-window="night"]').click()
                evidence = page.locator("#snow-evidence .evidence").first
                expect(evidence).to_contain_text(label)
                expect(evidence).to_contain_text("Remaining snow unknown")
                page.keyboard.press("Escape")
                expect(page.locator('[data-window="night"]')).to_be_focused()
                self.assertNotRegex(page.locator("body").text_content(), r"\d+\.\d+\s*cm\b")

    def test_snow_windows_require_each_hour_and_name_single_models(self):
        self.start(resort=True)
        page = self.page
        base = page.request.get(self.origin + "/v1/weather").json()
        weather = self.snow_fixture(base, "2026-11-27T02:30:00Z")
        page.route("**/v1/weather", lambda route: route.fulfill(json=weather))
        sources = weather["sources"]
        ifs = sources["ifs"]["data"]["points"]["lodge"]
        hrdps = sources["hrdps"]["data"]["points"]["lodge"]
        # An interior null and a missing timestamp are both incomplete.
        ifs["values"]["snowfall"][4] = None
        page.reload()
        expect(page.locator("#forecast-snow dd")).to_have_text("26 cm")
        expect(page.locator("#forecast-spread")).to_contain_text("HRDPS only")
        page.locator('[data-tab="forecast"]').click()
        overnight = page.locator("#model-comparison tr").filter(has_text="New snow by 9 a.m.")
        expect(overnight.locator("td")).to_have_text(["—", "26 cm"])
        expect(overnight).to_contain_text("HRDPS only")

        hrdps["times"].pop(4)
        for values in hrdps["values"].values():
            values.pop(4)
        page.reload()
        expect(page.locator("#forecast-snow dd")).to_have_text("Unavailable")

        # Exact boundary: the bin ending at the cutoff is already elapsed.
        weather = self.snow_fixture(base, "2026-11-27T03:00:00Z")
        weather["sources"]["hrdps"]["status"] = "stale"
        ifs = weather["sources"]["ifs"]["data"]["points"]["lodge"]
        ifs["values"]["snowfall"][0] = 99
        weather["sources"]["whitewater"]["status"] = "stale"
        page.reload()
        expect(page.locator("#forecast-snow dd")).to_have_text("13 cm")
        expect(page.locator("#forecast-spread")).to_contain_text("IFS only")
        expect(page.locator("#report-meta")).to_contain_text("Stale")
        expect(page.locator("#reported-snow dd")).to_have_text(["Unavailable"] * 3)

        # Missing the bin ending at opening invalidates the whole window.
        ifs["values"]["snowfall"][13] = None
        page.reload()
        expect(page.locator("#forecast-snow dd")).to_have_text("Unavailable")

    def test_snow_agreement_disagreement_and_supported_zero(self):
        self.start(resort=True)
        page = self.page
        weather = self.snow_fixture(page.request.get(self.origin + "/v1/weather").json(),
                                    "2026-11-27T03:00:00Z")
        page.route("**/v1/weather", lambda route: route.fulfill(json=weather))
        expect_overview = page.locator("#forecast-snow")
        for ifs, hrdps, label in ((0, 0, "Strong agreement"), (0.2, 0.3, "Strong agreement"), (0, 1, "Models split")):
            with self.subTest(ifs=ifs, hrdps=hrdps):
                for key, amount in (("ifs", ifs), ("hrdps", hrdps)):
                    point = weather["sources"][key]["data"]["points"]["lodge"]
                    point["values"]["snowfall"][:] = [amount] * len(point["times"])
                page.reload()
                expect(expect_overview).to_contain_text("09:00")
                expect(page.locator("#forecast-spread")).to_contain_text(label)
                expect(page.locator("#model-coverage")).to_contain_text("Opening assumed")
                if ifs == hrdps:
                    expect(expect_overview.locator("dd")).to_have_text("0 cm")
                if hrdps == 1:
                    expect(page.locator("#forecast-spread")).to_have_class(re.compile("snow-disagreement"))
                    expect(page.locator("#powdercards .pred")).to_contain_text("0–24 cm")

    def test_temperature_trends_keep_measurements_separate_and_show_gaps(self):
        self.start(resort=True)
        page = self.page
        weather = page.request.get(self.origin + "/v1/weather").json()
        page.route("**/v1/weather", lambda route: route.fulfill(json=weather))
        values = weather["sources"]["ifs"]["data"]["points"]["lodge"]["values"]
        values["temperature_2m"][2] = None
        page.reload()
        page.locator('[data-tab="forecast"]').click()
        trends = page.locator("#temperature-trends")
        lodge = trends.locator(".trend-site").filter(has=page.get_by_role("heading", name="Lodge", exact=True))
        expect(lodge.locator(".trend-ifs path")).to_have_attribute("d", re.compile(r"M.*M"))
        expect(lodge.locator(".trend-observed")).to_have_count(1)
        expect(lodge.locator(".trend-hrdps path")).to_have_attribute("d", re.compile(r"M"))
        summit = trends.locator(".trend-site").filter(has_text="Summit Top")
        expect(summit).to_contain_text("Measured")
        expect(summit.locator("svg")).to_have_count(0)
        expect(page.locator("#profile-detail")).to_contain_text("awaits confirmation")

    def test_all_primary_tabs_fit_embedded_wall_with_extreme_data_and_refresh_results(self):
        self.start(resort=True, clock_confirmed=True)
        page = self.page
        self.api.frame_parents[self.origin] = {self.origin}
        base = page.request.get(self.origin + "/v1/weather").json()
        weather = base
        refresh = {"state": "idle", "outcomes": {}, "retry_in": 0}
        page.route("**/v1/weather", lambda route: route.fulfill(json=weather))
        page.route("**/v1/refresh", lambda route: route.fulfill(json=refresh))
        page.route("**/fixture-wall", lambda route: route.fulfill(content_type="text/html", body="""
          <style>body{margin:0} iframe{width:100%;height:100vh;border:0;display:block}
            nav{position:fixed;inset:auto 0 0;height:96px;background:#253545}</style>
          <iframe title="Mountain" src="/"></iframe><nav aria-label="Fixture dock"></nav>
        """))
        cases = ("normal", "heavy with completed refresh", "missing")
        for height, theme, case in product((1080, 900), ("light", "dark"), cases):
            with self.subTest(height=height, theme=theme, case=case):
                page.set_viewport_size({"width": 1920, "height": height})
                weather = deepcopy(base)
                refresh = {"state": "idle", "outcomes": {}, "retry_in": 0}
                if case.startswith("heavy"):
                    report = weather["sources"]["whitewater"]["data"]["values"]
                    report.update(overnight=78, base_depth=404)
                    report["24h"] = 102
                    ifs = weather["sources"]["ifs"]
                    ifs["last_error"] = "long_source_message_" * 60
                    forecast = ifs["data"]["lodge_snowfall_windows"]
                    for key, snow_per_hour in (("ifs", 5.5), ("hrdps", 6.5)):
                        snow = weather["sources"][key]["data"]["points"]["lodge"]["values"]["snowfall"]
                        snow[:] = [snow_per_hour] * len(snow)
                    forecast["max_rolling_24h"]["cm"] = 132
                    weather["sources"]["freezing_profile"]["data"]["crossings"][0] = [
                        {"lower_m": elevation, "upper_m": elevation} for elevation in range(500, 2500, 100)]
                    refresh = {"state": "complete", "retry_in": 0, "outcomes": dict.fromkeys(
                        (*weather["sources"], "drivebc_whitewater"), "weather_budget_exhausted")}
                if case == "missing":
                    for item in weather["sources"].values():
                        item.update(status="unavailable", data=None)
                    weather.update(measured_inversion=None, observed_freezing_elevation=None, camera=None)
                page.goto(self.origin + "/fixture-wall")
                frame = page.frame_locator('iframe[title="Mountain"]')
                expect(frame.locator("#reported-snow dd")).to_have_count(3)
                frame.locator("#theme").select_option(theme)
                extent = frame.locator("#dashboard-scroll")
                dock_y = page.get_by_role("navigation", name="Fixture dock").bounding_box()["y"]
                self.assertEqual(dock_y, height - 96)
                self.assertEqual(extent.bounding_box()["height"], height - 96)
                for tab in ("overview", "forecast", "webcams", "avalanche", "sources"):
                    frame.locator(f'[data-tab="{tab}"]').click()
                    self.assertTrue(extent.evaluate("""node =>
                        node.scrollHeight <= node.clientHeight && node.scrollWidth <= node.clientWidth
                    """), (case, tab))
                    footer = frame.locator("footer").bounding_box()
                    self.assertLessEqual(footer["y"] + footer["height"], dock_y)
                if case.startswith("heavy"):
                    expect(frame.locator("#refresh-brief")).to_have_text("Refresh finished.")
                    frame.get_by_role("button", name="Check results").click()
                    expect(frame.locator("#refresh-detail")).to_contain_text("daily weather budget used")
                    frame.locator("#refresh-detail").get_by_role("button", name="Close").click()
                    frame.get_by_role("button", name="Source status and attribution").click()
                    details = frame.locator("#source-detail")
                    expect(details).to_contain_text("long_source_message_")
                    self.assertTrue(details.locator(".detail-body").evaluate(
                        "node => node.scrollWidth <= node.clientWidth"))
                    details.get_by_role("button", name="Close").click()
                if (height, theme, case) == (900, "dark", "normal"):
                    frame.locator('[data-tab="forecast"]').click()
                    opener = frame.get_by_role("button", name="Atmospheric detail")
                    opener.press("Enter")
                    forecast_detail = frame.locator("#profile-detail")
                    links = forecast_detail.locator(".freezing-links a")
                    external = frame.locator("#external-link-dialog")
                    for link in links.all():
                        address = link.get_attribute("href")
                        link.press("Enter")
                        expect(external.locator("#external-link-address")).to_have_value(address)
                        self.assertEqual(page.context.pages, [page])
                        external.get_by_role("button", name="Close").press("Escape")
                        expect(link).to_be_focused()
                    forecast_detail.get_by_role("button", name="Close").press("Escape")
                    expect(opener).to_be_focused()

    def test_freezing_profile_uses_one_scale_and_preserves_edge_states(self):
        self.start(resort=True)
        page = self.page
        weather = page.request.get(self.origin + "/v1/weather").json()
        source = weather["sources"]["freezing_profile"]
        anchor = source["data"]["times"][0]
        # Legacy snapshots have no coverage array.
        source["data"].pop("hourly_coverage", None)
        page.route("**/v1/weather", lambda route: route.fulfill(json=weather))
        cases = [
            ([(1630, 1630)], "1,630 m", (1, 0, 0, 0)),
            ([(1540, 1710)], "1,540–1,710 m layer", (1, 1, 0, 0)),
            ([(400, 550), (2002, 2002), (2400, 2400)],
             "400–550 m layer (below scale) · 2,002 m · 2,400 m (above scale)", (2, 1, 1, 1)),
            ([(2400, 2600)], "2,400–2,600 m layer (above scale)", (0, 0, 1, 0)),
            ([], "No crossing in sampled layers", (0, 0, 0, 0)),
            (None, "Insufficient coverage", (0, 0, 0, 0)),
        ]
        for levels, description, counts in cases:
            with self.subTest(levels=levels):
                source["data"]["times"] = [anchor]
                source["data"]["crossings"] = [None if levels is None else [
                    {"lower_m": bottom, "upper_m": top} for bottom, top in levels]]
                page.reload()
                expect(page.locator("#profile-valid")).to_contain_text(description)
                expect(page.locator("#profile-valid")).to_contain_text("Valid Nov 26")
                for selector, count in zip((".freeze", ".freeze-layer", ".above", ".below"), counts):
                    expect(page.locator(f"#profile {selector}")).to_have_count(count)
                expect(page.locator("#profile .station-dot")).to_have_count(4)
                if levels == [(1630, 1630)]:
                    self.assertTrue(page.locator("#profile svg").evaluate("""plot => {
                      const line = plot.querySelector('.freeze');
                      const lodge = plot.querySelector('[data-elevation="1630"]');
                      return Math.abs(line.getBBox().y - Number(lodge.getAttribute('cy'))) < .001;
                    }"""))
        source["data"]["crossings"] = [None]
        source["data"]["hourly_coverage"] = [{"state": "unavailable"}]
        page.reload()
        expect(page.locator("#profile-valid")).to_contain_text("Forecast unavailable")
        expect(page.locator("#profile .gfs-floor")).to_have_count(0)

        source["status"] = "stale"
        source["data"]["crossings"] = [[{"lower_m": 1630, "upper_m": 1630}]]
        page.reload()
        expect(page.locator("#profile-valid")).to_contain_text("Stale forecast")
        expect(page.locator("#profile-valid")).not_to_contain_text("1,630 m")
        expect(page.locator("#profile .freeze")).to_have_count(0)

    def test_shared_atmospheric_detail_stale_readings_and_official_links(self):
        self.start(resort=True)
        page = self.page
        expect(page.locator("#forecast-freezing")).not_to_contain_text("Surface 0°C estimate")
        expect(page.locator("#profile")).to_contain_text("Lowest sample 1,200 m")
        expect(page.locator("#profile .surface-mark")).to_have_count(0)
        expect(page.locator("#profile svg")).to_have_attribute("aria-label", re.compile(r"lowest usable GFS sample at 1,200 m"))
        expect(page.locator("#profile .gfs-floor")).to_have_count(1)
        expect(page.locator("#mountain-stations")).to_contain_text("Nelson CS")
        overview_detail = page.get_by_role("button", name="Atmospheric detail")
        overview_detail.click()
        expect(page.locator("#profile-detail")).to_be_visible()
        page.locator("#profile-detail").get_by_role("button", name="Close").press("Escape")
        expect(overview_detail).to_be_focused()
        page.locator('[data-tab="forecast"]').click()
        page.get_by_role("button", name="Atmospheric detail").click()
        dialog = page.locator("#profile-detail")
        expect(dialog).to_contain_text("Sampled intervals")
        expect(dialog).to_contain_text("Measured station temperatures")
        expect(dialog).to_contain_text("awaits confirmation")
        expect(dialog.locator(".coverage-crossing")).to_have_count(2)
        expect(dialog.locator(".coverage-interval")).not_to_have_count(0)
        expect(dialog).to_contain_text("Exact model initialization unavailable")
        links = dialog.locator(".freezing-links a")
        expect(links).to_have_count(2)
        for link in links.all():
            self.assertGreaterEqual(link.bounding_box()["height"], 44)
            expect(link).to_have_attribute("target", "_blank")
        dialog.get_by_role("button", name="Close").click()

        self.now += 2 * 3600 + 1
        page.reload()
        expect(page.locator("#profile-valid")).to_contain_text("Forecast unavailable")
        expect(page.locator("#profile .surface-mark")).to_have_count(0)
        for station in page.locator(".station-reading").all():
            expect(station.locator(".stale-label")).to_have_text("Stale")
            expect(station).to_contain_text("Nov 26")
        expect(page.locator("#temperature-trends .trend-observed")).to_have_count(0)
        expect(page.locator("#temperature-trends .stale-label")).to_have_count(3)

    def test_camera_selection_enlarge_refresh_and_stale_still(self):
        self.start()
        page = self.page
        selector = page.locator('#camera-select')
        road = page.get_by_role('button',name='Previous camera',exact=True)
        image = page.locator('#camhero img')
        expect(selector).to_have_value("5")
        expect(image).to_be_visible()
        self.assertEqual(image.evaluate("node => node.naturalWidth"), 320)
        original = image.get_attribute("src")
        reply = page.request.get(self.origin + original)
        self.assertEqual(reply.headers["content-type"], "image/jpeg")
        self.assertEqual(reply.body(), jpeg(1))
        self.assertIn("private", reply.headers["cache-control"])

        lodge = page.get_by_role('button',name='Next camera',exact=True)
        lodge.focus()
        page.keyboard.press("Enter")
        expect(lodge).to_be_focused()
        expect(page.locator('#camhero')).to_contain_text("Synthetic sample · No current conditions")
        expect(image).to_have_attribute("src", "mountain_service/camera_fixtures/lodge.webp")
        expect(image).to_be_visible()
        expect(page.locator('#camlink a')).to_have_attribute(
            'href', 'https://webcams.skiwhitewater.com/webcams/lodge/current.jpg'
        )
        page.reload()
        expect(selector).to_have_value("0")
        road.click()

        enlarge = page.locator("#camhero [data-enlarge]")
        expect(enlarge).to_be_visible()
        enlarge.focus()
        page.keyboard.press("Enter")
        modal = page.get_by_role("dialog")
        expect(modal.locator("img")).to_be_visible()
        page.keyboard.press("Escape")
        expect(modal).to_be_hidden()
        expect(enlarge).to_be_focused()

        page.locator('[data-tab="webcams"]').click()
        expect(page.locator("#road-camera img")).to_be_visible()
        expect(page.locator("#cameragrid img[src]")).to_have_count(2)
        expect(page.locator("#cameragrid")).to_contain_text("Snow Plot")
        page.set_viewport_size({"width": 390, "height": 844})
        gallery_url = "https://whitewatermountainresort.com/webcams/"
        gallery = page.get_by_role("link", name="Open Whitewater webcam gallery", exact=True)
        expect(gallery).to_have_attribute("href", gallery_url)
        self.assertGreaterEqual(gallery.bounding_box()["height"], 44)
        page.context.route(gallery_url, lambda route: route.fulfill(body="Official gallery fixture"))
        gallery.focus()
        with page.expect_popup() as new_tab:
            page.keyboard.press("Enter")
        popup = new_tab.value
        self.addCleanup(popup.close)
        expect(popup.locator("body")).to_have_text("Official gallery fixture")
        self.assertEqual(popup.url, gallery_url)
        self.assertTrue(popup.evaluate("window.opener === null && document.referrer === ''"))
        expect(page.locator("#webcams")).to_be_visible()

        page.locator("#road-camera [data-enlarge]").click()
        modal.get_by_role("button", name="Close").click()
        expect(modal).to_be_hidden()
        page.locator('[data-tab="overview"]').click()
        expect(selector).to_have_value("5")

        self.now += cameras.MANUAL_SPACING
        page.locator("#refresh-button").click()
        expect(page.locator("#refresh-status")).to_contain_text("DriveBC check succeeded")
        expect(image).not_to_have_attribute("src", original)
        self.assertEqual(page.request.get(self.origin + original).status, 404)
        expect(page.locator("#weather-budget")).to_contain_text("5/6 left")

        self.camera_offline = True
        self.now += cameras.DRIVEBC.fresh_for + 1
        expect(page.locator("#camhero")).to_contain_text("Stale", timeout=20000)
        expect(image).to_be_visible()

    def test_refresh_progress_partial_failure_staleness_and_recovery(self):
        self.start()
        page = self.page
        button = page.locator("#refresh-button")
        status = page.locator("#refresh-status")
        self.now += 61
        self.ifs_error = FetchError("http_503")
        self.gate.clear()
        button.click()
        expect(status).to_contain_text("ECMWF IFS HRES checking")
        expect(button).to_be_disabled()
        self.assertTrue(page.evaluate("document.documentElement.scrollHeight <= innerHeight"))
        expect(page.locator("#powdercards .pred strong")).to_have_text("6–13 cm")
        expect(page.locator("#extended-powder")).to_contain_text("Extended outlook · IFS only · 22 cm")
        self.gate.set()
        expect(status).to_contain_text("ECMWF IFS HRES check failed")
        expect(status).to_contain_text("Canadian HRDPS check succeeded")
        expect(status).to_contain_text("Nelson CS skipped · recently checked")
        expect(page.locator("#powdercards .pred strong")).to_have_text("6–13 cm")
        expect(page.locator("#extended-powder")).to_contain_text("Extended outlook · IFS only · 22 cm")
        self.assertEqual(self.calls.count("ecmwf_ifs"), 2)
        expect(button).to_have_text("Refresh Data (60s)")

        # Scheduled retry uses its original due time and can recover without a page action.
        self.now += 61
        self.ifs_error = None
        expect(button).to_be_enabled()
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            ifs = page.request.get(self.origin + "/v1/weather").json()["sources"]["ifs"]
            if ifs["last_error"] is None:
                break
            time.sleep(0.05)
        self.assertIsNone(ifs["last_error"])
        self.assertEqual(self.calls.count("ecmwf_ifs"), 3)

        # Keep the last observation in SQLite and show it as stale without using it in a tile.
        self.stale_nelson = True
        self.now += 3 * 3600
        button.click()
        expect(page.locator("#live-summary")).to_contain_text("Nelson CS stale")
        expect(page.locator("#forecast-reference")).to_contain_text("-6.1°C · Stale")
        expect(page.locator("#inversion-comparison")).to_contain_text("Forecast")

    def test_whitewater_reports_mountain_conditions_and_measured_inversion(self):
        self.start(resort=True)
        page = self.page
        expect(page.locator("#atmospheric-stations")).to_contain_text("Wind N 0 km/h")
        expect(page.locator("#atmospheric-stations")).to_contain_text("Wind W 9.7 km/h")
        expect(page.locator("#reported-snow dd")).to_have_text(["17 cm", "22 cm", "65 cm"])
        expect(page.locator("#report-meta")).to_contain_text("Updated Nov 26")
        expect(page.locator("#report-meta")).to_contain_text("Fresh")
        expect(page.locator("#powdercards .powder").first).to_have_attribute("data-level", "3")
        expect(page.locator("#powdercards .pred strong")).to_have_text("6–13 cm")
        expect(page.locator("#extended-powder")).to_contain_text("Extended outlook · IFS only · 22 cm")
        observed = page.locator("#inversion-comparison .observed")
        expect(observed).to_contain_text("+5.6°C · Notable")
        expect(observed).to_contain_text("Valley Nov 26")
        expect(page.locator("#forecast-inversion")).to_contain_text("+5.6°C · Notable")
        self.assertTrue(page.evaluate("document.documentElement.scrollHeight <= innerHeight"))

        page.locator('[data-tab="forecast"]').click()
        page.get_by_role("button", name="Snow and report detail").click()
        report = page.locator("#resort-report")
        expect(report.locator("strong")).to_have_text(
            ["17 cm", "22 cm", "26 cm", "33 cm", "52 cm", "108 cm", "65 cm"])
        expect(report.get_by_role("link", name="Whitewater Mountain Resort")).to_have_attribute(
            "href", RESORT_SNOW.link)
        page.locator("#snow-detail").get_by_role("button", name="Close").click()

        self.now += 61
        page.locator("#refresh-button").click()
        expect(page.locator("#refresh-status")).to_contain_text("Whitewater weather skipped · recently checked")
        expect(page.locator("#refresh-status")).to_contain_text("Whitewater snow report skipped · recently checked")

        self.resort_unavailable = True
        self.now += 31 * 3600
        expect(page.locator("#refresh-button")).to_be_enabled()
        page.locator("#refresh-button").click()
        expect(page.locator("#powdercards .powder").first).to_contain_text("Unavailable")
        expect(report).to_contain_text("Stale")
        page.locator('[data-tab="overview"]').click()
        expect(observed).to_contain_text("Unavailable")
        expect(page.locator("#forecast-inversion .brief-row").first).to_contain_text("Unavailable")
        expect(page.locator("#reported-snow dd")).to_have_text(["Unavailable"] * 3)
        expect(page.locator("#report-meta")).to_contain_text("Updated Nov 26")
        expect(page.locator("#report-meta")).to_contain_text("Stale")
        page.set_viewport_size({"width": 320, "height": 844})
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
