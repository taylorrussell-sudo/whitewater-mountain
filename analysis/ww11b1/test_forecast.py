from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal
import unittest

from ..snowstudy.ledger import HOUR, PACIFIC
from ..snowstudy.test_replay import TARGET, E, demo
from .demo import FIRST, SITE, fixture
from .forecast import contrast, detached_v1, forecast, opening, project_hours, support


class Vintage(unittest.TestCase):
    def setUp(self):
        self.plan, _, targets, _ = fixture(["high winds"])
        self.target = targets[0]
        self.at = self.target["at"]
        self.f = self.plan["forecasts"][0]

    def selected(self):
        return forecast(self.plan, SITE, self.target)["IFS"]

    def extra(self, offset):
        at = (self.at+offset).isoformat()
        new = dict(deepcopy(self.f), id=3, retrieved=at, ingested=at)
        self.plan["forecasts"].append(new)
        return new

    def test_projection(self):
        values = dict(snowfall=[7], wind_speed_10m=[36])
        units = dict(snowfall="cm", wind_speed_10m="km/h")
        intervals = dict(snowfall=[-3600, 0], wind_speed_10m=[0, 0])
        row = project_hours([3600], values, units, intervals)[0]
        self.assertEqual(row["wind_ms"], 10)
        self.assertNotIn("solid_mm", row)
        with self.assertRaises(ValueError):
            project_hours([3600], values, dict(units, wind_speed_10m="m/s"), intervals)
        with self.assertRaises(ValueError):
            project_hours([3600], values, units, dict(intervals, snowfall=[0, 3600]))
        with self.assertRaises(ValueError):
            project_hours([3600], dict(values, showers=[2]), units, intervals)

    def test_opening(self):
        self.assertEqual(self.at.astimezone(PACIFIC).hour, 9)
        self.assertEqual(self.at.hour, 16)
        evening = opening(FIRST, "night", "16")
        self.assertEqual(evening["at"], evening["start"])
        self.assertEqual(evening["end"]-evening["start"], 17*HOUR)
        self.assertEqual(opening(FIRST, "day", "16")["stage"], "remaining")
        for lead in (6, 12, 36, 48, 72):
            t = opening(FIRST, decision=lead)
            self.assertEqual(t["end"]-t["at"], lead*HOUR)
            self.assertEqual(t["end"]-t["start"], min(lead, 17)*HOUR)

    def test_timezone_transitions(self):
        for day, h in ((date(2025, 11, 2), 25), (date(2026, 3, 8), 23),
                       (date(2026, 11, 1), 24)):
            target = opening(day, "day")
            self.assertEqual(target["at"], target["start"])
            self.assertEqual(target["end"]-target["start"], h*HOUR)

    def test_remainder(self):
        end = self.target["end"]
        for us, n in ((0, 2), (1, 1)):
            t = support(end-2*HOUR+timedelta(microseconds=us), self.at, end)
            self.assertEqual(t["start"], end-n*HOUR)
        for offset in (0, 1):
            with self.assertRaises(ValueError):
                support(end-timedelta(seconds=offset), self.at, end)
        with self.assertRaises(ValueError):
            support(self.at, self.at+timedelta(minutes=30), end)

    def test_interval_edges(self):
        start, end = self.target["start"], self.target["end"]
        rows = self.f["hours"]
        rows.insert(0, dict(end=start.isoformat(), snow_cm=80))
        rows[-1]["snow_cm"] = 1
        rows.append(dict(end=(end+HOUR).isoformat(), snow_cm=80))
        result = self.selected()
        self.assertEqual(result["snow_cm"], Decimal("9.4"))
        self.assertEqual(result["timing"]["hours"], 17)
        self.assertEqual(result["timing"]["half"], int((start+2*HOUR).timestamp()))

    def test_tie_revision(self):
        self.extra(-HOUR)["hours"][1]["snow_cm"] = 9
        r = self.selected()
        self.assertEqual(r["audit"]["id"], 3)
        self.assertEqual(r["previous"]["delta_cm"], Decimal(".6"))

    def test_no_future_or_backfill(self):
        late = self.extra(timedelta(microseconds=1))
        self.assertEqual(self.selected()["audit"]["id"], 1)
        late["retrieved"] = self.at.isoformat()
        self.assertEqual(self.selected()["status"], "ingestion clock")
        late["ingested"] = late["retrieved"]
        late["hours"].pop()
        result = self.selected()
        self.assertIsNone(result["snow_cm"])
        self.assertIsNone(result["crocus_cm"])
        self.assertTrue(result["hours"][-1]["absent"])
        self.assertEqual(result["timing"]["partial_only_cm"], Decimal("8.4"))

    def test_hole_and_null_masks(self):
        self.f["hours"].pop(5)
        self.f["hours"][6]["snow_cm"] = None
        result = self.selected()
        self.assertEqual(result["missing"]["snow_cm"], 2)
        self.assertEqual(result["missing"]["solid_mm"], 1)

    def test_age_and_snapshot(self):
        self.f["retrieved"] = (self.at-6*HOUR).isoformat()
        self.assertEqual(self.selected()["status"], "ok")
        self.f["retrieved"] = (self.at-6*HOUR-timedelta(microseconds=1)).isoformat()
        self.assertEqual(self.selected()["status"], "stale")
        self.plan["forecasts"] = []
        self.plan["through"] = (self.at-HOUR).isoformat()
        self.assertEqual(self.selected()["status"], "beyond snapshot")

    def test_drift(self):
        self.extra(-HOUR)["cell"][0] += 0.01
        self.assertIn("drift", self.selected()["status"])

    def test_contract(self):
        for change in (dict(water_kind="from_depth"), dict(water_source="snowfall"),
                       dict(product="run"), dict(retrieved="2027-01-01T00:00:00"),
                       dict(published=(self.at+HOUR).isoformat(), evidence="test")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.plan["forecasts"][0] = dict(self.f, **change)
                self.selected()

    def test_bad_bins(self):
        rows = self.f["hours"]
        for change in (dict(end=rows[1]["end"]), dict(total_mm=0, solid_mm=1),
                       dict(wind_kmh=10), dict(end="2027-01-02T03:30:00Z")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                rows[0] = dict(end=(self.target["start"]+HOUR).isoformat())
                rows[0].update(change)
                self.selected()

    def test_contrasts(self):
        with self.assertRaises(ValueError):
            contrast(self.selected(), self.selected())
        self.f["init"] = (self.at-3*HOUR).isoformat()
        a = self.selected()
        b = deepcopy(a)
        b["audit"]["point"][2] += 300
        self.assertEqual(contrast(a, b)["kind"], "height")
        b["audit"]["cell"][1] -= .01
        self.assertEqual(contrast(a, b)["kind"], "combined")
        b["audit"]["point"] = [49.1, -117, 1600]
        self.assertEqual(contrast(a, b)["kind"], "geography")
        b["audit"]["model"] = "HRDPS"
        with self.assertRaises(ValueError):
            contrast(a, b)

    def test_detached_v1(self):
        r = detached_v1(demo(), E, TARGET)
        self.assertEqual(r["ifs"]["thermal"], "marginal")
        self.assertEqual(r["hrdps"]["thermal"], "cold")
        self.assertNotIn("solid_mm", r["ifs"])
        self.assertNotIn("depth_scale_only", r["ifs"])
        self.assertEqual(r["agreement"]["gap"], Decimal(".3"))
        self.assertEqual(detached_v1(demo(), E, TARGET, "16")["ifs"]["revision"]["delta"], 0)
        self.assertEqual(detached_v1(demo(), E, TARGET, 6)["ifs"]["hours"], 6)
