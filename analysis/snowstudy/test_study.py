"""No network, system services, archives or observation data."""
import json
import unittest
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from .demo import LODGE, SUMMIT, event, example, historical
from .ledger import HOUR, qualify, stamp
from .match import candidates, select, validate, window
from .study import crossing, load, paired_delta, render, score, study


class Fixture(unittest.TestCase):
    def setUp(self):
        self.plan, self.book = example()
        self.task = self.plan["tasks"][0]
        self.f = self.plan["forecasts"][0]
        self.when = window(self.task["day"], "night", 24)
        self.cut, self.start, self.end = self.when
        self.book["events"] = self.book["events"][:2]
        self.clear, self.read = self.book["events"]

    def match(self):
        validate(self.plan)
        return select(self.plan, self.task, "IFS", *self.when)

    def observation(self):
        return qualify(self.book)[-1]


class Ledger(Fixture):
    def test_overnight_clear(self):
        self.assertTrue(self.observation()["usable"])
        self.clear["at"] = (self.start-HOUR*24).isoformat()
        self.clear["zone"] = "UTC"
        report = study(self.plan, self.book)
        self.assertIsNone(report["groups"][0]["cases"][0]["obs"])

    def test_other_board(self):
        self.clear["site"] = SUMMIT
        self.assertFalse(qualify(self.book)[0]["usable"])
        self.book["sites"][LODGE]["point"] = [49, -117, 500]
        with self.assertRaises(ValueError):
            study(self.plan, self.book)

    def test_second_clear(self):
        event(self.book, self.start+HOUR, "clear")
        self.assertEqual(self.observation()["start"], (self.start+HOUR).isoformat())
        event(self.book, self.start+HOUR, "clear")
        self.assertFalse(self.observation()["usable"])

    def test_uncertain_or_interrupted(self):
        for kind in ["unknown", "approximate", "missed", "obscured"]:
            self.clear["kind"] = kind
            self.assertFalse(self.observation()["usable"])
        self.clear["kind"] = "clear"
        self.read["continuous"] = False
        self.assertFalse(self.observation()["usable"])

    def test_quality(self):
        for flag in ("wind", "settling", "melt", "shift", "stale", "clock", "gap"):
            self.read["flags"] = [flag]
            self.assertIn(flag, self.observation()["reason"])
        self.read["flags"] = []
        self.read["instrument"] = "replaced"
        self.assertFalse(self.observation()["usable"])

    def test_zero_and_trace(self):
        self.read.update(kind="zero", low=None, high=None)
        self.assertFalse(crossing(self.observation(), 0))
        self.read.update(kind="missed")
        self.assertNotIn("low", self.observation())
        self.read.update(kind="trace", high=0.1)
        self.assertTrue(crossing(self.observation(), 0))
        self.assertFalse(crossing(self.observation(), 5))
        self.read.update(kind="depth", low=0, high=0)
        with self.assertRaises(ValueError):
            self.observation()

    def test_units_and_bounds(self):
        self.read.update(low=90, high=110, unit="mm")
        self.assertIsNone(crossing(self.observation(), 10))
        self.assertTrue(crossing(self.observation(), 5))
        self.assertFalse(crossing(self.observation(), 15))
        self.read.update(low=1, high=1, unit="in")
        self.assertEqual(self.observation()["low"], Decimal("2.54"))

    def test_unconfirmed_net(self):
        self.clear.update(kind="depth", low=2, high=3)
        self.read.update(low=6, high=9)
        self.assertEqual(self.observation()["net_only_cm"], [3, 7])
        self.assertFalse(self.observation()["usable"])

    def test_drop(self):
        event(self.book, self.start+HOUR, "depth", low=9, high=12)
        self.assertIn("drop", self.observation()["reason"])

    def test_supersession_as_of(self):
        correction = event(self.book, self.end, "depth", low=11, high=11,
                           supersedes=self.read["id"], recorded=(self.end+200*HOUR).isoformat())
        self.assertEqual(qualify(self.book)[1]["low"], 11)
        self.assertIn("superseded", self.observation()["reason"])
        old = qualify(self.book, self.end+2*HOUR)[-1]
        self.assertEqual(old["low"], Decimal("5.1"))
        # Later correction cannot tune a target already issued.
        result = study(self.plan, self.book)["groups"][0]["cases"]
        self.assertEqual(result[1]["shift"], 3)
        correction["supersedes"] = "absent"
        with self.assertRaises(ValueError):
            self.observation()

    def test_read_before_clear(self):
        event(self.book, self.end, "clear", after_read=self.read["id"])
        event(self.book, self.end+24*HOUR, "zero")
        self.assertEqual(sum(r["usable"] for r in qualify(self.book)), 2)

    def test_uncertain_zero(self):
        self.read.update(low=0, high=2)
        self.assertIsNone(crossing(self.observation(), 0))

    def test_partial_hour(self):
        self.clear["at"] = "2026-12-01T16:15-07:00"
        self.assertEqual(self.observation()["reason"], "partial hour")

    def test_unqualified(self):
        self.book["sites"][LODGE]["qualified"] = False
        self.assertFalse(self.observation()["usable"])


