import json
import contextlib
import io
import os
from unittest.mock import patch
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'tools'))
import perf_baseline as p
import busy_rooms
import emulator_test


class PerfBaselineTests(unittest.TestCase):
    def setUp(self):
        self.key = 'busy/test@F1@3:0:20@normal'
        self.row = dict(samples=480, frames=480, p50=15000, p95=17000,
                        p99=18000, max=19000, headroom_min=10780,
                        headroom_p01=11780, lag=0)
        self.base = dict(frames=500, rooms={self.key: self.row.copy()})

    def test_cli_rejects_missing_reason_disabled_updates_and_empty_sets(self):
        cases = [
            (['--update-baseline'], {}),
            (['--update-baseline', '--why', 'deliberate'], {'PERF_WATCH': '0'}),
            (['--sets', 'not-a-real-set', '--pack', 'nonexistent'], {}),
        ]
        for args, env in cases:
            with self.subTest(args=args), patch.dict(os.environ, env), patch.object(sys, 'argv', ['busy_rooms.py', *args]), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    busy_rooms.main()
                self.assertEqual(caught.exception.code, 2)

    def test_nearest_rank(self):
        self.assertEqual(p.percentile(list(range(1, 101)), .99), 99)
        self.assertEqual(p.percentile([7], .5), 7)
        with self.assertRaises(ValueError):
            p.percentile([], .99)

    def test_detects_before_lag(self):
        row = {**self.row, 'p99': 19500, 'max': 20500}
        failures = p.compare({self.key: row}, self.base, ['busy/test'], 500)
        self.assertEqual(len(failures), 2)
        self.assertIn('lag=0', failures[0])

    def test_threshold_boundary(self):
        row = {**self.row, 'p99': 18900, 'max': 19950}
        self.assertEqual(p.compare({self.key: row}, self.base, ['busy/test'], 500), [])

    def test_absolute_floor(self):
        self.base['rooms'][self.key]['p99'] = 1000
        row = {**self.row, 'p99': 1500}
        self.assertEqual(p.compare({self.key: row}, self.base, ['busy/test'], 500), [])
        row['p99'] += 1
        self.assertIn('p99', p.compare({self.key: row}, self.base, ['busy/test'], 500)[0])

    def test_missing_and_coverage(self):
        self.assertTrue(p.compare({}, self.base, ['busy/test'], 500))
        row = {**self.row, 'samples': 0, 'lag': 1}
        self.assertEqual(len(p.compare({self.key: row}, self.base, ['busy/test'], 500)), 2)
        self.assertTrue(p.compare({self.key+'new': self.row}, self.base, [], 500))
        self.assertTrue(p.compare({self.key: self.row}, self.base, [], 600))

    def test_update_requires_reason_and_preserves_threshold(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'baseline.json'
            with self.assertRaises(ValueError):
                p.update(path, {}, ' ', 500, 'abc')
            p.update(path, {self.key: self.row}, 'first baseline', 500, 'abc')
            data = json.loads(path.read_text())
            data['rooms'][self.key]['threshold'] = {'cycles': 700, 'fraction': .03}
            path.write_text(json.dumps(data))
            p.update(path, {self.key: {**self.row, 'max': 19010}}, 'deliberate', 500, 'def')
            data = json.loads(path.read_text())
            self.assertEqual(data['rooms'][self.key]['threshold']['cycles'], 700)
            self.assertEqual(data['rooms'][self.key]['why'], 'deliberate')
            with self.assertRaises(ValueError):
                p.update(path, {}, 'window change', 600, 'def')

    def test_exception_entries_have_narrow_worlds_and_evidence(self):
        path = Path(__file__).resolve().parents[2]/'tools/perf_exceptions.json'
        data = json.loads(path.read_text())
        seen = set()
        for entry in data['intentional']:
            self.assertTrue(entry['worlds'])
            self.assertTrue(entry['reason'].strip())
            self.assertIn('$', entry['reason'])
            self.assertIsInstance(entry['code'], int)
            for world in entry['worlds']:
                key = world, entry['code']
                self.assertNotIn(key, seen)
                seen.add(key)
        self.assertNotIn((0, 5), seen)  # ordinary overworld Bit is not a hidden jar

    def test_policy_serialization(self):
        rules = [dict(worlds=[0], code=15, reason='generator $D78F'),
                 dict(worlds=[4], code=34, region=1, visible_timer={'min': 224, 'max': 239}, reason='Carock $AEB2')]
        lua = emulator_test.perf_exception_lua(rules)
        self.assertIn('["0:15"]=true', lua)
        self.assertIn('["4:34"]={timerMin=224,timerMax=239,region=1,minHp=0}', lua)
        lua = emulator_test.perf_exception_lua([dict(worlds=[0], code=6, region=2, reason='Moa without Cross')])
        self.assertIn('["0:6"]={timerMin=1,timerMax=0,region=2,minHp=0}', lua)
        with self.assertRaises(ValueError):
            emulator_test.perf_exception_lua([dict(worlds=[0], code=1)])
        rules[1]['visible_timer']['max'] = 300
        with self.assertRaises(ValueError):
            emulator_test.perf_exception_lua(rules)

    def test_csv_summary(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'frames.csv'
            path.write_text('state,room,age,nmi,lag\nbusy/test,3:0:20,22,1000,0\nbusy/test,3:0:20,23,2000,0\nbusy/test,3:0:20,24,0,1\n')
            row = p.summarize(path, 'normal', {'busy/test': 1})[self.key]
            self.assertEqual((row['p50'], row['p99'], row['lag']), (1000, 2000, 1))
            self.assertEqual(row['headroom_min'], 27780)


if __name__ == '__main__':
    unittest.main()
