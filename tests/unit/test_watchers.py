"""Registry wiring and grading; no emulator or ROM required."""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import watchers
import run_suite


class RegistryTests(unittest.TestCase):
    def test_unique_complete_entries(self):
        for attr in ('name', 'lua', 'suffix'):
            self.assertEqual(len(watchers.WATCHERS), len({getattr(w, attr) for w in watchers.WATCHERS}))
        for w in watchers.WATCHERS:
            self.assertTrue((ROOT / 'tests' / w.lua).is_file())
            self.assertIn(Path(w.lua).stem, run_suite.HELPERS)
            self.assertTrue(w.disable_env)

    def test_original_skips_and_shared_switch(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertTrue(watchers.chr_watchdog_enabled(ROOT / 'tests/gameplay.lua', {'x': 1}))
            for name in ('subgame_x', 'portal_x', 'waldo_x', 'chr_watchdog', 'chr_census'):
                self.assertFalse(watchers.chr_watchdog_enabled(ROOT / 'tests' / f'{name}.lua', {'x': 1}))
            self.assertFalse(watchers.chr_watchdog_enabled(ROOT / 'build/probe.lua', {'x': 1}))
            self.assertFalse(watchers.chr_watchdog_enabled(ROOT / 'tests/boot.lua', {}))
        with patch.dict(os.environ, {'CHRWATCH': '0'}):
            for w in watchers.WATCHERS[:2]:
                self.assertEqual(w.prelude(ROOT / 'tests/boot.lua', {'x': 1}, Path('fake.nes')), '')
            self.assertFalse(watchers.skip_own(ROOT / 'tests/boot.lua', {'x': 1}, Path('fake.nes')))

    def test_ownership_is_opt_in_and_independently_switchable(self):
        own = watchers.WATCHERS[2]
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(own.prelude(ROOT / 'tests/boot.lua', {'x': 1}, Path('fake')), '')
        with patch.dict(os.environ, {'OWNWATCH': '0'}):
            self.assertEqual(own.prelude(ROOT / 'tests/boot.lua', {'x': 1}, Path('fake')), '')
        with patch.dict(os.environ, {'OWNWATCH': '1', 'CHRWATCH': '0'}):
            probe = watchers.Watcher('p', 'p.lua', 'p', 'OWNWATCH', watchers.skip_own,
                                     lambda *a: 'ENABLED', opt_in=True)
            self.assertEqual(probe.prelude(ROOT / 'tests/boot.lua', {'x': 1}, Path('fake')), 'ENABLED')

    def test_generic_preparation_and_disabled_cleanup(self):
        w = watchers.Watcher('probe', 'probe.lua', 'probe', 'PROBE', lambda *a: False, lambda *a: 'PROBE=1\n')
        with tempfile.TemporaryDirectory() as temp, patch.object(watchers, 'WATCHERS', (w,)):
            out = Path(temp)
            report = out / 'boot-probe.txt'
            report.write_text('stale')
            script, suffixes = watchers.prepare(Path('boot.lua'), {}, Path('fake'), out)
            self.assertEqual(suffixes, ['probe'])
            self.assertEqual(script, "PROBE=1\ndofile(TEST_DIR..'/probe.lua')\n")
            self.assertFalse(report.exists())
            report.write_text('stale FAIL')
            with patch.dict(os.environ, {'PROBE': '0'}):
                self.assertEqual(watchers.prepare(Path('boot.lua'), {}, Path('fake'), out), ('', []))
                self.assertFalse(report.exists())

    def test_missing_watcher_cannot_hide_behind_scenario_result(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(run_suite, 'ROOT', Path(temp)):
            build = Path(temp) / 'build';build.mkdir()
            (build / 'boot.txt').write_text('RESULT PASS\n')
            (build / 'boot-watchers.json').write_text(json.dumps(['chrwatch']))
            since = time.time() - 1
            self.assertEqual(run_suite.grade('boot', 0, since)[0], 'FAIL')
            report = build / 'boot-chrwatch.txt'
            report.write_text('INFO no result\n')
            self.assertEqual(run_suite.grade('boot', 0, since)[0], 'FAIL')
            report.write_text('RESULT PASS\n')
            self.assertEqual(run_suite.grade('boot', 0, since)[0], 'PASS')
            report.write_text('FAIL collision\nRESULT FAIL\n')
            self.assertEqual(run_suite.grade('boot', 0, since)[0], 'FAIL')

    def test_subgame_tile_watchdog_targets_only_subgames(self):
        sub = next(w for w in watchers.WATCHERS if w.name == 'subgame_tile_watchdog')
        self.assertEqual(sub.name, 'subgame_tile_watchdog')
        with patch.dict(os.environ, {}, clear=True):
            self.assertNotEqual(
                sub.prelude(ROOT / 'tests/subgames/feud_barba_gameplay.lua', {}, Path('fake.nes')), '')
            self.assertEqual(
                sub.prelude(ROOT / 'tests/boot.lua', {'x': 1}, Path('fake.nes')), '')
        with patch.dict(os.environ, {'SUBGAME_TILEWATCH': '0'}):
            self.assertEqual(
                sub.prelude(ROOT / 'tests/subgames/feud_barba_gameplay.lua', {}, Path('fake.nes')), '')
