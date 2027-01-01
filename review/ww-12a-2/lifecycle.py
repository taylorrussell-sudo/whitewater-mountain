"""WW-12A.2 regression. One real in-memory feed, synthetic clock and fetch."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from threading import Barrier, Event, Lock
from unittest.mock import patch
import json
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from mountain_service import backcountry as bc
from mountain_service.tests.test_backcountry import bulletin_fixture
from mountain_service.collect import FetchError
from mountain_service.store import iso

H = 3600
START = datetime.fromisoformat('2027-01-16T16:00:00-07:00').timestamp()


def edition(issue=START-H, version=1, life=24*H, text='Synthetic snow.'):
    item = bulletin_fixture(issue+H, version=version)
    item['report'].update(title='Ymir area', validUntil=iso(issue+life))
    item['report']['summaries'][1]['content'] = text
    return item


class Lab:
    """Exercise actual single flight and parser. No real sleeps, sockets or timer threads."""
    def __init__(self, enabled=True):
        self.now = START
        self.starts = []
        self.sherpa_starts = 0
        self.local = 0
        self.outcome = edition()
        self.arrived = Event()
        self.release = Event()
        self.done = Event()
        self.count_lock = Lock()
        self.enabled = enabled
        self.restart()

    def restart(self):
        self.service = bc.Backcountry(lambda:self.now, bulletins=self.enabled, automatic=True, fetch=self.stub)
        # Observe the end of a real refresh thread. Only expiry timers are stubbed.
        self.feed = self.service.bulletin
        check = self.feed._check
        def observed(start):
            try:
                check(start)
            finally:
                self.done.set()
        self.feed._check = observed

    def stub(self, url, types, limit):
        if url != bc.POINT_URL:
            self.sherpa_starts += 1
        assert url == bc.POINT_URL and limit == 100_000
        self.starts.append(self.now)
        self.arrived.set()
        assert self.release.wait(10), 'driver did not complete the synthetic response'
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return json.dumps(self.outcome).encode(), None

    def read(self):
        with self.count_lock:
            self.local += 1
        reply = self.service.status('bulletin')
        assert not reply['checking'] or reply['next_check_at'] is None
        return reply

    def finish(self, delay=0):
        assert self.arrived.wait(3)
        self.now += delay
        self.release.set()
        assert self.done.wait(3)
        for signal in (self.release,self.done,self.arrived):
            signal.clear()

    def burst(self, n=3):
        gate = Barrier(n)
        def simultaneous(_):
            gate.wait(timeout=5)
            return self.read()
        with ThreadPoolExecutor(n) as pool:
            return list(pool.map(simultaneous, range(n)))

    def result(self):
        assert self.sherpa_starts == 0
        return dict(local_reads=self.local, provider_starts_s=[round(t-START,3) for t in self.starts],
                    sherpa_starts=self.sherpa_starts)


def next_read(reply):
    """Schedule a settled visible client. Tests drive the bounded checking loop separately."""
    if not reply['next_check_at']:
        return None
    due = bc.instant(reply['next_check_at']).timestamp()
    if reply['data']:
        expiry = bc.instant(reply['data']['valid_until']).timestamp()
        if due <= expiry <= due+30:
            return expiry
    return due


def run():
    results = {}
    lab = Lab()
    assert all(r['status']=='checking' for r in lab.burst(12))
    lab.finish(0.6)
    assert all(r['data']['version']==1 for r in lab.burst())
    for _ in range(100):
        assert lab.read()['status']=='available'
    assert len(lab.starts)==1
    results['cold_12_then_3_then_100_opens'] = lab.result()
    lab.now += 10*H  # no client was visible
    assert all(r['status']=='checking' and not r['data'] for r in lab.burst())
    lab.finish()
    assert all(r['data'] for r in lab.burst())
    assert len(lab.starts)==2
    results['same_process_after_10h_hidden_and_reconnect'] = lab.result()
    lab.restart()
    assert all(r['status']=='checking' for r in lab.burst())
    lab.finish()
    assert len(lab.starts)==3
    results['same_sequence_plus_process_restart'] = lab.result()

    for size in (1,3):
        lab = Lab()
        for i in range(12):
            if i:
                lab.now = next_read(reply)
            # Synthetic new edition at hour 12, without a separate publication check.
            lab.outcome = edition(START + (12 if i>=6 else -12)*H)
            assert all(x['checking'] for x in lab.burst(size))
            lab.finish(0.45)
            lab.now += 0.25
            for reply in lab.burst(size):
                assert reply['data'] and not reply['checking']
        assert lab.starts==[START+2*i*H for i in range(12)]
        assert next_read(reply)==START+24*H
        results[f'visible_24h_{size}_clients'] = lab.result()

    lab = Lab()
    lab.outcome = edition(START-22*H+20)
    lab.read()
    lab.finish()
    scheduled = next_read(lab.read())
    assert scheduled==START+2*H+20
    lab.now = scheduled
    lab.outcome = edition(scheduled)
    assert all(r['data'] is None for r in lab.burst())
    lab.finish(1)
    assert lab.read()['data']['issued_at']==iso(scheduled)
    results['publication_in_30s_grace'] = lab.result()

    lab = Lab()
    rollover = START+2*H+300
    lab.outcome = edition(rollover-24*H)
    lab.read()
    lab.finish()
    assert next_read(lab.read()) == rollover
    lab.now += 2*H
    assert all(r['data'] and not r['checking'] for r in lab.burst(12))
    lab.now += 30
    assert all(r['status']=='expired' and not r['data'] for r in lab.burst())
    lab.now = rollover
    lab.outcome = edition(rollover)
    assert all(r['checking'] for r in lab.burst(12))
    lab.finish()
    assert lab.read()['data']['issued_at']==iso(rollover)
    assert lab.starts==[START,rollover]
    results['known_rollover'] = dict(**lab.result(), unavailable_minutes=4.5)

    lab = Lab()
    lab.outcome = edition(START-23*H-55*60)
    lab.read()
    lab.finish()
    due = next_read(lab.read())
    lab.now += 300
    lab.outcome = edition(lab.now)
    assert all(r['status']=='expired' and not r['data'] for r in lab.burst())
    assert len(lab.starts)==1 and due==START+2*H
    lab.now = due
    lab.read()
    lab.finish()
    assert lab.read()['data']['issued_at']==iso(START+300)
    results['five_minutes_before_expiry'] = dict(**lab.result(), unavailable_minutes=115)

    lab = Lab()
    for i, (product, status) in enumerate([
            (edition(), 'available'), (edition(version=2,text='Correction.'),'available'),
            (edition(version=1),'superseded'), (edition(START-3*H,9),'superseded'),
            (edition(START+7*H,1),'available'), (edition(START+11*H),'unavailable'),
            (edition(START-2*H,1,60),'superseded')]):
        lab.now=START+i*2*H
        lab.outcome=product
        lab.burst()
        lab.finish()
        r = lab.read()
        assert r['status']==status and bool(r['data'])==(status=='available')
        if i==0:
            lab.now += 1
            lab.outcome = edition(version=2,text='Correction.')
            assert lab.read()['data']['version']==1  # not discoverable yet
        if i==1:
            assert r['data']['weather']=='Correction.' and r['data']['version']==2
    results['corrected_then_regressed_then_new_issue'] = lab.result()

    for case, outcome, status, wait in [
            ('timeout', FetchError('timeout'),'unavailable',2*H),
            ('429',FetchError('http_429','provider_wait','10800'),'unavailable',3*H),
            ('503',FetchError('http_503','provider_wait','60'),'unavailable',2*H),
            ('401',FetchError('http_401','stop'),'blocked',None),
            ('403',FetchError('http_403','stop'),'blocked',None),
            ('bad_shape',{'type':'wrong'},'malformed',2*H),
            ('expired_response',edition(START+H,life=60),'expired',2*H),
            ('missing',None,'unavailable',2*H)]:
        lab=Lab()
        lab.read()
        lab.finish()
        lab.now+=2*H
        lab.outcome=outcome
        pending=lab.burst()
        assert all(r['checking'] and r['data'] for r in pending)
        lab.finish()
        failed=lab.read()
        assert failed['status']==status and not failed['data'], (case,failed['status'])
        assert next_read(failed)==(lab.now+wait if wait else None)
        lab.now += wait-1 if wait else 24*H
        assert all(not r['data'] for r in lab.burst()) and len(lab.starts)==2
        if wait:
            lab.now += 1
            lab.outcome=edition(lab.now)
            lab.burst()
            lab.finish()
            assert lab.read()['data'] and len(lab.starts)==3
        results[case]=lab.result()
    lab = Lab()
    lab.read()
    lab.finish()
    lab.now += 2*H
    lab.outcome = dict(edition(version=3), url='https://avalanche.ca/forecasts/changed')
    lab.read()
    lab.finish()
    assert lab.read()['status']=='superseded'
    results['same_issue_conflict']=lab.result()
    lab=Lab(False)
    assert not lab.service.automatic and not bc.Backcountry(lambda:START, bulletins=True).automatic
    assert all(r['status']=='disabled' for r in lab.burst()) and not lab.starts
    results['disabled']=lab.result()
    return results


if __name__=='__main__':
    with patch.object(bc,'Timer'):
        evidence=run()
    print(json.dumps(evidence,indent=2))
    (HERE/'counts.json').write_text(json.dumps(evidence, indent=2)+'\n')
