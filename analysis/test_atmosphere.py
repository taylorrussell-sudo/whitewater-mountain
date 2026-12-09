import unittest

from analysis import atmosphere as a
from analysis.archive_expansion import fixtures
from mountain_service import archive_format as af, freezing, sources


def profile(temperatures, heights=None, terrain=800):
    if heights is None:
        heights = [1000 + i * 300 for i in range(len(temperatures))]
    return a.analyze(zip(heights, temperatures), terrain, sources.LEVELS[:len(temperatures)])


class AtmosphericProfileTest(unittest.TestCase):
    def test_interpolation_and_gradients_reuse_existing_crossings(self):
        temperatures = [-1, 2, -4]
        heights = [1000, 1300, 1600]
        p = profile(temperatures, heights)
        legacy, diagnostics = sources.profile_coverage(list(zip(heights, temperatures)), 800)
        self.assertEqual(p["coverage"], diagnostics)
        self.assertEqual([f["lower_gpm"] for f in p["features"]], [f["lower_m"] for f in legacy])
        self.assertEqual([f["lower_gpm"] for f in p["features"]], [1100, 1400])
        self.assertEqual([g["c_per_km"] for g in p["gradients"]], [10, -20])
        self.assertEqual([i["lower_gpm"] for i in p["inversions"]], [1000])
        self.assertTrue(p["warm_between_cold"])
        self.assertEqual(p["interpretation"], "warm_between_cold")
        self.assertEqual([layer["kind"] for layer in p["layers"]], ["cold", "warm", "cold"])

    def test_single_multiple_and_same_sign_columns(self):
        cases = [
            ([-3, 2, 4], 1, "zero_features"),
            ([4, -2, 4], 2, "multiple_crossings"),
            ([-4, -1, -2], 0, "sampled_cold"),
            ([2, 4, 6], 0, "sampled_warm"),
        ]
        for temperatures, roots, label in cases:
            with self.subTest(label=label):
                p = profile(temperatures)
                self.assertEqual(p["sign_changes"], roots)
                self.assertEqual(p["interpretation"], label)
                self.assertEqual(len(p["inversions"]), 2 if label in ("sampled_warm", "zero_features") else 1)
                self.assertTrue(p["lower_unsampled"])
                self.assertTrue(p["upper_unsampled"])

    def test_exact_zero_layer_touch_and_edge(self):
        for temperatures, direction, count in (
            ([-1, 0, -0.0, 1], "warming", 1),
            ([-1, 0, 0, -1], "touch", 0),
            ([None, 0, 0, 1], "unresolved", 0),
        ):
            with self.subTest(temperatures=temperatures):
                p = profile(temperatures)
                self.assertEqual(len(p["features"]), 1)
                feature, = p["features"]
                self.assertEqual((feature["lower_gpm"], feature["upper_gpm"]), (1300, 1600))
                self.assertEqual(feature["direction"], direction)
                self.assertEqual(p["sign_changes"], count)
                self.assertIn("zero", [layer["kind"] for layer in p["layers"]])
        p = profile([-3, 0, 2])
        self.assertEqual(p["sign_changes"], 1)
        self.assertEqual(p["features"][0]["lower_gpm"], 1300)
        self.assertEqual(profile([0, 0])["layers"][0]["kind"], "zero")

    def test_terrain_missing_gap_and_unresolved_extents(self):
        p = profile([99, None, -4, -2, None, 4, 3, -1],
                    [800, None, 1600, 1900, 2200, 2500, 2800, 3100], terrain=850)
        self.assertEqual(p["coverage"]["below_terrain_hpa"], [1000])
        self.assertEqual(p["coverage"]["missing_hpa"], [975, 900])
        self.assertEqual(p["coverage"]["lowest_sampled_m"], 1600)
        self.assertEqual(p["coverage"]["highest_sampled_m"], 3100)
        self.assertEqual(len(p["runs"]), 2)
        self.assertEqual(len(p["gradients"]), 3)
        self.assertEqual([f["lower_gpm"] for f in p["features"]], [3025])
        self.assertFalse(p["warm_between_cold"])
        gapped = profile([-2, -1, None, 1, 2])
        self.assertEqual(gapped["interpretation"], "unresolved")
        self.assertEqual(gapped["features"], [])
        self.assertEqual(profile([None, -1, None, 2])["interpretation"], "insufficient")

    def test_bad_height_order_and_missing_column(self):
        for heights in ([1000, 1000, 1300], [1500, 1600, 1400]):
            p = profile([-1, None if heights[0] == 1500 else 1, 2], heights)
            self.assertEqual(p["coverage"]["reason"], "non_monotonic_heights")
            self.assertEqual(p["gradients"], [])
            self.assertEqual(p["runs"], [])
        self.assertEqual(profile([None, None], [None, None])["coverage"]["state"], "unavailable")
        with self.assertRaises(ValueError):
            profile([0, float("nan")])
        with self.assertRaises(ValueError):
            a.analyze([(1000, 0)], 800, [1000, 975])

    def test_archive_provenance_and_exact_valid_axis(self):
        key = af.PROFILE
        capture = af.unpack(af.packet(key, *fixtures.captures(key)))
        hours = list(a.profile_hours(capture))
        self.assertEqual([h["valid_unix"] for h in hours], capture["revision"]["response"]["hourly"]["time"])
        self.assertTrue(all(h["source"] == key and h["model"] == "gfs025" and h["issued_at"] is None
                            and h["retrieved_us"] == capture["retrieved_us"]
                            and "geopotential" in h["height_reference"] for h in hours))
        capture["revision"]["model"] = "hrdps"
        with self.assertRaises(ValueError):
            list(a.profile_hours(capture))
        key = "ifs"
        point = af.unpack(af.packet(key, *fixtures.captures(key)))
        with self.assertRaises(ValueError):
            list(a.profile_hours(point))


