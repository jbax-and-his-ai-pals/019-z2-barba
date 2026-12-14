"""Game Boy (LR35902) to NES (6502 / MMC3) static translator and asset converter.

Used by subgame packers (starting with tools/pack_sml.py for Super Mario Land)
to decode clean .gb ROMs at build time into:
  - NES 2bpp planar CHR-ROM banks
  - Verbatim GB ROM data banks (for 8 KB R6 window reads)
  - Statically translated 6502 assembly (ca65 syntax) for Bank 0..N
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


def gb_2bpp_to_nes_2bpp(tile: bytes) -> bytes:
    """Convert one 16-byte Game Boy 2bpp tile to a 16-byte NES 2bpp planar tile."""
    if len(tile) != 16:
        raise ValueError(f'Expected 16 bytes per tile, got {len(tile)}')
    lo = bytearray(8)
    hi = bytearray(8)
    for row in range(8):
        lo[row] = tile[row * 2]
        hi[row] = tile[row * 2 + 1]
    return bytes(lo) + bytes(hi)


def convert_gb_chr_block(data: bytes) -> bytes:
    """Convert a multiple-of-16-byte GB 2bpp tile block to NES 2bpp CHR bytes."""
    if len(data) % 16 != 0:
        raise ValueError(f'CHR block length {len(data)} is not a multiple of 16')
    out = bytearray(len(data))
    for i in range(0, len(data), 16):
        out[i:i + 16] = gb_2bpp_to_nes_2bpp(data[i:i + 16])
    return bytes(out)


# ---------------------------------------------------------------------------
# LR35902 Instruction Decoder
# ---------------------------------------------------------------------------

REGS8 = ('B', 'C', 'D', 'E', 'H', 'L', '(HL)', 'A')
ALU_OPS = ('ADD', 'ADC', 'SUB', 'SBC', 'AND', 'XOR', 'OR', 'CP')
CB_ROT_OPS = ('RLC', 'RRC', 'RL', 'RR', 'SLA', 'SRA', 'SWAP', 'SRL')
CC_NAMES = ('NZ', 'Z', 'NC', 'C')
RP16_SP = ('BC', 'DE', 'HL', 'SP')
RP16_AF = ('BC', 'DE', 'HL', 'AF')

OP_LEN = [1] * 256
for _op in (
    0x06, 0x0E, 0x16, 0x1E, 0x26, 0x2E, 0x36, 0x3E,
    0x10, 0x18, 0x20, 0x28, 0x30, 0x38,
    0xC6, 0xCE, 0xD6, 0xDE, 0xE0, 0xE6, 0xE8, 0xEE, 0xF0, 0xF6, 0xF8, 0xFE,
    0xCB,
):
    OP_LEN[_op] = 2
for _op in (
    0x01, 0x11, 0x21, 0x31, 0x08,
    0xC2, 0xC3, 0xC4, 0xCA, 0xCC, 0xCD, 0xD2, 0xD4, 0xDA, 0xDC, 0xEA, 0xFA,
):
    OP_LEN[_op] = 3


@dataclass
class GbInsn:
    bank: int
    addr: int
    raw: bytes
    op: int
    imm8: int = 0
    imm16: int = 0
    cb_op: int = 0

    @property
    def length(self) -> int:
        return len(self.raw)

    @property
    def rel_target(self) -> int:
        off = self.imm8 - 256 if self.imm8 >= 128 else self.imm8
        return (self.addr + 2 + off) & 0xFFFF


def decode_insn(rom: bytes, bank: int, addr: int) -> GbInsn:
    """Decode one LR35902 instruction at (bank, addr)."""
    if addr < 0x4000:
        off = addr
    else:
        off = bank * 0x4000 + (addr - 0x4000)
    op = rom[off]
    length = OP_LEN[op]
    raw = rom[off:off + length]
    imm8 = raw[1] if length >= 2 else 0
    imm16 = (raw[1] | (raw[2] << 8)) if length == 3 else 0
    cb_op = raw[1] if op == 0xCB else 0
    return GbInsn(bank=bank, addr=addr, raw=raw, op=op, imm8=imm8, imm16=imm16, cb_op=cb_op)


def trace_reachable(
    rom: bytes,
    entry_points: list[tuple[int, int]],
    rst28_tables: dict[tuple[int, int], list[int]] | None = None,
) -> tuple[dict[tuple[int, int], GbInsn], set[tuple[int, int]]]:
    """Trace reachable LR35902 instructions from entry_points.

    Returns (insns_by_key, branch_targets) where key is (bank, addr).
    Bank 0 addresses (< $4000) always use bank=0.
    """
    insns: dict[tuple[int, int], GbInsn] = {}
    targets: set[tuple[int, int]] = set(entry_points)
    work: list[tuple[int, int]] = list(entry_points)

    def norm(b: int, a: int) -> tuple[int, int]:
        return (0 if a < 0x4000 else b, a)

    while work:
        b, pc = norm(*work.pop())
        last_a: int | None = None
        last_bank: int | None = None
        while True:
            key = norm(b, pc)
            if key in insns:
                break
            if pc >= 0x8000:
                break
            if pc >= 0x4000 and b == 0:
                break
            insn = decode_insn(rom, key[0], key[1])
            insns[key] = insn
            op = insn.op

            # Track simple LD A, imm -> [LDH ($FD), A] -> LD ($2000), A bank switches
            if op == 0x3E:
                last_a = insn.imm8
            elif op == 0xE0 and insn.imm8 == 0xFD:
                pass  # preserve last_a across LDH ($FD), A
            elif op == 0xEA and insn.imm16 in (0x2000, 0x2100) and last_a is not None:
                last_bank = last_a & 0x03
                last_a = None
            elif op not in (0xCD, 0xC3):
                last_a = None

            # Control flow
            if op == 0xC3:  # JP a16
                t = norm(last_bank if (insn.imm16 >= 0x4000 and last_bank) else key[0], insn.imm16)
                targets.add(t)
                work.append(t)
                break
            if op in (0xC2, 0xCA, 0xD2, 0xDA):  # JP cc, a16
                t = norm(key[0], insn.imm16)
                targets.add(t)
                work.append(t)
            elif op == 0xCD:  # CALL a16
                tb = last_bank if (insn.imm16 >= 0x4000 and last_bank) else key[0]
                t = norm(tb, insn.imm16)
                targets.add(t)
                work.append(t)
            elif op in (0xC4, 0xCC, 0xD4, 0xDC):  # CALL cc, a16
                t = norm(key[0], insn.imm16)
                targets.add(t)
                work.append(t)
            elif op == 0x18:  # JR r8
                t = norm(key[0], insn.rel_target)
                targets.add(t)
                work.append(t)
                break
            elif op in (0x20, 0x28, 0x30, 0x38):  # JR cc, r8
                t = norm(key[0], insn.rel_target)
                targets.add(t)
                work.append(t)
            elif op in (0xC9, 0xD9, 0xE9):  # RET, RETI, JP (HL)
                break
            elif op == 0xEF:  # RST $28 jump table
                if rst28_tables and key in rst28_tables:
                    for tgt_addr in rst28_tables[key]:
                        t = norm(key[0], tgt_addr)
                        targets.add(t)
                        work.append(t)
                break
            elif op == 0xFF:  # RST $38 (padding / unused)
                break
            elif op in (0xC7, 0xCF, 0xD7, 0xDF, 0xE7, 0xF7):  # other RST
                t = (0, op & 0x38)
                targets.add(t)
                work.append(t)

            pc += insn.length

    return insns, targets


# ---------------------------------------------------------------------------
# LR35902 -> 6502 Static Code Emitter (ca65 syntax)
# ---------------------------------------------------------------------------

def lbl_name(bank: int, addr: int) -> str:
    b = 0 if addr < 0x4000 else bank
    return f'gb_b{b}_{addr:04X}'


def call_target_name(cur_bank: int, addr: int) -> str:
    if addr < 0x4000:
        return f'gb_b0_{addr:04X}'
    if cur_bank == 0:
        return f'gb_far_{addr:04X}'
    return f'gb_b{cur_bank}_{addr:04X}'


class GbTo6502Emitter:
    """Translates decoded LR35902 instructions into ca65 6502 assembly."""

    def __init__(
        self,
        hooks: dict[tuple[int, int], str] | None = None,
        rst28_tables: dict[tuple[int, int], list[int]] | None = None,
        label_to_bank: dict[str, int] | None = None,
    ) -> None:
        self.hooks = hooks or {}
        self.rst28_tables = rst28_tables or {}
        self.label_to_bank = label_to_bank or {}
        self.cur_bank = 30
        self.lines: list[str] = []
        self._uid = 0

    def _emit_jmp(self, label: str) -> None:
        tb = self.label_to_bank.get(label, 30)
        if tb == 30 or tb == self.cur_bank:
            self.emit(f'    jmp {label}')
        else:
            # Use GbFarCall + rts so R7/CUR_CODE_BANK is always restored to the caller's bank
            self.emit(f'    jsr GbFarCall\n    .byte {tb}\n    .word {label}\n    rts')

    def _emit_jsr(self, label: str) -> None:
        tb = self.label_to_bank.get(label, 30)
        if tb == 30 or tb == self.cur_bank:
            self.emit(f'    jsr {label}')
        else:
            self.emit(f'    jsr GbFarCall\n    .byte {tb}\n    .word {label}')

    def _u(self, prefix: str = 'L') -> str:
        self._uid += 1
        return f'@{prefix}_{self._uid}'

    def emit(self, line: str) -> None:
        self.lines.append(line)

    def _emit_inc16(self, hi: str, lo: str) -> None:
        skip = self._u('inc16')
        self.emit(f'    inc {lo}\n    bne {skip}\n    inc {hi}\n{skip}:')

    def _emit_dec16(self, hi: str, lo: str) -> None:
        skip = self._u('dec16')
        self.emit(f'    lda {lo}\n    bne {skip}\n    dec {hi}\n{skip}:\n    dec {lo}')

    def _emit_push_a(self) -> None:
        self.emit('    ldx GB_SP\n    sta $0400, x\n    dec GB_SP')

    def _emit_pop_a(self) -> None:
        self.emit('    inc GB_SP\n    ldx GB_SP\n    lda $0400, x')

    def _reg_zp(self, r_idx: int) -> str:
        return ('GB_B', 'GB_C', 'GB_D', 'GB_E', 'GB_H', 'GB_L', '', 'GB_A')[r_idx]

    def _load_r8(self, r_idx: int) -> None:
        if r_idx == 6:  # (HL)
            self.emit('    jsr GbReadHL')
        else:
            self.emit(f'    lda {self._reg_zp(r_idx)}')

    def _store_r8(self, r_idx: int) -> None:
        if r_idx == 6:  # (HL)
            self.emit('    jsr GbWriteHL')
        else:
            self.emit(f'    sta {self._reg_zp(r_idx)}')

    def _emit_cc_branch(self, cc_idx: int, label: str, invert: bool = False) -> None:
        # cc_idx: 0=NZ, 1=Z, 2=NC, 3=C
        flag_bit = 0x80 if cc_idx < 2 else 0x10  # Z=$80, C=$10 in GB_F
        want_set = (cc_idx in (1, 3)) ^ invert
        skip = self._u('cc')
        self.emit('    lda GB_F')
        self.emit(f'    and #${flag_bit:02X}')
        if want_set:
            self.emit(f'    beq {skip}')
        else:
            self.emit(f'    bne {skip}')
        self._emit_jmp(label)
        self.emit(f'{skip}:')

    def _emit_set_zn_from_a(self, n_flag: bool = False, h_flag: bool | None = None) -> None:
        """Update Z (bit 7), N (bit 6), and optionally H (bit 5) in GB_F from 6502 Z flag."""
        skip = self._u('zn')
        keep = 0x10 | (0x20 if h_flag is None else 0x00)
        base = (0x40 if n_flag else 0x00) | (0x20 if h_flag is True else 0x00)
        self.emit(f'    php')
        self.emit(f'    lda GB_F')
        self.emit(f'    and #${keep:02X}')
        if base:
            self.emit(f'    ora #${base:02X}')
        self.emit(f'    plp')
        self.emit(f'    bne {skip}')
        self.emit(f'    ora #$80')
        self.emit(f'{skip}:')
        self.emit(f'    sta GB_F')

    def translate_insn(self, insn: GbInsn, targets: set[tuple[int, int]]) -> None:
        key = (0 if insn.addr < 0x4000 else insn.bank, insn.addr)
        if key in targets:
            self.emit(f'{lbl_name(*key)}:')
        if key in self.hooks:
            self.emit(f'    jmp {self.hooks[key]}')
            return

        op = insn.op
        b = key[0]

        # NOP
        if op == 0x00:
            return
        # DI / EI
        if op == 0xF3:
            self.emit('    lda #$00')
            self.emit('    sta GB_IME')
            return
        if op == 0xFB:
            self.emit('    lda #$01')
            self.emit('    sta GB_IME')
            return
        # HALT
        if op == 0x76:
            self.emit('    jsr GbHalt')
            return
        # LD r, r' (0x40..0x7F except 0x76)
        if 0x40 <= op <= 0x7F:
            dst = (op >> 3) & 7
            src = op & 7
            if dst != src:
                self._load_r8(src)
                self._store_r8(dst)
            return
        # LD r, d8
        if op in (0x06, 0x0E, 0x16, 0x1E, 0x26, 0x2E, 0x36, 0x3E):
            dst = (op >> 3) & 7
            self.emit(f'    lda #${insn.imm8:02X}')
            self._store_r8(dst)
            return
        # LD rr, d16
        if op in (0x01, 0x11, 0x21, 0x31):
            rp = (op >> 4) & 3
            lo, hi = insn.imm16 & 0xFF, (insn.imm16 >> 8) & 0xFF
            if rp == 0:
                self.emit(f'    lda #${lo:02X}\n    sta GB_C\n    lda #${hi:02X}\n    sta GB_B')
            elif rp == 1:
                self.emit(f'    lda #${lo:02X}\n    sta GB_E\n    lda #${hi:02X}\n    sta GB_D')
            elif rp == 2:
                self.emit(f'    lda #${lo:02X}\n    sta GB_L\n    lda #${hi:02X}\n    sta GB_H')
            else:
                self.emit('    ldx #$FF\n    stx GB_SP')
            return
        # LD (BC)/(DE), A and LD A, (BC)/(DE)
        if op == 0x02:
            self.emit('    lda GB_A\n    jsr GbWriteBC')
            return
        if op == 0x12:
            self.emit('    lda GB_A\n    jsr GbWriteDE')
            return
        if op == 0x0A:
            self.emit('    jsr GbReadBC\n    sta GB_A')
            return
        if op == 0x1A:
            self.emit('    jsr GbReadDE\n    sta GB_A')
            return
        # LDI / LDD (HL), A and A, (HL)
        if op == 0x22:
            self.emit('    lda GB_A\n    jsr GbWriteHL')
            self._emit_inc16('GB_H', 'GB_L')
            return
        if op == 0x32:
            self.emit('    lda GB_A\n    jsr GbWriteHL')
            self._emit_dec16('GB_H', 'GB_L')
            return
        if op == 0x2A:
            self.emit('    jsr GbReadHL\n    sta GB_A')
            self._emit_inc16('GB_H', 'GB_L')
            return
        if op == 0x3A:
            self.emit('    jsr GbReadHL\n    sta GB_A')
            self._emit_dec16('GB_H', 'GB_L')
            return
        # LD (a16), A / LD A, (a16)
        if op == 0xEA:
            a16 = insn.imm16
            if 0xC000 <= a16 <= 0xDAFF:
                self.emit(f'    lda GB_A\n    sta ${0x6000 + (a16 - 0xC000):04X}')
            elif 0xDF00 <= a16 <= 0xDFFF:
                self.emit(f'    lda GB_A\n    sta ${0x7D00 + (a16 & 0xFF):04X}')
            elif 0xFE00 <= a16 <= 0xFE9F:
                self.emit(f'    lda GB_A\n    sta ${0x0500 + (a16 & 0xFF):04X}')
            elif 0xFF80 <= a16 <= 0xFFFF:
                self.emit(f'    lda GB_A\n    sta ${0x0380 + (a16 & 0x7F):04X}')
            elif 0x2000 <= a16 <= 0x3FFF:
                ok = self._u('mbc')
                self.emit(f'    lda GB_A\n    and #$03\n    bne {ok}\n    lda #$01\n{ok}:\n    sta GB_BANK')
            else:
                lo, hi = a16 & 0xFF, (a16 >> 8) & 0xFF
                self.emit(f'    lda #${lo:02X}\n    sta GB_PTR_L\n    lda #${hi:02X}\n    sta GB_PTR_H\n    lda GB_A\n    jsr GbWritePtr')
            return
        if op == 0xFA:
            a16 = insn.imm16
            if 0xC000 <= a16 <= 0xDAFF:
                self.emit(f'    lda ${0x6000 + (a16 - 0xC000):04X}\n    sta GB_A')
            elif 0xDF00 <= a16 <= 0xDFFF:
                self.emit(f'    lda ${0x7D00 + (a16 & 0xFF):04X}\n    sta GB_A')
            elif 0xFE00 <= a16 <= 0xFE9F:
                self.emit(f'    lda ${0x0500 + (a16 & 0xFF):04X}\n    sta GB_A')
            elif 0xFF80 <= a16 <= 0xFFFF:
                self.emit(f'    lda ${0x0380 + (a16 & 0x7F):04X}\n    sta GB_A')
            elif 0x9800 <= a16 <= 0x99FF:
                self.emit(f'    lda ${0x0600 + (a16 - 0x9800):04X}\n    sta GB_A')
            elif 0x9A00 <= a16 <= 0x9BFF:
                self.emit(f'    lda ${0x7B00 + (a16 - 0x9A00):04X}\n    sta GB_A')
            else:
                lo, hi = a16 & 0xFF, (a16 >> 8) & 0xFF
                self.emit(f'    lda #${lo:02X}\n    sta GB_PTR_L\n    lda #${hi:02X}\n    sta GB_PTR_H\n    jsr GbReadPtr\n    sta GB_A')
            return
        # LDH (a8), A / LDH A, (a8) / LD (C), A / LD A, (C)
        if op == 0xE0:
            a8 = insn.imm8
            if a8 >= 0x80:
                self.emit(f'    lda GB_A\n    sta ${0x0300 + a8:04X}')
            elif a8 == 0x41:
                self.emit('    lda GB_A\n    sta GB_STAT')
            elif a8 == 0x42:
                self.emit('    lda GB_A\n    sta GB_SCY')
            elif a8 == 0x43:
                self.emit('    lda GB_A\n    sta GB_SCX')
            elif a8 == 0x45:
                self.emit('    lda GB_A\n    sta GB_LYC')
            else:
                self.emit(f'    lda #${a8:02X}\n    sta GB_PTR_L\n    lda #$FF\n    sta GB_PTR_H\n    lda GB_A\n    jsr GbWritePtr')
            return
        if op == 0xF0:
            a8 = insn.imm8
            if a8 >= 0x80:
                self.emit(f'    lda ${0x0300 + a8:04X}\n    sta GB_A')
            elif a8 == 0x40:
                self.emit('    lda GB_LCDC\n    sta GB_A')
            elif a8 == 0x42:
                self.emit('    lda GB_SCY\n    sta GB_A')
            elif a8 == 0x43:
                self.emit('    lda GB_SCX\n    sta GB_A')
            elif a8 == 0x44:
                self.emit('    lda GB_LY\n    sta GB_A')
            elif a8 == 0x45:
                self.emit('    lda GB_LYC\n    sta GB_A')
            else:
                self.emit(f'    lda #${a8:02X}\n    sta GB_PTR_L\n    lda #$FF\n    sta GB_PTR_H\n    jsr GbReadPtr\n    sta GB_A')
            return
        if op == 0xE2:
            self.emit('    lda GB_C\n    sta GB_PTR_L\n    lda #$FF\n    sta GB_PTR_H\n    lda GB_A\n    jsr GbWritePtr')
            return
        if op == 0xF2:
            self.emit('    lda GB_C\n    sta GB_PTR_L\n    lda #$FF\n    sta GB_PTR_H\n    jsr GbReadPtr\n    sta GB_A')
            return
        # INC / DEC r8
        if op in (0x04, 0x0C, 0x14, 0x1C, 0x24, 0x2C, 0x34, 0x3C):
            r = (op >> 3) & 7
            if r == 6:
                self.emit('    jsr GbReadHL\n    clc\n    adc #$01\n    pha\n    jsr GbWriteHL\n    pla')
            else:
                z = self._reg_zp(r)
                self.emit(f'    inc {z}')
            self._emit_set_zn_from_a(n_flag=False, h_flag=False)
            return
        if op in (0x05, 0x0D, 0x15, 0x1D, 0x25, 0x2D, 0x35, 0x3D):
            r = (op >> 3) & 7
            if r == 6:
                self.emit('    jsr GbReadHL\n    sec\n    sbc #$01\n    pha\n    jsr GbWriteHL\n    pla')
            else:
                z = self._reg_zp(r)
                self.emit(f'    dec {z}')
            self._emit_set_zn_from_a(n_flag=True, h_flag=False)
            return
        # INC / DEC rr16
        if op in (0x03, 0x13, 0x23, 0x33):
            rp = (op >> 4) & 3
            if rp == 0:
                self._emit_inc16('GB_B', 'GB_C')
            elif rp == 1:
                self._emit_inc16('GB_D', 'GB_E')
            elif rp == 2:
                self._emit_inc16('GB_H', 'GB_L')
            return
        if op in (0x0B, 0x1B, 0x2B, 0x3B):
            rp = (op >> 4) & 3
            if rp == 0:
                self._emit_dec16('GB_B', 'GB_C')
            elif rp == 1:
                self._emit_dec16('GB_D', 'GB_E')
            elif rp == 2:
                self._emit_dec16('GB_H', 'GB_L')
            return
        # ADD HL, rr
        if op in (0x09, 0x19, 0x29, 0x39):
            rp = (op >> 4) & 3
            if rp == 0:  # BC
                nc = self._u('nc')
                self.emit(f'    lda GB_L\n    clc\n    adc GB_C\n    sta GB_L\n    lda GB_H\n    adc GB_B\n    sta GB_H\n    lda GB_F\n    and #$80\n    bcc {nc}\n    ora #$10\n{nc}:\n    sta GB_F')
            elif rp == 1:  # DE
                nc = self._u('nc')
                self.emit(f'    lda GB_L\n    clc\n    adc GB_E\n    sta GB_L\n    lda GB_H\n    adc GB_D\n    sta GB_H\n    lda GB_F\n    and #$80\n    bcc {nc}\n    ora #$10\n{nc}:\n    sta GB_F')
            elif rp == 2:  # HL
                nc = self._u('nc')
                self.emit(f'    lda GB_L\n    asl a\n    sta GB_L\n    lda GB_H\n    rol a\n    sta GB_H\n    lda GB_F\n    and #$80\n    bcc {nc}\n    ora #$10\n{nc}:\n    sta GB_F')
            return
        # ALU A, r8 (0x80..0xBF) & ALU A, d8
        if 0x80 <= op <= 0xBF or op in (0xC6, 0xCE, 0xD6, 0xDE, 0xE6, 0xEE, 0xF6, 0xFE):
            alu = (op >> 3) & 7
            # Fast-path common single-cycle register/immediate logic ops
            if op == 0xAF:  # XOR A
                self.emit('    lda #$00\n    sta GB_A\n    lda #$80\n    sta GB_F')
                return
            if op == 0xA7:  # AND A
                nz = self._u('nz')
                self.emit(f'    lda #$20\n    ldx GB_A\n    bne {nz}\n    ora #$80\n{nz}:\n    sta GB_F')
                return
            if op == 0xB7:  # OR A
                nz = self._u('nz')
                self.emit(f'    lda #$00\n    ldx GB_A\n    bne {nz}\n    lda #$80\n{nz}:\n    sta GB_F')
                return
            if op in (0xE6, 0xEE, 0xF6):  # AND/XOR/OR d8
                op6502 = {0xE6: 'and', 0xEE: 'eor', 0xF6: 'ora'}[op]
                hflag = 0x20 if op == 0xE6 else 0x00
                nz = self._u('nz')
                self.emit(
                    f'    lda GB_A\n    {op6502} #${insn.imm8:02X}\n    sta GB_A\n'
                    f'    tax\n    lda #${hflag:02X}\n    txa\n    bne {nz}\n'
                    f'    lda #${hflag | 0x80:02X}\n{nz}:\n    sta GB_F'
                ) if False else self.emit(
                    f'    lda GB_A\n    {op6502} #${insn.imm8:02X}\n    sta GB_A\n'
                    f'    lda #${hflag:02X}\n    ldx GB_A\n    bne {nz}\n'
                    f'    ora #$80\n{nz}:\n    sta GB_F'
                )
                return
            if op == 0xFE:  # CP d8
                nob = self._u('nob')
                nz = self._u('nz')
                self.emit(
                    f'    lda GB_A\n    cmp #${insn.imm8:02X}\n    php\n'
                    f'    lda #$40\n    bcs {nob}\n    ora #$10\n{nob}:\n'
                    f'    plp\n    bne {nz}\n    ora #$80\n{nz}:\n    sta GB_F'
                )
                return
            if op >= 0xC0:
                self.emit(f'    lda #${insn.imm8:02X}')
            else:
                self._load_r8(op & 7)
            self.emit(f'    jsr GbAlu_{ALU_OPS[alu]}')
            return
        # Rotate A (RLCA/RRCA/RLA/RRA)
        if op in (0x07, 0x0F, 0x17, 0x1F):
            names = {0x07: 'GbRlca', 0x0F: 'GbRrca', 0x17: 'GbRla', 0x1F: 'GbRra'}
            self.emit(f'    jsr {names[op]}')
            return
        # DAA, CPL, SCF, CCF
        if op == 0x27:
            self.emit('    jsr GbDaa')
            return
        if op == 0x2F:
            self.emit('    lda GB_A\n    eor #$FF\n    sta GB_A\n    lda GB_F\n    ora #$60\n    sta GB_F')
            return
        if op == 0x37:
            self.emit('    lda GB_F\n    and #$80\n    ora #$10\n    sta GB_F')
            return
        if op == 0x3F:
            self.emit('    lda GB_F\n    and #$90\n    eor #$10\n    sta GB_F')
            return
        # PUSH / POP
        if op in (0xC5, 0xD5, 0xE5, 0xF5):
            rp = (op >> 4) & 3
            hi, lo = (('GB_B', 'GB_C'), ('GB_D', 'GB_E'), ('GB_H', 'GB_L'), ('GB_A', 'GB_F'))[rp]
            self.emit(f'    lda {hi}')
            self._emit_push_a()
            self.emit(f'    lda {lo}')
            self._emit_push_a()
            return
        if op in (0xC1, 0xD1, 0xE1, 0xF1):
            rp = (op >> 4) & 3
            hi, lo = (('GB_B', 'GB_C'), ('GB_D', 'GB_E'), ('GB_H', 'GB_L'), ('GB_A', 'GB_F'))[rp]
            self._emit_pop_a()
            self.emit(f'    sta {lo}')
            self._emit_pop_a()
            self.emit(f'    sta {hi}')
            return
        # Jumps / Calls / Returns
        if op == 0xC3:
            self._emit_jmp(call_target_name(b, insn.imm16))
            return
        if op in (0xC2, 0xCA, 0xD2, 0xDA):
            cc = (op >> 3) & 3
            self._emit_cc_branch(cc, call_target_name(b, insn.imm16))
            return
        if op == 0x18:
            self._emit_jmp(lbl_name(b, insn.rel_target))
            return
        if op in (0x20, 0x28, 0x30, 0x38):
            cc = (op >> 3) & 3
            self._emit_cc_branch(cc, lbl_name(b, insn.rel_target))
            return
        if op == 0xCD:
            self._emit_jsr(call_target_name(b, insn.imm16))
            return
        if op in (0xC4, 0xCC, 0xD4, 0xDC):
            cc = (op >> 3) & 3
            skip = self._u('callcc')
            flag_bit = 0x80 if cc < 2 else 0x10
            want_set = cc in (1, 3)
            self.emit(f'    lda GB_F\n    and #${flag_bit:02X}')
            self.emit(f'    {"beq" if want_set else "bne"} {skip}')
            self._emit_jsr(call_target_name(b, insn.imm16))
            self.emit(f'{skip}:')
            return
        if op == 0xC9 or op == 0xD9:
            if op == 0xD9:
                self.emit('    lda #$01\n    sta GB_IME')
            self.emit('    rts')
            return
        if op in (0xC0, 0xC8, 0xD0, 0xD8):
            cc = (op >> 3) & 3
            skip = self._u('retcc')
            flag_bit = 0x80 if cc < 2 else 0x10
            want_set = cc in (1, 3)
            self.emit(f'    lda GB_F\n    and #${flag_bit:02X}')
            self.emit(f'    {"beq" if want_set else "bne"} {skip}')
            self.emit('    rts')
            self.emit(f'{skip}:')
            return
        if op == 0xEF:  # RST $28 jump table
            tbl = self.rst28_tables.get(key, [])
            if tbl:
                tbl_bank_lbl = self._u('rst28_bnk')
                tbl_lo_lbl = self._u('rst28_lo')
                tbl_hi_lbl = self._u('rst28_hi')
                self.emit('    ldx GB_A')
                self.emit(f'    lda {tbl_bank_lbl}, x')
                self.emit('    cmp #30')
                skip_sw = self._u('r28_sw')
                self.emit(f'    beq {skip_sw}')
                self.emit('    sta CUR_CODE_BANK')
                self.emit('    ldy #$07\n    sty $8000\n    sta $8001')
                self.emit(f'{skip_sw}:')
                self.emit(f'    lda {tbl_lo_lbl}, x\n    sta GB_JMP_L')
                self.emit(f'    lda {tbl_hi_lbl}, x\n    sta GB_JMP_H')
                self.emit('    jmp (GB_JMP_L)')
                self.emit(f'{tbl_bank_lbl}:')
                for t in tbl:
                    tb = self.label_to_bank.get(lbl_name(b, t), 30)
                    self.emit(f'    .byte {tb}')
                self.emit(f'{tbl_lo_lbl}:')
                for t in tbl:
                    self.emit(f'    .byte <{lbl_name(b, t)}')
                self.emit(f'{tbl_hi_lbl}:')
                for t in tbl:
                    self.emit(f'    .byte >{lbl_name(b, t)}')
            else:
                self.emit('    rts ; unparsed RST 28')
            return
        if op == 0xFF:
            self.emit('    rts ; RST 38 guard')
            return
        if op in (0xC7, 0xCF, 0xD7, 0xDF, 0xE7, 0xF7):
            self._emit_jsr(lbl_name(0, op & 0x38))
            return
        # CB prefix
        if op == 0xCB:
            cb = insn.cb_op
            r = cb & 7
            grp = cb >> 6
            bit_or_rot = (cb >> 3) & 7
            self._load_r8(r)
            if grp == 0:  # Rot/shift
                self.emit(f'    jsr GbCb_{CB_ROT_OPS[bit_or_rot]}')
                self._store_r8(r)
            elif grp == 1:  # BIT b, r
                self.emit(f'    and #${1 << bit_or_rot:02X}')
                self._emit_set_zn_from_a(n_flag=False, h_flag=True)
            elif grp == 2:  # RES b, r
                self.emit(f'    and #${(~(1 << bit_or_rot)) & 0xFF:02X}')
                self._store_r8(r)
            elif grp == 3:  # SET b, r
                self.emit(f'    ora #${1 << bit_or_rot:02X}')
                self._store_r8(r)
            return

        # Fallback comment for unhandled opcodes (LD SP, HL, etc.)
        self.emit(f'    ; TODO unhandled GB op ${op:02X} at {b}:{insn.addr:04X}')
