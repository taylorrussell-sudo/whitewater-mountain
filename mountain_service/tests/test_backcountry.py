"""Synthetic contract coverage for the private Avalanche Canada adapters."""

import base64
import json
import unittest
from datetime import datetime, timezone
from email.utils import formatdate
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from mountain_service import backcountry
from mountain_service.collect import FetchError
from mountain_service.sources import LODGE
from mountain_service.store import iso

NOW = datetime(2026, 11, 27, 18, tzinfo=timezone.utc).timestamp()
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jM7sAAAAASUVORK5CYII="
)


def bulletin_fixture(now=NOW, *, version=1, delta=0):
    issue = now - 3600 + delta
    # A 03 UTC date falls on the preceding local day. Forecast dates extend past
    # the edition's expiry. Deliberately reorder dates and elevation keys.
    local_day = (int(now) // 86400) * 86400
    ratings = [("considerable", "moderate", "low"), ("high", "considerable", "moderate"),
               ("moderate", None, "noRating")]
    return {
        "type": "avalancheforecast", "version": version,
        "url": "https://avalanche.ca/forecasts/synthetic-example",
        "owner": {"value": "avalanche-canada"},
        "area": {"id": "synthetic-area", "name": "Synthetic area"},
        "report": {
            "title": "Synthetic Kootenay bulletin",
            "dateIssued": iso(issue), "validUntil": iso(issue + 86400),
            "timezone": "America/Vancouver",
            "dangerRatings": [
                {"date": {"value": iso(local_day + 3 * 3600 + (i + 1) * 86400)},
                 "ratings": {key: {"rating": {"value": level}} if level else None
                             for key, level in zip(("alp", "tln", "btl"), ratings[i])}}
                for i in (2, 0, 1)
            ],
            "confidence": {"rating": {"display": "Moderate"},
                           "statements": ["<p>Timing varies across the synthetic region.</p>"]},
            "problems": [
                {"type": {"display": "Wind slab"}, "comment": "<p>Synthetic example on wind-loaded slopes.</p>",
                 "data": {"elevations": [{"value": "alp"}, {"value": "tln"}],
                          "aspects": [{"value": "n"}, {"value": "e"}, {"value": "ne"}],
                          "aspectElevations": ["n_alp", "ne_alp", "e_tln"]}},
                {"type": {"display": "Storm slab"}, "comment": "<p>Synthetic example after new snow.</p>",
                 "data": {"elevations": [{"value": "alp"}], "aspects": [{"value": "nw"}]}},
            ],
            "summaries": [
                {"type": {"value": "snowpack-summary"}, "content": "<p>Synthetic snowpack.</p>"},
                {"type": {"value": "weather-summary"},
                 "content": "<p>Fictional flurries overnight.</p><p>Winds ease tomorrow.</p><script>discard()</script>"},
            ],
        },
    }


class BackcountryTest(unittest.TestCase):
    def test_standalone_weather_headings_survive_normalization(self):
        item = bulletin_fixture()
        item["report"]["summaries"][1]["content"] = (
            "<h3>Wednesday Night</h3><p>Mostly cloudy with 10 cm of snow.</p>"
            "<div><strong>Thursday</strong></div>Mostly cloudy with 0 to 1 cm of snow."
            "<br>Friday\nAdditional forecast discussion.")
        self.assertEqual(backcountry.bulletin_view(item)["weather"],
                         "Wednesday Night\nMostly cloudy with 10 cm of snow.\n"
                         "Thursday\nMostly cloudy with 0 to 1 cm of snow.\n"
                         "Friday\nAdditional forecast discussion.")

    def test_automatic_setting_requires_existing_opt_in(self):
        from mountain_service import __main__ as cli
        for enabled in (False, True):
            for automatic in (False, True):
                args = ["mountain_service", "serve", "--db", "unused"]
                if enabled:
                    args.append("--avcan-bulletin")
                if automatic:
                    args.append("--automatic-bulletin")
                with patch("sys.argv", args), patch.object(cli, "serve") as serve, \
                        patch.object(cli, "private_path"), patch("os.umask"), patch("logging.basicConfig"):
                    self.assertEqual(cli.main(), 0)
                options = serve.call_args.kwargs
                service = backcountry.Backcountry(lambda: NOW, bulletins=options["avcan_bulletin"],
                                                  automatic=options["automatic_bulletin"])
                self.assertEqual(service.automatic, enabled and automatic)
                self.assertEqual(service.bulletin.enabled, enabled)
                self.assertFalse(service.sherpa.enabled)

    def test_documented_point_and_region_dates_elevation_mapping(self):
        seen = []

        def fetch(url, types, limit):
            seen.append((url, types, limit))
            return json.dumps(bulletin_fixture()).encode(), None

        report = backcountry.load_bulletin(NOW, fetch)
        url, _, limit = seen[0]
        self.assertEqual(urlsplit(url).path, "/forecasts/en/products/point")
        self.assertEqual(parse_qs(urlsplit(url).query),
                         {"lat": [str(LODGE["latitude"])], "long": [str(LODGE["longitude"])]})
        self.assertEqual(limit, 100_000)
        first, second, third = report["days"]
        self.assertEqual([day["date"] for day in report["days"]], ["2026-11-27", "2026-11-28", "2026-11-29"])
        self.assertEqual(first["ratings"], {"Alpine": (3, "Considerable"), "Treeline": (2, "Moderate"),
                                            "Below treeline": (1, "Low")})
        self.assertEqual(second["ratings"]["Alpine"], (4, "High"))
        self.assertIsNone(third["ratings"]["Treeline"])
        self.assertIsNone(third["ratings"]["Below treeline"])
        self.assertEqual(report["problems"][0]["paired_aspects"], {"Alpine": ["N", "NE"], "Treeline": ["E"]})
        self.assertEqual(report["weather"], "Fictional flurries overnight.\nWinds ease tomorrow.")
        self.assertEqual(report["confidence"], "Moderate")

    def test_weather_summary_drift_preserves_ratings_without_guessing(self):
        product = bulletin_fixture()
        weather = product["report"]["summaries"][1]
        for sections in (None, {}, [None], [{"type": "changed"}], [weather, weather],
                         [dict(weather, content={"value": "new format"})]):
            with self.subTest(sections=sections):
                product["report"]["summaries"] = sections
                view = backcountry.bulletin_view(product)
                self.assertEqual(view["weather"], "")
                self.assertEqual(len(view["days"]), 3)

    @patch.object(backcountry, "Timer")
    def test_valid_expired_superseded_missing_and_malformed(self, timer):
        clock = [NOW]
        product = bulletin_fixture()
        feed = backcountry.Backcountry(lambda: clock[0], bulletins=True,
                                       fetch=lambda *_: (json.dumps(product).encode(), None)).bulletin

        def check(status):
            feed._check(clock[0])
            actual, result, _, _ = feed.view(refresh=False)
            self.assertEqual(actual, status)
            self.assertEqual(result is not None, status == "available")

        check("available")
        clock[0] = NOW + 7200
        product = bulletin_fixture(version=2)
        check("available")
        self.assertEqual(feed.data["version"], 2)
        self.assertTrue(timer.return_value.cancel.called)
        clock[0] += 7200
        product = bulletin_fixture(version=1)
        check("superseded")
        product = bulletin_fixture(delta=7200)
        check("available")
        clock[0] = feed.expires
        self.assertEqual(feed.view(refresh=False)[:2], ("expired", None))
        clock[0] = NOW + 86400 * 2
        check("expired")
        product = None
        check("unavailable")
        product = {"type": "avalancheforecast"}
        check("malformed")
        product = bulletin_fixture(clock[0], delta=7200)
        check("unavailable")

    def test_rejects_duplicate_dates_foreign_owner_and_insecure_url(self):
        for change in ("date", "owner", "url"):
            product = bulletin_fixture()
            if change == "date":
                product["report"]["dangerRatings"][0]["date"] = product["report"]["dangerRatings"][1]["date"]
            elif change == "owner":
                product["owner"]["value"] = "other-owner"
            else:
                product["url"] = "https://avalanche.ca.example.invalid/forecasts/other"
            with self.subTest(change=change), self.assertRaises(ValueError):
                backcountry.bulletin_view(product)

    @patch.object(backcountry, "Thread")
    def test_opt_in_single_flight_provider_wait_and_stop(self, thread):
        clock = [NOW]
        feeds = backcountry.Backcountry(lambda: clock[0], bulletins=True)
        self.assertEqual(feeds.status("sherpa")["status"], "disabled")
        self.assertFalse(thread.called)
        self.assertEqual(feeds.status("bulletin")["status"], "checking")
        self.assertEqual(feeds.status("bulletin")["status"], "checking")
        self.assertEqual(thread.call_count, 1)

        def wait(*_):
            raise FetchError("http_429", "provider_wait", "10000")

        feeds.bulletin.fetch = wait
        feeds.bulletin._check(NOW)
        clock[0] += 9999
        self.assertEqual(feeds.status("bulletin")["status"], "unavailable")
        self.assertEqual(thread.call_count, 1)
        clock[0] += 1
        self.assertEqual(feeds.status("bulletin")["status"], "checking")
        self.assertEqual(thread.call_count, 2)

        def blocked(*_):
            raise FetchError("http_403", "stop")

        feeds.bulletin.fetch = blocked
        feeds.bulletin._check(clock[0])
        clock[0] += 86400
        self.assertEqual(feeds.status("bulletin")["status"], "blocked")
        self.assertEqual(thread.call_count, 2)

    @patch.object(backcountry, "Timer")
    def test_sherpa_cycle_file_date_expiry_and_failure(self, _timer):
        urls = []

        def fetch(url, types, limit):
            urls.append(url)
            self.assertEqual(types, ("image/png",))
            self.assertEqual(limit, backcountry.IMAGE_LIMIT)
            return PNG, formatdate(NOW - 5400, usegmt=True)

        clock = [NOW]
        feed = backcountry.Backcountry(lambda: clock[0], sherpa=True, fetch=fetch)
        feed.sherpa._check(NOW)
        self.assertIn("LAMc.12Z_Kootenay.Boundary_Sherpa.png", urls[0])
        frame = feed.status("sherpa")["data"]
        self.assertIsNotNone(frame)
        self.assertNotIn("body", frame)
        self.assertEqual(feed.image(frame["image"]), PNG)
        self.assertIsNone(feed.image("/v1/backcountry/sherpa/other.png"))
        clock[0] = feed.sherpa.expires
        self.assertIsNone(feed.image(frame["image"]))
        self.assertEqual(backcountry.sherpa_cycle(NOW - 3600 - 1).hour, 0)
        self.assertIsNone(backcountry.load_sherpa(NOW, lambda *_: (PNG, formatdate(NOW - 86400))))
        with self.assertRaises(ValueError):
            backcountry.load_sherpa(NOW, lambda *_: (b"bad image", None))
