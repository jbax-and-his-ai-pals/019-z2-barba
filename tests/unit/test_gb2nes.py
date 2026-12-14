"""Unit tests for tools/gb2nes.py (LR35902 -> 6502 static translator & 2bpp CHR converter)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))

import gb2nes  # noqa: E402


class TestGb2Nes(unittest.TestCase):
    def test_gb_2bpp_to_nes_2bpp(self) -> None:
        # GB tile: row 0 = (0xAA, 0x55), row 7 = (0xFF, 0x01), others 0
        tile = bytearray(16)
        tile[0], tile[1] = 0xAA, 0x55
        tile[14], tile[15] = 0xFF, 0x01
        nes = gb2nes.gb_2bpp_to_nes_2bpp(bytes(tile))
        self.assertEqual(len(nes), 16)
        self.assertEqual(nes[0], 0xAA)   # plane 0 row 0
        self.assertEqual(nes[8], 0x55)   # plane 1 row 0
        self.assertEqual(nes[7], 0xFF)   # plane 0 row 7
        self.assertEqual(nes[15], 0x01)  # plane 1 row 7

    def test_decode_and_trace_basic_block(self) -> None:
        # 0x0150: LD A, $42; LD ($C000), A; RET
        rom = bytearray(0x8000)
        rom[0x0150:0x0156] = bytes([0x3E, 0x42, 0xEA, 0x00, 0xC0, 0xC9])
        insns, targets = gb2nes.trace_reachable(bytes(rom), [(0, 0x0150)])
        self.assertIn((0, 0x0150), insns)
        self.assertIn((0, 0x0152), insns)
        self.assertIn((0, 0x0155), insns)
        self.assertIn((0, 0x0150), targets)

        em = gb2nes.GbTo6502Emitter()
        for k in sorted(insns):
            em.translate_insn(insns[k], targets)
        asm = '\n'.join(em.lines)
        self.assertIn('gb_b0_0150:', asm)
        self.assertIn('lda #$42', asm)
        self.assertIn('sta $6000', asm)
        self.assertIn('rts', asm)

    def test_vram_write_uses_shim(self) -> None:
        # 0x0150: LD ($9800), A; RET
        rom = bytearray(0x8000)
        rom[0x0150:0x0154] = bytes([0xEA, 0x00, 0x98, 0xC9])
        insns, targets = gb2nes.trace_reachable(bytes(rom), [(0, 0x0150)])
        em = gb2nes.GbTo6502Emitter()
        for k in sorted(insns):
            em.translate_insn(insns[k], targets)
        asm = '\n'.join(em.lines)
        self.assertIn('jsr GbWritePtr', asm)


if __name__ == '__main__':
    unittest.main()
