"""Synthetic fixtures for detached, prospective Nelson verification."""

import csv
import hashlib
import json
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from analysis import verify_nelson as verify
from mountain_service import archive, archive_migration, archive_segments
from mountain_service.sources import FORECAST_FIELDS, NELSON
from mountain_service.tests.test_archive_acceptance import packet

VALID = verify.parse_utc("2026-12-02T18:00:00Z")
HR = verify.HOUR
MICRO = verify.MICRO


def feature(valid=VALID, temperature=0, flag=None, row_flag=None):
    return {"type": "Feature",
            "geometry": {"type": "Point", "coordinates": [NELSON["longitude"], NELSON["latitude"]]},
            "properties": {"CLIMATE_IDENTIFIER": "1145M29", "STN_ID": 6839,
                           "ID": f"1145M29.{valid}", "UTC_DATE": verify.format_utc(valid)[:-1],
                           "LOCAL_DATE": "2026-12-02 11:00:00", "LOCAL_HOUR": 11,
                           "TEMP": temperature, "TEMP_FLAG": flag, "FLAG": row_flag}}


class VerifyNelsonTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.archive = self.root / "archive.sqlite"
        archive.prepare(self.archive)

    def record(self, source_key, cutoff, values, *, microseconds=0, unit="°C", returned=NELSON):
        source = archive.SOURCES[source_key]
        forecast = {
            "model": source.model, "model_issued_at": None,
            "units": {**FORECAST_FIELDS, "temperature_2m": unit},
            "points": {"nelson": {"requested_point": NELSON, "returned_point": returned,
                                  "times": sorted(values),
                                  "values": {"temperature_2m": [values[t] for t in sorted(values)]}}},
        }
        request = source.url(datetime.fromtimestamp(cutoff, timezone.utc))
        message = archive.envelope(source, request, forecast, cutoff * MICRO + microseconds)
        with archive.connect(self.archive, write=True) as db:
            archive.record(db, self.archive, message, free_floor=0)

    def obs(self, rows, filename="observations.json"):
        path = self.root / filename
        path.write_text(json.dumps({"type": "FeatureCollection", "features": rows}))
        return path

    def cases(self, rows, hours=1):
        end = VALID + hours * HR
        obs = verify.load_observations([self.obs(rows)], VALID, end)
        cases, _ = verify.verify(self.archive, obs, VALID, end, max_age=6)
        return cases

    def test_cutoff_microseconds_tie_and_no_hindsight(self):
        cutoff = VALID - 6 * HR
        self.record("ifs", cutoff - 3600, {VALID: 40})
        self.record("ifs", cutoff, {VALID: 22})
        self.record("ifs", cutoff, {VALID: 1})
        self.record("ifs", cutoff, {VALID: 60}, microseconds=1)
        self.record("hrdps", cutoff, {VALID: -2})
        cases = self.cases([feature()])
        six, twelve, twenty_four = cases
        self.assertTrue(six["common_pair"])
        result = six["forecasts"]["ifs"]
        self.assertEqual((result["sighting_id"], result["retrieved_us"], result["temperature_c"]),
                         (3, cutoff * MICRO, 1))
        self.assertEqual(result["revision_sha256"],
                         archive.as_of(self.archive, "ifs", cutoff * MICRO)["revision_sha256"])
        for other in (twelve, twenty_four):
            self.assertEqual(other["forecasts"]["ifs"]["status"], "no_sighting")
        stats = verify.summarize([six])
        self.assertEqual(stats["models"]["ifs"]["bias_c"], 1)
        self.assertEqual(stats["models"]["hrdps"]["bias_c"], -2)
        self.assertEqual(stats["models"]["hrdps"]["mae_c"], 2)
        self.assertEqual(stats["models"]["hrdps"]["rmse_c"], 2)
        self.assertEqual(six["local_time_period"], "06–11")
        self.assertEqual(six["observed_regime"], "-1_to_1C")

    def test_monthly_analysis_uses_late_retrieval_tie_break(self):
        cutoff = (VALID - 6 * HR) * MICRO
        with archive.connect(self.archive, write=True) as db:
            for source in ("ifs", "hrdps"):
                archive.record(db, self.archive, packet(source, cutoff, expanded=False))
        stage = self.root / "transition"
        stage.mkdir(mode=0o700)
        archive_migration.prepare_monthly(self.archive, stage, clock=lambda: cutoff * 1000)
        catalog = stage / archive_segments.LAYOUT / archive_segments.CATALOG
        next_month = verify.parse_utc("2027-01-01T00:00:00Z") * MICRO
        updated = archive_segments.rollover(catalog, archive_segments.load(catalog), next_month)
        active = updated["active"]
        path = catalog.parent / active["name"]
        with archive.connect(path, write=True) as db:
            archive.record(db, path, packet("ifs", cutoff, expanded=True), version=2,
                           after_id=active["after_id"], clock=lambda: next_month * 1000)
        end = VALID + HR
        obs = verify.load_observations([self.obs([feature()])], VALID, end)
        cases, identity = verify.verify(catalog, obs, VALID, end, max_age=6)
        self.assertEqual(identity["uuid"], updated["archive_uuid"])
        self.assertEqual(cases[0]["forecasts"]["ifs"]["sighting_id"], 3)
        self.assertEqual(cases[0]["forecasts"]["hrdps"]["sighting_id"], 2)
        self.assertEqual(cases[0]["forecasts"]["ifs"]["revision_sha256"],
                         archive.as_of(catalog, "ifs", cutoff)["revision_sha256"])

    def test_all_horizons_select_their_own_revision(self):
        for horizon in (24, 12, 6):
            cutoff = VALID - horizon * HR
            self.record("ifs", cutoff, {VALID: float(horizon)})
            self.record("hrdps", cutoff, {VALID: float(-horizon)})
        cases = self.cases([feature()])
        self.assertEqual([case["horizon_hours"] for case in cases], [6, 12, 24])
        self.assertTrue(all(case["common_pair"] for case in cases))
        self.assertEqual([case["forecasts"]["ifs"]["temperature_c"] for case in cases], [6, 12, 24])
        self.assertEqual([case["forecasts"]["hrdps"]["temperature_c"] for case in cases], [-6, -12, -24])

    def test_checksum_mismatch_fails_closed(self):
        self.record("ifs", VALID - 6 * HR, {VALID: 0})
        with archive.connect(self.archive, write=True) as db, db:
            db.execute("PRAGMA foreign_keys=OFF")
            db.execute("UPDATE revision SET hash = ?", ("0" * 64,))
            db.execute("UPDATE sighting SET revision_hash = ?", ("0" * 64,))
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.cases([feature()])

    def test_null_tail_and_missing_hour_never_borrow_other_revisions(self):
        cutoff = VALID - 6 * HR
        later = VALID + HR
        self.record("ifs", cutoff - HR, {VALID: 11, later: 22})
        self.record("ifs", cutoff, {VALID: None})
        self.record("hrdps", cutoff, {VALID: 1, later: 2})
        cases = self.cases([feature(), feature(later)], hours=2)
        by_horizon = verify.by_horizon(cases)["6"]["overall"]
        self.assertEqual(by_horizon["common_pairs"], 0)
        self.assertEqual(by_horizon["models"]["ifs"]["status"], {"null_forecast": 1, "no_valid_hour": 1})
        self.assertEqual(by_horizon["models"]["hrdps"]["status"], {"eligible": 2})
        self.assertIsNone(by_horizon["models"]["hrdps"]["mae_c"])

    def test_repeated_content_reversion_and_age_at_cutoff(self):
        cutoff = VALID - 6 * HR
        self.record("ifs", cutoff - 8 * HR, {VALID: 1})
        self.record("ifs", cutoff - 7 * HR, {VALID: 2})
        self.record("ifs", cutoff - 6 * HR, {VALID: 1})
        self.record("hrdps", cutoff - 6 * HR, {VALID: 3}, microseconds=-1)
        cases = self.cases([feature(temperature=-7)])
        ifs = cases[0]["forecasts"]["ifs"]
        hrdps = cases[0]["forecasts"]["hrdps"]
        first = archive.as_of(self.archive, "ifs", (cutoff - 8 * HR) * MICRO)
        self.assertEqual(ifs["revision_sha256"], first["revision_sha256"])
        self.assertEqual(ifs["sighting_id"], 3)
        self.assertEqual((ifs["status"], ifs["age_hours"]), ("eligible", 6))
        self.assertEqual(hrdps["status"], "old_sighting")
        self.assertFalse(cases[0]["common_pair"])
        self.assertEqual(cases[0]["observed_regime"], "below_-1C")

    def test_observation_quality_duplicate_pages_and_missing(self):
        next_hour = VALID + HR
        duplicate = feature(temperature=4)
        first = self.obs([duplicate, feature(next_hour, flag="E")])
        second = self.obs([duplicate, feature(next_hour + HR, row_flag="M"),
                           feature(next_hour + 2 * HR, temperature=None),
                           feature(next_hour + 3 * HR, temperature=100),
                           feature(next_hour + 4 * HR, temperature=5),
                           feature(next_hour + 4 * HR, temperature=6)], "page2.json")
        end = VALID + 8 * HR
        obs = verify.load_observations([first, second], VALID, end)
        cases, _ = verify.verify(self.archive, obs, VALID, end, max_age=6)
        stats = verify.by_horizon(cases)["24"]["overall"]
        self.assertEqual(stats["observation_status"], {
            "eligible": 1, "flagged_observation": 2, "missing_temperature": 1,
            "invalid_observation": 1, "conflicting_observations": 1, "no_observation": 2,
        })
        self.assertEqual(cases[0]["observed_regime"], "above_1C")

    def test_wrong_station_units_and_forecast_point_excluded(self):
        row = feature()
        row["properties"]["STN_ID"] = 123
        with self.assertRaisesRegex(ValueError, "match Nelson CS"):
            self.cases([row])
        self.record("hrdps", VALID - 6 * HR, {VALID: 4}, unit="°F")
        bad_unit = self.cases([feature()])[0]
        self.assertEqual(bad_unit["forecasts"]["hrdps"]["status"], "incompatible_revision")
        self.assertFalse(bad_unit["common_pair"])
        self.record("hrdps", VALID - 6 * HR, {VALID: 4}, returned={**NELSON, "elevation": 1000})
        bad_point = self.cases([feature()])[0]
        self.assertEqual(bad_point["forecasts"]["hrdps"]["status"], "incompatible_revision")
        self.assertFalse(bad_point["common_pair"])

    def test_rejects_wal_archive_without_creating_sidecars(self):
        with sqlite3.connect(self.archive) as db:
            db.execute("PRAGMA journal_mode=WAL")
        db.close()
        before = set(self.root.iterdir())
        with self.assertRaisesRegex(ValueError, "detached standalone"):
            verify.verify(self.archive, {}, VALID, VALID + HR, max_age=6)
        self.assertEqual(before, set(self.root.iterdir()))

    def test_cli_private_exports_reproducible_and_inputs_unmodified(self):
        self.record("ifs", VALID - 10 * HR, {VALID: 1, VALID + HR: -1})
        self.record("hrdps", VALID - 7 * HR, {VALID: 2, VALID + HR: -3})
        obs = self.obs([feature(), feature(VALID + HR)])
        before = [hashlib.sha256(p.read_bytes()).digest() for p in (self.archive, obs)]
        command = [sys.executable, "-B", "-m", "analysis.verify_nelson", "--archive", str(self.archive),
                   "--observations", str(obs), "--observations-retrieved-at", "2026-12-03T00:00:00Z",
                   "--start", verify.format_utc(VALID), "--end", verify.format_utc(VALID + 2 * HR),
                   "--output"]
        out = self.root / "report"
        result = subprocess.run([*command, str(out)], check=True, capture_output=True, text=True)
        self.assertIn("6h · 2/2 common pairs", result.stdout)
        report = json.loads((out / "summary.json").read_text())
        self.assertEqual(report["by_horizon"]["6"]["overall"]["models"]["ifs"]["bias_c"], 0)
        self.assertEqual(report["by_horizon"]["6"]["overall"]["models"]["ifs"]["rmse_c"], 1)
        self.assertEqual(report["age_sensitivity_3h"]["6"]["common_pairs"], 0)
        with (out / "cases.csv").open(newline="") as file:
            self.assertEqual(len(list(csv.DictReader(file))), 6)
        self.assertEqual(out.stat().st_mode & 0o777, 0o700)
        self.assertEqual(before, [hashlib.sha256(p.read_bytes()).digest() for p in (self.archive, obs)])
        self.assertFalse(any(self.root.glob("archive.sqlite-*")))
        other = self.root / "replay"
        subprocess.run([*command, str(other)], check=True, capture_output=True)
        for path in out.iterdir():
            self.assertEqual(path.read_bytes(), (other / path.name).read_bytes())
        result = subprocess.run([*command, str(out)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("exists", result.stderr)
