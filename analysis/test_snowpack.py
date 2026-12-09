from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from .snowpack import compare, parse_edition, reference_curve, seasonal_comparison, study_metric

HEADER = "DATE(UTC),2D14P Redfish Creek,other\n"
STATION = "2D14P Redfish Creek"


class SnowpackTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.archive = Path(scratch.name) / "archive.csv"
        self.current = Path(scratch.name) / "current.csv"

    def test_coverage_exact_hour_and_season_boundary(self):
        self.archive.write_text(HEADER
                                + "2023-10-01 00:00,0,999\n"
                                  "2023-10-01 01:00,8,999\n"
                                  "2024-10-01 00:00,10,999\n"
                                  "2025-10-01 00:00,20,999\n"
                                  "2026-09-30 23:00,-99,999\n")
        self.current.write_text(HEADER + "2026-10-01 00:00,5,999\n"
                                          "2026-10-01 01:00,999,999\n")
        report = study_metric(self.archive, self.current, STATION, 2023, 2024,
                              date(2026, 10, 1), 0, 2)
        self.assertEqual(report["archive"]["rows"], 5)
        self.assertEqual(report["as_of"]["median"], 5)
        self.assertEqual(report["as_of"]["p10"], 1)
        self.assertEqual(report["as_of"]["percent_of_median"], 100)
        self.assertEqual(report["previous"][0]["value"], 20)
        self.assertFalse(report["previous"][0]["in_reference"])
        self.assertEqual(report["seasons"][2025]["hourly"]["invalid"], 1)
        self.assertEqual(report["seasons"][2026]["hourly"],
                         {"expected": 1, "numeric": 1, "blank": 0, "invalid": 0, "absent": 0})

    def test_missing_is_never_filled_and_zero_normal_is_undefined(self):
        self.archive.write_text(HEADER + "2023-10-01 00:00,0,0\n"
                                           "2024-10-01 00:00,,0\n"
                                           "2025-10-01 00:00,0,0\n"
                                           "2026-09-30 23:00,,0\n")
        self.current.write_text(HEADER + "2026-10-01 00:00,NaN,0\n"
                                          "2026-10-01 01:00,5,0\n")
        report = study_metric(self.archive, self.current, STATION, 2023, 2025,
                              date(2026, 10, 1), 0, 2)
        self.assertEqual(report["as_of"]["n"], 2)
        self.assertEqual(report["as_of"]["median"], 0)
        self.assertIsNone(report["as_of"]["value"])
        self.assertIsNone(compare(5, report["as_of"])["percent_of_median"])
        self.assertEqual(report["seasons"][2024]["hourly"]["blank"], 1)

    def test_leap_day_reference_and_mean_differ_from_median(self):
        curve = reference_curve({date(2020, 2, 29): 5, date(2024, 2, 29): 6,
                                 date(2020, 3, 1): 1, date(2021, 3, 1): 1,
                                 date(2022, 3, 1): 4}, 2019, 2023, 2)
        self.assertEqual(curve["02-29"]["possible"], 2)
        self.assertEqual(curve["02-29"]["median"], 5.5)
        result = compare(2, curve["03-01"])
        self.assertEqual(result["percent_of_mean"], 100)
        self.assertEqual(result["percent_of_median"], 200)
        self.assertNotIn("median", curve["12-01"])

    def test_seasonal_rows_align_previous_years_and_ignore_future_current_values(self):
        by_day = {
            date(2022, 12, 8): 10, date(2023, 12, 8): 20, date(2024, 12, 8): 30,
            date(2025, 12, 8): 80, date(2026, 12, 8): 8, date(2026, 12, 10): 99,
        }
        report = seasonal_comparison(by_day, 2022, 2024, date(2026, 12, 8), 3, 2)
        self.assertEqual(report["seasons"], [2026, 2025, 2024, 2023])
        rows = {row["day"]: row for row in report["days"]}
        self.assertEqual(len(rows), 366)
        self.assertEqual(report["days"][0]["day"], "10-01")
        self.assertEqual(report["days"][-1]["day"], "09-30")
        sample = rows["12-08"]
        self.assertEqual(sample["previous"], [80, 30, 20])
        self.assertEqual(sample["observation_utc"], "2026-12-08T03:00:00Z")
        self.assertEqual(sample["median"], 20)
        self.assertEqual(sample["percent_of_median"], 40)
        self.assertEqual(sample["departure_from_median"], -12)
        self.assertEqual(sample["n"], 3)
        for key in ("value", "observation_utc", "departure_from_median"):
            self.assertIsNone(rows["12-10"][key])
        self.assertNotIn("p10", rows["12-10"])
        self.assertEqual(rows["02-29"]["possible"], 1)
        with self.assertRaisesRegex(ValueError, "completed"):
            seasonal_comparison(by_day, 2022, 2026, date(2026, 12, 8), 3, 2)

    def test_seasonal_export_uses_exact_hour_and_accepts_publication_gap(self):
        self.archive.write_text(HEADER + "2024-10-01 00:00,0,0\n"
                                          "2025-10-01 00:00,0,0\n"
                                          "2026-09-30 23:00,,0\n")
        self.current.write_text(HEADER + "2026-10-01 00:00,3,0\n"
                                          "2026-10-01 01:00,7,0\n"
                                          "2026-10-02 01:00,8,0\n")
        report = study_metric(self.archive, self.current, STATION, 2024, 2025,
                              date(2026, 10, 3), 0, 2, seasonal=True)
        oct1, oct2, oct3 = report["days"][:3]
        self.assertEqual(oct1["value"], 3)
        self.assertEqual(oct1["median"], 0)
        self.assertIsNone(oct1["percent_of_median"])
        self.assertEqual(oct1["departure_from_median"], 3)
        self.assertIsNone(oct2["observation_utc"])
        self.assertIsNone(oct3["value"])
        with self.assertRaisesRegex(ValueError, "Archive labels"):
            study_metric(self.archive, self.current, STATION, 2023, 2025,
                         date(2026, 10, 3), 0, 2, seasonal=True)

        self.current.write_text(HEADER + "2027-10-01 00:00,3,0\n")
        with self.assertRaisesRegex(ValueError, "beyond the as-of water year"):
            study_metric(self.archive, self.current, STATION, 2024, 2025,
                         date(2026, 10, 3), 0, 2, seasonal=True)

    def test_refuses_duplicate_timestamps_and_wrong_header(self):
        self.archive.write_text(HEADER + "2023-10-01 00:00,0,0\n" * 2)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            parse_edition(self.archive, STATION)
        self.archive.write_text("Date,2D14P Redfish Creek,other\n")
        with self.assertRaisesRegex(ValueError, "DATE"):
            parse_edition(self.archive, STATION)
