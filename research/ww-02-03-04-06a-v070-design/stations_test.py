"""Synthetic station tables through unchanged v0.6.0 parser, store, API and pairing."""
from datetime import datetime, timezone
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from mountain_service import api,store,whitewater as ww
from mountain_service.tests.test_whitewater import station_html
from mountain_service.sources import RESORT_WEATHER as resort,NELSON_CS as valley
from poc.synthetic import valley_fixture

def at(t):
    return datetime.fromtimestamp(t,timezone.utc)

def replay(lag_min,elapsed=0,nelson_offset=None,step=0):
    lodge=int(datetime.fromisoformat("2027-01-19T19:00:00-07:00").timestamp())+step*3600
    fetch=lodge+lag_min*60
    v=valley_fixture()
    valid=fetch-240 if nelson_offset is None else lodge+nelson_offset
    v["features"][0]["properties"]["obs_date_tm"]=at(valid).isoformat()
    with tempfile.TemporaryDirectory() as scratch:
        path=Path(scratch)/"test.sqlite"
        store.prepare(path)
        with store.connect(path,write=True) as db:
            for src,body in [(resort,station_html(lodge)),(valley,v)]:
                store.save(db,src,fetch,src.normalize(body,at(fetch)),None,0,fetch+3600)
            result=api.weather(db,{resort.key,valley.key},fetch+elapsed)
    source=result["sources"][resort.key]
    stations=source["data"]["stations"]
    assert "whitewater_clock_unconfirmed" in result["observed_freezing_elevation"]["reason_codes"]
    return ([stations[k]["age_seconds"]/60 for k in ("lodge","summit")],
            [stations[k]["status"] for k in ("lodge","summit")],source["status"],bool(result["measured_inversion"]))

class Stations(unittest.TestCase):
    def test_progression(self):
        for delay,h in [(94,0),(95,8)]:
            self.assertEqual(replay(delay,step=h),([delay,delay+60],["fresh","stale"],"fresh",False))
            self.assertEqual(replay(delay,1800,step=h),([delay+30,delay+90],["stale","stale"],"stale",False))
    def test_limit_and_pair(self):
        self.assertTrue(replay(95,25*60,1800)[3])
        self.assertFalse(replay(95,25*60,1801)[3])
        self.assertFalse(replay(95,25*60+1,0)[3])
        self.assertTrue(replay(95,0,0)[3]) # Summit stale, surface clock gate off
    def test_poll_phase(self):
        # A page lag of one or two labels plus poll minute. Evaluate all 24 hourly polls.
        for station,initial,expected in [('lodge',95,25*60+1),('summit',155,0)]:
            count=0
            for second in range(24*3600):
                latest_fetch=(second//3600)*3600
                label=latest_fetch-initial*60
                count+=api.freshness(second-label,resort.fresh_for)=='fresh'
            self.assertEqual(count,24*expected,station)
    def test_timestamp_policy(self):
        for stamp,utc in [('2025-01-01 09:00',17),('2026-12-01 09:00',16),('2027-07-01 09:00',16)]:
            self.assertEqual(ww.resort_time(datetime.fromisoformat(stamp)).hour,utc)
        now=datetime.fromisoformat('2027-01-01T01:00-07:00')
        self.assertEqual(ww.observation_time('Dec 31 23:00',now).year,2027) # UTC
        self.assertEqual(ww.observation_time('Dec 31 23:00',now).astimezone(ww.PERMANENT_PACIFIC).year,2026)
        self.assertIsNone(ww.observation_time('Jan 01 02:00',now))
        self.assertIsNone(ww.observation_time('Dec 29 00:00',now))
    def test_legacy_fold_and_gap(self):
        def convert(label):return ww.resort_time(datetime.fromisoformat(label))
        self.assertEqual(convert("2025-11-02 01:30").hour,8)
        self.assertEqual(convert("2025-03-09 02:30"),convert("2025-03-09 03:30"))
    def test_selection(self):
        now=datetime.fromisoformat('2027-02-03T09:30-07:00')
        def row(h,temp=-2,wind=4):
            return f'<tr><td>Feb 03 {h}:00</td><td>{temp}</td><td>{wind}</td><td>—</td></tr>'
        def parse(*rows):
            html='<table><tr>'+''.join(f'<th>{c}</th>' for c in ww.WEATHER_HEADERS)+'</tr>'+''.join(rows)+'</table>'
            return ww.latest_observation(ww.MeasurementsHTML(html).root,now)
        for rows in [(row(10),row(7),row(9),row(8)),(row(9),row(8),row(10))]:
            self.assertEqual(parse(*rows)["source_time_label"],'Feb 03 9:00')
        self.assertIsNone(parse(row(8),row(9,'—'))['temperature_c'])
        self.assertEqual(parse(row(9,'—','—'),row(8))['source_time_label'],'Feb 03 8:00')
        with self.assertRaises(ValueError):parse(row(8),row(8))
if __name__=="__main__":unittest.main(verbosity=2)
