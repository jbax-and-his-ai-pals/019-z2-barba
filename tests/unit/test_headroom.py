"""Unit tests for tools/check_headroom.py."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

import check_headroom  # noqa: E402


class TestHeadroom(unittest.TestCase):
    def test_cfg_parses_floors(self) -> None:
        sizes = check_headroom.parse_cfg_sizes(check_headroom.CFG_PATH.read_text(encoding='utf-8'))
        for seg in check_headroom.HEADROOM_FLOORS:
            self.assertIn(seg, sizes)

    def test_map_meets_floors(self) -> None:
        if not check_headroom.DEFAULT_MAP_PATH.exists():
            self.skipTest('build/barba.map not present')
        self.assertEqual(check_headroom.check_map(), [])


if __name__ == '__main__':
    unittest.main()
