"""Offline checks use only synthetic records and the published measurements."""
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest

import model
import redact


class Filter(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2027, 1, 15, tzinfo=timezone.utc)
        self.records = [
            dict(hostname='fixture-private', id=ch*64, tags=[redact.SYSTEM],
                 paths=['/sensitive/'+ch], time='2027-01-14T00:00:00Z',
                 summary=dict(backup_start='2027-01-14T00:00:00Z',
                              backup_end='2027-01-14T00:00:21Z', data_added_packed=123))
            for ch in 'ab']

    def test_path_fragmentation_and_no_disclosure(self):
        result = redact.history(self.records, ['a'*64], self.now)
        self.assertEqual(result['host_tags'], 1)
        self.assertEqual(result['all']['host_paths'], 2)
        self.assertEqual(result['all']['7']['packed_bytes'], 246)
        self.assertEqual(result['all']['7']['max_backup_s'], 21)
        self.assertTrue(result['protected_present'])
        for token in ('sensitive', 'fixture-private', 'a'*64, redact.SYSTEM, '2027'):
            self.assertNotIn(token, json.dumps(result))

    def test_tag_split_and_missing_checkpoint(self):
        self.records[1]['tags'].append('other-tag')
        self.records[1].pop('summary')
        result = redact.history(self.records, ['c'*64], self.now)
        self.assertFalse(result['protected_present'])
        self.assertEqual(result['host_tags'], 2)
        self.assertEqual(result['all']['30']['packed_samples'], 1)
        self.assertNotIn('other-tag', json.dumps(result))

    def test_incomplete_inputs(self):
        for invalid in ([], ['short'], ['a'*64]*2):
            with self.assertRaises(ValueError):
                redact.history(self.records, invalid, self.now)
        self.records[1]['id'] = self.records[0]['id']
        with self.assertRaises(ValueError):
            redact.history(self.records, now=self.now)
        with self.assertRaises(ValueError):
            redact.read(io.BytesIO(b' '*(16*1024**2+1)))

    def test_quota_no_inference(self):
        self.assertIsNone(redact.reduce_input('quota', {'total': 90, 'used': 10})['free'])
        self.assertEqual(redact.reduce_input('size', dict(count=3, bytes=30, private='secret')),
                         dict(objects=3, bytes=30))
        for n in (True, -1, 'private'):
            with self.assertRaises(ValueError):
                redact.reduce_input('quota', {'free': n})

    def test_failure_is_redacted(self):
        result = subprocess.run([sys.executable, '-IB', redact.__file__, 'history'],
                                input=b'[{"private":"secret"}]', capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout), dict(incomplete=True))
        self.assertEqual(result.stderr, b'')


class Evidence(unittest.TestCase):
    def test_ledger_and_guard(self):
        samples = list(model.rows())
        self.assertEqual(len(samples), 10)
        end = samples[-1]
        self.assertEqual((end['archive_reserve'], end['free_after']), (1688, 563))
        for row in samples:
            self.assertGreater(row['archive_reserve'], row['repo'])
            self.assertLessEqual(row['upload']/row['up_floor']+row['download']/row['down_floor'], 175)
            self.assertLessEqual((row['upload']+row['download'])/row['symmetric'], 175)

    def test_guest_outcomes(self):
        runs = json.loads(Path(__file__).with_name('guest.json').read_text())
        self.assertEqual([r['passed'] for r in runs], [False, True, False, True, True])
        for guest in runs:
            if guest['passed']:
                actions = {r['action']: r for r in guest['steps']}
                self.assertEqual(actions['init']['rows'], 434)
                self.assertEqual(actions['load']['committed'], 30)
                self.assertTrue(actions['final']['failure_held'])
                self.assertEqual(actions['finish']['continuation'], 465)
                self.assertLess(guest['stop_s'], 10)
        self.assertTrue(runs[-1]['final_harness'])
        self.assertEqual(runs[-1]['guest_queue'], 512)
        self.assertEqual(runs[-1]['clock'], 'wall')

    def test_no_transfer_window(self):
        with self.assertRaises(ValueError):
            model.rate_floor(1, 0)

    def test_workstation_continuation(self):
        lines = Path(__file__).with_name('x86.jsonl').read_text().splitlines()
        self.assertEqual(len(lines), 27)
        for i, base in enumerate((434, 1612, 4994)):
            run = list(map(json.loads, lines[i*9:(i+1)*9]))
            actions = {r['action']: r for r in run if 'action' in r}
            self.assertEqual(actions['init']['rows'], base)
            self.assertEqual(actions['load']['committed'], 30)
            self.assertLess(run[6]['stop_s'], 10)
            self.assertTrue(actions['final']['failure_held'])
            self.assertEqual(actions['finish']['continuation'], base+31)
