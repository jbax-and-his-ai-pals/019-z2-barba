"""Unit tests for tools/wram_schema.py."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

import wram_schema  # noqa: E402


class TestWramSchema(unittest.TestCase):
    def test_no_overlaps_and_sync(self) -> None:
        wram_schema.validate_regions()
        self.assertEqual(wram_schema.check_all(), [])

    def test_overlap_rejected(self) -> None:
        bad = (
            wram_schema.WramRegion('A', 0x6400, 0x6410, 'a'),
            wram_schema.WramRegion('B', 0x6410, 0x6420, 'b'),
        )
        with self.assertRaises(ValueError):
            wram_schema.validate_regions(bad)

    def test_room_buffer_guard(self) -> None:
        with self.assertRaises(ValueError):
            wram_schema.WramRegion('BAD', 0x633F, 0x6340, 'overlaps vanilla room buffer')


    def test_disjoint_scopes_allowed_and_same_scope_rejected(self) -> None:
        ok = (
            wram_schema.WramRegion('OW', 0x6360, 0x638A, 'ow', scope='overworld'),
            wram_schema.WramRegion('SV', 0x6360, 0x638A, 'sv', scope='sideview'),
        )
        wram_schema.validate_regions(ok)
        bad = (
            wram_schema.WramRegion('A', 0x6360, 0x638A, 'a', scope='sideview'),
            wram_schema.WramRegion('B', 0x6370, 0x6380, 'b', scope='sideview'),
        )
        with self.assertRaises(ValueError):
            wram_schema.validate_regions(bad)


if __name__ == '__main__':
    unittest.main()
