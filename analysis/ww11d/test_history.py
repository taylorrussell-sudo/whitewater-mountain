"""Artificial forecasts only. Use hand-computed counterexamples as well as the CLI fixture."""
from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace
import unittest

from ..snowstudy.replay import H, HU, U, MODELS, TARGET, History, bounds, local, tier
from .demo import fixture
from .history import CHECKS, change_stats, movement, one_day, previous, schedule, study
from .report import cm, render
from .weather import AIR, WIND, describe, hourly, paired, sample, temperature, wind

DAY, NIGHT, END = bounds(TARGET)


def line(*rows):
    captures = list(rows)
    return SimpleNamespace(rows=captures, order=lambda: captures.sort(key=lambda c: (c.r, c.i)))


def capture(i, at, rates, delay=0, digest=None):
    times = list(range(DAY+H, END+H, H))
    p = dict(times=times, returned_point=[1, 2, 3],
             values=dict(snowfall=[rates.get(t, 0) for t in times],
                         temperature_2m=[-8]*24, wind_speed_10m=[3.6]*24))
    return SimpleNamespace(i=i, r=at*U, w=at*U+delay, digest=digest or i,
                           points=dict(lodge=p, nelson=p))


def event(*captures):
    return one_day(TARGET, {m: History(line(*captures)) for m in MODELS}, END*U)


class Conditions(unittest.TestCase):
    def test_temperature_edges(self):
        self.assertEqual([temperature(x) for x in (-10.01, -10, -5, -1, .1, 1.01)], list(AIR))
        self.assertEqual((temperature(0), temperature(1), temperature(None)), ("near-", "near+", "unknown"))

    def test_wind_edges_and_kmh(self):
        self.assertEqual([wind(sample((1, 0, k))[2]) for k in (7.19, 7.2, 18, 36)], list(WIND))
        self.assertEqual(wind(None), "unknown")
        for row in ((1, 3, -3), (1, float("nan"), 3), (True, 0, 0)):
            with self.assertRaises(ValueError):
                sample(row)

    def test_density_and_no_water(self):
        w = describe([(1, (2, -5, 14.4)), (2, (1, -11, None))])
        self.assertEqual(w["crocus"]["rho"]["mean"], 131)
        self.assertEqual(w["crocus"]["ratio"]["median"], D(1000)/131)
        self.assertEqual(w["clm"]["rho"]["low"], D("63.6"))
        self.assertEqual(w["clm"]["rho"]["n"], 2)
        self.assertEqual(w["cm"], 3)
        self.assertFalse({"solid_mm", "crocus_cm", "phase"} & w.keys())

    def test_missing_dry_and_partial(self):
        w = describe([(1, (1, None, 0)), (1, (3, -8, None)), (1, (0, 30, 1)),
                      (2, None), (2, (None, 4, 0))])
        self.assertEqual((w["hours"], w["wet"], w["dates"], w["absent"], w["null"]), (3, 2, 1, 1, 1))
        self.assertEqual((w["missing_air"], w["missing_wind"], w["missing_joint"]), (1, 1, 2))
        self.assertEqual(w["bins"]["unknown"]["share"], D(".25"))
        self.assertEqual(w["air"]["mean"], -8)
        self.assertIsNone(w["crocus"]["ratio"]["mean"])

    def test_weighting(self):
        w = describe([(1, (1, -8, 0)), (1, (3, 0, 14.4))])
        self.assertEqual((w["air"]["mean"], w["weighted_air"], w["weighted_wind"]), (-4, -2, 3))
        self.assertEqual(w["bins"]["near-/breeze"]["share"], D(".75"))
        self.assertEqual(w["snow_dates"], 1)

    def test_extrapolation_and_plateaus(self):
        w = describe([(1, (1, t, u)) for t, u in [(-16, 0), (2, 108), (-17, 1), (3, 0), (0, 109)]])
        self.assertEqual((w["outside"], w["clipped"]), (3, 3))
        self.assertEqual((w["crocus"]["light"], w["crocus"]["dense"]), (1, 1))
        self.assertEqual(w["crocus"]["ratio"]["high"], 20)

    def test_matched_intensity_only(self):
        p = paired([(1, (1, -7, 0), (0, -4, 7)), (1, (3, 0, 4), None),
                    (2, (0, 1, 2), (0, 2, 7)), (2, (None, -8, 4), (2, -4, 8))])
        self.assertEqual(set(p), {"1+", "cold", "light"})
        self.assertEqual(p["cold"]["gap"]["mean"], 1)

    def test_all_dry(self):
        w = describe([(1, (0, -8, 0))])
        self.assertIsNone(w["bins"]["cold"]["share"])
        self.assertIsNone(w["weighted_wind"])


