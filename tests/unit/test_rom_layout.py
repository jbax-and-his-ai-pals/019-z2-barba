"""Unit tests for tools/rom_layout.py."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

import rom_layout  # noqa: E402


class TestRomLayout(unittest.TestCase):
    def test_default_layout_and_portal_pool_sync(self) -> None:
        self.assertEqual(rom_layout.check_all(), [])

    def test_prg_overlap_rejected(self) -> None:
        bad = rom_layout.PARTITIONS + (
            rom_layout.RomPartition('dup', 256 * 1024, 64 * 1024, 0, 0, 0xA3, 0, 0, 0),
        )
        with self.assertRaises(ValueError):
            rom_layout.validate_layout(bad)

    def test_chr_overlap_rejected(self) -> None:
        bad = rom_layout.PARTITIONS + (
            rom_layout.RomPartition('dup_chr', 3328 * 1024, 256 * 1024, 512 * 1024, 64 * 1024, 0xA3, 0, 0, 0),
        )
        with self.assertRaises(ValueError):
            rom_layout.validate_layout(bad)

    def test_free_gaps_reported(self) -> None:
        prg_gaps = rom_layout.free_prg_gaps()
        chr_gaps = rom_layout.free_chr_gaps()
        self.assertEqual(prg_gaps, [])
        self.assertTrue(any(s == 448 * 1024 and sz == 64 * 1024 for s, sz in chr_gaps))
        self.assertTrue(any(s == 1280 * 1024 and sz == 512 * 1024 for s, sz in chr_gaps))

    def test_persistent_wram_bank_conflict_rejected(self) -> None:
        bad = (
            rom_layout.RomPartition('a', 0, 256 * 1024, 0, 0, 0xA0, 1, 0, 0, active=True, wram_persistent=True),
            rom_layout.RomPartition('b', 256 * 1024, 256 * 1024, 0, 0, 0xA0, 1, 0, 0, active=True, wram_persistent=True),
        )
        with self.assertRaises(ValueError):
            rom_layout.validate_layout(bad)

    def test_odd_128k_chr_requires_bit4(self) -> None:
        bad = (
            rom_layout.RomPartition('smb_bad', 1536 * 1024, 256 * 1024, 640 * 1024, 128 * 1024, 0xA3, 0x01, 0x60, 0x50),
        )
        with self.assertRaises(ValueError):
            rom_layout.validate_layout(bad)

    def test_odd_128k_chr_accepted_with_bit4(self) -> None:
        good = (
            rom_layout.RomPartition('smb_ok', 1536 * 1024, 256 * 1024, 640 * 1024, 128 * 1024, 0xA3, 0x11, 0x60, 0x50),
        )
        rom_layout.validate_layout(good)

    def test_256k_chr_rejected_with_128k_window(self) -> None:
        bad = (
            rom_layout.RomPartition('waldo_bad', 256 * 1024, 256 * 1024, 1792 * 1024, 256 * 1024, 0xA2, 0x11, 0x10, 0xE0),
        )
        with self.assertRaises(ValueError):
            rom_layout.validate_layout(bad)


if __name__ == '__main__':
    unittest.main()
