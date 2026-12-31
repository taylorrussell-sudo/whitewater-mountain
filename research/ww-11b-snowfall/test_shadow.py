"""Deterministic arithmetic and evidence boundaries, no observations."""
import unittest
from dataclasses import replace
from decimal import Decimal as D

from analysis.atmosphere import analyze
from shadow import Hour, Target, HOUR, evaluate, fixed_cell, window

DRY = Hour(0, 0, 0, -4, -5, 9)
COLD = Hour(2.8, 4, 4, -12, -13, 3.6)


class Synthetic(unittest.TestCase):
    def setUp(self):
        _, start, self.end = window("2027-01-01", "night", 24)
        self.target = Target("board", 1900, start, self.end)
        self.bins = {self.end - i * HOUR: DRY for i in range(17)}

    def run_hour(self, hour):
        return evaluate(self.target, {**self.bins, self.end: hour})

    def test_dry_trace(self):
        self.assertEqual(self.run_hour(DRY)["fixed_span_cm"], (0, 0))
        trace = self.run_hour(Hour(.07, .1, .1, -1, -1, 0))
        self.assertEqual(trace["raw"], D(".07"))
        self.assertEqual(trace["density_cm"]["12:1"], D(".12"))
        self.assertEqual(trace["uncertain_hours"], 1)

    def test_cold_powder_and_wind(self):
        cold = self.run_hour(COLD)
        self.assertEqual(cold["raw"], D("2.8"))
        self.assertEqual(cold["conversion_residual_cm"], 0)
        self.assertEqual(cold["wet_bulb_cm"], D("4.8"))
        est = cold["density_cm"]
        self.assertEqual([est[f"{r}:1"] for r in (7, 10, 12, 15, 20)],
                         [D("2.8"), 4, D("4.8"), 6, 8])
        self.assertGreater(est["cold"], est["10:1"])
        self.assertEqual(est["crocus"], D(400) / 63)
        windy = self.run_hour(replace(COLD, kmh=72))
        self.assertLess(windy["density_cm"]["crocus"], est["crocus"])
        self.assertEqual(windy["raw"], cold["raw"])

    def test_near_freezing_and_mixed(self):
        near = self.run_hour(Hour(.7, 1, 1, .3, -.5, 5))
        self.assertNotIn("cold", near["density_cm"])
        self.assertEqual(near["wet_bulb_cm"], D(".75"))
        self.assertEqual(near["phase_span_at_10_cm"], (0, 1))
        mixed = self.run_hour(Hour(.7, 1, 4, 0, 0, 10))
        self.assertEqual(mixed["fixed_span_cm"], (D(".7"), 2))
        self.assertEqual(mixed["phase_span_at_10_cm"], (0, 4))

    def test_rain_and_phase_conflict(self):
        rain = Hour(0, 0, 4, 4, 3, 18)
        self.assertEqual(self.run_hour(rain)["phase_span_at_10_cm"], (0, 0))
        conflict = self.run_hour(replace(rain, air=-1, bulb=-2))
        self.assertEqual(conflict["phase_span_at_10_cm"], (0, 4))
        self.assertEqual(conflict["wet_bulb_cm"], 0)

    def test_multiple_wet_bins_and_separate_baseline(self):
        self.bins[self.end - HOUR] = replace(COLD, cm=3)
        result = self.run_hour(Hour(.7, 1, 2, 0, 0, 0))
        self.assertEqual(result["raw"], D("3.7"))
        self.assertEqual(result["conversion_residual_cm"], D(".2"))
        self.assertEqual(result["wet_bulb_cm"], D("5.5"))
        self.assertEqual(result["phase_span_at_10_cm"], (4, 6))

    def test_missing_fields(self):
        self.assertNotIn("density_cm", self.run_hour(replace(COLD, solid=None)))
        self.assertNotIn("crocus", self.run_hour(replace(COLD, kmh=None))["density_cm"])
        self.assertNotIn("cold", self.run_hour(replace(COLD, air=None))["density_cm"])
        for row in (replace(COLD, bulb=None), replace(COLD, total=None), replace(COLD, total=3)):
            out = self.run_hour(row)
            self.assertNotIn("phase_span_at_10_cm", out)
            self.assertEqual(out["density_cm"]["10:1"], 4)

    def test_gaps_horizon_and_invalid_values(self):
        self.assertIsNone(self.run_hour(replace(COLD, cm=None))["raw"])
        del self.bins[self.end]
        out = evaluate(self.target, self.bins)
        self.assertEqual(out, {"support": (16, 17), "raw": None})
        for x in (-1, float("nan")):
            with self.assertRaises(ValueError):
                self.run_hour(replace(COLD, solid=x))

    def test_year_end_daily(self):
        self.assertEqual(self.end.isoformat(), "2027-01-01T16:00:00+00:00")
        self.assertEqual(self.target.start.isoformat(), "2026-12-31T23:00:00+00:00")
        _, start, end = window("2027-01-01", "day", 24)
        self.assertEqual(end - start, 24 * HOUR)
        bins = {start + i * HOUR: DRY for i in range(25)}
        bins[start] = bins[start + HOUR] = COLD
        self.assertEqual(evaluate(replace(self.target, start=start), bins)["raw"], D("2.8"))
        self.assertEqual(evaluate(self.target, bins)["raw"], 0)

    def test_fixed_cell_filter_boundaries(self):
        self.assertEqual(fixed_cell(1800, 1700, 0, 3), (D(".65"), 3))
        self.assertEqual(fixed_cell(1800, 1600, -1.3, 3), (0, 0))
        self.assertEqual(fixed_cell(1800, 2000, -1.3, 3), (D("-2.6"), 3))
        self.assertEqual(fixed_cell(1800, 2000, -1.3, 0), (D("-2.6"), 0))

    def test_observation_support_and_elevation(self):
        site = self.target
        self.assertTrue(site.matches("board", 1900, site.start, site.end))
        self.assertFalse(site.matches("board", 1500, site.start, site.end))
        self.assertFalse(site.matches("ridge", 1900, site.start, site.end))
        self.assertFalse(site.matches("board", 1900, None, site.end))
        self.assertFalse(site.matches("board", 1900, site.start, site.end - HOUR))
        # Changing only a label must never generate a height gain.
        low = replace(site, metres=1500)
        self.assertEqual(evaluate(low, self.bins), evaluate(site, self.bins))

    def test_inversion_multiple_crossings_and_gap(self):
        levels = [(1500, 4), (2000, -2), (2300, 2), (2600, -3)]
        profile = analyze(levels, 1700, [850, 800, 750, 700])
        self.assertTrue(profile["inversions"])
        self.assertTrue(profile["warm_between_cold"])
        self.assertEqual(profile["sign_changes"], 2)
        levels[2] = (2300, None)
        gap = analyze(levels, 1700, [850, 800, 750, 700])
        self.assertFalse(gap["warm_between_cold"])
        self.assertEqual(gap["sign_changes"], 0)