class SurfaceContextTest(unittest.TestCase):
    def test_observed_freshness_alignment_and_clock(self):
        as_of = 24_000
        low = {"kind": "observed", "valid_unix": as_of - freezing.MAX_AGE,
               "elevation_m": 535, "temperature_c": -6, "clock_confirmed": True}
        high = {"kind": "observed", "valid_unix": low["valid_unix"] + freezing.MAX_SKEW,
                "elevation_m": 1630, "temperature_c": -1.5, "clock_confirmed": False}
        p = a.surface_contrast(low, high, as_of=as_of)
        self.assertEqual((p["status"], p["delta_c"], p["positive"]), ("provisional_clock", 4.5, True))
        self.assertEqual(p["elevation_difference_m"], 1095)
        self.assertEqual(a.surface_contrast(low, {**high, "clock_confirmed": True},
                                           as_of=as_of)["status"], "aligned")
        for low_at, high_at, status in (
            (low["valid_unix"] - 1, high["valid_unix"], "stale"),
            (low["valid_unix"], high["valid_unix"] + 1, "time_mismatch"),
            (low["valid_unix"], as_of + 1, "invalid_time"),
        ):
            p = a.surface_contrast({**low, "valid_unix": low_at}, {**high, "valid_unix": high_at}, as_of=as_of)
            self.assertEqual(p["status"], status)
            self.assertIsNone(p["delta_c"])

    def test_forecast_matching_and_context(self):
        low = {"kind": "forecast", "valid_unix": 3600, "source": "ifs", "edition": "sighting-1",
               "elevation_m": 535, "temperature_c": -1}
        high = {**low, "elevation_m": 1630, "temperature_c": 0.3}
        self.assertEqual(a.surface_contrast(low, high)["status"], "aligned")
        for update, status in (({"source": "hrdps"}, "different_forecast"),
                               ({"edition": None}, "different_forecast"),
                               ({"edition": "sighting-2"}, "different_forecast"),
                               ({"valid_unix": 7200}, "time_mismatch"),
                               ({"kind": "observed"}, "unavailable")):
            result = a.surface_contrast(low, {**high, **update})
            self.assertEqual(result["status"], status)
            self.assertIsNone(result["delta_c"])
        self.assertTrue(a.near_freezing(-1))
        self.assertFalse(a.near_freezing(1.1))
        self.assertFalse(a.near_freezing(None))


if __name__ == "__main__":
    unittest.main()
