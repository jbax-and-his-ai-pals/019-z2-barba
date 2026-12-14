"""Unit tests for tools/check_bank_hops.py."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

import check_bank_hops  # noqa: E402


class TestBankHops(unittest.TestCase):
    def test_repo_bank_hops_valid(self) -> None:
        map_path = ROOT / 'build' / 'barba.map'
        if not map_path.exists():
            self.skipTest('build/barba.map not present')
        self.assertEqual(check_bank_hops.check_hops(map_path), [])

    def test_wrong_bank_hop_rejected(self) -> None:
        fake_map = (
            'Segments list:\n'
            'TOWN                  00B803  00BF6F  00076D  00001\n'
            'Exports list by name:\n'
            'EncounterTorsoFrom6       00B900  RLA\n'
            'Imports list:\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            map_file = tmp_path / 'barba.map'
            map_file.write_text(fake_map, encoding='utf-8')
            inc_file = tmp_path / 'bad.inc'
            inc_file.write_text(
                '    lda #>(EncounterTorsoFrom6-1)\n'
                '    pha\n'
                '    lda #<(EncounterTorsoFrom6-1)\n'
                '    pha\n'
                '    lda #$0C\n'
                '    jmp $FFCC\n',
                encoding='utf-8',
            )
            errs = check_bank_hops.check_hops(map_file, tmp_path)
            self.assertEqual(len(errs), 1)
            self.assertIn('EncounterTorsoFrom6 is in bank 3', errs[0])


if __name__ == '__main__':
    unittest.main()
