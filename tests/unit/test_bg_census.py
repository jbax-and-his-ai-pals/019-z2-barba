"""ROM-free background census guard and integration tests."""
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import bg_census
import watchers


def rom(prg, chr_data):
    h = bytearray(b'NES\x1a' + bytes(12))
    h[4], h[5] = len(prg) // 16384, len(chr_data) // 8192
    return bytes(h) + prg + chr_data


class BackgroundCensusTest(unittest.TestCase):
    def setUp(self):
        self.p = bytes(131072)
        self.c = bytes(131072)
        self.v = rom(self.p, self.c)
        self.db = {'tiles': {'0:03': 'unit', 'P:00010': 'unit'},
                   'sources': {}, 'intentional': {}}

    def test_clean_and_single_8x8_overwrite(self):
        self.assertEqual(bg_census.check_rom(self.v, self.db, self.v), [])
        c = bytearray(self.c);c[3 * 16] = 1
        self.assertIn('0:03:', bg_census.check_rom(rom(self.p, c), self.db, self.v)[0])
        c = bytearray(self.c);c[4 * 16] = 1
        self.assertEqual(bg_census.check_rom(rom(self.p, c), self.db, self.v), [])

    def test_fixed_palette_remap_and_corruption(self):
        self.db['tiles'] = {'P:1C010': 'unit'}
        p = bytearray(262144)
        self.assertEqual(bg_census.check_rom(rom(p, self.c), self.db, self.v), [])
        p[0x3C010] = 1
        self.assertTrue(bg_census.check_rom(rom(p, self.c), self.db, self.v))

    def test_exact_exception_hash_not_blanket_skip(self):
        self.db['intentional']['0:03'] = {'why': 'approved animation frame',
                                        'sha256': hashlib.sha256(bytes(16)).hexdigest()}
        self.assertEqual(bg_census.check_rom(self.v, self.db, self.v), [])
        c = bytearray(self.c);c[48] = 2
        self.assertIn('approved frame', bg_census.check_rom(rom(self.p, c), self.db, self.v)[0])

    def test_frozen_clone_source(self):
        self.db['tiles'] = {'128:03': 'unit'}
        self.db['sources'] = {'128': 0}
        self.assertEqual(bg_census.check_rom(rom(self.p, self.c + bytes(8192)), self.db, self.v), [])
        self.db['sources'] = {}
        self.assertIn('no frozen source', bg_census.check_rom(rom(self.p, self.c + bytes(8192)), self.db, self.v)[0])

    def test_animation_frame_set_hash_is_enforced(self):
        self.db['frame_sets'] = {'sway': {'keys': ['0:03'],
            'sha256': hashlib.sha256(bytes(16)).hexdigest()}}
        self.assertEqual(bg_census.check_rom(self.v, self.db, self.v), [])
        self.db['frame_sets']['sway']['sha256'] = '0' * 64
        self.assertIn('frame set changed: sway', bg_census.check_rom(self.v, self.db, self.v))

    def test_runtime_approval_requires_current_rom_hash(self):
        self.db['intentional']['0:03'] = {'why': 'sway',
            'sha256': hashlib.sha256(bytes(16)).hexdigest()}
        with tempfile.TemporaryDirectory() as d:
            vanilla, built = Path(d)/'v.nes', Path(d)/'b.nes'
            vanilla.write_bytes(self.v);built.write_bytes(self.v)
            with patch.object(bg_census, 'VANILLA_ROM', vanilla), patch.object(bg_census, 'load_db', return_value=self.db):
                self.assertIn('["0:03"]=true', bg_census.lua_globals(built, 'unit'))
                c = bytearray(self.c);c[48] = 1;built.write_bytes(rom(self.p, c))
                self.assertNotIn('["0:03"]=true', bg_census.lua_globals(built, 'unit'))

    def test_missing_recorded_bank_fails(self):
        self.db['tiles'] = {'999:03': 'unit'}
        self.assertIn('missing recorded data', bg_census.check_rom(self.v, self.db, self.v)[0])

    def test_reports_and_key_validation(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, 'a-bgcensus.txt').write_text('BGCENSUS 1:03=frame 1\nFAIL fault\nRESULT FAIL\n')
            reports, seen, fails = bg_census.read_reports(Path(d))
            self.assertEqual(len(reports), 1)
            self.assertEqual(seen, {'1:03': 'a-bgcensus frame 1'})
            self.assertEqual(len(fails), 1)
        for k in ('0:40', '-1:00', 'P:20000'):
            with self.assertRaises(ValueError):
                bg_census.parse_key(k)

    def test_registry_disable_independent_of_chrwatch(self):
        w = next(w for w in watchers.WATCHERS if w.name == 'bg_census')
        with patch.dict(os.environ, {'BGCENSUS': '0'}):
            self.assertEqual(w.prelude(ROOT/'tests/gameplay.lua', {'a': 1}, Path('x')), '')
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(w.prelude(ROOT/'tests/gameplay.lua', {'a': 1}, Path('x')), '')
        self.assertTrue(w.opt_in)
        self.assertFalse(w.skip(ROOT/'tests/gameplay.lua', {'a': 1}, Path('x')))
        self.assertTrue(w.skip(ROOT/'tests/subgame_example.lua', {'a': 1}, Path('x')))

    def test_database_exceptions_are_reviewable(self):
        db = bg_census.load_db()
        for key, e in db['intentional'].items():
            bg_census.parse_key(key)
            self.assertTrue(e['why'].strip())
            self.assertRegex(e['sha256'], r'^[0-9a-f]{64}$')

    def test_pack_tour_timeout_override_and_default(self):
        import json
        import pack_tour
        with tempfile.TemporaryDirectory() as d:
            root = Path(d);build = root/'build';build.mkdir()
            built = build/'barba.nes';built.touch()
            (build/'build-report.json').write_text(json.dumps({'output_sha256': 'a'*64}))
            states = build/'test-pack'/('a'*12)/'core';states.mkdir(parents=True)
            (states/'one.mss').touch()
            for argv, expected in ((['tour', '--rom', str(built)], 63),
                                   (['tour', '--rom', str(built), '--timeout', '1800'], 1800)):
                with patch.object(pack_tour, 'ROOT', root), patch.object(sys, 'argv', argv), patch.object(pack_tour.emulator_test, 'run', return_value=0) as run:
                    self.assertEqual(pack_tour.main(), 0)
                    self.assertEqual(run.call_args.kwargs['timeout'], expected)

    def test_lua_short_strings_never_contain_newline(self):
        import re
        code = (ROOT/'tests/bg_census.lua').read_text()
        for match in re.finditer(r"'([^'\\]|\\.)*'", code):
            self.assertNotIn('\n', match.group())


if __name__ == '__main__':
    unittest.main()
