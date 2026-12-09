import unittest
from copy import deepcopy
from datetime import timedelta

from .snowfall_attribution import (FIELDS, compare, control, elevation_bridge, profile_evidence)
from .snowfall_drivers import utc_hour

START = "2026-01-15T12:00"
END = "2026-01-15T16:00"


def point(rows, *, model="IFS", init="2026-01-15T06:00", adjustment="site"):
    return {
        "site": [49.44, -117.15, 1630], "model": model, "product": "single_run",
        "interval_seconds": [-3600, 0], "init_utc": init, "adjustment": adjustment,
        "grid_id": model, "cell": [10, 20], "processing": "synthetic",
        "response": {
            "utc_offset_seconds": 0,
            "hourly_units": {"time": "iso8601", **FIELDS},
            "hourly": {"time": [
                (utc_hour(START) + timedelta(hours=i)).isoformat(timespec="minutes")
                for i in range(len(rows))],
                **{key: [row[index] for row in rows] for index, key in enumerate(FIELDS)}},
        },
    }


class AttributionTests(unittest.TestCase):
    def test_exact_reconciliation_with_gaps_and_unresolved_phase(self):
        ignored = (100, 100, 70, -5, -5)
        a = point([ignored, (4, 2, 1.4, -2, -2), (0, 0, 0, 1, 0),
                   (2, 3, 2.1, 1, 0), (2, 1, None, 1, 0)])
        b = point([ignored, (8, 8, 8, -4, -5), (2, 1, .7, 0, -1),
                   (2, 1, .7, 0, -1), (2, 1, .7, 0, -1)], model="HRDPS", init=None)
        r = compare(a, b, START, END)
        self.assertEqual((r["common_hours"], r["expected_hours"], r["decomposed_hours"]), (3, 4, 1))
        self.assertAlmostEqual(r["difference_cm"], 5.9)
        for field, expected in {"amount": 2.1, "phase": 2.1, "conversion": 2.4, "unassigned": -.7}.items():
            self.assertAlmostEqual(r["contributions_cm"][field], expected)
        self.assertAlmostEqual(r["absolute_contributions_cm"]["unassigned"], 2.1)
        self.assertAlmostEqual(r["closure_error_cm"], 0)
        self.assertEqual(r["model_context"][0]["lead_end_hours"], [7, 10])
        self.assertIsNone(r["model_context"][1]["lead_end_hours"])
        self.assertEqual(r["indicator"], "Incomplete snowfall comparison")

    def test_omitted_columns_preserve_snowfall_support(self):
        a = point([(1, 1, .7, -2, -3)] * 5)
        b = point([(5, 5, 3.5, -4, -5)] * 5)
        for field in ("precipitation", "snowfall_water_equivalent"):
            del b["response"]["hourly_units"][field]
            del b["response"]["hourly"][field]
        r = compare(a, b, START, END)
        self.assertEqual(r["field_hours"], {"precipitation": 0, "snowfall_water_equivalent": 0, "snowfall": 4})
        self.assertIsNone(r["totals"]["precipitation"])
        self.assertAlmostEqual(r["contributions_cm"]["unassigned"], 11.2)
        self.assertAlmostEqual(r["closure_error_cm"], 0)
        self.assertEqual(r["indicator"], "Insufficient information to explain the difference")

    def test_no_common_depth_and_impossible_conversion(self):
        a = point([(1, 0, 1, 1, 0)] * 5)
        b = point([(1, 1, .7, 0, -1)] * 5)
        r = compare(a, b, START, END)
        self.assertEqual(r["contributions_cm"]["conversion"], 0)
        self.assertAlmostEqual(r["contributions_cm"]["unassigned"], -1.2)
        b["response"]["hourly"]["snowfall"] = [float("nan")] * 5
        r = compare(a, b, START, END)
        self.assertEqual(r["common_hours"], 0)
        self.assertIsNone(r["difference_cm"])
        self.assertIsNone(r["contributions_cm"])

    def test_amount_and_phase_indicators_and_reversed_sign(self):
        a = point([(1, 1, .7, -5, -6)] * 5)
        b = point([(3, 3, 2.1, -5, -6)] * 5, model="HRDPS")
        self.assertEqual(compare(a, a, START, END)["indicator"], "Models broadly agree on snowfall")
        self.assertEqual(compare(a, b, START, END)["indicator"], "Mostly precipitation amount")
        c = point([(3, 1, .7, 1, .5)] * 5)
        for left, right, expected in ((c, b, 5.6), (b, c, -5.6)):
            r = compare(left, right, START, END)
            self.assertEqual(r["indicator"], "Mostly precipitation phase")
            self.assertAlmostEqual(r["contributions_cm"]["phase"], expected)

    def test_competing_phase_terms_cannot_cancel_into_an_amount_label(self):
        a = point([(4, 4, 2.8, -3, -4), (4, 0, 0, 1, 0)] * 3)
        b = point([(6, 0, 0, 1, 0), (6, 6, 4.2, -3, -4)] * 3, model="HRDPS")
        r = compare(a, b, START, END)
        self.assertAlmostEqual(r["contributions_cm"]["phase"], 0)
        self.assertAlmostEqual(r["absolute_contributions_cm"]["phase"], 14)
        self.assertEqual(r["indicator"], "Several factors in the snowfall difference")

    def test_timing_cancellation_prevents_agreement(self):
        a = point([(4, 4, 2.8, -5, -6), (0, 0, 0, -5, -6)] * 3)
        b = point([(0, 0, 0, -5, -6), (4, 4, 2.8, -5, -6)] * 3)
        r = compare(a, b, START, END)
        self.assertAlmostEqual(r["difference_cm"], 0)
        self.assertGreater(r["absolute_contributions_cm"]["unassigned"], 10)
        self.assertEqual(r["indicator"], "Insufficient information to explain the difference")

    def test_site_units_support_and_time_mismatches(self):
        a = point([(2, 1, .7, 1, 0)] * 5)
        for key, invalid in (("interval_seconds", [-10800, 0]), ("site", [45, -110, 2000]),
                             ("init_utc", "2026-01-15T13:00")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                compare(a, {**a, key: invalid}, START, END)
        b = deepcopy(a)
        b["response"]["hourly_units"]["precipitation"] = "in"
        with self.assertRaisesRegex(ValueError, "unit"):
            compare(a, b, START, END)
        with self.assertRaisesRegex(ValueError, "hourly label"):
            compare(a, a, START, "2026-01-15T15:59")

    def test_elevation_bridge_closes_only_with_common_complete_hours(self):
        a = point([(2, 0, 0, 3, 2)] * 5)
        a_grid = point([(2, 1, .7, -.5, -1)] * 5, adjustment="disabled")
        b = point([(2, 2, 1.4, -3, -4)] * 5, model="HRDPS")
        b_grid = {**b, "adjustment": "disabled"}
        r = elevation_bridge(a, b, a_grid, b_grid, START, END)
        self.assertAlmostEqual(r["site"]["difference_cm"], 5.6)
        self.assertAlmostEqual(r["grid_option"]["difference_cm"], 2.8)
        self.assertAlmostEqual(r["differential_adjustment_cm"], 2.8)
        self.assertAlmostEqual(r["closure_error_cm"], 0)
        r = control(a_grid, a, START, END, "elevation")
        self.assertEqual(r["temperature_shift"]["temperature_2m"]["difference_range_c"], [3.5, 3.5])
        a_grid["response"]["hourly"]["snowfall"][1] = None
        self.assertIsNone(elevation_bridge(a, b, a_grid, b_grid, START, END)["differential_adjustment_cm"])
        with self.assertRaisesRegex(ValueError, "cell"):
            control({**a_grid, "cell": [10, 21]}, a, START, END, "elevation")

    def test_initialization_control_with_known_leads(self):
        new = point([(2, 2, 1.4, -2, -3)] * 5)
        old = point([(2, 1, .7, 0, -1)] * 5, init="2026-01-15T00:00")
        r = control(old, new, START, END, "initialization")["comparison"]
        self.assertAlmostEqual(r["difference_cm"], 2.8)
        self.assertEqual(r["model_context"][0]["lead_end_hours"], [13, 16])
        with self.assertRaisesRegex(ValueError, "exact initialization"):
            control({**old, "init_utc": None}, new, START, END, "initialization")

    def test_profile_multiple_crossings_and_gap(self):
        profile = {"model": "synthetic GFS", "valid": END, "ground": 1500,
                   "pressures": [950, 900, 850, 800, 750],
                   "levels": [(1460, 2), (1600, -1), (1800, 1), (2000, 2), (2400, -2)]}
        r = profile_evidence(profile)
        self.assertTrue(r["warm_nose"])
        self.assertEqual([root["lower_m"] for root in r["crossings"]], [1700, 2200])
        self.assertEqual(r["coverage"]["below_terrain_hpa"], [950])
        profile["levels"][2] = (1800, None)
        r = profile_evidence(profile)
        self.assertFalse(r["warm_nose"])
        self.assertEqual([root["lower_m"] for root in r["crossings"]], [2200])

    def test_replay_mixed_formats_with_pre_window_cutoff(self):
        from datetime import datetime, timezone
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from mountain_service import archive, archive_format
        from .archive_expansion import fixtures
        from .snowfall_attribution import replay

        with TemporaryDirectory() as temp:
            path = Path(temp) / "forecast.sqlite"
            archive.create(path, archive.EXPANDED_VERSION, "00000000-0000-4000-8000-000000000001")
            with archive.connect(path, write=True) as db:
                archive.record(db, path, fixtures.legacy_packet("ifs"),
                               version=archive.EXPANDED_VERSION)
                args = fixtures.captures("hrdps")
                archive.record(db, path, archive_format.packet("hrdps", *args),
                               version=archive.EXPANDED_VERSION)
                archive.record(db, path, fixtures.legacy_packet("ifs", 1),
                               version=archive.EXPANDED_VERSION)
            start, end = [datetime.fromtimestamp(fixtures.START + offset, timezone.utc)
                          .strftime("%Y-%m-%dT%H:%M") for offset in (0, 3600 * 4)]
            result = replay(path, "lodge", start, end, start)
            self.assertEqual(result["sightings"]["ifs"]["age_hours_at_cutoff"], 0)
            r = result["comparison"]
            self.assertGreater(r["common_hours"], 0)
            self.assertEqual(r["field_hours"]["precipitation"], 0)
            self.assertIsNone(r["model_context"][1]["lead_end_hours"])
            self.assertAlmostEqual(r["closure_error_cm"], 0)
            with self.assertRaisesRegex(ValueError, "cutoff"):
                replay(path, "lodge", start, end, end)