class Decisions(unittest.TestCase):
    def test_calendar_and_leads(self):
        self.assertEqual([k for k, *_ in schedule(TARGET)], list(CHECKS))
        self.assertEqual([(END-t)//H for k, t, _ in schedule(TARGET)],
                         [72, 48, 36, 24, 21, 17, 15, 13, 11, 9, 6, 4, 3, 2, 1])
        self.assertEqual(local(END*U), "2026-12-30T09:00:00-07:00")
        for d, n in ((date(2025, 11, 2), 25), (date(2026, 3, 8), 23), (TARGET, 24)):
            start, _, end = bounds(d)
            self.assertEqual(end-start, n*H)
            self.assertEqual(dict((k, t) for k, t, _ in schedule(d))["p09"], start)

    def test_latest_tie_ingestion_and_age(self):
        older = capture(1, NIGHT-H, {})
        delayed = capture(3, NIGHT, {}, 1)
        history = History(line(delayed, older, capture(2, NIGHT, {})))
        self.assertEqual(history.choose(NIGHT*U), (None, "late_or_clock"))
        self.assertIs(history.choose(NIGHT*U+1)[0], delayed)
        self.assertIs(history.choose(NIGHT*U+6*HU)[0], delayed)
        self.assertEqual(history.choose(NIGHT*U+6*HU+1)[1], "stale")
        delayed.w = delayed.r-1
        self.assertEqual(history.choose(NIGHT*U)[1], "late_or_clock")

    def test_no_future_or_elapsed_bins(self):
        rates = {NIGHT+H: 7, END: 1}
        rows = event(capture(1, NIGHT, rates), capture(2, NIGHT+2*H, rates), capture(3, END, {END: 50}))
        self.assertEqual(rows["p16"]["periods"]["night"]["ifs"]["cm"], 8)
        p = rows["p18"]["periods"]
        self.assertFalse({"night", "day"} & p.keys())
        self.assertEqual((p["left"]["ifs"]["cm"], p["left"]["ifs"]["change"]["delta"]), (1, 0))
        self.assertEqual(p["left"]["ifs"]["vintage"]["delta"], 0)
        self.assertIsNone(p["next24"]["ifs"]["cm"])

    def test_tails_no_fallback(self):
        rows = event(capture(1, NIGHT-H, {END: 15}), capture(2, NIGHT, {END: None}))
        a = rows["p16"]["periods"]["night"]["hrdps"]
        self.assertEqual((a["cm"], a["missing"], a["change"]), (None, 1, None))

    def test_missing_and_invalid_axes(self):
        c = capture(1, NIGHT, {})
        p = c.points["lodge"]
        p["times"].pop(-2)
        for values in p["values"].values():
            values.pop(-2)
        self.assertIsNone(event(c)["p16"]["periods"]["left"]["ifs"]["cm"])
        p["times"][1] = p["times"][0]
        with self.assertRaises(ValueError):
            hourly(c, "lodge")
        p["times"] = []
        with self.assertRaises(ValueError):
            hourly(c, "lodge")

    def test_repeated_and_changed_point(self):
        a, b = capture(1, NIGHT-H, {}), capture(2, NIGHT, {}, digest=1)
        self.assertEqual(History(line(a, b)).reused, {2})
        new = dict(cm=0, tier=0, half=None)
        delta = previous(a, b, (NIGHT, END), new)
        self.assertTrue(delta["same_payload"])
        self.assertFalse(delta["same_capture"])
        self.assertEqual(change_stats([delta])["new_abs"]["n"], 0)
        b.points["lodge"]["returned_point"][0] = 5
        self.assertIsNone(previous(a, b, (NIGHT, END), new))

    def test_direction_trace_thresholds_and_timing(self):
        def move(x, y):
            return movement(dict(cm=x, tier=tier(x), half=H if x else None),
                            dict(cm=y, tier=tier(y), half=4*H if y else None))
        changes = [move(0, D(".01")), move(D("4.999"), 15), move(40, 10), move(15, 15)]
        s = change_stats(changes)
        self.assertEqual(s["upward"], [1, 1, 1, 1, 0, 0])
        self.assertEqual(s["downward"], [0, 0, 0, 1, 1, 1])
        self.assertEqual((s["flat"], s["up"], s["down"], s["shifted"]), (1, 2, 1, 3))
        self.assertEqual((s["grew"], s["to10"], s["lost"]), (1, 1, 1))
        self.assertEqual(s["absolute"]["p90"], 30)
        self.assertEqual(s["signed"]["mean"], D("-19.989")/4)
        self.assertEqual((cm(D(".01")), cm(D("14.999"))), ("<1", "<15"))

    def test_snapshot_and_empty(self):
        empty = {m: line() for m in MODELS}
        s = study(empty, END*U)
        self.assertEqual(s["days"], 0)
        self.assertIsNone(s["case"])
        self.assertIn("unavailable", render(s, True))
        partial = {m: line(capture(1, NIGHT, {END: 1})) for m in MODELS}
        s = study(partial, NIGHT*U)
        self.assertEqual(s["case"]["p18"]["status"]["ifs"], "beyond_snapshot")
        self.assertEqual(s["days"], 0)
        with self.assertRaises(ValueError):
            study(partial, NIGHT*U-1)

    def test_case_and_earlier_analogues(self):
        def forecasts():
            earlier = capture(1, NIGHT-86400, {END: 2})
            earlier.points["lodge"]["times"] = [t-86400 for t in earlier.points["lodge"]["times"]]
            return line(earlier, capture(2, NIGHT, {END: 1}))
        s = study({m: forecasts() for m in MODELS}, END*U)
        self.assertEqual(s["analogues"]["prior"], 1)
        self.assertEqual(s["analogues"]["matches"], [date(2026, 12, 29)])
        self.assertEqual(s["analogues"]["small_cold_light"], 2)
        self.assertEqual(s["case"]["p16"]["periods"]["night"]["ifs"]["cm"], 1)

    def test_distinct_target_counts_and_determinism(self):
        data = fixture()
        s = study(*data)
        self.assertEqual(s["days"], 28)
        self.assertEqual(s["inventory"]["ifs"]["captures"], 224)
        self.assertLessEqual(s["weather"]["lodge"]["ifs"]["hours"], 28*24)
        self.assertEqual(s["groups"]["72h", "left"]["hrdps"]["cm"]["n"], 0)
        self.assertGreater(s["groups"]["p09", "day"]["gap"]["n"], 0)
        for detail in (True, False):
            text = render(s, detail)
            self.assertIn("SYNTHETIC", text)
            self.assertEqual(text, render(study(*data), detail))
            self.assertLess(len(text.encode("ascii")), 16384)

    def test_persistent_split_breaks_on_missing_check(self):
        series = {m: line(*(capture(i, at, {END: 15 if m == "ifs" else 14})
                            for i, at in enumerate((DAY, DAY+3*H, NIGHT), 1))) for m in MODELS}
        s = study(series, END*U)
        self.assertEqual(s["persistence"][15], dict(dates=1, eligible=1, lasting=1, first={"p09": 1}))
        series["ifs"].rows[1].points["lodge"]["values"]["snowfall"][-1] = None
        self.assertEqual(study(series, END*U)["persistence"][15]["lasting"], 0)

    def test_rolling_revision_drops_elapsed_and_includes_new_tail(self):
        old, new = capture(1, DAY, {DAY+H: 10}), capture(2, DAY+3*H, {})
        for c in (old, new):
            p = c.points["lodge"]
            for j in range(1, 4):
                p["times"].append(END+j*H)
                for field, column in p["values"].items():
                    column.append(int(field == "snowfall" and c is new))
        row = event(old, new)["p12"]["periods"]
        self.assertEqual(row["next24"]["ifs"]["change"]["delta"], 3)
        self.assertEqual(row["to_open"]["ifs"]["change"]["delta"], 0)

    def test_support_and_sampling_days(self):
        s = describe([(1, (1, -1, 3)), (1, (1, 0, None)), (2, (1, -6, 0)), (2, (1, -6, 18))])
        self.assertEqual(s["opportunities"], {"near-zero": 1, "cold-light": 1, "cold-windy": 1})
        plan = study(*fixture(6))["plan"]
        for m in MODELS:
            self.assertEqual(len({plan[m, "p16"][k]["n"] for k in ("36h", "p09", "p12")}), 1)

    def test_oversized_or_future_source(self):
        with self.assertRaises(ValueError):
            study({m: line(capture(1, END-126*86400, {})) for m in MODELS}, END*U)
        result = study(*fixture(2))
        result["inventory"]["ifs"]["captures"] = "0"*5000  # simulate expanded display widths
        self.assertIn("detail exceeds cap", render(result, True))
