"""Vanilla sprite census file and helpers (ROM-free)."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import chr_census  # noqa: E402

KEY = re.compile(r'^\d+:[0-9A-F]{2}$')


class CensusFileTest(unittest.TestCase):
    def setUp(self):
        self.db = chr_census.load_db()

    def test_keys_are_8x16_pairs(self):
        for section in ('tiles', 'intentional', 'review'):
            for key in self.db.get(section, {}):
                self.assertRegex(key, KEY)
                bank, tile = chr_census._key_sort(key)
                self.assertEqual(tile % 2, 0, f'{section} {key}: pairs start on an even tile')
                self.assertLess(tile, 64, key)

    def test_every_exception_has_a_reason_and_frozen_bytes(self):
        for section in ('intentional', 'review'):
            for key, entry in self.db.get(section, {}).items():
                self.assertTrue(entry.get('why', '').strip(), f'{section} {key} has no reason')
                self.assertRegex(entry.get('sha256', ''), r'^[0-9a-f]{64}$', f'{section} {key}')
                self.assertNotIn(key, self.db['intentional'] if section == 'review' else {},
                                 f'{key} is both intentional and under review')

    def test_census_is_not_empty(self):
        self.assertGreater(len(self.db['tiles']), 100, 'run the suite and tools/chr_census.py --update')


class HelperTest(unittest.TestCase):
    def test_split_rom_nes2_sizes(self):
        header = bytearray(16)
        header[:4] = b'NES\x1a'
        header[4], header[5], header[7], header[9] = 0x00, 0x00, 0x08, 0x11  # 4 MB PRG, 2 MB CHR
        prg, chr_data = chr_census.split_rom(bytes(header) + bytes(0x400000) + b'\x01' * 0x200000)
        self.assertEqual(len(prg), 0x400000)
        self.assertEqual(len(chr_data), 0x200000)
        self.assertEqual(chr_data[:1], b'\x01')

    def test_ext_sources_pick_the_cloned_bank(self):
        vchr = bytearray(128 * 1024)
        for bank in range(128):
            for t in range(64):
                vchr[bank * 1024 + t * 16:bank * 1024 + t * 16 + 16] = bytes([bank, t] * 8)
        chr_data = bytearray(vchr) + bytearray(1024)
        chr_data[128 * 1024:129 * 1024] = vchr[25 * 1024:26 * 1024]   # clone of bank 25
        chr_data[128 * 1024 + 0x12 * 16] ^= 0xFF                        # with one tile repainted
        self.assertEqual(chr_census.ext_sources(bytes(chr_data), bytes(vchr)), {128: 25})


if __name__ == '__main__':
    unittest.main()
