"""No forecast service or operational archive."""
from decimal import Decimal as D
import unittest

from .__main__ import fmt
from .forecast import speed_ms
from .physics import (anderson, attribution, crocus, filter_control, hourly,
                      summarize)


class Density(unittest.TestCase):
    def test_crocus_published_equation(self):
        # 109 - 30 + 26*2 = 131. Using linear wind would give 183.
        self.assertEqual(crocus(-5, speed_ms(14.4)), 131)
        self.assertEqual(crocus(0, 0), 109)
        self.assertEqual(crocus(-20, 1), 50)
        self.assertEqual(crocus(-10, 0), 50)
        self.assertEqual(crocus(0, 100), 369)  # no V12 upper clamp
        self.assertEqual(hourly(dict(solid_mm=13.1, air_c=-5, wind_ms=4))["crocus_cm"], 10)

    def test_clm_plateaus(self):
        self.assertEqual(anderson(-30), 50)
        self.assertEqual(anderson(-15), 50)
        self.assertEqual(anderson(-11), D("63.6"))
        self.assertAlmostEqual(float(anderson(0)), 148.7610753, places=5)
        self.assertAlmostEqual(float(anderson(2)), 169.1574, places=3)
        self.assertEqual(anderson(2), anderson(4))

    def test_fixed_and_parity(self):
        r = summarize([dict(solid_mm=2, snow_cm=1.4), dict(solid_mm=8, snow_cm=5.6)])
        self.assertEqual(list(r["fixed_cm"].values()), [7, 10, 12, 15, 20])
        self.assertEqual(r["parity_flags"], 0)
        self.assertEqual(r["snow_cm"], r["fixed_cm"]["7"])
        self.assertIsNone(r["crocus_cm"])

    def test_hourly_not_mean(self):
        rows = [dict(solid_mm=5, air_c=-15, wind_ms=0),
                dict(solid_mm=10, air_c=-1.5, wind_ms=0)]
        self.assertEqual(summarize(rows)["crocus_cm"], 20)
        self.assertNotEqual(1500/crocus(-8.25, 0), 20)

    def test_numeric_integrity(self):
        for k in ("air_c", "wind_ms", "solid_mm", "total_mm", "snow_cm", "rain_mm", "bulb_c"):
            for x in ("3", True, float("inf"), float("nan"), 1001):
                with self.subTest(k=k, x=x), self.assertRaises(ValueError):
                    hourly({k: x})
            if k not in ("air_c", "bulb_c"):
                with self.assertRaises(ValueError):
                    hourly({k: -1})
        with self.assertRaises(ValueError):
            crocus(268.15, 0)
        with self.assertRaises(ValueError):
            speed_ms(601)
        self.assertIsNone(speed_ms(None))

    def test_dry_and_missing(self):
        self.assertEqual(summarize([dict(solid_mm=0)])["crocus_cm"], 0)
        self.assertIsNone(summarize([dict(snow_cm=7)])["solid_mm"])
        self.assertIsNone(summarize([dict(total_mm=0)])["fixed_cm"].get("7"))
        r = summarize([dict(solid_mm=10, air_c=-11)])
        self.assertIsNone(r["crocus_cm"])
        self.assertIsNotNone(r["clm_cm"])
        self.assertIsNone(r["snow_cm"])
        self.assertIsNone(summarize([dict(solid_mm=1, wind_ms=3)])["clm_cm"])
        with self.assertRaises(ValueError):
            summarize([])

    def test_thermal_flags(self):
        for tw, s, flag in [(-1, 10, "near zero"), (1, 0, "near zero"), (-5, 4, "mixed"),
                            (-4, 0, "conflict"), (2, 10, "conflict")]:
            r = hourly(dict(solid_mm=s, total_mm=10, bulb_c=tw))
            self.assertEqual((r["low_mm"], r["high_mm"], r["flag"]), (0, 10, flag))
        r = summarize([dict(solid_mm=4, total_mm=4, bulb_c=-4),
                       dict(solid_mm=0, total_mm=3, bulb_c=0)])
        self.assertEqual((r["low_mm"], r["high_mm"]), (4, 7))
        self.assertEqual(r["regime"], "transition")

    def test_rain_is_not_additive(self):
        r = summarize([dict(solid_mm=2, total_mm=5, rain_mm=1)])
        self.assertEqual(r["total_mm"], 5)
        self.assertEqual(r["wet_missing_bulb"], 1)
        self.assertIsNone(r["low_mm"])
        self.assertTrue(summarize([dict(solid_mm=2, total_mm=1)])["inconsistent"])

    def test_partition_decomposition(self):
        def series(p, s):
            return [dict(hourly(dict(total_mm=p, solid_mm=s)), end="t")]
        # ΔP=4, fractions .5 and .75, P mean 6.
        self.assertEqual(attribution(series(4, 2), series(8, 6)),
                         dict(amount_mm=2.5, phase_mm=1.5, unassigned_mm=0))
        self.assertEqual(attribution(series(0, 0), series(8, 6))["unassigned_mm"], 6)
        self.assertIsNone(attribution(series(8, None), series(4, 2)))

    def test_filter(self):
        self.assertEqual(filter_control(1700, 1600, 0, 2), (D(".65"), 2))
        self.assertEqual(filter_control(1800, 1600, -1.3, 2), (0, 0))
        self.assertEqual(filter_control(1600, 1800, 1, 2), (D("-.3"), 2))
        self.assertEqual(filter_control(1600, 1800, -4, 0)[1], 0)

    def test_round_only_at_display(self):
        self.assertEqual(fmt(14.5), "15")
        self.assertEqual(fmt(-1.5), "-2")
        self.assertEqual(fmt(14.999, True), "14.999")
        self.assertEqual(fmt(14.5, guard=True), "<15")
        self.assertEqual(fmt(.2, guard=True), "<1")
        self.assertEqual(fmt(None), "–")
