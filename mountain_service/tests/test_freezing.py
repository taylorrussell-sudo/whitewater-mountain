"""Cache-only surface estimate and GFS coverage regressions."""

import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from mountain_service import freezing, store
from mountain_service.api import weather
from mountain_service.sources import FREEZING, NELSON_CS, PROFILE_FIELDS, RESORT_WEATHER
from mountain_service.tests.test_service import ANCHOR, NOW, profile
from mountain_service.tests.test_whitewater import NOW as RESORT_NOW, station_html
from poc.synthetic import valley_fixture


class SurfaceTest(unittest.TestCase):
    now = int(RESORT_NOW.timestamp())

    def row(self, site, temperature, age=0):
        name, elevation = freezing.STATIONS[site]
        return {"station": name, "elevation": elevation, "temperature_c": temperature,
                "valid_at": store.iso(self.now - age), "source_time_label": "fixture time"}

    def estimate(self, temperatures, ages=(0, 0, 0), *, valley_extra=(), clock=True,
                 mountain_status="fresh", invalid_lodge=False):
        rows = {site: self.row(site, value, age) if value is not None else None
                for site, value, age in zip(("nelson", "lodge", "summit"), temperatures, ages)}
        if invalid_lodge:
            rows["lodge"]["elevation"] = -1
        return freezing.surface_estimate({
            NELSON_CS.key: {"status": "fresh", "data": rows["nelson"]},
            RESORT_WEATHER.key: {"status": mountain_status, "data": None if mountain_status == "disabled"
                                else {"stations": {key: rows[key] for key in ("lodge", "summit")}}},
        }, [row for row in (rows["nelson"], *valley_extra) if row], self.now, clock_confirmed=clock)

    def test_crossings_exact_zeros_and_partial_coverage(self):
        for values, state, coverage, features in (
            ((4, -2, -5), "resolved", "complete", [("interpolated_crossing", 1265, 1265)]),
            ((None, 2, -2), "resolved", "partial", [("interpolated_crossing", 1816, 1816)]),
            ((-4, 2, -2), "resolved", "complete",
             [("interpolated_crossing", 1265, 1265), ("interpolated_crossing", 1816, 1816)]),
            ((2, 0, -2), "resolved", "complete", [("sampled_zero", 1630, 1630)]),
            ((2, 0, 2), "resolved", "complete", [("sampled_zero", 1630, 1630)]),
            ((2, 0, 0), "resolved", "complete", [("zero_endpoint_interval", 1630, 2002)]),
            ((0, 0, 0), "resolved", "complete",
             [("zero_endpoint_interval", 535, 1630), ("zero_endpoint_interval", 1630, 2002)]),
            ((4, None, -5), "insufficient_coverage", "none", []),
            ((4, 2, 5), "no_crossing_in_assessed_pairs", "complete", []),
            ((-4, -2, -5), "no_crossing_in_assessed_pairs", "complete", []),
        ):
            with self.subTest(values=values):
                result = self.estimate(values)
                self.assertEqual((result["state"], result["coverage"]), (state, coverage))
                self.assertEqual([(f["type"], round(f["lower_m"]), round(f["upper_m"]))
                                  for f in result["features"]], features)
        result = self.estimate((-4, 2, -2))
        self.assertEqual([f["direction"] for f in result["features"]], ["cold_to_warm", "warm_to_cold"])
        self.assertEqual(self.estimate((2, 0, 2))["features"][0]["direction"], "touch")
        self.assertEqual(self.estimate((4, 2, 5))["sampled_temperature_state"], "all_above_zero")
        self.assertEqual(self.estimate((-4, -2, -5))["sampled_temperature_state"], "all_below_zero")

    def test_sensitivity_includes_boundary_and_uses_all_four_corners(self):
        stable, = self.estimate((4, -2, -5))["features"]
        low, high = stable["sensitivity_range_m"]
        self.assertLess(low, stable["lower_m"])
        self.assertGreater(high, stable["lower_m"])
        for t in (0.2, 0.5):
            weak = self.estimate((t, -2, -5))["features"][0]
            self.assertTrue(weak["near_zero"])
            self.assertIsNone(weak["sensitivity_range_m"])
            self.assertIn("broad_bracket", weak["flags"])
        result = self.estimate((0.5, 2, 3))
        self.assertEqual(result["state"], "no_crossing_in_assessed_pairs")
        self.assertIn("near_zero", result["segments"][0]["flags"])
        self.assertFalse(self.estimate((0.501, -2, -5))["features"][0]["near_zero"])

    def test_group_prefers_completeness_and_obeys_full_window_and_ties(self):
        result = self.estimate((7, -2, -5), (0, 1000, 1900),
                               valley_extra=(self.row("nelson", 4, 900), self.row("nelson", 9, 900)))
        self.assertEqual(result["coverage"], "complete")
        self.assertEqual(result["stations"][0]["temperature_c"], 4)
        self.assertEqual(result["valid_through"], store.iso(self.now - 900))
        result = self.estimate((4, -2, -5), (0, 1800, 3600))
        self.assertEqual(result["coverage"], "partial")
        self.assertEqual([s["status"] for s in result["stations"]], ["fresh", "fresh", "time_mismatch"])
        self.assertEqual(self.estimate((4, -2, -5), (0, 1801, 3602))["coverage"], "none")

    def test_age_clock_gate_and_individual_quality(self):
        result = self.estimate((4, -2, -5), (7200, 7200, 7190))
        self.assertEqual(result["coverage"], "complete")
        stale = self.estimate((4, -2, -5), (7201, 7200, 7190))
        self.assertEqual(stale["coverage"], "partial")
        self.assertEqual(stale["stations"][0]["status"], "stale")
        future = self.estimate((4, -2, -5), (0, -1, 0))
        self.assertEqual(future["stations"][1]["status"], "future")
        self.assertEqual(future["coverage"], "none")
        invalid = self.estimate((4, -2, -5), invalid_lodge=True)
        self.assertEqual(invalid["stations"][1]["status"], "invalid")
        self.assertEqual(invalid["coverage"], "none")
        self.assertEqual(self.estimate((4, -2, -5), mountain_status="stale")["coverage"], "complete")
        self.assertEqual(self.estimate((4, -2, -5), mountain_status="disabled")["state"], "disabled")
        gated = self.estimate((4, -2, -5), clock=False)
        self.assertEqual(gated["reason_codes"], ["whitewater_clock_unconfirmed"])
        self.assertEqual(gated["features"], [])

    def test_reads_real_cache_and_leaves_inversion_and_snapshots_unchanged(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "weather.sqlite"
            store.prepare(path)
            payload = valley_fixture()
            payload["features"][0]["properties"]["obs_date_tm"] = store.iso(self.now - 600)
            mountain = RESORT_WEATHER.normalize(station_html(self.now, lodge=2, summit=-2, summit_lag=600), RESORT_NOW)
            with store.connect(path, write=True) as db:
                store.save(db, NELSON_CS, self.now, NELSON_CS.normalize(payload, RESORT_NOW), None, 0, self.now)
                store.save(db, RESORT_WEATHER, self.now, mountain, None, 0, self.now)
                keys = {NELSON_CS.key, RESORT_WEATHER.key}
                gated = weather(db, keys, self.now)
                enabled = weather(db, keys, self.now, whitewater_clock_confirmed=True)
                self.assertEqual(gated["measured_inversion"], enabled["measured_inversion"])
                self.assertEqual(gated["observed_freezing_elevation"]["state"], "disabled")
                self.assertEqual(enabled["observed_freezing_elevation"]["coverage"], "complete")
                self.assertEqual(len(enabled["observed_freezing_elevation"]["features"]), 2)
                self.assertEqual(db.execute("SELECT count(*) FROM snapshots").fetchone()[0], 1)


class GFSProfileTest(unittest.TestCase):
    def test_per_hour_diagnostics_use_existing_request_and_keep_crossings(self):
        query = parse_qs(urlsplit(FREEZING.url(NOW)).query)
        self.assertEqual(query, {"models": ["gfs025"], "hourly": [",".join(PROFILE_FIELDS)],
                                 "forecast_hours": ["72"], "latitude": ["49.443"], "longitude": ["-117.146"],
                                 "elevation": ["nan"], "timezone": ["GMT"], "timeformat": ["unixtime"],
                                 "temperature_unit": ["celsius"], "wind_speed_unit": ["kmh"],
                                 "cell_selection": ["nearest"]})
        data = profile([ANCHOR + i * 3600 for i in range(6)])
        hours = data["hourly"]
        hours["temperature_850hPa"][1] = None
        hours["geopotential_height_800hPa"][1] = None
        hours["temperature_850hPa"][2] = -1
        hours["geopotential_height_850hPa"][3] = 1190
        for field in PROFILE_FIELDS:
            hours[field][4] = None
        hours["temperature_875hPa"][5] = 0
        hours["temperature_850hPa"][5] = 0
        forecast = FREEZING.normalize(data, NOW)
        full, sparse, cold, broken, missing, zero = forecast["hourly_coverage"]
        self.assertEqual(full["lowest_sampled_m"], 1200)
        self.assertEqual(full["highest_sampled_m"], 1800)
        self.assertIn(900, full["below_terrain_hpa"])
        self.assertEqual(full["state"], "resolved")
        self.assertEqual(len(forecast["crossings"][0]), 2)
        self.assertEqual(sparse["state"], "insufficient_coverage")
        self.assertEqual(sparse["reason"], "no_adjacent_samples")
        self.assertIn(850, sparse["missing_hpa"])
        self.assertIn(800, sparse["missing_hpa"])
        self.assertEqual([r["sample_count"] for r in sparse["intervals"]], [1, 1])
        self.assertIsNone(forecast["crossings"][1])
        self.assertEqual(cold["intervals"][0]["sampled_temperature_state"], "all_below_zero")
        self.assertEqual(cold["state"], "no_crossing_in_sampled_layers")
        self.assertEqual(forecast["crossings"][2], [])
        self.assertEqual(broken["reason"], "non_monotonic_heights")
        self.assertIsNone(broken["lowest_sampled_m"])
        self.assertEqual(missing["state"], "unavailable")
        self.assertEqual(zero["state"], "resolved")
        self.assertEqual(forecast["crossings"][5], [{"lower_m": 1200, "upper_m": 1400, "method": "sampled_zero"}])

    def test_legacy_payload_serves_without_diagnostics_and_present_hour_can_expire(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "weather.sqlite"
            store.prepare(path)
            enabled = {FREEZING.key}
            data = FREEZING.normalize(profile(), NOW)
            del data["hourly_coverage"]
            now = int(NOW.timestamp())
            with store.connect(path, write=True) as db:
                store.save(db, FREEZING, now, data, None, 0, now)
                source = weather(db, enabled, now)["sources"][FREEZING.key]
                self.assertEqual(source["status"], "fresh")
                self.assertNotIn("hourly_coverage", source["data"])
                self.assertEqual(weather(db, enabled, now + 3600)["sources"][FREEZING.key]["status"], "unavailable")
                self.assertEqual(weather(db, enabled, now + 13 * 3600)["sources"][FREEZING.key]["status"], "stale")