class Hours(Fixture):
    def test_calendar(self):
        for day, hours in [("2025-03-09", 23), ("2025-11-02", 25), ("2026-11-01", 24)]:
            _, a, b = window(day, "day", 36)
            self.assertEqual(b-a, hours*HOUR)
        self.assertEqual(window("2026-02-10", "night", 24)[2].hour, 17)
        self.assertEqual(window("2026-12-10", "night", 24)[2].hour, 16)
        self.assertEqual(stamp("2026-12-10T09:00-08:00", "Etc/GMT+8").hour, 17)
        with self.assertRaises(ValueError):
            stamp("2026-12-10T09:00-08:00", "America/Vancouver")
        with self.assertRaises(ValueError):
            stamp("2025-03-09T02:00-08:00", "America/Vancouver")

    def test_horizons(self):
        for h in (6, 12, 24, 36, 48, 72):
            c, a, e = window(self.task["day"], "night", h)
            self.assertEqual(e-a, HOUR*min(h, 17))
            self.assertEqual(e-c, HOUR*h)

    def test_exact_and_remainder(self):
        self.task.update(period="exact", **{"from":self.start.isoformat(), "to":self.end.isoformat()})
        self.plan["tasks"] = [self.task]
        def first():
            return study(self.plan, self.book)["groups"][0]["cases"][0]
        self.assertTrue(first()["obs"])
        self.task.update(period="night", lead=6)
        self.f.update(retrieved=(self.end-7*HOUR).isoformat(), ingested=(self.end-6*HOUR).isoformat())
        self.assertIsNone(first()["obs"])
        self.clear.update(at=(self.end-6*HOUR).isoformat(), zone="UTC",
                          recorded=(self.end-6*HOUR).isoformat())
        self.assertTrue(first()["obs"])
        self.assertEqual(first()["audit"]["IFS"]["complete"], 6)

    def test_gap_tail(self):
        self.f["hours"].pop(2)
        self.assertEqual(self.match()[0]["reason"], "interior gap")
        self.assertEqual(study(*example())["groups"][0]["coverage"]["HRDPS"]["missing tail"], 1)

    def test_capture_no_future_revision(self):
        copy = deepcopy(self.f)
        copy.update(id=100, retrieved=(self.cut+HOUR).isoformat(), ingested=(self.cut+HOUR).isoformat())
        self.plan["forecasts"].append(copy)
        self.assertEqual(self.match()[0]["id"], self.f["id"])
        copy.update(retrieved=self.f["retrieved"])
        self.assertEqual(self.match()[0]["reason"], "ingestion clock")
        copy.update(ingested=self.f["ingested"])
        copy["hours"][-1]["snow_cm"] = None
        self.assertIsNone(self.match()[1])

    def test_grid_and_version(self):
        self.f["cell"] = [49, -117, 2000]
        self.assertIsNone(self.match()[1])
        self.f["cell"] = self.plan["sites"][LODGE]["IFS"]["cell"]
        self.f["version"] = "changed"
        self.assertIsNone(self.match()[1])

    def test_run_separation(self):
        self.f.update(product="run", init=(self.cut-HOUR).isoformat(), retrieved=None, ingested=None)
        self.assertIsNone(self.match()[1])
        self.task.update(product="run", run=self.f["init"])
        self.assertEqual(self.match()[0]["availability"], "retrospective only")
        self.f.update(published=(self.cut+HOUR).isoformat(), evidence="simulated release")
        self.assertIsNone(self.match()[1])
        self.task["run"] = (self.cut+HOUR).isoformat()
        self.assertEqual(self.match()[0]["reason"], "future initialization")

    def test_retro_remainder(self):
        group = study(*historical())["groups"][0]
        case, = group["cases"]
        self.assertEqual(case["hours"], 5)
        self.assertEqual(case["obs"]["kind"], "zero")
        self.assertEqual(case["audit"]["IFS"]["opening_lead_h"], 10)
        self.assertNotIn("shadow", case["predictions"])

    def test_v1_missing_water(self):
        for row in self.f["hours"]:
            row.pop("solid_mm")
            row.pop("total_mm")
        case = study(self.plan, self.book)["groups"][0]["cases"][0]
        self.assertIn("IFS.raw", case["predictions"])
        self.assertNotIn("IFS.7:1", case["predictions"])
        self.assertEqual(case["audit"]["IFS"]["missing_fields"]["solid_mm"], 17)

    def test_duplicate_decision(self):
        self.plan["tasks"].append(self.task)
        with self.assertRaises(ValueError):
            study(self.plan, self.book)

    def test_stale_duplicate_hour(self):
        self.f["retrieved"] = (self.cut-7*HOUR).isoformat()
        self.assertIsNone(self.match()[1])
        self.f["hours"].append(self.f["hours"][-1])
        with self.assertRaises(ValueError):
            self.match()


