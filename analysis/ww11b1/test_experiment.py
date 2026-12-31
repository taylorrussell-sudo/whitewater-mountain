from copy import deepcopy
from decimal import Decimal as D
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ..snowstudy.ledger import HOUR, PACIFIC
from ..snowstudy.study import load, render
from .__main__ import checkpoint
from .demo import HIGH, SCENARIOS, SITE, fixture, january
from .experiment import blocks, case, metrics, paired, pilot
from .forecast import support


class Board(unittest.TestCase):
    def setUp(self):
        self.plan, self.book, targets, _ = fixture(["cold dry powder"])
        self.t = targets[0]
        self.clear, self.read = self.book["events"]

    def row(self):
        return case(self.plan, self.book, SITE, self.t)

    def test_normal(self):
        row = self.row()
        self.assertTrue(paired(row, "IFS"))
        self.assertEqual(row["result"]["IFS"]["error_cm"], D("-9.6"))
        self.assertEqual(row["reading"]["uncertainty_cm"], D(".5"))

    def test_unknown_reset(self):
        for kind in ("unknown", "approximate", "missed", "obscured"):
            self.clear["kind"] = kind
            self.assertIsNone(self.row()["obs"])
        self.book["events"].pop(0)
        self.assertIn("no verified", self.row()["reading"]["reason"])

    def test_disturbance(self):
        for flag in ("wind", "melt", "settling", "gap", "disturbed", "clock"):
            self.read["flags"] = [flag]
            self.assertIn(flag, self.row()["reading"]["reason"])

    def test_visual_read_or_reset(self):
        self.read.update(direct=False)
        self.assertIn("estimated", self.row()["reading"]["reason"])
        self.read.update(direct=True)
        self.clear.update(direct=False)
        self.assertIsNone(self.row()["obs"])

    def test_prior_day_carryover(self):
        self.clear["at"] = (self.t["start"]-24*HOUR).astimezone(PACIFIC).isoformat()
        self.assertIn("multi-day", self.row()["reading"]["reason"])

    def test_remainder_is_new_interval(self):
        self.t = support(self.t["end"]-6*HOUR, self.t["start"], self.t["end"])
        self.assertIn("different clear", self.row()["reading"]["reason"])
        self.clear.update(at=self.t["start"].astimezone(PACIFIC).isoformat(),
                          recorded=self.t["start"].isoformat())
        self.assertIsNotNone(self.row()["obs"])

    def test_report_clock(self):
        self.read.update(published=self.read["recorded"])
        self.assertIsNotNone(self.row()["obs"])
        self.read.update(published=self.clear["at"])
        self.assertIsNone(self.row()["obs"])
        self.book["as_of"] = self.t["end"].isoformat()
        self.assertIn("missing", self.row()["reading"]["reason"])
        self.book["as_of"] = self.t["start"].isoformat()
        self.assertIn("unfinished", self.row()["reading"]["reason"])

    def test_wrong_instrument(self):
        self.plan["sites"][SITE]["instrument"] = "B"
        self.assertIsNone(self.row()["obs"])

    def test_transfer(self):
        plan, book, targets, _ = fixture(["cross elevation"])
        r = case(plan, book, SITE, targets[0], HIGH)
        self.assertIn("cross_site_gap_cm", r["result"]["IFS"])
        self.assertNotIn("error_cm", r["result"]["IFS"])
        self.assertFalse(paired(r, "IFS"))
        self.book["sites"][SITE]["point"] = [49, -117, 1950]
        self.assertIsNone(self.row()["obs"])

    def test_censored(self):
        self.read.update(kind="trace", low=None, high=.5)
        self.assertIn("censored", self.row()["reading"]["reason"])
        self.read.update(kind="depth", low=5, high=8)
        self.assertIsNone(self.row()["obs"])

    def test_nonzero_residual(self):
        hours = self.plan["forecasts"][0]["hours"]
        hours[1]["snow_cm"] = 8.3
        hours[0]["snow_cm"] = .1
        r = self.row()
        self.assertEqual(r["result"]["IFS"]["parity_cm"], 0)
        self.assertEqual(r["result"]["IFS"]["parity_flags"], 2)
        self.assertFalse(paired(r, "IFS"))
        self.assertTrue(paired(r, "HRDPS"))


