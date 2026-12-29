"""Synthetic station delay. Use the real parser, API freshness and clock gate."""
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from mountain_service import store
from mountain_service.api import weather
from mountain_service.sources import RESORT_WEATHER
from mountain_service.tests.test_whitewater import NOW, station_html


class StationClock(TestCase):
    def test_advancing_hourly_rows_can_stay_stale(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.sqlite"
            store.prepare(path)
            with store.connect(path, write=True) as db:
                source = RESORT_WEATHER
                key = source.key
                for step in (0, 9):
                    now = NOW + timedelta(hours=step, minutes=36)
                    checked = int(now.timestamp())
                    lodge = checked - 96 * 60
                    html = station_html(lodge, summit_lag=3600)
                    # Append older rows after the newest rows to exercise selection.
                    for table in station_html(lodge - 3600).split(b"</table>")[:2]:
                        head, row = table.rsplit(b"<tr>", 1)
                        label = head.split(b"<h2>")[-1].split(b"</h2>")[0]
                        before, after = html.split(label)
                        html = before + label + after.replace(b"</table>", b"<tr>"+row+b"</table>", 1)
                    snapshot = source.normalize(html, now)
                    store.save(db, source, checked, snapshot, None, 0, checked)
                    result = weather(db, {key}, checked)
                    readings = result["sources"][key]["data"]["stations"]
                    self.assertEqual([readings[k]["age_seconds"] for k in ("lodge", "summit")], [5760, 9360])
                    self.assertEqual(readings["lodge"]["status"], "fresh")
                    self.assertEqual(readings["summit"]["status"], "stale")
                    self.assertEqual(result["sources"][key]["status"], "fresh")
                    self.assertFalse(result["observed_freezing_elevation"]["whitewater_clock"]["confirmed"])
                    self.assertIsNone(result["measured_inversion"])
                    for offset, expected in [(1440, "fresh"), (1441, "stale")]:
                        later = weather(db, {key}, checked + offset)
                        self.assertEqual(later["sources"][key]["data"]["stations"]["lodge"]["status"], expected)
                        self.assertEqual(later["sources"][key]["data"]["stations"]["summit"]["status"], "stale")

    def test_december_hourly_rows_stale_even_on_successful_collection(self):
        now = NOW.replace(month=12, day=29, hour=15, minute=5)
        checked = int(now.timestamp())
        with TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.sqlite"
            store.prepare(path)
            with store.connect(path, write=True) as db:
                source = RESORT_WEATHER
                html = station_html(checked - 125*60, lodge=-3.2, summit=-4.2)
                store.save(db, source, checked, source.normalize(html, now), None, 0, checked)
                for minutes in (0, 14):
                    report = weather(db, {source.key}, checked + minutes*60)["sources"][source.key]
                    self.assertEqual(report["status"], "stale")
                    for site, age in (("lodge", 125), ("summit", 185)):
                        reading = report["data"]["stations"][site]
                        self.assertEqual(reading["age_seconds"], (age+minutes)*60)
                        self.assertEqual(reading["status"], "stale")
                        self.assertIsNotNone(reading["wind_kmh"])
