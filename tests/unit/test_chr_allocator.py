"""Unit tests for tools/chr_allocator.py."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

import chr_allocator  # noqa: E402


class TestChrAllocator(unittest.TestCase):
    def test_valid_and_synced(self) -> None:
        chr_allocator.validate_allocations()
        self.assertEqual(chr_allocator.check_all(), [])
        by_name = {a.name: a.bank_id for a in chr_allocator.CHR_ALLOCATIONS}
        self.assertEqual(by_name['HUD_SPR'], 185)
        self.assertNotIn(by_name['HUD_SPR'], (128, 129, 130, 131))

    def test_duplicate_bank_rejected(self) -> None:
        bad = (
            chr_allocator.ChrBankAlloc('A', 128, 'dedicated', 'a'),
            chr_allocator.ChrBankAlloc('B', 128, 'dedicated', 'b'),
        )
        with self.assertRaises(ValueError):
            chr_allocator.validate_allocations(bad)

    def test_over_mmc3_limit_rejected(self) -> None:
        bad = (
            chr_allocator.ChrBankAlloc('OVER', 256, 'dedicated', 'over 256'),
        )
        with self.assertRaises(ValueError):
            chr_allocator.validate_allocations(bad)

    def test_range_overlap_rejected(self) -> None:
        bad = (
            chr_allocator.ChrBankAlloc('A', 128, 'dedicated', 'a', count=2),
            chr_allocator.ChrBankAlloc('B', 129, 'dedicated', 'b', count=1),
        )
        with self.assertRaises(ValueError):
            chr_allocator.validate_allocations(bad)

    def test_tile_collision_same_context_rejected(self) -> None:
        bad = (
            chr_allocator.ChrTileAlloc('town_r3_182', 0x6E, 2, 'HUD_SPRITE_PAIRS', ('town_outdoor',)),
            chr_allocator.ChrTileAlloc('town_r3_182', 0x6E, 2, 'BAD_GLYPH', ('town_outdoor', 'town_indoor')),
        )
        with self.assertRaises(ValueError):
            chr_allocator.validate_tile_allocations(bad)

    def test_tile_overlap_disjoint_context_allowed(self) -> None:
        ok = (
            chr_allocator.ChrTileAlloc('town_r4', 0x8C, 2, 'LOCK_INDOOR', ('town_indoor',)),
            chr_allocator.ChrTileAlloc('town_r4', 0x8C, 6, 'CLOUDS_OUTDOOR', ('town_outdoor',)),
        )
        chr_allocator.validate_tile_allocations(ok)

    def test_chr_overlay_write_bank_guards(self) -> None:
        ov = chr_allocator.ChrOverlay()
        with self.assertRaises(ValueError):
            ov.write_bank(127, b'\x00' * 1024, 'bad_bank')
        with self.assertRaises(ValueError):
            ov.write_bank(185, b'\x00' * 512, 'bad_size')
        ov.write_bank(185, b'\xaa' * 1024, 'hud_a')
        with self.assertRaises(ValueError):
            ov.write_bank(185, b'\xbb' * 1024, 'hud_b')

    def test_chr_overlay_patch_tiles_guards(self) -> None:
        ov = chr_allocator.ChrOverlay()
        ov.patch_tiles(229, 0x0C, b'\x11' * 32, 'clouds')
        ov.patch_tiles(229, 0x1A, b'\x22' * 32, 'lock')
        with self.assertRaises(ValueError):
            ov.patch_tiles(229, 0x0C, b'\x33' * 16, 'other_owner')


if __name__ == '__main__':
    unittest.main()