class Evaluation(unittest.TestCase):
    def test_all_cases(self):
        for name in SCENARIOS:
            plan, book, targets, _ = fixture([name])
            before = deepcopy(plan)
            row = case(plan, book, SITE, targets[0])
            self.assertEqual(plan, before)
            if name in ("missing solid", "missing wind", "partial horizon",
                        "unverified reset", "cross elevation"):
                self.assertFalse(paired(row, "IFS"))
            else:
                self.assertTrue(paired(row, "IFS"))

    def test_daily_dependence(self):
        _, _, targets, weather = fixture(["warm dense"]*6)
        self.assertEqual(len(set(blocks(targets, weather))), 1)
        self.assertEqual(blocks(targets, None), ["unknown"]*6)
        weather["wet"] = []
        self.assertEqual(len(set(blocks(targets, weather))), 3)
        self.assertEqual(len(set(blocks(targets, weather, 48))), 2)
        with self.assertRaises(ValueError):
            blocks([targets[0]]*2, weather)

    def test_exact_gap(self):
        _, _, targets, weather = fixture(["warm dense"]*2)
        weather["wet"][1][0] = (targets[1]["start"]+3*HOUR).isoformat()
        weather["wet"][1][1] = (targets[1]["start"]+4*HOUR).isoformat()
        self.assertEqual(len(set(blocks(targets, weather))), 2)
        self.assertEqual(len(set(blocks(targets, weather, 48))), 1)

    def test_pilot(self):
        data = january()
        report = pilot(**data)
        self.assertEqual((report["wet"], report["planned"], report["withheld"]), (5, 9, 1))
        self.assertEqual(report["IFS"]["change"]["pairs"], 9)
        self.assertEqual(report["IFS"]["quiet"], 4)
        self.assertEqual(report["IFS"]["paired_raw"]["tables"]["15"]["misses"], 1)
        self.assertIsNotNone(report["HRDPS"]["change"]["omit_one_range"])
        data["weather"]["continuous"] = False
        self.assertEqual(pilot(**data)["wet"], 0)

    def test_longer_blocks_keep_holdout_closed(self):
        result = pilot(**january(), separation=48)
        self.assertEqual(result["wet"], 5)
        self.assertEqual(result["withheld"], 1)
        self.assertEqual(result["IFS"]["wet"], 1)

    def test_pilot_masks(self):
        data = january()
        data["plan"]["forecasts"][0]["hours"][1]["wind_ms"] = None
        data["plan"]["forecasts"].pop(1)
        r = pilot(**data)
        self.assertEqual(r["wet"], 4)
        self.assertEqual(r["IFS"]["baseline"]["exact"], 10)
        self.assertEqual(r["IFS"]["candidate"]["exact"], 9)
        self.assertEqual(r["HRDPS"]["baseline"]["coverage"], .9)
        self.assertEqual(r["IFS"]["input_issues"]["solid_missing_wind"], 1)

    def test_v1_raw_only(self):
        data = january()
        for capture in data["plan"]["forecasts"]:
            for key in ("water_source", "water_kind"):
                del capture[key]
            for hour in capture["hours"]:
                for key in ("solid_mm", "rain_mm", "total_mm", "bulb_c"):
                    del hour[key]
        report = pilot(**data)
        self.assertEqual(report["IFS"]["baseline"]["exact"], 10)
        self.assertEqual(report["IFS"]["candidate"]["exact"], 0)
        self.assertEqual(report["wet"], 0)
        self.assertIn("Raw matched 10", checkpoint(report))
        self.assertIn("No eligible Crocus pairs", checkpoint(report))

    def test_empty_scores(self):
        data = january()
        data["book"]["events"] = []
        r = pilot(**data)
        self.assertIsNone(r["IFS"]["change"]["delta_mae"])
        self.assertEqual(r["wet"], 0)
        self.assertIsNone(r["IFS"]["candidate"]["tables"]["5"]["csi"])

    def test_misses_and_false_alarms(self):
        def trial(x, y, block):
            return dict(obs=dict(low=D(y), high=D(y), kind="depth" if y else "zero"),
                        predictions={"x": D(x)}, storm=block, reading=dict(uncertainty_cm=D(".5")))
        # Errors -1, 15, 0, 2. First block mean absolute loss 8, second 1.
        rows = [trial(14, 15, "a"), trial(15, 0, "a"), trial(40, 40, "b"), trial(2, 0, "b")]
        m = metrics(rows, "x")
        self.assertEqual((m["bias"], m["mae"], m["median_ae"]), (4, 4.5, 1.5))
        self.assertEqual((m["under_rate"], m["over_rate"]), (.25, .5))
        self.assertEqual(m["dry_false_snow"], 2)
        self.assertEqual(m["by_storm"]["a"]["sampled_accumulation_error"], 14)
        table = m["tables"]["15"]
        self.assertEqual([table[k] for k in ("hits", "misses", "false_alarms", "correct_negatives")],
                         [1, 1, 1, 1])
        self.assertEqual(table["uncertain"], 1)
        self.assertEqual(m["lower_upper"][0]["tables"]["15"]["misses"], 0)
        self.assertEqual(m["tables"]["40"]["hits"], 1)
        self.assertEqual(m["tables"]["0"]["misses"], 0)
        self.assertEqual(metrics(rows[:3], "x")["storm_mae"], 4)
        self.assertEqual(metrics([trial("14.999", 15, "a")], "x")["tables"]["15"]["misses"], 1)

    def test_json_roundtrip(self):
        with TemporaryDirectory() as scratch:
            path = Path(scratch)/"pilot.json"
            path.write_text(json.dumps(january()))
            self.assertEqual(render(pilot(**load(path))), render(pilot(**load(path))))
