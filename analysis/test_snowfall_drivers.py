import unittest

from .snowfall_drivers import UNITS, point_series, summarize, utc_hour


def point(rows):
    return {"utc_offset_seconds": 0, "hourly_units": {"time": "iso8601", **UNITS},
            "hourly": {field: list(values) for field, values in zip(("time", *UNITS), zip(*rows))}}


class SnowfallDriverTests(unittest.TestCase):
    def test_matched_support_and_attribution(self):
        start, mixed, dry, end = ["2026-12-08T0%s:00" % h for h in range(4)]
        left = point([(start, 99, 99, 69.3), (mixed, 2, 1, .7), (dry, 0, 0, 0), (end, None, 0, 0)])
        right = point([(mixed, 4, 4, 2.8), (dry, 1, 1, .7), (end, 2, 2, 1.4)])
        report = summarize(left, right, utc_hour(start), utc_hour(end))
        self.assertEqual(report["expected_hours"], 3)
        self.assertEqual(report["common_hours"], 2)
        self.assertEqual(report["decomposed_hours"], 1)
        self.assertEqual(report["difference_second_minus_first_mm"],
                         {"amount": 1.5, "phase_fraction": 1.5, "unassigned": 1})
        self.assertEqual(report["common_hour_totals"][1]["snowfall"], 3.5)

    def test_excess_snow_water_is_unassigned(self):
        start, end = map(utc_hour, ("2026-12-08T00:00", "2026-12-08T01:00"))
        label = end.isoformat(timespec="minutes")
        report = summarize(point([(label, 1, .5, .35)]), point([(label, .8, .9, .63)]), start, end)
        self.assertEqual(report["decomposed_hours"], 0)
        self.assertEqual(report["difference_second_minus_first_mm"]["unassigned"], .4)

    def test_rejects_axis_or_unit_mismatch(self):
        bad = point([("2026-12-08T01:00", 2, 1, .7)])
        bad["hourly_units"]["snowfall"] = "inch"
        with self.assertRaisesRegex(ValueError, "unit"):
            point_series(bad)
        with self.assertRaisesRegex(ValueError, "hourly label"):
            utc_hour("2026-12-08T01:01")
