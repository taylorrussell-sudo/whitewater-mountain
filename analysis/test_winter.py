"""Synthetic verification of offline winter comparisons and repeat observation editions."""

import json
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from . import fetch_nelson, verify_nelson, verify_winter
from .test_verify_nelson import HR, VALID, feature
from mountain_service import archive
from mountain_service.sources import NELSON


def forecast_payload(start, values, field):
    return {**NELSON, "utc_offset_seconds": 0,
            "hourly_units": {"time": "unixtime", field: "°C"},
            "hourly": {"time": [start + i * HR for i in range(len(values))], field: values}}


class WinterVerificationTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def test_common_pair_average_and_near_freezing_counts(self):
        window = verify_winter.Window("first", "transition", VALID, VALID + 4 * HR)
        elapsed = [VALID + i * HR for i in range(4)]
        observations = {t: {"status": "eligible", "temperature_c": v}
                        for t, v in zip(elapsed, (0, 2, 0, -4))}
        previous = {"ifs": dict(zip(elapsed, (1, 3, 2, 4))),
                    "hrdps": dict(zip(elapsed, (-1, 1, 2, None)))}
        cases = verify_winter.score_cases([window], [], observations, previous, None)
        summary = verify_winter.scores(cases)
        self.assertEqual(summary["common_pairs"], 3)
        self.assertEqual(summary["guidance"]["ifs"]["available"], 4)
        self.assertIsNone(cases[-1]["equal_weight"])
        self.assertAlmostEqual(summary["guidance"]["equal_weight"]["mae_c"], 2 / 3)
        self.assertEqual(summary["guidance"]["equal_weight"]["near_freezing"], {
            "accuracy": 2 / 3, "hits": 1, "misses": 1, "false_alarms": 0, "correct_negatives": 1,
            "sensitivity": 0.5, "specificity": 1, "balanced_accuracy": 0.75,
        })
        self.assertEqual({case["product"] for case in cases}, {"previous"})
        self.assertTrue(all(case["initialization_utc"] is None for case in cases))

    def test_single_run_keeps_exact_leads_and_separate_cases(self):
        run = VALID
        window = verify_winter.Window("test", "cold", run, run + 25 * HR)
        single = {m: {run: {run + h * HR: h for h in verify_winter.LEADS}} for m in verify_winter.MODELS}
        previous = {m: {} for m in verify_winter.MODELS}
        rows = verify_winter.score_cases([window], [run], {}, previous, single)
        exact = [row for row in rows if row["product"] == "single"]
        self.assertEqual([r["lead_hours"] for r in exact], [6, 12, 24])
        self.assertEqual([r["equal_weight"] for r in exact], [6, 12, 24])
        self.assertEqual([r["initialization_utc"] for r in exact], [verify_nelson.format_utc(run)] * 3)
        self.assertTrue(all(not r["common_pair"] for r in rows))

    def test_exact_axis_units_and_budget_checked_before_access(self):
        data = forecast_payload(VALID, [None, 0], verify_winter.PREVIOUS_FIELD)
        _, values = verify_winter.forecast_axis(data, verify_winter.PREVIOUS_FIELD, VALID, 2)
        self.assertEqual(list(values.values()), [None, 0])
        data["hourly_units"][verify_winter.PREVIOUS_FIELD] = "°F"
        with self.assertRaisesRegex(ValueError, "Unexpected time axis"):
            verify_winter.forecast_axis(data, verify_winter.PREVIOUS_FIELD, VALID, 2)
        with patch("analysis.verify_winter.download") as download:
            with self.assertRaisesRegex(ValueError, "requires 2 requests"):
                verify_winter.download_forecasts("previous", [(date(2026, 12, 1), date(2026, 12, 2))],
                                                 [], "digest", self.root / "output", 1)
            download.assert_not_called()

    def test_forecast_bundle_validates_schedule_and_keeps_null_coverage(self):
        periods = [(date(2026, 12, 2), date(2026, 12, 3))]
        start = verify_nelson.parse_utc("2026-12-02T00:00:00Z")
        forecast = forecast_payload(start, [None] * 24, verify_winter.PREVIOUS_FIELD)
        file = self.root / "bundle.json"
        records = [{"model": model, "url": url, "retrieved_utc": "2026-12-07T00:00:00Z",
                    "http_status": 200, "payload": forecast}
                   for model, url in verify_winter.planned_requests("previous", periods, [])]
        file.write_text(json.dumps({"product": "previous", "study_sha256": "test", "records": records}))
        series, coverage = verify_winter.load_forecasts(file, "previous", periods, [], "test")
        self.assertIsNone(series["ifs"][start])
        self.assertEqual([r["finite_hours"] for r in coverage], [0, 0])
        with self.assertRaisesRegex(ValueError, "fixed study"):
            verify_winter.load_forecasts(file, "previous", periods, [], "other")

    def test_observation_padding_and_page_refusal(self):
        end = VALID + 8 * 24 * HR
        requests = list(fetch_nelson.request_windows(VALID, end))
        self.assertEqual([last - first for first, last, _ in requests], [7 * 24 * HR, 24 * HR])
        self.assertIn("datetime=2026-12-01T00%3A00%3A00Z", requests[0][2])
        partial = {"type": "FeatureCollection", "features": [feature()], "numberMatched": 2}
        with patch("analysis.fetch_nelson.download", return_value=partial), patch(
                "analysis.fetch_nelson.now_utc", return_value="2026-12-20T00:00:00Z"):
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                fetch_nelson.fetch(VALID, end, self.root / "incomplete")
        self.assertFalse((self.root / "incomplete/edition.json").exists())

    def test_repeat_fixed_window_adds_observations_and_preserves_first_edition(self):
        end = VALID + 2 * HR
        older = {"type": "FeatureCollection", "features": [feature(), feature(VALID - HR)]}
        newer = {"type": "FeatureCollection", "features": [*older["features"], feature(VALID + HR)]}
        with patch("analysis.fetch_nelson.download", side_effect=[older, newer]), patch(
                "analysis.fetch_nelson.now_utc", side_effect=["2026-12-03T00:00:00Z"] * 2
                + ["2026-12-04T00:00:00Z"] * 2):
            before = fetch_nelson.fetch(VALID, end, self.root / "first")
            after = fetch_nelson.fetch(VALID, end, self.root / "second")
        self.assertEqual((before["eligible_hours"], after["eligible_hours"]), (1, 2))
        editions = [self.root / label / "edition.json" for label in ("first", "second")]
        for path, count in zip(editions, (1, 2)):
            files, _ = verify_nelson.read_observation_edition(path, VALID, end)
            self.assertEqual(len(verify_nelson.load_observations(files, VALID, end)), count)
        db_path = self.root / "archive.sqlite"
        archive.prepare(db_path)
        output = self.root / "analysis"
        subprocess.run([sys.executable, "-B", "-m", "analysis.verify_nelson", "--archive", str(db_path),
                        "--start", verify_nelson.format_utc(VALID), "--end", verify_nelson.format_utc(end),
                        "--observation-edition", str(editions[1]), "--output", str(output)],
                       check=True, capture_output=True)
        summary = json.loads((output / "summary.json").read_text())
        self.assertEqual(summary["observations_retrieved_utc"], "2026-12-04T00:00:00Z")
        self.assertEqual(summary["by_horizon"]["6"]["overall"]["eligible_observations"], 2)
        with self.assertRaisesRegex(ValueError, "assessment window"):
            verify_nelson.read_observation_edition(editions[0], VALID + HR, end)
        (self.root / "second/observations-01.geojson").write_text("{}")
        with self.assertRaisesRegex(ValueError, "checksum"):
            verify_nelson.read_observation_edition(editions[1], VALID, end)


if __name__ == "__main__":
    unittest.main()
