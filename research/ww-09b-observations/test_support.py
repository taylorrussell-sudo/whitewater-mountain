"""Offline WW-09B checks. No network, archives, real readings or scores."""
import unittest
from datetime import timedelta

from analysis.snowstudy.demo import LODGE, SUMMIT, event, example
from analysis.snowstudy.ledger import HOUR, qualify, stamp
from analysis.snowstudy.match import window
from analysis.snowstudy.study import truth


def target(date, period="night", lead=24):
    _, start, end = window(date, period, lead)
    return dict(site=LODGE, start=start.isoformat(), end=end.isoformat())


def practice():
    _, book = example()
    book["events"].clear()
    return book


class ObservationSupport(unittest.TestCase):
    dates = ("2026-12-09", "2026-12-30")

    def test_civil_support_and_december_run_indices(self):
        for day in self.dates:
            prev = int(day[-2:]) - 1
            origin = stamp(f"2026-12-{prev:02d}T00:00Z")
            for period, first in (("night", 24), ("day", 17)):
                cutoff, start, end = window(day, period, 24)
                self.assertEqual(cutoff, origin + 16*HOUR)
                self.assertEqual(start+HOUR, origin + first*HOUR)
                self.assertEqual(end, origin + 40*HOUR)
                self.assertEqual(end, stamp(day+"T09:00-07:00", "America/Vancouver"))
                self.assertIsNone(truth(qualify(practice()), target(day, period)))

    def test_fixed_logger_is_a_different_instant(self):
        for day in self.dates:
            fixed = stamp(day+"T09:00-08:00", "Etc/GMT+8")
            self.assertEqual(fixed, stamp(target(day)["end"])+HOUR)
            with self.assertRaises(ValueError):
                stamp(day+"T09:00-08:00", "America/Vancouver")

    def test_missing_or_half_hour_clear(self):
        for day in self.dates:
            _, start, end = window(day, "night", 24)
            for kind, reason in ((None, "no verified clear"), ("approximate", "approximate"),
                                 ("clear", "partial hour")):
                book = practice()
                if kind:
                    event(book, start-timedelta(minutes=30), kind)
                event(book, end, "zero")
                rows = qualify(book)
                self.assertIn(reason, rows[-1]["reason"])
                self.assertIsNone(truth(rows, target(day)))

    def test_extra_clear_changes_support_and_missed_check_breaks_it(self):
        for day in self.dates:
            _, start, end = window(day, "night", 24)
            for kind in ("clear", "missed", "unknown"):
                book = practice()
                event(book, start, "clear")
                event(book, end-12*HOUR, kind)
                event(book, end, "zero")
                rows = qualify(book)
                self.assertIsNone(truth(rows, target(day)))
                self.assertEqual(bool(truth(rows, target(day, lead=12))), kind == "clear")

    def test_known_long_interval_and_other_board(self):
        for day in self.dates:
            _, start, end = window(day, "night", 24)
            for site, anchor in ((LODGE, start-24*HOUR), (SUMMIT, start)):
                book = practice()
                event(book, anchor, "clear", site)
                event(book, end, "zero", site)
                rows = qualify(book)
                self.assertTrue(rows[-1]["usable"])
                self.assertEqual(rows[-1]["start"], anchor.isoformat())
                for period in ("night", "day"):
                    self.assertIsNone(truth(rows, target(day, period)))

    def test_same_site_exact_control_and_disqualifiers(self):
        for day in self.dates:
            _, start, end = window(day, "night", 24)
            book = practice()
            event(book, start, "clear")
            read = event(book, end, "zero")
            self.assertIsNotNone(truth(qualify(book), target(day)))
            for changes in (dict(flags=["settling"]), dict(continuous=False),
                            dict(instrument="changed"), dict(at=(end-HOUR).isoformat(),
                                                             zone="UTC")):
                book["events"][-1] = {**read, **changes}
                self.assertIsNone(truth(qualify(book), target(day)))
            book["events"][-1] = read
            book["sites"][LODGE]["qualified"] = False
            self.assertIsNone(truth(qualify(book), target(day)))


if __name__ == "__main__":
    unittest.main()