class Experiments(Fixture):
    def test_phase(self):
        row = dict(snow_cm=1, total_mm=20, solid_mm=5, air_c=-15, wind_ms=0)
        values = candidates([row])
        self.assertEqual(values["raw"], 1)
        self.assertEqual(values["7:1"], Decimal("3.5"))
        self.assertEqual(values["cold"], 10)
        self.assertEqual(values["crocus"], 10)
        row["solid_mm"] = 0
        self.assertEqual(candidates([row])["15:1"], 0)
        row.pop("solid_mm")
        self.assertEqual(candidates([row]), {"raw":1})

    def test_provenance_and_mass(self):
        self.f["water_kind"] = "inverted raw"
        with self.assertRaises(ValueError):
            self.match()
        self.f["water_kind"] = "independent_solid"
        self.f["hours"][0]["solid_mm"] = 10
        with self.assertRaises(ValueError):
            self.match()

    def test_missing_atmosphere(self):
        row = dict(snow_cm=7, solid_mm=10)
        self.assertNotIn("cold", candidates([row]))
        self.assertNotIn("crocus", candidates([row]))
        row["air_c"] = 1
        self.assertNotIn("cold", candidates([row]))

    def test_equal_storm_weight_and_counts(self):
        def make(key, error):
            return dict(storm=key, obs=dict(kind="zero", low=0, high=0),
                        predictions={"a":error, "b":0})
        cases = [make("a", 0)]*5 + [make("b", 10)]
        s = score(cases, "a")
        self.assertEqual(s["storm_count"], 2)
        self.assertEqual(s["storm_mae"], 5)
        self.assertEqual(s["tables"]["10"]["false_alarms"], 1)
        self.assertIsNone(s["tables"]["15"]["far"])
        self.assertEqual(paired_delta(cases, "a", "b")["omit_one_range"], [0,10])

    def test_forward_failure(self):
        g = study(*example())["groups"][0]
        cases = g["cases"]
        self.assertNotIn("shadow", cases[0]["predictions"])
        self.assertEqual(cases[2]["shift"], 3)
        self.assertEqual(paired_delta(cases[2:4], "shadow", "mean")["delta_mae"], 3)
        self.assertEqual(g["scores"]["mean"]["tables"]["10"]["ambiguous"], 1)
        self.assertEqual(g["common"]["IFS.raw"]["exact"], 7)

    def test_same_storm_held_out(self):
        self.plan["tasks"][1]["storm"] = self.task["storm"]
        g = study(self.plan, self.book)["groups"][0]
        self.assertEqual(g["cases"][1]["training_storms"], 0)

    def test_scratch_restore(self):
        with TemporaryDirectory() as d:
            path = Path(d)/"ledger.json"
            path.write_text(json.dumps(self.book))
            other = Path(d)/"plan.json"
            other.write_text(json.dumps(self.plan))
            before = render(study(load(other), load(path)))
            saved = path.read_bytes()
            path.unlink()
            self.assertFalse(path.exists())
            path.write_bytes(saved)
            self.assertEqual(path.read_bytes(), saved)
            self.assertEqual(render(study(load(other), load(path))), before)
        self.assertFalse(Path(d).exists())
