"""PPU registry/policy tests; synthetic headers only, no copyrighted ROM."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import ppu_policy
import watchers


class PpuTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / 'tools/ppu_exceptions.json').read_text())

    def test_policy_serializes_exact_pc_and_label_offset(self):
        lua = ppu_policy.exception_lua(self.data)
        self.assertIn('pc=42837,lo=140,hi=140', lua)
        self.assertIn('LABELS.ArcadeRugR0Irq7', lua)
        self.assertIn('lo=207,hi=207', lua)
        self.assertIn('relative=true', lua)

    def test_rejects_unexplained_and_broad_invalid_rules(self):
        for field, value in [('reason', ''), ('min', -1), ('max', 240),
                             ('kind', 'anything'), ('pc', 65536)]:
            data = copy.deepcopy(self.data)
            data['intentional'][0][field] = value
            with self.assertRaises(ValueError):
                ppu_policy.exception_lua(data)
        self.data['forced_blank_reason'] = ''
        with self.assertRaises(ValueError):
            ppu_policy.exception_lua(self.data)

    def test_mapper_header_and_name_quoting(self):
        with tempfile.TemporaryDirectory() as temp:
            rom = Path(temp) / 'fake.nes'
            for mapper in (0, 4, 176, 260):
                h = bytearray(b'NES\x1a' + bytes(12))
                h[6] = (mapper & 15) << 4
                h[7] = (mapper & 240) | 8
                h[8] = mapper >> 8
                rom.write_bytes(h)
                lua = ppu_policy.lua_globals(rom, 'a"b')
                self.assertIn('PPU_NAME="a\\"b"', lua)
                self.assertIn('PPU_MMC3=' + ('true' if mapper in (4, 176) else 'false'), lua)

    def test_switch_and_subgame_scope(self):
        w = next(w for w in watchers.WATCHERS if w.name == 'ppu_watch')
        self.assertFalse(watchers.skip_ppu(ROOT / 'tests/boot.lua', {}, Path('fake')))
        self.assertFalse(watchers.skip_ppu(ROOT / 'tests/subgames/x.lua', {}, Path('fake')))
        self.assertTrue(watchers.skip_ppu(ROOT / 'build/x.lua', {}, Path('fake')))
        self.assertFalse(watchers.skip_ppu(ROOT / 'build/busy_rooms_gen.lua', {'IrqSetup6': 1}, Path('fake')))
        self.assertTrue(watchers.skip_ppu(ROOT / 'tests/ppu_watch.lua', {}, Path('fake')))
        with patch.dict(os.environ, {'PPUWATCH': '0'}):
            self.assertEqual(w.prelude(ROOT / 'tests/boot.lua', {}, Path('missing')), '')
