"""Synthetic timelines only. No provider or service calls."""
from types import SimpleNamespace
import unittest

from .brief import run
from .demo import example, LODGE
from .evidence import classify
from .replay import (TARGET, MODELS, H, U, HU, History, LEVELS, amount, batch, bounds, compare,
                     date, decision, event, local, tier)
from .study import paired_delta, reconstruct

DAY, NIGHT, END = bounds(TARGET)
E = END*U


def capture(i, lead, rates, shift=0, delay=1, digest=None, air=-2):
    times = list(range(DAY-4*H+shift*H, END+H, H))
    snow = [rates.get((END-t)//H, 0) for t in times]
    point = dict(times=times, returned_point=[0, 1, 1630],
                 values=dict(snowfall=snow, temperature_2m=[air]*len(times), wind_speed_10m=[12]*len(times)))
    return SimpleNamespace(i=i, r=E-lead*HU, w=E-lead*HU+delay, points={"lodge": point}, digest=digest or i)


def line(*rows):
    return SimpleNamespace(rows=rows, order=lambda: None)


def demo():
    return dict(ifs=line(capture(1, 27, {18: 1, 3: 1.5}, air=.5),
                         capture(3, 22, {18: 1, 3: 1.5}, shift=3),
                         capture(5, 16, {3: 2}), capture(7, 11, {3: 6}), capture(9, 5, {3: 6}, digest=7)),
                hrdps=line(capture(2, 27, {3: 1.2}), capture(4, 22, {3: 1.2}),
                           capture(6, 16, {3: 1}), capture(8, 11, {3: 1}), capture(10, 5, {3: 1})))


class Replay(unittest.TestCase):
    def setUp(self):
        self.h = {m: History(s) for m, s in demo().items()}

    def row(self, lead):
        return decision(self.h, E, bounds(TARGET), E-lead*HU)

    def test_time(self):
        self.assertEqual(local(E), "2026-12-30T09:00:00-07:00")
        self.assertEqual(local(bounds(date(2027, 1, 1))[0]*U), "2026-12-31T09:00:00-07:00")
        self.assertEqual(bounds(date(2026, 2, 1))[2] % 86400, 17*H)

    def test_clocks(self):
        h = self.h["ifs"]
        t = E-22*HU
        self.assertEqual(h.choose(t-1)[0].i, 1)
        self.assertEqual(h.choose(t), (None, "late_or_clock"))
        self.assertEqual(h.choose(t+1)[0].i, 3)
        self.assertEqual(h.choose(E-30*HU)[1], "absent")
        self.assertEqual(History(line(capture(2, 27, {}))).choose(t+2*HU)[1], "stale")
        self.assertEqual(decision(self.h, t, bounds(TARGET), t+1)["ifs"]["status"], "beyond_snapshot")

    def test_synthetic_mismatch(self):
        report = event(self.h, E)
        self.assertEqual(len(report["decisions"]), 16)
        self.assertEqual(len(report["captures"]), 10)
        r = report["decisions"][3]
        self.assertEqual(r["at"][11:16], "08:05")
        self.assertEqual(r["ifs"]["day"]["cm"], 2.5)
        self.assertEqual(r["ifs"]["night"]["cm"], 1.5)
        self.assertEqual(r["pairs"]["day"]["agreement"], "moderate")
        self.assertEqual(r["ifs"]["day"]["wet_wind_kmh"], [12, 12])
        self.assertEqual(r["ifs"]["day"]["cumulative_cm"][-1], 2.5)
        self.assertEqual(r["ifs"]["day"]["depth_scale_only"]["10"], r["ifs"]["day"]["cm"]*10/7)
        self.assertIsNone(r["ifs"]["init"])
        self.assertEqual(report["scoring"], "unqualified")
        self.assertIn("No qualified observation", run(demo(), E))

    def test_partial_shift_reuse(self):
        at = E-17*HU+1
        row = decision(self.h, E, bounds(TARGET), at)["ifs"]
        self.assertEqual(row["elapsed"]["hours"], 7)
        self.assertEqual(row["remaining"]["hours"], 16)
        self.assertEqual(row["remaining"]["cm"], 1.5)
        self.assertEqual(row["remaining"]["revision"]["delta"], 0)
        self.assertNotIn("revision", row["day"])
        self.assertTrue(self.row(4)["ifs"]["reused"])
        self.assertEqual(self.row(3)["ifs"]["remaining"]["cm"], 0)
        self.assertEqual(self.row(3)["ifs"]["remaining"]["revision"]["delta"], 0)

    def test_gaps_and_tail_no_fallback(self):
        self.h["hrdps"] = History(line(capture(1, 27, {2: 10}), capture(2, 23, {0: None, 2: None})))
        row = self.row(21)["hrdps"]
        self.assertEqual(row["remaining"]["missing"], 2)
        self.assertIsNone(row["remaining"]["cm"])
        self.assertEqual(row["last_snow_end"], local(E-HU))
        self.assertEqual(self.row(21)["pairs"]["remaining"]["agreement"], "single")

    def test_levels(self):
        self.assertEqual([tier(i) for i in (0, .01, 5, 10, 15, 25, 40)], list(range(7)))
        r = self.row(9)
        self.assertEqual(r["ifs"]["remaining"]["revision"]["crossings"], (5,))
        self.assertEqual(r["pairs"]["remaining"]["agreement"], "split")
        a, b = [amount({H: (x, -4, 0)}, 0, H) for x in (14.99, 15)]
        self.assertEqual(compare(a, b)["agreement"], "split")

    def test_scarce_evidence(self):
        case = dict(storm="one", predictions={"mean": 1, "raw": 2}, obs=None)
        self.assertEqual(paired_delta([case], "mean", "raw")["storms"], 0)
        case["obs"] = dict(low=3, high=3)
        result = paired_delta([case]*16, "mean", "raw")
        self.assertEqual(result["status"], "single block")
        self.assertIsNone(result["omit_one_range"])

    def test_sensitivity_and_same_hours(self):
        rows = event(self.h, E)["decisions"]
        self.assertEqual(rows[3]["ifs"]["hypothetical_06"]["boundary_delta_cm"], 0)
        self.assertEqual(rows[6]["ifs"]["remaining"]["since_decision_cm"], 0)
        self.assertEqual(rows[6]["ifs"]["day"]["stage"], "retained_or_mixed")
        self.assertEqual(rows[3]["ifs"]["day"]["stage"], "first_comparable_full")

    def test_month(self):
        result = batch(self.h, E)
        self.assertEqual(result["after"]["ifs/12"]["levels"], [0, 1, 0, 0, 0, 0])
        self.assertEqual(result["updates"]["ifs/remaining/12"]["largest"]["delta"], 4)
        self.assertEqual(result["decisions"][1440]["ifs"]["median_difference"], 1)
        self.assertEqual(result["decisions"][720]["remaining"]["ifs"]["complete"], 1)


class Evidence(unittest.TestCase):
    def setUp(self):
        plan, self.book = example()
        self.case = reconstruct(plan, plan["tasks"][0])
        self.at = "2028-01-01T00:00Z"
        self.ctx = dict(kind="camera", site=LODGE, reset=self.case["start"], measured=self.case["end"],
                        available=self.at, read=self.book["events"][1]["id"])

    def labels(self, **kw):
        return classify({**self.ctx, **kw}, self.case, self.book, self.at)

    def test_reset(self):
        self.assertIn("qualified_exact", self.labels())
        self.assertEqual(self.labels(reset=None), ["camera_unknown_reset"])
        self.assertNotIn("qualified_exact", self.labels(missed=True))
        self.assertNotIn("qualified_exact", self.labels(disturbed=True))
        self.book["events"][0]["kind"] = "missed"
        self.assertNotIn("qualified_exact", self.labels())

    def test_official(self):
        self.assertEqual(self.labels(kind="official", measured=None, reported=self.at, elevation=1950),
                         ["different_elevation", "official_uncertain"])
        self.assertNotIn("qualified_exact", self.labels(kind="official", start=self.case["start"], elevation=1950))
        self.assertEqual(self.labels(available=None), ["unsupported"])


if __name__ == "__main__":
    print("SYNTHETIC ONLY")
    print(run(demo(), E))
