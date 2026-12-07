"""Synthetic checks for the offline mountain research contracts."""

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from . import hrdps_wcs, verify_snowfall, verify_winter
from .mountain_observations import SITES, load_mountain_observations
from .temperature_transect import compare
from .verify_nelson import HOUR, format_utc, parse_utc

START = "2026-02-11T08:00:00Z"
T = parse_utc(START)


class MountainObservationTest(unittest.TestCase):
    def test_redfish_utc_and_conflicts(self):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "redfish.csv"
            path.write_text("DATE(UTC),2D14P Redfish Creek\n2026-02-11 08:00,-4\n"
                            "2026-02-11 09:00,\n2026-02-11 08:00,-3\n"
                            "2026-02-11 10:00,0\n")
            data = load_mountain_observations("redfish", [path], T, T + 3 * HOUR)
        self.assertEqual(data[T]["status"], "conflicting_observations")
        self.assertEqual(data[T + HOUR]["status"], "missing_temperature")
        self.assertEqual(data[T + 2 * HOUR]["temperature_c"], 0)

    def test_southridge_edition_and_sentinel(self):
        header = "CODE,DATE TIME,OBS TYPE,PRES TEMP\n"
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "southridge.csv"
            path.write_text(header + "31321,2026/02/11 00:00,RAW,-99\n31321,2026/02/11 01:00,ST,-4\n")
            data = load_mountain_observations("southridge", [path], T, T + 3 * HOUR)
            self.assertEqual(data[T]["status"], "missing_temperature")
            self.assertEqual(data[T + HOUR]["row_type"], "ST")
            path.write_text(header + "31321,2026/03/11 00:00,RAW,5\n")
            with self.assertRaises(ValueError):
                load_mountain_observations("southridge", [path], T, T + HOUR)

    def test_co_located_request_and_bundle_identity(self):
        periods = [(date(2026, 2, 1), date(2026, 2, 2))]
        req = list(verify_winter.planned_requests("previous", periods, [], SITES["redfish"]))
        self.assertIn("elevation=2100", req[0][1])
        self.assertIn("latitude=49.69008", req[0][1])
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "forecast.json"
            path.write_text(json.dumps({"product": "previous", "study_sha256": "test",
                                        "records": [{"model": m, "url": url} for m, url in req]}))
            with self.assertRaisesRegex(ValueError, "does not match"):
                verify_winter.load_forecasts(path, "previous", periods, [], "test", SITES["southridge"])

    def test_transect_pairs_and_contrast(self):
        def report(site, observed, forecast):
            record = {"common_pair": "True", "observed_c": observed, "regime": "cold"}
            return ({"dataset": "retrospective_" + site, "study_sha256": "x", "station": site,
                     "requested_point": {"latitude": 49.5, "longitude": -117.3, "elevation": 1000}},
                    {START: {**record, **dict.fromkeys(verify_winter.GUIDANCE, forecast)}})

        rows = compare(report("nelson", -2, 0), report("redfish", 1, -1))["groups"]["all"]
        self.assertEqual(rows["observed_opposite_sign_hours"], 1)
        self.assertEqual(rows["guidance"]["ifs"]["contrast_c"]["bias"], -4)
        self.assertEqual(rows["guidance"]["ifs"]["mountain_warmer"]["misses"], 1)


