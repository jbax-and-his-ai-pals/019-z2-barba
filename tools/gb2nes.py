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
        insns: dict[tuple[int, int], GbInsn] | None = None,
    ) -> None:
        self.hooks = hooks or {}
        self.rst28_tables = rst28_tables or {}
        self.label_to_bank = label_to_bank or {}
        self._label_to_hook: dict[str, str] = {lbl_name(*k): h for k, h in self.hooks.items()}
        self.insns = insns
        self.cur_bank = 30
        self.lines: list[str] = []
        self._uid = 0
        self._skip_next = False
        self._hl_h: int | None = None
        self._hl_l: int | None = None
        self._bc_h: int | None = None
        self._bc_l: int | None = None
        self._de_h: int | None = None
        self._de_l: int | None = None
        self._a_const: int | None = None
        self._gb_bank: int | None = None
        self._expected_next: tuple[int, int] | None = None
        self._bank_clobbers: set[tuple[int, int]] = set()
        self._call_kills: dict[tuple[int, int], tuple[bool, bool, bool]] = {}
        if self.insns:
            self._build_call_summaries()

    def _reset_const_state(self) -> None:
        self._hl_h = None
        self._hl_l = None
        self._bc_h = None
        self._bc_l = None
        self._de_h = None
        self._de_l = None
        self._a_const = None
        self._gb_bank = None

    @staticmethod
    def _nes_ram_addr(gb_addr: int) -> int | None:
        if 0xC000 <= gb_addr <= 0xDAFF:
            return 0x6000 + (gb_addr - 0xC000)
        if 0xDF00 <= gb_addr <= 0xDFFF:
            return 0x7D00 + (gb_addr & 0xFF)
        if 0xFE00 <= gb_addr <= 0xFE9F:
            return 0x0500 + (gb_addr & 0xFF)
        if 0xFF80 <= gb_addr <= 0xFFFF:
            return 0x0380 + (gb_addr & 0x7F)
        return None

    @staticmethod
    def _nes_read_addr(gb_addr: int) -> int | None:
        nes = GbTo6502Emitter._nes_ram_addr(gb_addr)
        if nes is not None:
            return nes
        if 0x9800 <= gb_addr <= 0x99FF:
            return 0x0600 + (gb_addr - 0x9800)
        if 0x9A00 <= gb_addr <= 0x9BFF:
            return 0x7B00 + (gb_addr - 0x9A00)
        return None

    def _const_hl_ram(self) -> int | None:
        if self._hl_h is not None and self._hl_l is not None:
            return self._nes_ram_addr((self._hl_h << 8) | self._hl_l)
        return None

    def _const_hl_read(self) -> int | None:
        if self._hl_h is not None and self._hl_l is not None:
            return self._nes_read_addr((self._hl_h << 8) | self._hl_l)
        return None

    def _emit_jmp(self, label: str) -> None:
        hook = self._label_to_hook.get(label)
        if hook:
            self.emit(f'    jmp {hook}')
            return
        tb = self.label_to_bank.get(label, 30)
        if tb == 30 or tb == self.cur_bank:
            self.emit(f'    jmp {label}')
        else:
            # Use GbFarCall + rts so R7/CUR_CODE_BANK is always restored to the caller's bank
            self.emit(f'    jsr GbFarCall\n    .byte {tb}\n    .word {label}\n    rts')

    def _emit_jsr(self, label: str) -> None:
        hook = self._label_to_hook.get(label)
        if hook:
            self.emit(f'    jsr {hook}')
            return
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

    def _load_indirect_rr(
        self, hi: str, lo: str, slow_fn: str, c_h: int | None = None, c_l: int | None = None
    ) -> None:
        """Fast-path LD A, (BC)/(DE) for constant RAM or WRAM $C0-$DA / sound RAM $DF."""
        if c_h is not None and c_l is not None:
            nes = self._nes_read_addr((c_h << 8) | c_l)
            if nes is not None:
                self.emit(f'    lda ${nes:04X}\n    sta GB_A')
                return
        if c_h is not None and (0xC0 <= c_h <= 0xDA or c_h == 0xDF):
            hi_nes = (c_h - 0x60) if c_h <= 0xDA else 0x7D
            self.emit(f'    lda #${hi_nes:02X}\n    sta GB_PTR_H\n    lda {lo}\n    sta GB_PTR_L\n    lda (GB_PTR_L), y\n    sta GB_A')
            return
        if self.cur_bank != 30:
            slow = self._u('rr_s')
            wram = self._u('rr_w')
            sethi = self._u('rr_h')
            done = self._u('rr_d')
            self.emit(
                f'    lda {hi}\n    cmp #$C0\n    bcc {slow}\n    cmp #$DB\n    bcc {wram}\n'
                f'    cmp #$DF\n    bne {slow}\n    lda #$7D\n    bne {sethi}\n'
                f'{wram}:\n    sbc #$5F\n'
                f'{sethi}:\n    sta GB_PTR_H\n    lda {lo}\n    sta GB_PTR_L\n'
                f'    lda (GB_PTR_L), y\n    jmp {done}\n'
                f'{slow}:\n    jsr {slow_fn}\n{done}:\n    sta GB_A'
            )
        else:
            self.emit(f'    jsr {slow_fn}\n    sta GB_A')

    def _store_indirect_rr(
        self, hi: str, lo: str, slow_fn: str, c_h: int | None = None, c_l: int | None = None
    ) -> None:
        if c_h is not None and c_l is not None:
            nes = self._nes_ram_addr((c_h << 8) | c_l)
            if nes is not None:
                self.emit(f'    lda GB_A\n    sta ${nes:04X}')
                return
        if c_h is not None and (0xC0 <= c_h <= 0xDA or c_h == 0xDF):
            hi_nes = (c_h - 0x60) if c_h <= 0xDA else 0x7D
            self.emit(f'    lda #${hi_nes:02X}\n    sta GB_PTR_H\n    lda {lo}\n    sta GB_PTR_L\n    lda GB_A\n    sta (GB_PTR_L), y')
            return
        if self.cur_bank != 30:
            slow = self._u('rw_s')
            wram = self._u('rw_w')
            sethi = self._u('rw_h')
            done = self._u('rw_d')
            self.emit(
                f'    lda {hi}\n    cmp #$C0\n    bcc {slow}\n    cmp #$DB\n    bcc {wram}\n'
                f'    cmp #$DF\n    bne {slow}\n    lda #$7D\n    bne {sethi}\n'
                f'{wram}:\n    sbc #$5F\n'
                f'{sethi}:\n    sta GB_PTR_H\n    lda {lo}\n    sta GB_PTR_L\n'
                f'    lda GB_A\n    sta (GB_PTR_L), y\n    jmp {done}\n'
                f'{slow}:\n    lda GB_A\n    jsr {slow_fn}\n{done}:'
            )
        else:
            self.emit(f'    lda GB_A\n    jsr {slow_fn}')

    def _load_r8(self, r_idx: int) -> None:
        if r_idx == 6:  # (HL) — relies on global Y == 0 invariant
            nes = self._const_hl_read()
            if nes is not None:
                self.emit(f'    lda ${nes:04X}')
                return
            if self._hl_h is not None and (0xC0 <= self._hl_h <= 0xDA or self._hl_h == 0xDF):
                hi_nes = (self._hl_h - 0x60) if self._hl_h <= 0xDA else 0x7D
                self.emit(f'    lda #${hi_nes:02X}\n    sta GB_PTR_H\n    lda GB_L\n    sta GB_PTR_L\n    lda (GB_PTR_L), y')
                return
            if self.cur_bank != 30:
                slow = self._u('hlr_s')
                wram = self._u('hlr_w')
                sethi = self._u('hlr_h')
                done = self._u('hlr_d')
                self.emit(
                    f'    lda GB_H\n    cmp #$C0\n    bcc {slow}\n    cmp #$DB\n    bcc {wram}\n'
                    f'    cmp #$DF\n    bne {slow}\n    lda #$7D\n    bne {sethi}\n'
                    f'{wram}:\n    sbc #$5F\n'
                    f'{sethi}:\n    sta GB_PTR_H\n    lda GB_L\n    sta GB_PTR_L\n'
                    f'    lda (GB_PTR_L), y\n    jmp {done}\n'
                    f'{slow}:\n    jsr GbReadHL\n{done}:'
                )
            else:
                self.emit('    jsr GbReadHL')
        else:
            self.emit(f'    lda {self._reg_zp(r_idx)}')

    def _store_r8(self, r_idx: int) -> None:
        if r_idx == 6:  # (HL) — relies on global Y == 0 invariant
            nes = self._const_hl_ram()
            if nes is not None:
                self.emit(f'    sta ${nes:04X}')
                return
            if self._hl_h is not None and (0xC0 <= self._hl_h <= 0xDA or self._hl_h == 0xDF):
                hi_nes = (self._hl_h - 0x60) if self._hl_h <= 0xDA else 0x7D
                self.emit(f'    tax\n    lda #${hi_nes:02X}\n    sta GB_PTR_H\n    lda GB_L\n    sta GB_PTR_L\n    txa\n    sta (GB_PTR_L), y')
                return
            if self.cur_bank != 30:
                slow = self._u('hlw_s')
                wram = self._u('hlw_w')
                sethi = self._u('hlw_h')
                done = self._u('hlw_d')
                self.emit(
                    f'    tax\n    lda GB_H\n    cmp #$C0\n    bcc {slow}\n    cmp #$DB\n    bcc {wram}\n'
                    f'    cmp #$DF\n    bne {slow}\n    lda #$7D\n    bne {sethi}\n'
                    f'{wram}:\n    sbc #$5F\n'
                    f'{sethi}:\n    sta GB_PTR_H\n    lda GB_L\n    sta GB_PTR_L\n'
                    f'    txa\n    sta (GB_PTR_L), y\n    jmp {done}\n'
                    f'{slow}:\n    txa\n    jsr GbWriteHL\n{done}:'
                )
            else:
                self.emit('    jsr GbWriteHL')
        else:
            self.emit(f'    sta {self._reg_zp(r_idx)}')

    def _emit_rmw_hl(self, op6502: str, imm_byte: int | None, need_z: bool = False) -> None:
        """Read-modify-write (HL) in one WRAM/$DF lookup (or direct abs if constant)."""
        nes = self._const_hl_ram()
        if nes is not None:
            if op6502 == 'inc':
                self.emit(f'    inc ${nes:04X}')
            elif op6502 == 'dec':
                self.emit(f'    dec ${nes:04X}')
            else:
                self.emit(f'    lda ${nes:04X}\n    {op6502} #${imm_byte:02X}\n    sta ${nes:04X}')
            return
        if self._hl_h is not None and (0xC0 <= self._hl_h <= 0xDA or self._hl_h == 0xDF):
            hi_nes = (self._hl_h - 0x60) if self._hl_h <= 0xDA else 0x7D
            self.emit(f'    lda #${hi_nes:02X}\n    sta GB_PTR_H\n    lda GB_L\n    sta GB_PTR_L\n    lda (GB_PTR_L), y')
            if op6502 == 'inc':
                self.emit('    clc\n    adc #$01')
            elif op6502 == 'dec':
                self.emit('    sec\n    sbc #$01')
            else:
                self.emit(f'    {op6502} #${imm_byte:02X}')
            self.emit('    sta (GB_PTR_L), y')
            return
        if self.cur_bank != 30:
            slow = self._u('rmw_s')
            wram = self._u('rmw_w')
            sethi = self._u('rmw_h')
            done = self._u('rmw_d')
            self.emit(
                f'    lda GB_H\n    cmp #$C0\n    bcc {slow}\n    cmp #$DB\n    bcc {wram}\n'
                f'    cmp #$DF\n    bne {slow}\n    lda #$7D\n    bne {sethi}\n'
                f'{wram}:\n    sbc #$5F\n'
                f'{sethi}:\n    sta GB_PTR_H\n    lda GB_L\n    sta GB_PTR_L\n    lda (GB_PTR_L), y'
            )
            if op6502 == 'inc':
                self.emit('    clc\n    adc #$01')
            elif op6502 == 'dec':
                self.emit('    sec\n    sbc #$01')
            else:
                self.emit(f'    {op6502} #${imm_byte:02X}')
            self.emit(f'    sta (GB_PTR_L), y\n    jmp {done}\n{slow}:\n    jsr GbReadHL')
            if op6502 == 'inc':
                self.emit('    clc\n    adc #$01')
            elif op6502 == 'dec':
                self.emit('    sec\n    sbc #$01')
            else:
                self.emit(f'    {op6502} #${imm_byte:02X}')
            if need_z:
                self.emit(f'    pha\n    jsr GbWriteHL\n    pla\n{done}:')
            else:
                self.emit(f'    jsr GbWriteHL\n{done}:')
            return
        self.emit('    jsr GbReadHL')
        if op6502 == 'inc':
            self.emit('    clc\n    adc #$01')
        elif op6502 == 'dec':
            self.emit('    sec\n    sbc #$01')
        else:
            self.emit(f'    {op6502} #${imm_byte:02X}')
        if need_z:
            self.emit('    pha\n    jsr GbWriteHL\n    pla')
        else:
            self.emit('    jsr GbWriteHL')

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

    def _build_call_summaries(self) -> None:
        """Compute straight-line flag kill summaries (kz, kc, knh) before any read for CALL targets."""
        assert self.insns is not None
        call_targets: set[tuple[int, int]] = set()
        for k, ins in self.insns.items():
            if ins.op == 0xCD:
                b = k[0]
                t = (0 if ins.imm16 < 0x4000 else b, ins.imm16)
                if t in self.insns and t not in self.hooks:
                    call_targets.add(t)
        for t in call_targets:
            cur = t
            kz = kc = knh = False
            rz = rc = rnh = False
            for _ in range(12):
                if cur not in self.insns or cur in self.hooks:
                    break
                ins = self.insns[cur]
                op, cb = ins.op, ins.cb_op
                if op in (0x20, 0x28, 0xC0, 0xC2, 0xC4, 0xC8, 0xCA, 0xCC):
                    if not kz:
                        rz = True
                elif op in (0x30, 0x38, 0xD0, 0xD2, 0xD4, 0xD8, 0xDA, 0xDC):
                    if not kc:
                        rc = True
                elif op in (0x17, 0x1F, 0x3F) or (0x88 <= op <= 0x8F) or (0x98 <= op <= 0x9F) or op in (0xCE, 0xDE) or (op == 0xCB and 0x10 <= cb <= 0x1F):
                    if not kc:
                        rc = True
                elif op in (0x27, 0xF5, 0xC9, 0xD9, 0xCD, 0xE9, 0xEF, 0x76, 0xFF, 0xC7, 0xCF, 0xD7, 0xDF, 0xE7, 0xF7):
                    break
                if (0x80 <= op <= 0xBF) or op in (0xC6, 0xCE, 0xD6, 0xDE, 0xE6, 0xEE, 0xF6, 0xFE, 0x07, 0x0F, 0x17, 0x1F) or (op == 0xCB and cb < 0x40):
                    if not rz: kz = True
                    if not rc: kc = True
                    if not rnh: knh = True
                elif op in (0x04, 0x0C, 0x14, 0x1C, 0x24, 0x2C, 0x34, 0x3C, 0x05, 0x0D, 0x15, 0x1D, 0x25, 0x2D, 0x35, 0x3D) or (op == 0xCB and 0x40 <= cb <= 0x7F):
                    if not rz: kz = True
                    if not rnh: knh = True
                elif op in (0x09, 0x19, 0x29, 0x39, 0x37, 0x3F):
                    if not rc: kc = True
                    if not rnh: knh = True
                elif op == 0x2F:
                    if not rnh: knh = True
                if kz and kc and knh:
                    break
                cbk = cur[0]
                if op == 0x18:
                    cur = (0 if ins.rel_target < 0x4000 else cbk, ins.rel_target)
                elif op == 0xC3:
                    cur = (0 if ins.imm16 < 0x4000 else cbk, ins.imm16)
                elif op in (0x20, 0x28, 0x30, 0x38, 0xC2, 0xCA, 0xD2, 0xDA, 0xC0, 0xC4, 0xC8, 0xCC, 0xD0, 0xD4, 0xD8, 0xDC):
                    break
                else:
                    na = ins.addr + ins.length
                    cur = (0 if na < 0x4000 else cbk, na)
            self._call_kills[t] = (kz and not rz, kc and not rc, knh and not rnh)
        for hk, hname in self.hooks.items():
            # 2CDC/2CE2/2CEE/2CF4 read C flag into GB_F; all others overwrite/kill all flags
            if hname in ('SmlHook_2CDC', 'SmlHook_2CE2', 'SmlHook_2CEE', 'SmlHook_2CF4'):
                self._call_kills[hk] = (True, False, True)
            else:
                self._call_kills[hk] = (True, True, True)
        # Mark any function whose call tree might write MBC1 ROM bank ($2000-$3FFF)
        adj_rev: dict[tuple[int, int], list[tuple[int, int]]] = {}
        seeds: list[tuple[int, int]] = []
        # Map each instruction key to owning function roots conservatively by scanning CALL callers
        caller_of: dict[tuple[int, int], set[tuple[int, int]]] = {}
        for k, ins in self.insns.items():
            b = k[0]
            if ins.op == 0xEA and 0x2000 <= ins.imm16 <= 0x3FFF:
                seeds.append(k)
            elif ins.op == 0xCD:
                t = (0 if ins.imm16 < 0x4000 else b, ins.imm16)
                caller_of.setdefault(t, set()).add(k)
        # Wait: checking direct `b != 0` vs `b == 0`: in SML Bank 1..3 never write $2000..$3FFF;
        # walk backwards over linear instruction predecessors + callers within <= 200 steps.
        seen_clob = set(seeds)
        q = list(seeds)
        while q:
            cur = q.pop()
            if cur in caller_of:
                for ck in caller_of[cur]:
                    if ck not in seen_clob:
                        seen_clob.add(ck)
                        q.append(ck)
            # Also walk back along fixed-size fallthrough? Better: per-CALL check walks forward <=64 insns
        self._bank_clobbers = seen_clob

    def _call_writes_bank(self, target: tuple[int, int]) -> bool:
        """Return True if calling `target` might switch GB_BANK (MBC1 $2000-$3FFF)."""
        if target in self.hooks or target[0] != 0:
            # SmlHooks and Bank 1..3 routines never switch GB_BANK
            return False
        if not self.insns or target not in self.insns:
            return True
        seen: set[tuple[int, int]] = set()
        stack = [target]
        while stack:
            cur = stack.pop()
            if cur in seen or len(seen) > 128:
                if len(seen) > 128:
                    return True
                continue
            if cur not in self.insns:
                return True
            seen.add(cur)
            ins = self.insns[cur]
            op = ins.op
            b = cur[0]
            if op == 0xEA and 0x2000 <= ins.imm16 <= 0x3FFF:
                return True
            if op in (0xEF, 0xE9, 0xFF):
                return True
            if op == 0xCD:
                t = (0 if ins.imm16 < 0x4000 else b, ins.imm16)
                if t not in seen:
                    stack.append(t)
            if op == 0x18:
                stack.append((0 if ins.rel_target < 0x4000 else b, ins.rel_target))
            elif op == 0xC3:
                stack.append((0 if ins.imm16 < 0x4000 else b, ins.imm16))
            elif op in (0x20, 0x28, 0x30, 0x38):
                stack.append((0 if ins.rel_target < 0x4000 else b, ins.rel_target))
                na = ins.addr + ins.length
                stack.append((0 if na < 0x4000 else b, na))
            elif op in (0xC2, 0xCA, 0xD2, 0xDA):
                stack.append((0 if ins.imm16 < 0x4000 else b, ins.imm16))
                na = ins.addr + ins.length
                stack.append((0 if na < 0x4000 else b, na))
            elif op not in (0xC9, 0xD9):
                na = ins.addr + ins.length
                stack.append((0 if na < 0x4000 else b, na))
        return False

    def _walk_flags_live(self, start_key: tuple[int, int]) -> tuple[bool, bool, bool]:
        """Return (need_z, need_c, need_nh) for flags live starting AT `start_key`."""
        if not self.insns:
            return (True, True, True)
        need_z = False
        need_c = False
        need_nh = False
        stack: list[tuple[tuple[int, int], bool, bool, bool, int]] = [(start_key, True, True, True, 0)]
        seen: set[tuple[tuple[int, int], bool, bool, bool]] = set()
        while stack:
            cur, az, ac, anh, depth = stack.pop()
            if not (az or ac or anh):
                continue
            if cur in self.hooks:
                kz, kc, knh = self._call_kills.get(cur, (False, False, False))
                if not kz and az:
                    need_z = True
                if not kc and ac:
                    need_c = True
                if not knh and anh:
                    need_nh = True
                continue
            if depth >= 18 or cur not in self.insns:
                need_z = need_z or az
                need_c = need_c or ac
                need_nh = need_nh or anh
                continue
            state = (cur, az, ac, anh)
            if state in seen:
                continue
            seen.add(state)
            ins = self.insns[cur]
            op = ins.op
            cb = ins.cb_op
            cbank = cur[0]
            # Reads
            if op in (0x20, 0x28, 0xC0, 0xC2, 0xC4, 0xC8, 0xCA, 0xCC):
                if az:
                    need_z = True
            elif op in (0x30, 0x38, 0xD0, 0xD2, 0xD4, 0xD8, 0xDA, 0xDC):
                if ac:
                    need_c = True
            elif op in (0x17, 0x1F, 0x3F) or (0x88 <= op <= 0x8F) or (0x98 <= op <= 0x9F) or op in (0xCE, 0xDE):
                if ac:
                    need_c = True
            elif op == 0xCB and 0x10 <= cb <= 0x1F:
                if ac:
                    need_c = True
            elif op == 0xCD:
                t = (0 if ins.imm16 < 0x4000 else cbank, ins.imm16)
                kz, kc, knh = self._call_kills.get(t, (False, False, False))
                if not kz and az:
                    need_z = True
                if not kc and ac:
                    need_c = True
                if not knh and anh:
                    need_nh = True
                az = False
                ac = False
                anh = False
                continue
            elif op in (0x27, 0xF5, 0xC9, 0xD9, 0xE9, 0xEF, 0x76, 0xFF, 0xC7, 0xCF, 0xD7, 0xDF, 0xE7, 0xF7,
                        0xC0, 0xC4, 0xC8, 0xCC, 0xD0, 0xD4, 0xD8, 0xDC):
                need_z = need_z or az
                need_c = need_c or ac
                need_nh = need_nh or anh
                continue
            # Kills
            if (0x80 <= op <= 0xBF) or op in (0xC6, 0xCE, 0xD6, 0xDE, 0xE6, 0xEE, 0xF6, 0xFE, 0x07, 0x0F, 0x17, 0x1F) or (op == 0xCB and cb < 0x40):
                az = ac = anh = False
            elif op in (0x04, 0x0C, 0x14, 0x1C, 0x24, 0x2C, 0x34, 0x3C, 0x05, 0x0D, 0x15, 0x1D, 0x25, 0x2D, 0x35, 0x3D) or (op == 0xCB and 0x40 <= cb <= 0x7F):
                az = anh = False
            elif op in (0x09, 0x19, 0x29, 0x39, 0x37, 0x3F):
                ac = anh = False
            elif op == 0x2F:
                anh = False
            if not (az or ac or anh):
                continue
            # Successors
            if op == 0x18:
                t = (0 if ins.rel_target < 0x4000 else cbank, ins.rel_target)
                stack.append((t, az, ac, anh, depth + 1))
            elif op == 0xC3:
                t = (0 if ins.imm16 < 0x4000 else cbank, ins.imm16)
                stack.append((t, az, ac, anh, depth + 1))
            elif op in (0x20, 0x28, 0x30, 0x38):
                t = (0 if ins.rel_target < 0x4000 else cbank, ins.rel_target)
                na = ins.addr + ins.length
                ft = (0 if na < 0x4000 else cbank, na)
                stack.append((t, az, ac, anh, depth + 1))
                stack.append((ft, az, ac, anh, depth + 1))
            elif op in (0xC2, 0xCA, 0xD2, 0xDA):
                t = (0 if ins.imm16 < 0x4000 else cbank, ins.imm16)
                na = ins.addr + ins.length
                ft = (0 if na < 0x4000 else cbank, na)
                stack.append((t, az, ac, anh, depth + 1))
                stack.append((ft, az, ac, anh, depth + 1))
            else:
                na = ins.addr + ins.length
                ft = (0 if na < 0x4000 else cbank, na)
                stack.append((ft, az, ac, anh, depth + 1))
        return (need_z, need_c, need_nh)

    def _flags_live_after(self, key: tuple[int, int]) -> tuple[bool, bool, bool]:
        """Return (need_z, need_c, need_nh) for flags live immediately after `key`."""
        if not self.insns or key not in self.insns:
            return (True, True, True)
        ins0 = self.insns[key]
        na = ins0.addr + ins0.length
        return self._walk_flags_live((0 if na < 0x4000 else key[0], na))

    def _fusable_branch(
        self, key: tuple[int, int], targets: set[tuple[int, int]], allow_taken_flags: bool = False
    ) -> tuple[GbInsn, str, int, tuple[bool, bool, bool], tuple[bool, bool, bool]] | None:
        """If next insn is unfused JR/JP cc, return (nins, tlabel, cc, ft_live, t_live)."""
        if not self.insns:
            return None
        ins = self.insns[key]
        b = key[0]
        na = ins.addr + ins.length
        nkey = (0 if na < 0x4000 else b, na)
        if nkey in targets or nkey in self.hooks or nkey not in self.insns:
            return None
        if self.label_to_bank.get(lbl_name(*nkey), self.cur_bank) != self.cur_bank:
            return None
        nins = self.insns[nkey]
        nop = nins.op
        if nop in (0x20, 0x28, 0x30, 0x38):
            tlabel = lbl_name(b, nins.rel_target)
            tkey = (0 if nins.rel_target < 0x4000 else b, nins.rel_target)
        elif nop in (0xC2, 0xCA, 0xD2, 0xDA):
            tlabel = call_target_name(b, nins.imm16)
            tkey = (0 if nins.imm16 < 0x4000 else b, nins.imm16)
        else:
            return None
        if self.label_to_bank.get(tlabel, self.cur_bank) != self.cur_bank:
            return None
        tz, tc, tnh = self._walk_flags_live(tkey)
        if not allow_taken_flags and (tz or tc or tnh):
            return None
        ft_live = self._flags_live_after(nkey)
        return (nins, tlabel, (nop >> 3) & 3, ft_live, (tz, tc, tnh))

    def _fusable_ret_cc(
        self, key: tuple[int, int], targets: set[tuple[int, int]]
    ) -> tuple[int, tuple[bool, bool, bool]] | None:
        """If next insn is unfused RET cc (C0/C8/D0/D8), return (cc, ft_live)."""
        if not self.insns:
            return None
        ins = self.insns[key]
        b = key[0]
        na = ins.addr + ins.length
        nkey = (0 if na < 0x4000 else b, na)
        if nkey in targets or nkey in self.hooks or nkey not in self.insns:
            return None
        if self.label_to_bank.get(lbl_name(*nkey), self.cur_bank) != self.cur_bank:
            return None
        nins = self.insns[nkey]
        if nins.op not in (0xC0, 0xC8, 0xD0, 0xD8):
            return None
        ft_live = self._flags_live_after(nkey)
        return ((nins.op >> 3) & 3, ft_live)

    def _emit_fused_z_branch(
        self, cc: int, tlabel: str, ft_live: tuple[bool, bool, bool] = (False, False, False),
        n_flag: bool = False, h_flag: bool | None = None,
    ) -> None:
        skip = self._u('fz')
        self.emit(f'    {"beq" if cc == 0 else "bne"} {skip}')
        self._emit_jmp(tlabel)
        self.emit(f'{skip}:')
        if ft_live[0] or ft_live[2]:
            # At fallthrough, Z is statically known: cc==0 (JR NZ) -> Z=1; cc==1 (JR Z) -> Z=0
            zbit = 0x80 if cc == 0 else 0x00
            keep = 0x10 | (0x20 if h_flag is None else 0x00)
            base = zbit | (0x40 if n_flag else 0x00) | (0x20 if h_flag is True else 0x00)
            self.emit(f'    lda GB_F\n    and #${keep:02X}\n    ora #${base:02X}\n    sta GB_F')

    def _update_const_after(self, insn: GbInsn, b: int) -> None:
        """Maintain straight-line constant HL, A, and GB_BANK across sequential instructions."""
        op = insn.op
        if op in (0x00, 0xF3, 0xFB):
            return
        if op == 0x21:  # LD HL, d16
            self._hl_h = (insn.imm16 >> 8) & 0xFF
            self._hl_l = insn.imm16 & 0xFF
            return
        if op == 0x01:  # LD BC, d16
            self._bc_h = (insn.imm16 >> 8) & 0xFF
            self._bc_l = insn.imm16 & 0xFF
            return
        if op == 0x11:  # LD DE, d16
            self._de_h = (insn.imm16 >> 8) & 0xFF
            self._de_l = insn.imm16 & 0xFF
            return
        if op == 0x31:  # LD SP, d16
            return
        if op in (0x02, 0x12, 0xEA, 0xE0, 0xE2):  # Stores leaving A/B/C/D/E/H/L unchanged
            return
        if op == 0x3E:  # LD A, d8
            self._a_const = insn.imm8
            return
        if op == 0xAF:  # XOR A
            self._a_const = 0
            return
        if op == 0x06:  # LD B, d8
            self._bc_h = insn.imm8
            return
        if op == 0x0E:  # LD C, d8
            self._bc_l = insn.imm8
            return
        if op == 0x16:  # LD D, d8
            self._de_h = insn.imm8
            return
        if op == 0x1E:  # LD E, d8
            self._de_l = insn.imm8
            return
        if op == 0x26:  # LD H, d8
            self._hl_h = insn.imm8
            return
        if op == 0x2E:  # LD L, d8
            self._hl_l = insn.imm8
            return
        if op == 0x36:  # LD (HL), d8
            return
        if op == 0x03:  # INC BC
            if self._bc_h is not None and self._bc_l is not None:
                v = (((self._bc_h << 8) | self._bc_l) + 1) & 0xFFFF
                self._bc_h, self._bc_l = (v >> 8) & 0xFF, v & 0xFF
            return
        if op == 0x0B:  # DEC BC
            if self._bc_h is not None and self._bc_l is not None:
                v = (((self._bc_h << 8) | self._bc_l) - 1) & 0xFFFF
                self._bc_h, self._bc_l = (v >> 8) & 0xFF, v & 0xFF
            return
        if op == 0x13:  # INC DE
            if self._de_h is not None and self._de_l is not None:
                v = (((self._de_h << 8) | self._de_l) + 1) & 0xFFFF
                self._de_h, self._de_l = (v >> 8) & 0xFF, v & 0xFF
            return
        if op == 0x1B:  # DEC DE
            if self._de_h is not None and self._de_l is not None:
                v = (((self._de_h << 8) | self._de_l) - 1) & 0xFFFF
                self._de_h, self._de_l = (v >> 8) & 0xFF, v & 0xFF
            return
        if op == 0x23:  # INC HL
            if self._hl_h is not None and self._hl_l is not None:
                v = (((self._hl_h << 8) | self._hl_l) + 1) & 0xFFFF
                self._hl_h, self._hl_l = (v >> 8) & 0xFF, v & 0xFF
            return
        if op == 0x2B:  # DEC HL
            if self._hl_h is not None and self._hl_l is not None:
                v = (((self._hl_h << 8) | self._hl_l) - 1) & 0xFFFF
                self._hl_h, self._hl_l = (v >> 8) & 0xFF, v & 0xFF
            return
        if op in (0x33, 0x3B):  # INC/DEC SP
            return
        if op == 0x22 or op == 0x2A:  # LDI
            if op == 0x2A:
                self._a_const = None
            if self._hl_h is not None and self._hl_l is not None:
                v = (((self._hl_h << 8) | self._hl_l) + 1) & 0xFFFF
                self._hl_h, self._hl_l = (v >> 8) & 0xFF, v & 0xFF
            return
        if op == 0x32 or op == 0x3A:  # LDD
            if op == 0x3A:
                self._a_const = None
            if self._hl_h is not None and self._hl_l is not None:
                v = (((self._hl_h << 8) | self._hl_l) - 1) & 0xFFFF
                self._hl_h, self._hl_l = (v >> 8) & 0xFF, v & 0xFF
            return
        if op in (0x04, 0x05):
            if self._bc_h is not None:
                self._bc_h = (self._bc_h + (1 if op == 0x04 else -1)) & 0xFF
            return
        if op in (0x0C, 0x0D):
            if self._bc_l is not None:
                self._bc_l = (self._bc_l + (1 if op == 0x0C else -1)) & 0xFF
            return
        if op in (0x14, 0x15):
            if self._de_h is not None:
                self._de_h = (self._de_h + (1 if op == 0x14 else -1)) & 0xFF
            return
        if op in (0x1C, 0x1D):
            if self._de_l is not None:
                self._de_l = (self._de_l + (1 if op == 0x1C else -1)) & 0xFF
            return
        if op in (0x24, 0x25):  # INC/DEC H
            if self._hl_h is not None:
                self._hl_h = (self._hl_h + (1 if op == 0x24 else -1)) & 0xFF
            return
        if op in (0x2C, 0x2D):  # INC/DEC L
            if self._hl_l is not None:
                self._hl_l = (self._hl_l + (1 if op == 0x2C else -1)) & 0xFF
            return
        if op in (0x34, 0x35):
            return
        if op in (0xFE,) or (0xB8 <= op <= 0xBF):  # CP preserves all regs
            return
        if 0x40 <= op <= 0x7F and op != 0x76:  # LD dst, src
            dst = (op >> 3) & 7
            src = op & 7
            src_map = {7: self._a_const, 0: self._bc_h, 1: self._bc_l, 2: self._de_h, 3: self._de_l, 4: self._hl_h, 5: self._hl_l}
            src_val = src_map.get(src)
            if dst == 7:
                self._a_const = src_val
            elif dst == 0:
                self._bc_h = src_val
            elif dst == 1:
                self._bc_l = src_val
            elif dst == 2:
                self._de_h = src_val
            elif dst == 3:
                self._de_l = src_val
            elif dst == 4:
                self._hl_h = src_val
            elif dst == 5:
                self._hl_l = src_val
            return
        if op in (0xC5, 0xD5, 0xE5, 0xF5):  # PUSH preserves all regs
            return
        if op == 0xC1:  # POP BC
            self._bc_h = self._bc_l = None
            return
        if op == 0xD1:  # POP DE
            self._de_h = self._de_l = None
            return
        if op in (0x20, 0x28, 0x30, 0x38, 0xC2, 0xCA, 0xD2, 0xDA):
            return
        if op == 0xCD:
            self._hl_h = self._hl_l = None
            self._bc_h = self._bc_l = None
            self._de_h = self._de_l = None
            self._a_const = None
            cb = self._gb_bank if (b == 0 and insn.imm16 >= 0x4000 and self._gb_bank in (1, 2, 3)) else b
            t = (0 if insn.imm16 < 0x4000 else cb, insn.imm16)
            if self._call_writes_bank(t):
                self._gb_bank = None
            return
        if op == 0xCB:
            cb = insn.cb_op
            r = cb & 7
            grp = cb >> 6
            if grp == 1:  # BIT preserves all regs
                return
            if r == 7:
                self._a_const = None
            elif r == 0:
                self._bc_h = None
            elif r == 1:
                self._bc_l = None
            elif r == 2:
                self._de_h = None
            elif r == 3:
                self._de_l = None
            elif r == 4:
                self._hl_h = None
            elif r == 5:
                self._hl_l = None
            return
        # Default conservative invalidation for A (preserving B/C/D/E/H/L & GB_BANK across pure A ops)
        if op in (0x3C, 0x3D, 0x07, 0x0F, 0x17, 0x1F, 0x27, 0x2F, 0xFA, 0xF0, 0xF2, 0x0A, 0x1A, 0x7E) or (0x80 <= op <= 0xBF) or op in (0xC6, 0xCE, 0xD6, 0xDE, 0xE6, 0xEE, 0xF6):
            self._a_const = None
            return
        if op in (0x37, 0x3F):
            return
        self._reset_const_state()

    def translate_insn(self, insn: GbInsn, targets: set[tuple[int, int]]) -> None:
        key = (0 if insn.addr < 0x4000 else insn.bank, insn.addr)
        if self._skip_next:
            self._skip_next = False
            self._expected_next = (0 if insn.addr + insn.length < 0x4000 else key[0], insn.addr + insn.length)
            return
        if key in targets or self._expected_next != key:
            self._reset_const_state()
        if key in targets:
            self.emit(f'{lbl_name(*key)}:')
        if key in self.hooks:
            self.emit(f'    jmp {self.hooks[key]}')
            self._reset_const_state()
            self._expected_next = None
            return

        op = insn.op
        b = key[0]
        if op in (0xC3, 0x18, 0xC9, 0xD9, 0xE9, 0xEF, 0xFF):
            self._expected_next = None
        else:
            na = insn.addr + insn.length
            self._expected_next = (0 if na < 0x4000 else key[0], na)
        try:
            self._translate_insn_body(insn, key, targets, op, b)
        finally:
            self._update_const_after(insn, b)

    def _translate_insn_body(
        self, insn: GbInsn, key: tuple[int, int], targets: set[tuple[int, int]], op: int, b: int
    ) -> None:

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
            self._store_indirect_rr('GB_B', 'GB_C', 'GbWriteBC', self._bc_h, self._bc_l)
            return
        if op == 0x12:
            self._store_indirect_rr('GB_D', 'GB_E', 'GbWriteDE', self._de_h, self._de_l)
            return
        if op == 0x0A:
            self._load_indirect_rr('GB_B', 'GB_C', 'GbReadBC', self._bc_h, self._bc_l)
            return
        if op == 0x1A:
            self._load_indirect_rr('GB_D', 'GB_E', 'GbReadDE', self._de_h, self._de_l)
            return
        # LDI / LDD (HL), A and A, (HL)
        if op == 0x22:
            self.emit('    lda GB_A')
            self._store_r8(6)
            self._emit_inc16('GB_H', 'GB_L')
            return
        if op == 0x32:
            self.emit('    lda GB_A')
            self._store_r8(6)
            self._emit_dec16('GB_H', 'GB_L')
            return
        if op == 0x2A:
            self._load_r8(6)
            self.emit('    sta GB_A')
            self._emit_inc16('GB_H', 'GB_L')
            return
        if op == 0x3A:
            self._load_r8(6)
            self.emit('    sta GB_A')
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
                if self._a_const is not None:
                    bank = (self._a_const & 3) or 1
                    self.emit(f'    lda #${bank:02X}\n    sta GB_BANK\n    asl a\n    sta GB_BANK_X2')
                    self._gb_bank = bank
                else:
                    ok = self._u('mbc')
                    self.emit(f'    lda GB_A\n    and #$03\n    bne {ok}\n    lda #$01\n{ok}:\n    sta GB_BANK\n    asl a\n    sta GB_BANK_X2')
                    self._gb_bank = None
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
            elif a8 == 0x41:
                self.emit('    lda #$00\n    sta GB_A')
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
            hram = self._u('cwh')
            done = self._u('cwd')
            self.emit(
                f'    ldx GB_C\n    bmi {hram}\n'
                f'    stx GB_PTR_L\n    lda #$FF\n    sta GB_PTR_H\n'
                f'    lda GB_A\n    jsr GbWritePtr\n    jmp {done}\n'
                f'{hram}:\n    lda GB_A\n    sta $0300, x\n{done}:'
            )
            return
        if op == 0xF2:
            hram = self._u('crh')
            done = self._u('crd')
            self.emit(
                f'    ldx GB_C\n    bmi {hram}\n'
                f'    stx GB_PTR_L\n    lda #$FF\n    sta GB_PTR_H\n'
                f'    jsr GbReadPtr\n    jmp {done}\n'
                f'{hram}:\n    lda $0300, x\n{done}:\n    sta GB_A'
            )
            return
        # INC / DEC r8
        if op in (0x04, 0x0C, 0x14, 0x1C, 0x24, 0x2C, 0x34, 0x3C):
            r = (op >> 3) & 7
            fused = self._fusable_branch(key, targets) if r != 6 else None
            if fused and fused[2] in (0, 1):
                self.emit(f'    inc {self._reg_zp(r)}')
                self._emit_fused_z_branch(fused[2], fused[1], fused[3], n_flag=False, h_flag=False)
                self._skip_next = True
                return
            nz, _, nnh = self._flags_live_after(key)
            if r == 6:
                self._emit_rmw_hl('inc', None, need_z=bool(nz or nnh))
            else:
                z = self._reg_zp(r)
                self.emit(f'    inc {z}')
            if nz or nnh:
                self._emit_set_zn_from_a(n_flag=False, h_flag=False)
            return
        if op in (0x05, 0x0D, 0x15, 0x1D, 0x25, 0x2D, 0x35, 0x3D):
            r = (op >> 3) & 7
            fused = self._fusable_branch(key, targets) if r != 6 else None
            if fused and fused[2] in (0, 1):
                self.emit(f'    dec {self._reg_zp(r)}')
                self._emit_fused_z_branch(fused[2], fused[1], fused[3], n_flag=True, h_flag=False)
                self._skip_next = True
                return
            nz, _, nnh = self._flags_live_after(key)
            if r == 6:
                self._emit_rmw_hl('dec', None, need_z=bool(nz or nnh))
            else:
                z = self._reg_zp(r)
                self.emit(f'    dec {z}')
            if nz or nnh:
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
            _, nc_live, nnh_live = self._flags_live_after(key)
            need_f = nc_live or nnh_live
            if rp == 0:  # BC
                self.emit('    lda GB_L\n    clc\n    adc GB_C\n    sta GB_L\n    lda GB_H\n    adc GB_B\n    sta GB_H')
            elif rp == 1:  # DE
                self.emit('    lda GB_L\n    clc\n    adc GB_E\n    sta GB_L\n    lda GB_H\n    adc GB_D\n    sta GB_H')
            elif rp == 2:  # HL
                self.emit('    lda GB_L\n    asl a\n    sta GB_L\n    lda GB_H\n    rol a\n    sta GB_H')
            if need_f and rp in (0, 1, 2):
                nc = self._u('nc')
                self.emit(f'    lda GB_F\n    and #$80\n    bcc {nc}\n    ora #$10\n{nc}:\n    sta GB_F')
            return
        # ALU A, r8 (0x80..0xBF) & ALU A, d8
        if 0x80 <= op <= 0xBF or op in (0xC6, 0xCE, 0xD6, 0xDE, 0xE6, 0xEE, 0xF6, 0xFE):
            alu = (op >> 3) & 7
            # Fast-path common single-cycle register/immediate logic ops
            if op == 0xAF:  # XOR A
                nz, nc_l, nnh = self._flags_live_after(key)
                self.emit('    lda #$00\n    sta GB_A')
                if nz or nc_l or nnh:
                    self.emit('    lda #$80\n    sta GB_F')
                return
            if op in (0xA7, 0xB7):  # AND A / OR A
                fused = self._fusable_branch(key, targets)
                if fused and fused[2] in (0, 1):
                    self.emit('    lda GB_A')
                    self._emit_fused_z_branch(fused[2], fused[1], fused[3], n_flag=False, h_flag=(op == 0xA7))
                    self._skip_next = True
                    return
                f_ret = self._fusable_ret_cc(key, targets)
                if f_ret and f_ret[0] in (0, 1):
                    cc_r, (fz, _, fnh) = f_ret
                    h_bit = 0x20 if op == 0xA7 else 0x00
                    skip_r = self._u('fr')
                    self.emit(f'    ldx GB_A\n    {"beq" if cc_r == 0 else "bne"} {skip_r}')
                    if cc_r == 1:
                        self.emit(f'    lda #${0x80 | h_bit:02X}\n    sta GB_F\n    rts')
                    else:
                        self.emit(f'    lda #${h_bit:02X}\n    sta GB_F\n    rts')
                    self.emit(f'{skip_r}:')
                    if fz or fnh:
                        z_ft = 0x80 if cc_r == 0 else 0x00
                        self.emit(f'    lda GB_F\n    and #$10\n    ora #${z_ft | h_bit:02X}\n    sta GB_F')
                    self._skip_next = True
                    return
                nz, nc_l, nnh = self._flags_live_after(key)
                if nz or nc_l or nnh:
                    hval = '$20' if op == 0xA7 else '$00'
                    nz_l = self._u('nz')
                    self.emit(f'    lda #{hval}\n    ldx GB_A\n    bne {nz_l}\n    ora #$80\n{nz_l}:\n    sta GB_F')
                return
            if op in (0xE6, 0xEE, 0xF6) or (0xA0 <= op <= 0xB7 and (op & 7) != 6):  # AND/XOR/OR d8 or r8
                if op >= 0xC0:
                    op6502 = {0xE6: 'and', 0xEE: 'eor', 0xF6: 'ora'}[op]
                    operand = f'#${insn.imm8:02X}'
                    is_and = op == 0xE6
                else:
                    op6502 = {4: 'and', 5: 'eor', 6: 'ora'}[alu]
                    operand = self._reg_zp(op & 7)
                    is_and = alu == 4
                fused = self._fusable_branch(key, targets)
                if fused and fused[2] in (0, 1):
                    self.emit(f'    lda GB_A\n    {op6502} {operand}\n    sta GB_A')
                    self._emit_fused_z_branch(fused[2], fused[1], fused[3], n_flag=False, h_flag=is_and)
                    self._skip_next = True
                    return
                nz, nc_l, nnh = self._flags_live_after(key)
                self.emit(f'    lda GB_A\n    {op6502} {operand}\n    sta GB_A')
                if nz or nc_l or nnh:
                    hflag = 0x20 if is_and else 0x00
                    nz_l = self._u('nz')
                    self.emit(f'    lda #${hflag:02X}\n    ldx GB_A\n    bne {nz_l}\n    ora #$80\n{nz_l}:\n    sta GB_F')
                return
            if op == 0xFE or (0xB8 <= op <= 0xBF and (op & 7) != 6):  # CP d8 / CP r8
                operand = f'#${insn.imm8:02X}' if op == 0xFE else self._reg_zp(op & 7)
                fused = self._fusable_branch(key, targets, allow_taken_flags=True)
                if fused:
                    _, tlabel, cc, (fz, fc, fnh), (tz, tc, tnh) = fused
                    self.emit(f'    lda GB_A\n    cmp {operand}')
                    skip = self._u('fc')
                    self.emit(f'    {("beq", "bne", "bcc", "bcs")[cc]} {skip}')
                    if tz or tc or tnh:
                        if cc == 0:
                            if tc:
                                tnb = self._u('tnb')
                                self.emit(f'    lda #$40\n    bcs {tnb}\n    ora #$10\n{tnb}:\n    sta GB_F')
                            else:
                                self.emit('    lda #$40\n    sta GB_F')
                        elif cc == 1:
                            self.emit('    lda #$C0\n    sta GB_F')
                        elif cc == 2:
                            if tz:
                                tze = self._u('tze')
                                tdone = self._u('tdn')
                                self.emit(f'    beq {tze}\n    lda #$40\n    bne {tdone}\n{tze}:\n    lda #$C0\n{tdone}:\n    sta GB_F')
                            else:
                                self.emit('    lda #$40\n    sta GB_F')
                        else:
                            self.emit('    lda #$50\n    sta GB_F')
                    self._emit_jmp(tlabel)
                    self.emit(f'{skip}:')
                    if fz or fc or fnh:
                        if cc == 0:
                            self.emit('    lda #$C0\n    sta GB_F')
                        elif cc == 1:
                            if fc:
                                nb = self._u('nb')
                                self.emit(f'    lda #$40\n    bcs {nb}\n    ora #$10\n{nb}:\n    sta GB_F')
                            else:
                                self.emit('    lda #$40\n    sta GB_F')
                        elif cc == 2:
                            self.emit('    lda #$50\n    sta GB_F')
                        else:
                            if fz:
                                zeq = self._u('zeq')
                                zd = self._u('zd')
                                self.emit(f'    beq {zeq}\n    lda #$40\n    bne {zd}\n{zeq}:\n    lda #$C0\n{zd}:\n    sta GB_F')
                            else:
                                self.emit('    lda #$40\n    sta GB_F')
                    self._skip_next = True
                    return
                f_ret = self._fusable_ret_cc(key, targets)
                if f_ret:
                    cc_r, (fz, fc, fnh) = f_ret
                    self.emit(f'    lda GB_A\n    cmp {operand}')
                    skip_r = self._u('rc')
                    self.emit(f'    {("beq", "bne", "bcc", "bcs")[cc_r]} {skip_r}')
                    if cc_r == 0:
                        nb = self._u('rnb')
                        self.emit(f'    lda #$40\n    bcs {nb}\n    ora #$10\n{nb}:\n    sta GB_F\n    rts')
                    elif cc_r == 1:
                        self.emit('    lda #$C0\n    sta GB_F\n    rts')
                    elif cc_r == 2:
                        rze = self._u('rze')
                        rzd = self._u('rzd')
                        self.emit(f'    beq {rze}\n    lda #$40\n    bne {rzd}\n{rze}:\n    lda #$C0\n{rzd}:\n    sta GB_F\n    rts')
                    else:
                        self.emit('    lda #$50\n    sta GB_F\n    rts')
                    self.emit(f'{skip_r}:')
                    if fz or fc or fnh:
                        if cc_r == 0:
                            self.emit('    lda #$C0\n    sta GB_F')
                        elif cc_r == 1:
                            if fc:
                                fnb = self._u('fnb')
                                self.emit(f'    lda #$40\n    bcs {fnb}\n    ora #$10\n{fnb}:\n    sta GB_F')
                            else:
                                self.emit('    lda #$40\n    sta GB_F')
                        elif cc_r == 2:
                            self.emit('    lda #$50\n    sta GB_F')
                        else:
                            if fz:
                                fze = self._u('fze')
                                fzd = self._u('fzd')
                                self.emit(f'    beq {fze}\n    lda #$40\n    bne {fzd}\n{fze}:\n    lda #$C0\n{fzd}:\n    sta GB_F')
                            else:
                                self.emit('    lda #$40\n    sta GB_F')
                    self._skip_next = True
                    return
                nz, nc_l, nnh = self._flags_live_after(key)
                if not (nz or nc_l or nnh):
                    return
                nob = self._u('nob')
                nz_l = self._u('nz')
                self.emit(
                    f'    lda GB_A\n    cmp {operand}\n    php\n'
                    f'    lda #$40\n    bcs {nob}\n    ora #$10\n{nob}:\n'
                    f'    plp\n    bne {nz_l}\n    ora #$80\n{nz_l}:\n    sta GB_F'
                )
                return
            if op == 0xC6 or (0x80 <= op <= 0x87 and (op & 7) != 6):  # ADD A, d8/r8
                nz, nc_l, nnh = self._flags_live_after(key)
                operand = f'#${insn.imm8:02X}' if op == 0xC6 else self._reg_zp(op & 7)
                if not (nz or nc_l or nnh):
                    self.emit(f'    lda GB_A\n    clc\n    adc {operand}\n    sta GB_A')
                    return
                if not nnh:
                    noc = self._u('noc')
                    nz_l = self._u('nz')
                    self.emit(
                        f'    lda GB_A\n    clc\n    adc {operand}\n    sta GB_A\n'
                        f'    php\n    lda #$00\n    bcc {noc}\n    ora #$10\n{noc}:\n'
                        f'    plp\n    bne {nz_l}\n    ora #$80\n{nz_l}:\n    sta GB_F'
                    )
                    return
            if op == 0xD6 or (0x90 <= op <= 0x97 and (op & 7) != 6):  # SUB A, d8/r8
                nz, nc_l, nnh = self._flags_live_after(key)
                operand = f'#${insn.imm8:02X}' if op == 0xD6 else self._reg_zp(op & 7)
                if not (nz or nc_l or nnh):
                    self.emit(f'    lda GB_A\n    sec\n    sbc {operand}\n    sta GB_A')
                    return
                if not nnh:
                    nob = self._u('nob')
                    nz_l = self._u('nz')
                    self.emit(
                        f'    lda GB_A\n    sec\n    sbc {operand}\n    sta GB_A\n'
                        f'    php\n    lda #$40\n    bcs {nob}\n    ora #$10\n{nob}:\n'
                        f'    plp\n    bne {nz_l}\n    ora #$80\n{nz_l}:\n    sta GB_F'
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
            if op in (0x07, 0x0F):
                nz, nc_l, nnh = self._flags_live_after(key)
                if op == 0x07:  # RLCA
                    s1 = self._u('rlc')
                    self.emit(f'    lda GB_A\n    asl a\n    bcc {s1}\n    ora #$01\n{s1}:\n    sta GB_A')
                else:  # RRCA
                    s1 = self._u('rrc')
                    self.emit(f'    lda GB_A\n    lsr a\n    bcc {s1}\n    ora #$80\n{s1}:\n    sta GB_A')
                if nz or nc_l or nnh:
                    nc2 = self._u('nc')
                    self.emit(f'    lda #$00\n    bcc {nc2}\n    lda #$10\n{nc2}:\n    sta GB_F')
                return
            names = {0x17: 'GbRla', 0x1F: 'GbRra'}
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
            self.emit(f'    ldx GB_SP\n    lda {hi}\n    sta $0400, x\n    dex\n    lda {lo}\n    sta $0400, x\n    dex\n    stx GB_SP')
            return
        if op in (0xC1, 0xD1, 0xE1, 0xF1):
            rp = (op >> 4) & 3
            hi, lo = (('GB_B', 'GB_C'), ('GB_D', 'GB_E'), ('GB_H', 'GB_L'), ('GB_A', 'GB_F'))[rp]
            self.emit(f'    ldx GB_SP\n    inx\n    lda $0400, x\n    sta {lo}\n    inx\n    lda $0400, x\n    sta {hi}\n    stx GB_SP')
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
            if b == 0 and insn.imm16 >= 0x4000 and self._gb_bank in (1, 2, 3) and self.insns and (self._gb_bank, insn.imm16) in self.insns:
                self._emit_jsr(lbl_name(self._gb_bank, insn.imm16))
            else:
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
                self.emit('    ldy #$07\n    sty $8000\n    sta $8001\n    ldy #$00')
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
            if grp == 0 and bit_or_rot in (4, 7) and r != 6:  # SLA r / SRL r
                reg = self._reg_zp(r)
                nz, nc_l, nnh = self._flags_live_after(key)
                self.emit(f'    {"asl" if bit_or_rot == 4 else "lsr"} {reg}')
                if nz or nc_l or nnh:
                    noc = self._u('noc')
                    nzl = self._u('nz')
                    self.emit(f'    php\n    lda #$00\n    bcc {noc}\n    ora #$10\n{noc}:\n    plp\n    bne {nzl}\n    ora #$80\n{nzl}:\n    sta GB_F')
                return
            if grp == 0:  # Rot/shift
                self._load_r8(r)
                self.emit(f'    jsr GbCb_{CB_ROT_OPS[bit_or_rot]}')
                self._store_r8(r)
            elif grp == 1:  # BIT b, r
                self._load_r8(r)
                fused = self._fusable_branch(key, targets)
                self.emit(f'    and #${1 << bit_or_rot:02X}')
                if fused and fused[2] in (0, 1):
                    self._emit_fused_z_branch(fused[2], fused[1], fused[3], n_flag=False, h_flag=True)
                    self._skip_next = True
                else:
                    nz, _, nnh = self._flags_live_after(key)
                    if nz or nnh:
                        self._emit_set_zn_from_a(n_flag=False, h_flag=True)
            elif grp == 2:  # RES b, r
                mask = (~(1 << bit_or_rot)) & 0xFF
                if r == 6:
                    self._emit_rmw_hl('and', mask)
                else:
                    self._load_r8(r)
                    self.emit(f'    and #${mask:02X}')
                    self._store_r8(r)
            elif grp == 3:  # SET b, r
                mask = 1 << bit_or_rot
                if r == 6:
                    self._emit_rmw_hl('ora', mask)
                else:
                    self._load_r8(r)
                    self.emit(f'    ora #${mask:02X}')
                    self._store_r8(r)
            return

        # Fallback comment for unhandled opcodes (LD SP, HL, etc.)
        self.emit(f'    ; TODO unhandled GB op ${op:02X} at {b}:{insn.addr:04X}')


_NO_ZN_READ_PREFIXES = (
    '    sta ', '    stx ', '    sty ', '    tax', '    clc', '    sec',
    '    cmp ', '    and ', '    ora ', '    eor ', '    adc ', '    sbc ',
    '    lda ', '    ldx ', '    ldy ', '    jmp ', '    jsr ', '    rts',
    '    inc ', '    dec ', '    asl ', '    lsr ', '    pha', '    bcc ',
    '    bcs ', '    iny', '    dey', '    inx', '    dex',
)

_NZ_FROM_A_PREFIXES = (
    '    lda ', '    and ', '    ora ', '    eor ', '    adc ', '    sbc ',
    '    txa', '    tya', '    pla', '    asl ', '    lsr ', '    rol ', '    ror ',
)


def _is_safe_ram(var: str) -> bool:
    if ',' in var or var.startswith('('):
        return False
    return var.startswith('GB_') or (var.startswith('$') and var[1:2] in ('0', '6', '7'))


def optimize_lines(lines: list[str]) -> list[str]:
    """Peephole pass over emitted 6502 lines: drop redundant loads/jmps across straight-line blocks."""
    flat: list[str] = []
    for chunk in lines:
        flat.extend(chunk.split('\n'))
    out: list[str] = []
    a_equiv: set[str] = set()
    nz_from_a = False
    i = 0
    n = len(flat)
    while i < n:
        cur = flat[i]
        # Drop `jmp L` immediately before `L:`
        if cur.startswith('    jmp ') and i + 1 < n and flat[i + 1] == f'{cur[8:]}:':
            i += 1
            continue
        # Drop redundant `lda V` when A already holds V and N/Z are either already from A or unused
        if cur.startswith('    lda ') and ',' not in cur:
            var = cur[8:]
            if var in a_equiv and (nz_from_a or (i + 1 < n and flat[i + 1].startswith(_NO_ZN_READ_PREFIXES))):
                i += 1
                continue
        # Any write to tracked RAM var invalidates stale aliases (e.g. inc/dec/stx/sty)
        out.append(cur)
        if not cur.startswith('    ') or cur.startswith(('    jmp ', '    jsr ', '    rts', '    rti', '    b', '    plp')):
            a_equiv.clear()
            nz_from_a = False
        elif cur.startswith('    lda '):
            var = cur[8:]
            if var.startswith('#') or _is_safe_ram(var):
                a_equiv = {var}
            else:
                a_equiv.clear()
            nz_from_a = True
        elif cur.startswith('    sta '):
            var = cur[8:]
            if _is_safe_ram(var):
                a_equiv.add(var)
            else:
                a_equiv.clear()
            # sta never modifies N or Z
        elif cur.startswith(('    inc ', '    dec ', '    stx ', '    sty ')):
            var = cur[8:]
            a_equiv.discard(var)
            nz_from_a = False
        elif cur.startswith(('    and ', '    ora ', '    eor ', '    adc ', '    sbc ', '    pla', '    txa', '    tya', '    asl ', '    lsr ', '    rol ', '    ror ')):
            a_equiv.clear()
            nz_from_a = True
        elif cur.startswith(('    clc', '    sec', '    pha', '    tax', '    tay')):
            # A, N, Z preserved (Wait: tay sets N,Z from Y/A == A! tax sets N,Z == A!)
            pass
        else:
            a_equiv.clear()
            nz_from_a = False
        i += 1
    return out
