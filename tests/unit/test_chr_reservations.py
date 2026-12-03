"""Frozen CHR reservations: tiles the vanilla game draws must never be reused for Barba art.

The 2.0 whack-a-mole (combo digits 3/4 on the Wise Man's $74/$76, then on the
HUD meter's $6E/$70) got through because each move also edited the protected
list. These tests pin the lists so a protected pair can only be removed by
editing this file too, which makes the change visible in review.
"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from assets import HUD_SPRITE_PAIRS, R3_EXTENDED_BANKS, SHOUT_PAIR_SHA256, TOWN_SPRITE_PAIRS

# Pairs the vanilla game draws in towns (bank-3 townfolk table, items, emulator
# census) or in every side-view HUD. Only ever add to these.
FROZEN_TOWN_PAIRS = {
    7: set(range(0x00, 0x28, 2)) | {0x2E, 0x30, 0x64, 0x66, 0x74, 0x76, 0x7A, 0xC4, 0xF4, 0xFE},
    6: {0x4E, 0x50, 0x60, 0x62, 0x64, 0x6E, 0x70, 0x74, 0x76, 0x8A, 0x9C, 0x9E, 0xA0, 0xA2, 0xA4, 0xA6,
        0xB0, 0xB2, 0xB4, 0xB6, 0xB8, 0xBA, 0xBC, 0xBE} | set(range(0xC0, 0x100, 2)),
}
FROZEN_HUD_PAIRS = {0x6E, 0x70}
# Code sites that map a bank into sprite slot R3 with `ldx #$03` + WriteChrReg6.
# A new site must list its banks in assets.R3_EXTENDED_BANKS, then bump this.
KNOWN_R3_SITES = 2


class ChrReservationTest(unittest.TestCase):
    def test_protected_lists_only_grow(self):
        for bank, pairs in FROZEN_TOWN_PAIRS.items():
            missing = pairs - set(TOWN_SPRITE_PAIRS.get(bank, ()))
            self.assertFalse(missing, f'TOWN_SPRITE_PAIRS[{bank}] lost {sorted(hex(p) for p in missing)}')
        self.assertTrue(FROZEN_HUD_PAIRS <= set(HUD_SPRITE_PAIRS))

    def test_glyphs_avoid_protected_pairs(self):
        for bank, pair in SHOUT_PAIR_SHA256:
            self.assertNotIn(pair, TOWN_SPRITE_PAIRS.get(bank, ()), f'glyph on town pair {bank}:{pair:02X}')
            if bank == 6:
                self.assertNotIn(pair, HUD_SPRITE_PAIRS, f'glyph on HUD pair 6:{pair:02X}')

    def test_glyph_layout_matches_audit(self):
        include = (ROOT / 'src/shout_layout.inc').read_text()
        tiles = {int(m.group(1), 16) for m in re.finditer(r'^ShoutTile_\w+\s*=\s*\$([0-9A-F]{2})', include, re.M)}
        for tile in tiles:
            self.assertNotIn(tile & 0xFE, FROZEN_HUD_PAIRS if tile % 2 == 0 else set(), f'ShoutTile ${tile:02X}')

    def test_r3_mapping_sites_are_listed(self):
        lines = []
        for path in sorted((ROOT / 'src').glob('*.inc')):
            lines += [line.split(';')[0].strip() for line in path.read_text().splitlines()]
        code = [line for line in lines if line]
        sites = sum(1 for i, line in enumerate(code[:-1])
                    if re.fullmatch(r'ldx\s+#\$0?3', line, re.I)
                    and re.fullmatch(r'(jsr|jmp)\s+WriteChrReg6', code[i + 1], re.I))
        self.assertEqual(sites, KNOWN_R3_SITES,
                         'R3 mapping sites changed: list the new banks in assets.R3_EXTENDED_BANKS, '
                         'then update KNOWN_R3_SITES')
        self.assertIn(182, R3_EXTENDED_BANKS)


if __name__ == '__main__':
    unittest.main()