class SnowfallTest(unittest.TestCase):
    def data(self):
        point = {"latitude": 49.5, "longitude": -117.3, "elevation": 1800}
        obs = {k: "synthetic" for k in verify_snowfall.SUPPORT}
        obs.update(quantity="fresh_snowfall_depth_cm", site_id="demo", point=point,
                   retrieved_utc=format_utc(T + 8 * HOUR), intervals=[])
        fc = {"quantity": "preceding_hour_snowfall_depth_cm", "site_id": "demo", "requested_point": point,
              "product": "single", "hours": []}
        for i, (status, observed, ifs, hrdps) in enumerate([
            ("measured", 10, 7, 5), ("measured", 15, 3, 9), ("trace", None, 8, 8), ("measured", 0, 0, None),
        ]):
            start = T + i * 2 * HOUR
            obs["intervals"].append({"status": status, "snowfall_cm": observed,
                                     "start_utc": format_utc(start), "end_utc": format_utc(start + 2 * HOUR)})
            for model, amount in (("ifs", ifs), ("hrdps", hrdps)):
                for n in (0, 1, 2):
                    fc["hours"].append({"model": model, "initialization_utc": format_utc(start),
                                        "valid_utc": format_utc(start + n * HOUR),
                                        "snowfall_cm": 100 if n == 0 else amount})
        return obs, fc

    def test_complete_windows_trace_and_thresholds(self):
        data = verify_snowfall.study(*self.data(), 0)["duration_hours"][2]
        self.assertEqual((data["common_event_pairs"], data["common_measured_pairs"]), (3, 2))
        self.assertEqual(data["guidance"]["equal_weight"]["mae_cm"], 2.5)
        thresholds = data["guidance"]["ifs"]["thresholds_cm"]
        self.assertEqual((thresholds[15]["misses"], thresholds[10]["hits"], thresholds[5]["false_alarms"]),
                         (1, 1, 1))
        self.assertEqual(thresholds[20]["correct_negatives"], 3)

    def test_previous_runs_preserve_nominal_offset(self):
        obs, fc = self.data()
        fc.update(product="previous", nominal_offset_hours=24)
        fc["hours"] = [{**row, "initialization_utc": None} for row in fc["hours"]
                       if row["initialization_utc"] != row["valid_utc"]]
        result = verify_snowfall.study(obs, fc, None)
        self.assertEqual(result["nominal_offset_hours"], 24)
        self.assertIsNone(result["start_lead_hours"])
        self.assertEqual(result["duration_hours"][2]["guidance"]["equal_weight"]["mae_cm"], 2.5)

    def test_no_depth_or_guessed_previous_run_initialization(self):
        obs, fc = self.data()
        fc.update(product="previous", nominal_offset_hours=24)
        with self.assertRaisesRegex(ValueError, "cannot identify"):
            verify_snowfall.study(obs, fc, None)
        obs["quantity"] = "snow_depth_cm"
        with self.assertRaisesRegex(ValueError, "matching site"):
            verify_snowfall.study(obs, fc, 0)


class WcsTest(unittest.TestCase):
    def test_masks_and_no_invented_crossing(self):
        data = dict.fromkeys(hrdps_wcs.FIELDS)
        data.update(P0=81300, GZ=1870, TT=1, TT850=10, GZ850=1600, TT800=0, GZ800=2010,
                    TT750=-3, GZ750=2530)
        result = hrdps_wcs.surface_and_profile(data)
        self.assertEqual(result["below_terrain_hpa"], [925, 900, 875, 850])
        self.assertEqual(result["crossings"][0]["lower_m"], 2010)
        data["TT800"] = 9.96921e36
        self.assertIsNone(hrdps_wcs.surface_and_profile(data)["crossings"])
        self.assertIsNone(hrdps_wcs.valid_value(0, "P0"))
        self.assertIsNone(hrdps_wcs.valid_value(-9999, "TT850", -9999))

    def test_frame_rejects_mixed_request_times_and_http_200_xml(self):
        run, valid = "2026-12-07T06:00:00Z", "2026-12-07T18:00:00Z"
        rows = [{"file": f"{field}.tif", "run": run, "valid": valid, "field": field,
                 "url": hrdps_wcs.crop_url(field, run, valid)} for field in hrdps_wcs.FIELDS]
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "manifest.jsonl"
            path.write_text("\n".join(map(json.dumps, rows)))
            self.assertEqual(len(hrdps_wcs.frame_rows(path, run, valid)), 15)
            rows[0]["url"] = hrdps_wcs.crop_url(rows[0]["field"], run, "2026-12-08T00:00:00Z")
            path.write_text("\n".join(map(json.dumps, rows)))
            with self.assertRaisesRegex(ValueError, "mixed"):
                hrdps_wcs.frame_rows(path, run, valid)
        self.assertFalse(hrdps_wcs.is_tiff(b"<?xml", "image/tiff"))
