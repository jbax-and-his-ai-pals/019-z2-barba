"""ROM-free regressions for coverage classification, merge and ranking."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import coverage_report as cr
import emulator_test


class CoverageTests(unittest.TestCase):
    def test_code_not_data(self):
        self.assertEqual(cr.instruction_status(0, 2, b'AB', b'AB', b'\x01\x00'), (True, True))
        self.assertEqual(cr.instruction_status(0, 2, b'AB', b'AB', b'\x02\x00'), (True, False))

    def test_changed_operand_excluded(self):
        self.assertEqual(cr.instruction_status(0, 2, b'AC', b'AB', b'\x01\x00'), (False, False))

    def test_fixed_bank_and_alternate(self):
        vanilla = bytes([7]) * 131072
        current = bytearray(262144)
        p = cr.physical_offset(0x1c000, len(current))
        self.assertEqual(p, 0x3c000)
        current[p:p+2] = b'\x07\x07'
        flags = bytearray(len(current)); flags[p] = 1
        self.assertEqual(cr.instruction_status(0x1c000, 2, current, vanilla, flags), (True, True))
        flags[p] = 0; flags[0x1c000] = 1
        self.assertEqual(cr.instruction_status(0x1c000, 2, current, vanilla, flags), (True, False))
        current[0x1c000:0x1c002] = b'\x07\x07'
        self.assertEqual(cr.instruction_status(0x1c000, 2, current, vanilla, flags), (True, True))

    def test_catalog_filters_data_and_tags_stores(self):
        q = chr(96)
        index = f'## Bank 4\n| {q}$8000{q} | {q}Draw{q} | 1-3 |\n| {q}$8004{q} | {q}Data{q} | 4-5 |'
        source = 'Draw:\n STA $0201,y ; 0x10010 $8000 99 01 02 ;\n RTS ; 0x10013 $8003 60 ;\nData:\n.byt $00 ; 0x10014 $8004 00 ;'
        rows, _ = cr.catalog(index, {4: source})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['risk'], ['OAM shadow'])
        self.assertEqual(rows[0]['instructions'][0], (65536, 3))

    def test_enemy_ids_from_pointer_order(self):
        source = 'bank4_Pointer_table_for_Enemy_Routines0:\n.word Fairy ; 0x1149d $948D 1E D9 ;Fairy\n.word Boss ; 0x1149f $948F 59 D9 ;Horsehead\nOther:\n.word Data ; 0x114a1 $9491 91 D9 ;'
        _, ids = cr.catalog('', {4: source})
        self.assertEqual([(e['id'], e['description']) for e in ids], [(0, 'Fairy'), (1, 'Horsehead')])

    def test_enemy_area_scope(self):
        self.assertTrue(cr.enemy_seen(4, 'w3:o0:a13:r01:id20'))
        self.assertFalse(cr.enemy_seen(5, 'w3:o0:a13:r01:id20'))
        self.assertFalse(cr.enemy_seen(1, 'w0:o2:a13:r01:id20'))

    def test_risk_sort_partial_and_patched(self):
        rows = [dict(bank=0, address=i, label=str(i), source='', area='', instructions=[(i, 1)], risk=r)
                for i, r in enumerate([[], ['OAM shadow'], ['PPU data']])]
        result = cr.analyze(rows, [], b'ABX', b'ABC', b'\x01\x00\x01', set())
        self.assertEqual([r['label'] for r in result['routines']], ['1', '0'])
        self.assertEqual(result['totals']['vanilla_routines_total'], 2)


    def test_palaces_do_not_borrow_seen_ids(self):
        source = 'bank4_Pointer_table_for_Enemy_Routines0:\n.word Boss ; 0x1149d $948D 00 80 ;Horsehead\nBoss:\n RTS ; 0x10010 $8000 60 ;'
        _, entries = cr.catalog('', {4: source})
        result = cr.analyze([], entries, b'', b'', b'', {'w3:o0:a13:r08:p1:id00'})
        p1 = next(e for e in result['enemies'] if e['palace'] == 1)
        p2 = next(e for e in result['enemies'] if e['palace'] == 2)
        self.assertTrue(p1['seen'])
        self.assertFalse(p2['seen'])
        self.assertEqual(p1['routine_coverage'][0]['offset'], 65536)

    def test_alias_buffer_store(self):
        q = chr(96)
        index = f'## Bank 0\n| {q}$8000{q} | {q}Buffer{q} | 1-2 |'
        rows, _ = cr.catalog(index, {0: 'Buffer:\n STA L0302,x ; 0x10 $8000 9D 02 03 ;'})
        self.assertEqual(rows[0]['risk'], ['nametable buffer'])

    def test_switch_and_scope(self):
        with patch.dict(os.environ, {'COVERAGE': '0'}):
            self.assertFalse(emulator_test.coverage_enabled(emulator_test.ROOT / 'tests/boot.lua'))
        with patch.dict(os.environ, {'COVERAGE': '1'}):
            self.assertTrue(emulator_test.coverage_enabled(emulator_test.ROOT / 'tests/pack_tour.lua'))
            self.assertFalse(emulator_test.coverage_enabled(emulator_test.ROOT / 'tests/waldo_in_rom.lua'))

    def test_merge_provenance_and_completeness(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rom = root / 'rom.nes'
            rom.write_bytes(b'NES\x1a\x01\x00' + bytes(10) + bytes(16384))
            vanilla = root / 'vanilla.nes'; vanilla.write_bytes(rom.read_bytes())
            meta = {'rom_sha256': cr.sha(rom), 'vanilla_sha256': cr.sha(vanilla)}
            (root / 'a.meta.json').write_text(json.dumps(meta))
            (root / 'a.cdl').write_bytes(b'\x01' + bytes(16383))
            report = root / 'a-coverage.txt'
            report.write_text('INFO complete=1\nRESULT PASS coverage\nENEMY w3:o0:a13:r01:id20\n')
            merged, runs, seen = cr.load_runs(root, rom, vanilla)
            self.assertEqual(merged[0], 1); self.assertEqual(runs, ['a'])
            self.assertIn('w3:o0:a13:r01:id20', seen)
            report.write_text('RESULT PASS coverage\n')
            with self.assertRaisesRegex(ValueError, 'incomplete'):
                cr.load_runs(root, rom, vanilla)
            meta['rom_sha256'] = 'bad'; (root / 'a.meta.json').write_text(json.dumps(meta))
            with self.assertRaisesRegex(ValueError, 'fingerprint'):
                cr.load_runs(root, rom, vanilla)


if __name__ == '__main__':
    unittest.main()
