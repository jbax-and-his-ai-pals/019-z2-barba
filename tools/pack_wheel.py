"""Assemble and patch Wheel of Barba (Round 2 upgrade of Wheel of Fortune, AxROM) for the Barba Mapper 176 portal."""
from __future__ import annotations

import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from asm6502 import Asm6502
from portal_transitions import TransitionAsm, build_return_helper, emit_clean_apu_mute, emit_wavy_transition
import roar_sample
import wheel_art
import wheel_puzzles
import wheel_title_audio


# Fixed entry points in guest WRAM bank ($7800-$7BFF)
WHEEL_WRAM_CODE_BASE = 0x7800
WHEEL_SET_BANK       = 0x7800
WHEEL_SET_BANK_X     = 0x7822
WHEEL_PPUCTRL_A      = 0x782A
WHEEL_PPUCTRL_X      = 0x7844
WHEEL_NMI_HOOK       = 0x7850
WHEEL_WIN_HOOK       = 0x78A0
WHEEL_SET_BANK_BODY  = 0x78B0
WHEEL_PPUSCROLL_NT0  = 0x7900
WHEEL_PPUSCROLL_NT1  = 0x790C
WHEEL_RETURN         = 0x7960
WHEEL_TRANS_CORE     = 0x79D8
WHEEL_BOOT           = 0x7AE0
WHEEL_WIPE_CHECK     = 0x7B50
WHEEL_ROM_5FF1       = 0xFE14  # 16-byte common-ROM helper in all 4 banks: A=$5FF1 -> unlock, STA $5FF1, WRAM=$A3

# Bank 0 Wheel of Barba helpers ($FC48-$FE13) and relocated Bonus Prize bank in Block 0 MMC3 bank 2
WHEEL_ROAR_DMC_ADDR  = 0xE200  # 64-byte aligned DMC slot in Bank 0 & Bank 1 ($4012 = $88)
WHEEL_PLAY_ROAR      = 0xFC48
WHEEL_ROAR_SOLVE     = 0xFC69
WHEEL_BIG_SPIN_ROAR  = 0xFC6F
WHEEL_PRIZE_COPY     = 0xFC84
WHEEL_PRIZE_BANK     = 0x02    # Unused 8KB MMC3 bank 2 inside Block 0
WHEEL_BANK0_R6       = 0x1C    # Wheel Bank 0 $8000-$9FFF MMC3 bank index

# Guest WRAM state bytes (in guest WRAM bank)
WHEEL_NMI_SAVE_A     = 0x7FF1  # MMC3 standalone: temp A save in NMI restore
WHEEL_CUR_R6         = 0x7FF2  # MMC3 standalone: active R6 bank shadow
WHEEL_CUR_R7         = 0x7FF3  # MMC3 standalone: active R7 bank shadow
WHEEL_MARQUEE_TOP    = 0x7FF4  # Scratch byte for Screen 2 marquee top tile mirrored to NT1
WHEEL_TR_FRAME       = 0x7FF5
WHEEL_TR_CUT         = 0x7FF6
WHEEL_TR_BAND        = 0x7FF7
WHEEL_TR_DIR         = 0x7FF8
WHEEL_WIPE_DONE      = 0x7FF9
WHEEL_NT_BIT         = 0x7FFA  # Precomputed effective PPUCTRL bit 0: (($7FFD & $10) >> 4) ^ $7FFB
WHEEL_NT_XOR         = 0x7FFB  # Per-screen nametable XOR (1 for $926B/$B774 under Vertical mirroring)
WHEEL_PPUCTRL        = 0x7FFC  # Shadow of $2000 write with bit 0 masked off
WHEEL_AX_SHADOW      = 0x7FFD  # Shadow of $8000 AxROM latch (bits 0-1: bank, bit 4: nametable)
WHEEL_WIN_FLAG       = 0x7FFE  # 0 = Start+Select exit, WHEEL_REWARD_MAGIC = bonus round win
WHEEL_DEBOUNCE       = 0x7FFF  # 60-frame ($3C) NMI debounce counter

# Barba WRAM bank 0 reward flag
WHEEL_REWARD_ADDR    = 0x648E
WHEEL_REWARD_MAGIC   = 0x57    # 'W'

# Wheel of Fortune (USA, Mapper 7 AxROM, 4x32KB PRG, CHR-RAM) addresses
WHEEL_ORIG_RESET     = 0xFF90
WHEEL_RESET_TARGET   = 0x8030
WHEEL_ORIG_NMIS      = (0x8B3A, 0xFDF2, 0xECF3, 0xFC48)
WHEEL_WIN_PATCH_ADDR = 0xC988  # Bonus Round win ("CONGRATULATIONS / YOU HAVE WON THE FOLLOWING")
WHEEL_PAD1_ZP        = 0x20    # P1 held buttons (Bit 5 = Select $20, Bit 4 = Start $10)
WHEEL_START_SELECT   = 0x30

STANDALONE_RESTORE_ADDR = 0x80F0

# All $8000 AxROM latch write sites per 32KB bank: (addr, expected_opcode)
AXROM_WRITE_SITES: dict[int, list[tuple[int, int]]] = {
    0: [
        (0x8099, 0x8D),
        (0x80A1, 0x8D),
        (0x80D0, 0x8D),
        (0x8101, 0x8E),  # STX $8000
        (0x8179, 0x8D),
        (0x8B45, 0x8D),
        (0xFF84, 0x8D),
        (0xFF8C, 0x8D),
        (0xFF93, 0x8D),
        (0xFFE2, 0x8D),
        (0xFFEA, 0x8D),
    ],
    1: [
        (0xFF84, 0x8D),
        (0xFF8C, 0x8D),
        (0xFF93, 0x8D),
        (0xFFE2, 0x8D),
        (0xFFEA, 0x8D),
    ],
    2: [
        (0xFF84, 0x8D),
        (0xFF8C, 0x8D),
        (0xFF93, 0x8D),
    ],
    3: [
        (0xFF84, 0x8D),
        (0xFF8C, 0x8D),
        (0xFF93, 0x8D),
    ],
}

# All $2000 PPUCTRL write sites per 32KB bank: (addr, expected_opcode)
PPUCTRL_WRITE_SITES: dict[int, list[tuple[int, int]]] = {
    0: [
        (0x802C, 0x8D), (0x8040, 0x8D), (0x8077, 0x8D), (0x811E, 0x8D),
        (0x81D6, 0x8D), (0x822A, 0x8D), (0x8254, 0x8D), (0x8274, 0x8E),  # STX $2000
        (0x8280, 0x8D), (0x8475, 0x8D), (0x84EC, 0x8D), (0x86B7, 0x8D),
        (0x8A65, 0x8D), (0x8B0E, 0x8D), (0x8B19, 0x8D), (0x8B98, 0x8D),
        (0x8BAD, 0x8D), (0x9277, 0x8D), (0x939C, 0x8D), (0x93A8, 0x8D),
        (0xA0E3, 0x8D), (0xA142, 0x8D), (0xA30C, 0x8D), (0xA44B, 0x8D),
        (0xA616, 0x8D), (0xB780, 0x8D), (0xB791, 0x8D), (0xB79D, 0x8D),
        (0xBB15, 0x8D), (0xC33F, 0x8D), (0xC34B, 0x8D), (0xC35A, 0x8D),
        (0xC55E, 0x8D), (0xC581, 0x8D), (0xC93F, 0x8D), (0xC97A, 0x8D),
        (0xF543, 0x8D),
    ],
    1: [
        (0x80DE, 0x8D),
        (0x8206, 0x8D),
    ],
    2: [],
    3: [
        (0x8099, 0x8D),
    ],
}


def make_wheel_wram_code(
    restore_addr: int,
    *,
    base_5ff0: int = 0x21,
    base_5ff1: int = 0x00,
    restore_r6: int = 0x0C,
    restore_r7: int = 0x0D,
    reward_addr: int = WHEEL_REWARD_ADDR,
    reward_magic: int = WHEEL_REWARD_MAGIC,
    build_number: int | None = None,
    enable_transitions: bool = False,
    game_id: int | None = None,
    mmc3_standalone: bool = False,
    standalone_stub: bool = False,
) -> bytes:
    """Assemble the 1024-byte ($7800-$7BFF) WRAM helper for Wheel of Fortune."""
    out = bytearray(b'\xFF' * 0x400)

    def place(addr: int, data: bytes, limit: int) -> None:
        off = addr - WHEEL_WRAM_CODE_BASE
        assert off + len(data) <= limit - WHEEL_WRAM_CODE_BASE, (
            f'Overflow at ${addr:04X}: {off + len(data)} > {limit - WHEEL_WRAM_CODE_BASE}'
        )
        out[off : off + len(data)] = data

    # 1. WHEEL_SET_BANK ($7800): virtualize AxROM $8000 write (A = bank[1:0] | nt[4])
    #    Fast-paths identical latch writes in 19 cycles so VBlank never overflows.
    a = Asm6502(WHEEL_SET_BANK)
    a.emit(0xCD, WHEEL_AX_SHADOW & 0xFF, WHEEL_AX_SHADOW >> 8)  # CMP $7FFD
    a.branch(0xF0, 'fast_done')                                 # BEQ fast_done
    a.emit(0x4C, WHEEL_SET_BANK_BODY & 0xFF, WHEEL_SET_BANK_BODY >> 8)  # JMP WHEEL_SET_BANK_BODY
    a.label('fast_done')
    a.emit(0x60)                                                # RTS
    place(WHEEL_SET_BANK, a.finish(), WHEEL_SET_BANK_X)

    # 1b. WHEEL_SET_BANK_BODY ($78B0): switches outer block only when bank bits 0-1 change,
    #     and updates precomputed WHEEL_NT_BIT ($7FFA) + $2000.
    a = Asm6502(WHEEL_SET_BANK_BODY)
    a.emit(0x48)                                                # PHA
    a.emit(0x4D, WHEEL_AX_SHADOW & 0xFF, WHEEL_AX_SHADOW >> 8)  # EOR $7FFD
    a.emit(0x29, 0x03)                                          # AND #$03
    a.branch(0xF0, 'nt_only')                                   # BEQ nt_only
    a.emit(0x68, 0x48)                                          # PLA; PHA
    a.emit(0x8D, WHEEL_AX_SHADOW & 0xFF, WHEEL_AX_SHADOW >> 8)  # STA $7FFD
    a.emit(0x29, 0x03)                                          # AND #$03
    if mmc3_standalone:
        a.emit(0x0A, 0x0A)                                      # ASL A; ASL A (bank * 4)
        a.emit(0x8D, WHEEL_CUR_R6 & 0xFF, WHEEL_CUR_R6 >> 8)    # STA $7FF2
        a.emit(0xA2, 0x06, 0x8E, 0x00, 0x80, 0x8D, 0x01, 0x80)  # R6 = b*4
        a.emit(0x18, 0x69, 0x01)                                # CLC; ADC #$01
        a.emit(0x8D, WHEEL_CUR_R7 & 0xFF, WHEEL_CUR_R7 >> 8)    # STA $7FF3
        a.emit(0xA2, 0x07, 0x8E, 0x00, 0x80, 0x8D, 0x01, 0x80)  # R7 = b*4+1
    else:
        a.emit(0x0A, 0x0A, 0x0A, 0x0A)                          # ASL A x4 (bank * $10)
        if base_5ff1:
            a.emit(0x18, 0x69, base_5ff1)                       # CLC; ADC #base_5ff1
        a.emit(0x20, WHEEL_ROM_5FF1 & 0xFF, WHEEL_ROM_5FF1 >> 8)  # JSR $FE14
    a.emit(0x68, 0x48)                                          # PLA; PHA
    a.abs_ref(0x4C, 'update_nt')                                # JMP update_nt
    a.label('nt_only')
    a.emit(0x68, 0x48)                                          # PLA; PHA
    a.emit(0x8D, WHEEL_AX_SHADOW & 0xFF, WHEEL_AX_SHADOW >> 8)  # STA $7FFD
    a.label('update_nt')
    a.emit(0x29, 0x10)                                          # AND #$10
    a.branch(0xF0, 'nt0')                                       # BEQ nt0
    a.emit(0xA9, 0x01)                                          # LDA #$01
    a.label('nt0')
    a.emit(0x4D, WHEEL_NT_XOR & 0xFF, WHEEL_NT_XOR >> 8)        # EOR $7FFB
    a.emit(0x8D, WHEEL_NT_BIT & 0xFF, WHEEL_NT_BIT >> 8)        # STA $7FFA
    a.emit(0x0D, WHEEL_PPUCTRL & 0xFF, WHEEL_PPUCTRL >> 8)      # ORA $7FFC
    a.emit(0x8D, 0x00, 0x20)                                    # STA $2000
    a.emit(0x68, 0x60)                                          # PLA; RTS
    place(WHEEL_SET_BANK_BODY, a.finish(), WHEEL_PPUSCROLL_NT0)

    # 1c. WHEEL_PPUSCROLL_NT0 ($7900) / WHEEL_PPUSCROLL_NT1 ($790C):
    #     Executes STA $2005 with A preserved and sets per-screen Vertical-mirroring NT XOR ($7FFB).
    a = Asm6502(WHEEL_PPUSCROLL_NT0)
    a.emit(0x8D, 0x05, 0x20)                                    # STA $2005
    a.emit(0x48, 0xA9, 0x00)                                    # PHA; LDA #$00
    a.emit(0x4C, (WHEEL_PPUSCROLL_NT1 + 6) & 0xFF, (WHEEL_PPUSCROLL_NT1 + 6) >> 8)
    place(WHEEL_PPUSCROLL_NT0, a.finish(), WHEEL_PPUSCROLL_NT1)

    a = Asm6502(WHEEL_PPUSCROLL_NT1)
    a.emit(0x8D, 0x05, 0x20)                                    # STA $2005 (offset +0..+2)
    a.emit(0x48, 0xA9, 0x01)                                    # PHA; LDA #$01 (offset +3..+5)
    # shared (+6):
    a.emit(0x8D, WHEEL_NT_XOR & 0xFF, WHEEL_NT_XOR >> 8)        # STA $7FFB
    a.emit(0xAD, WHEEL_AX_SHADOW & 0xFF, WHEEL_AX_SHADOW >> 8)  # LDA $7FFD
    a.emit(0x29, 0x10)                                          # AND #$10
    a.branch(0xF0, 'nt_done')                                   # BEQ nt_done
    a.emit(0xA9, 0x01)                                          # LDA #$01
    a.label('nt_done')
    a.emit(0x4D, WHEEL_NT_XOR & 0xFF, WHEEL_NT_XOR >> 8)        # EOR $7FFB
    a.emit(0x8D, WHEEL_NT_BIT & 0xFF, WHEEL_NT_BIT >> 8)        # STA $7FFA
    a.emit(0x0D, WHEEL_PPUCTRL & 0xFF, WHEEL_PPUCTRL >> 8)      # ORA $7FFC
    a.emit(0x8D, 0x00, 0x20)                                    # STA $2000
    a.emit(0x68, 0x60)                                          # PLA; RTS
    place(WHEEL_PPUSCROLL_NT1, a.finish(), WHEEL_RETURN)

    # 2. WHEEL_SET_BANK_X ($7822): virtualize STX $8000
    a = Asm6502(WHEEL_SET_BANK_X)
    a.emit(0x48, 0x8A)                                          # PHA; TXA
    a.emit(0x20, WHEEL_SET_BANK & 0xFF, WHEEL_SET_BANK >> 8)    # JSR WHEEL_SET_BANK
    a.emit(0x68, 0x60)                                          # PLA; RTS
    place(WHEEL_SET_BANK_X, a.finish(), WHEEL_PPUCTRL_A)

    # 3. WHEEL_PPUCTRL_A ($782A): shadow $2000 write (A) and inject precomputed WHEEL_NT_BIT
    a = Asm6502(WHEEL_PPUCTRL_A)
    a.emit(0x48)                                                # PHA
    a.emit(0x29, 0xFE)                                          # AND #$FE
    a.emit(0x8D, WHEEL_PPUCTRL & 0xFF, WHEEL_PPUCTRL >> 8)      # STA $7FFC
    a.emit(0x0D, WHEEL_NT_BIT & 0xFF, WHEEL_NT_BIT >> 8)        # ORA $7FFA
    a.emit(0x8D, 0x00, 0x20)                                    # STA $2000
    a.emit(0x68, 0x60)                                          # PLA; RTS
    place(WHEEL_PPUCTRL_A, a.finish(), WHEEL_PPUCTRL_X)

    # 4. WHEEL_PPUCTRL_X ($7844): shadow STX $2000
    a = Asm6502(WHEEL_PPUCTRL_X)
    a.emit(0x48, 0x8A)                                          # PHA; TXA
    a.emit(0x20, WHEEL_PPUCTRL_A & 0xFF, WHEEL_PPUCTRL_A >> 8)  # JSR WHEEL_PPUCTRL_A
    a.emit(0x68, 0x60)                                          # PLA; RTS
    place(WHEEL_PPUCTRL_X, a.finish(), WHEEL_NMI_HOOK)

    # 5. WHEEL_NMI_HOOK ($7850): 60-frame guard in $7FFF, Start+Select ($30 in $20),
    #    then dispatch to the active bank's original NMI handler preserving A, X, Y, SP.
    a = Asm6502(WHEEL_NMI_HOOK)
    a.emit(0x48)                                                # PHA
    a.emit(0xAD, WHEEL_DEBOUNCE & 0xFF, WHEEL_DEBOUNCE >> 8)    # LDA $7FFF
    a.emit(0xC9, 0x3C)                                          # CMP #$3C (60 frames)
    a.branch(0xB0, 'check_pad')                                 # BCS check_pad
    a.emit(0xEE, WHEEL_DEBOUNCE & 0xFF, WHEEL_DEBOUNCE >> 8)    # INC $7FFF
    a.branch(0xD0, 'normal_nmi')                                # BNE normal_nmi (always taken)
    a.label('check_pad')
    if not standalone_stub:
        a.emit(0xA5, WHEEL_PAD1_ZP, 0x29, WHEEL_START_SELECT, 0xC9, WHEEL_START_SELECT)
        a.branch(0xF0, 'do_return')                                 # BEQ do_return
    a.label('normal_nmi')
    if enable_transitions:
        a.emit(0x20, WHEEL_WIPE_CHECK & 0xFF, WHEEL_WIPE_CHECK >> 8)
    a.emit(0xAD, WHEEL_AX_SHADOW & 0xFF, WHEEL_AX_SHADOW >> 8)  # LDA $7FFD
    a.emit(0x29, 0x03)                                          # AND #$03
    a.branch(0xF0, 'nmi_b0')                                    # BEQ nmi_b0
    if mmc3_standalone:
        a.emit(0x4C, WHEEL_TRANS_CORE & 0xFF, WHEEL_TRANS_CORE >> 8)  # JMP nmi_mmc3_tramp ($79D8)
    else:
        a.emit(0xC9, 0x01)
        a.branch(0xF0, 'nmi_b1')                                # BEQ nmi_b1
        a.emit(0xC9, 0x02)
        a.branch(0xF0, 'nmi_b2')                                # BEQ nmi_b2
        a.emit(0x68, 0x4C, WHEEL_ORIG_NMIS[3] & 0xFF, WHEEL_ORIG_NMIS[3] >> 8)
        a.label('nmi_b1')
        a.emit(0x68, 0x4C, WHEEL_ORIG_NMIS[1] & 0xFF, WHEEL_ORIG_NMIS[1] >> 8)
        a.label('nmi_b2')
        a.emit(0x68, 0x4C, WHEEL_ORIG_NMIS[2] & 0xFF, WHEEL_ORIG_NMIS[2] >> 8)
    a.label('nmi_b0')
    a.emit(0x68, 0x4C, WHEEL_ORIG_NMIS[0] & 0xFF, WHEEL_ORIG_NMIS[0] >> 8)
    a.label('do_return')
    a.emit(0x68)                                                # PLA
    a.emit(0xA9, 0x00, 0x8D, WHEEL_WIN_FLAG & 0xFF, WHEEL_WIN_FLAG >> 8)
    a.emit(0x4C, WHEEL_RETURN & 0xFF, WHEEL_RETURN >> 8)
    place(WHEEL_NMI_HOOK, a.finish(), WHEEL_WIN_HOOK)

    # 6. WHEEL_WIN_HOOK ($78A0): called from $C988 on Bonus Round win
    a = Asm6502(WHEEL_WIN_HOOK)
    a.emit(0xA9, reward_magic)
    a.emit(0x8D, WHEEL_WIN_FLAG & 0xFF, WHEEL_WIN_FLAG >> 8)
    a.emit(0x4C, WHEEL_RETURN & 0xFF, WHEEL_RETURN >> 8)
    place(WHEEL_WIN_HOOK, a.finish(), WHEEL_RETURN)

    # 7. WHEEL_RETURN ($7960): silence APU/PPU/IRQ, copy RAM trampoline to $0300, restore Barba/standalone
    a = Asm6502(WHEEL_RETURN)
    a.emit(0x78)                                                # SEI
    if enable_transitions:
        ta = TransitionAsm(WHEEL_RETURN)
        ta.buf = a.buf
        ta.lda(WHEEL_PPUCTRL)
        ta.and_imm(0x7E)
        ta.ora(WHEEL_NT_BIT)
        ta.sta(0x2000)
        emit_clean_apu_mute(ta)
        ta.jsr_abs(WHEEL_TRANS_CORE)                            # A = 0 -> melt-out
    a.emit(0xA9, 0x00)
    a.emit(0x8D, 0x00, 0x20)                                    # STA $2000 (disable NMI)
    a.emit(0x8D, 0x01, 0x20)                                    # STA $2001 (disable rendering)
    if not enable_transitions:
        a.emit(0x8D, 0x15, 0x40)                                # STA $4015 (mute APU)
        a.emit(0x8D, 0x00, 0xE0)                                # STA $E000 (disable MMC3 IRQ)
    a.emit(0xAE, WHEEL_WIN_FLAG & 0xFF, WHEEL_WIN_FLAG >> 8)    # LDX $7FFE (preserve win flag across $A001 switch)
    if mmc3_standalone:
        tramp = (
            bytes.fromhex(
                '8a f0 03 '                                     # TXA; BEQ +3
                '8d'
            )
            + reward_addr.to_bytes(2, 'little')                 # STA reward_addr
            + bytes([
                0xA9, 0x06, 0x8D, 0x00, 0x80, 0xA9, restore_r6, 0x8D, 0x01, 0x80,
                0xA9, 0x07, 0x8D, 0x00, 0x80, 0xA9, restore_r7, 0x8D, 0x01, 0x80,
                0x4C,
            ])
            + restore_addr.to_bytes(2, 'little')
        )
    elif enable_transitions:
        tramp = build_return_helper(
            restore_addr,
            reward_addr,
            game_id=game_id,
            win_reg='x',
            restore_r6=restore_r6,
            restore_r7=restore_r7,
        )
    else:
        tramp = (
            bytes.fromhex(
                'a9 80 8d 01 a0 '                               # LDA #$80; STA $A001 (unlock $5FFx)
                'a9 01 8d f0 5f '                               # LDA #$01; STA $5FF0 (CHR-ROM mode)
                'a9 00 8d f1 5f 8d f2 5f '                      # LDA #$00; STA $5FF1; STA $5FF2
                'a9 a0 8d 01 a0 '                               # LDA #$A0; STA $A001 (Barba WRAM bank 0)
                '8a f0 03 '                                     # TXA; BEQ +3
                '8d'
            )
            + reward_addr.to_bytes(2, 'little')                 # STA reward_addr
            + bytes([
                0xA9, 0x06, 0x8D, 0x00, 0x80, 0xA9, restore_r6, 0x8D, 0x01, 0x80,
                0xA9, 0x07, 0x8D, 0x00, 0x80, 0xA9, restore_r7, 0x8D, 0x01, 0x80,
                0x4C,
            ])
            + restore_addr.to_bytes(2, 'little')
        )
    a.emit(0xA0, len(tramp) - 1)                                # LDY #(len(tramp)-1)
    a.label('cp_tramp')
    a.abs_ref(0xB9, 'tramp_data')                               # LDA tramp_data,Y
    a.emit(0x99, 0x00, 0x03)                                    # STA $0300,Y
    a.emit(0x88)                                                # DEY
    a.branch(0x10, 'cp_tramp')                                  # BPL cp_tramp
    a.emit(0x4C, 0x00, 0x03)                                    # JMP $0300
    a.label('tramp_data')
    a.emit(*tramp)
    place(WHEEL_RETURN, a.finish(), WHEEL_TRANS_CORE if (enable_transitions or mmc3_standalone) else WHEEL_BOOT)

    if mmc3_standalone:
        an = Asm6502(WHEEL_TRANS_CORE)
        an.emit(0x68, 0x8D, WHEEL_NMI_SAVE_A & 0xFF, WHEEL_NMI_SAVE_A >> 8)  # PLA; STA $7FF1 (save original A)
        an.emit(0xAD, WHEEL_AX_SHADOW & 0xFF, WHEEL_AX_SHADOW >> 8, 0x48)
        an.emit(0xAD, WHEEL_CUR_R6 & 0xFF, WHEEL_CUR_R6 >> 8, 0x48)
        an.emit(0xAD, WHEEL_CUR_R7 & 0xFF, WHEEL_CUR_R7 >> 8, 0x48)
        an.lda_hi('nmi_restore')
        an.emit(0x48)
        an.lda_lo('nmi_restore')
        an.emit(0x48, 0x08)                                     # PHP
        an.emit(0xA9, 0x06, 0x8D, 0x00, 0x80, 0xA9, 0x00, 0x8D, 0x01, 0x80)
        an.emit(0xA9, 0x07, 0x8D, 0x00, 0x80, 0xA9, 0x01, 0x8D, 0x01, 0x80)
        an.emit(0xAD, WHEEL_NMI_SAVE_A & 0xFF, WHEEL_NMI_SAVE_A >> 8)        # restore original A for $8B3A
        an.emit(0x4C, WHEEL_ORIG_NMIS[0] & 0xFF, WHEEL_ORIG_NMIS[0] >> 8)
        an.label('nmi_restore')
        an.emit(0x8D, WHEEL_NMI_SAVE_A & 0xFF, WHEEL_NMI_SAVE_A >> 8)
        an.emit(0x68, 0x8D, WHEEL_CUR_R7 & 0xFF, WHEEL_CUR_R7 >> 8)
        an.emit(0xA9, 0x07, 0x8D, 0x00, 0x80, 0xAD, WHEEL_CUR_R7 & 0xFF, WHEEL_CUR_R7 >> 8, 0x8D, 0x01, 0x80)
        an.emit(0x68, 0x8D, WHEEL_CUR_R6 & 0xFF, WHEEL_CUR_R6 >> 8)
        an.emit(0xA9, 0x06, 0x8D, 0x00, 0x80, 0xAD, WHEEL_CUR_R6 & 0xFF, WHEEL_CUR_R6 >> 8, 0x8D, 0x01, 0x80)
        an.emit(0x68, 0x8D, WHEEL_AX_SHADOW & 0xFF, WHEEL_AX_SHADOW >> 8)
        an.emit(0xAD, WHEEL_NMI_SAVE_A & 0xFF, WHEEL_NMI_SAVE_A >> 8)
        an.emit(0x40)                                           # RTI
        place(WHEEL_TRANS_CORE, an.finish(), WHEEL_BOOT)

    if enable_transitions:
        at = TransitionAsm(WHEEL_TRANS_CORE)
        emit_wavy_transition(
            at,
            prefix='wh',
            frame_addr=WHEEL_TR_FRAME,
            cut_addr=WHEEL_TR_CUT,
            band_addr=WHEEL_TR_BAND,
            dir_addr=WHEEL_TR_DIR,
            ppuctrl_addr=WHEEL_PPUCTRL,
            ppuctrl_mask=0x7E,
            ppuctrl_or_addr=WHEEL_NT_BIT,
            ppumask_const=0x1E,
            end_on_vblank=False,
        )
        place(WHEEL_TRANS_CORE, at.finish(), WHEEL_BOOT)

    # 8. WHEEL_BOOT ($7AE0): init FK23C ($5FF0=$21 via $0320 once at boot), PPU/APU/MMC3 Vertical mirroring,
    #    map Wheel Bank 0 ($1C, $1D) and jump to Wheel Reset ($8030).
    ram_fk23c = bytes([
        0xA9, 0x80, 0x8D, 0x01, 0xA0,                           # LDA #$80; STA $A001 (unlock $5FFx)
        0xA9, base_5ff0, 0x8D, 0xF0, 0x5F,                      # LDA #base_5ff0; STA $5FF0 (CHR-RAM + 256KB MMC3)
        0xA9, base_5ff1, 0x8D, 0xF1, 0x5F,                      # LDA #base_5ff1; STA $5FF1
        0xA9, 0x00, 0x8D, 0xF2, 0x5F,                           # LDA #$00; STA $5FF2
        0xA9, 0xA3, 0x8D, 0x01, 0xA0,                           # LDA #$A3; STA $A001 (WRAM bank 3)
        0x60,                                                   # RTS
    ])
    a = Asm6502(WHEEL_BOOT)
    a.emit(0x78, 0xD8)                                          # SEI; CLD
    a.emit(0xA9, 0x00)
    a.emit(0x8D, 0x00, 0x20)                                    # STA $2000 (disable NMI before WRAM copy)
    a.emit(0x8D, 0x01, 0x20)                                    # STA $2001
    if mmc3_standalone:
        # Copy 17 pages ($8000-$90FF from bank 29 -> $6000-$70FF WRAM)
        a.emit(0xA9, 0x06, 0x8D, 0x00, 0x80, 0xA9, 29, 0x8D, 0x01, 0x80)
        a.emit(0xA9, 0x00, 0x85, 0x00, 0x85, 0x02)
        a.emit(0xA9, 0x80, 0x85, 0x01, 0xA9, 0x60, 0x85, 0x03)
        a.emit(0xA2, 0x11, 0xA0, 0x00)
        a.label('cp_wram_assets')
        a.emit(0xB1, 0x00, 0x91, 0x02, 0xC8)
        a.branch(0xD0, 'cp_wram_assets')
        a.emit(0xE6, 0x01, 0xE6, 0x03, 0xCA)
        a.branch(0xD0, 'cp_wram_assets')
    else:
        a.emit(0xA2, len(ram_fk23c) - 1)
        a.label('cp_ram5')
        a.abs_ref(0xBD, 'ram5_data')
        a.emit(0x9D, 0x20, 0x03, 0xCA)
        a.branch(0x10, 'cp_ram5')
        a.emit(0x20, 0x20, 0x03)                                # JSR $0320
    a.emit(0xA9, 0x00)
    a.emit(0x8D, 0x15, 0x40)                                    # STA $4015
    a.emit(0x8D, 0x00, 0xE0)                                    # STA $E000 (ack/disable MMC3 IRQ)
    a.emit(0xA9, 0x00, 0x8D, 0x00, 0xA0)                        # LDA #$00; STA $A000 (Vertical mirroring)
    bank0_r6 = 0x00 if mmc3_standalone else 0x1C
    bank0_r7 = 0x01 if mmc3_standalone else 0x1D
    a.emit(0xA9, 0x06, 0x8D, 0x00, 0x80, 0xA9, bank0_r6, 0x8D, 0x01, 0x80)
    a.emit(0xA9, 0x07, 0x8D, 0x00, 0x80, 0xA9, bank0_r7, 0x8D, 0x01, 0x80)
    if mmc3_standalone:
        a.emit(0xA9, 0x00, 0x8D, WHEEL_CUR_R6 & 0xFF, WHEEL_CUR_R6 >> 8)
        a.emit(0xA9, 0x01, 0x8D, WHEEL_CUR_R7 & 0xFF, WHEEL_CUR_R7 >> 8)
    a.emit(0xA9, 0x00)
    a.emit(0x8D, WHEEL_NT_BIT & 0xFF, WHEEL_NT_BIT >> 8)
    a.emit(0x8D, WHEEL_NT_XOR & 0xFF, WHEEL_NT_XOR >> 8)
    a.emit(0x8D, WHEEL_PPUCTRL & 0xFF, WHEEL_PPUCTRL >> 8)
    a.emit(0x8D, WHEEL_AX_SHADOW & 0xFF, WHEEL_AX_SHADOW >> 8)
    a.emit(0x8D, WHEEL_WIN_FLAG & 0xFF, WHEEL_WIN_FLAG >> 8)
    a.emit(0x8D, WHEEL_DEBOUNCE & 0xFF, WHEEL_DEBOUNCE >> 8)
    if enable_transitions:
        a.emit(0x8D, WHEEL_WIPE_DONE & 0xFF, WHEEL_WIPE_DONE >> 8)
    a.emit(0x4C, WHEEL_RESET_TARGET & 0xFF, WHEEL_RESET_TARGET >> 8)  # JMP $8030
    if not mmc3_standalone:
        a.label('ram5_data')
        a.emit(*ram_fk23c)
    place(WHEEL_BOOT, a.finish(), WHEEL_WIPE_CHECK if enable_transitions else 0x7C00)

    if enable_transitions:
        ac = TransitionAsm(WHEEL_WIPE_CHECK)
        ac.lda(WHEEL_WIPE_DONE)
        ac.branch(0xD0, 'wchk_ret')
        ac.lda(WHEEL_DEBOUNCE)
        ac.cmp_imm(0x08)
        ac.branch(0x90, 'wchk_ret')
        ac.emit(0x8A, 0x48, 0x98, 0x48)                         # TXA; PHA; TYA; PHA
        ac.inc(WHEEL_WIPE_DONE)
        ac.lda_imm(0x01)
        ac.jsr_abs(WHEEL_TRANS_CORE)
        ac.emit(0x68, 0xA8, 0x68, 0xAA)                         # PLA; TAY; PLA; TAX
        ac.label('wchk_ret')
        ac.emit(0x60)
        place(WHEEL_WIPE_CHECK, ac.finish(), 0x7C00)

    if build_number is not None:
        tb_addr = 0x7BA0
        tb_tiles = bytes(0x16 if c == 'B' else 0x04 + int(c) for c in f'B{build_number}')
        a_tb = Asm6502(tb_addr)
        a_tb.emit(0xA5, 0x0E, 0xC9, 0xCE)
        a_tb.branch(0xD0, 'tb_skip')
        a_tb.emit(0x2C, 0x02, 0x20)
        a_tb.emit(0xA9, 0x23, 0x8D, 0x06, 0x20)
        a_tb.emit(0xA9, 0x7A, 0x8D, 0x06, 0x20)
        for ch_byte in tb_tiles:
            a_tb.emit(0xA9, ch_byte, 0x8D, 0x07, 0x20)
        a_tb.emit(0xA9, 0x00, 0x8D, 0x06, 0x20, 0x8D, 0x06, 0x20)
        a_tb.emit(0x8D, 0x05, 0x20, 0xA5, 0x16, 0x8D, 0x05, 0x20)
        a_tb.emit(0xAD, WHEEL_PPUCTRL & 0xFF, WHEEL_PPUCTRL >> 8)
        a_tb.emit(0x0D, WHEEL_NT_BIT & 0xFF, WHEEL_NT_BIT >> 8)
        a_tb.emit(0x8D, 0x00, 0x20)
        a_tb.label('tb_skip')
        a_tb.emit(0xAD, 0x00, 0x03, 0x60)
        place(tb_addr, a_tb.finish(), 0x7C00)

    return bytes(out)


def make_wheel_boot_bank0(
    restore_addr: int,
    *,
    wram_bank: int = 0xA3,
    base_5ff0: int = 0x21,
    base_5ff1: int = 0x00,
    restore_r6: int = 0x0C,
    restore_r7: int = 0x0D,
    standalone_stub: bool = False,
    reward_addr: int = WHEEL_REWARD_ADDR,
    reward_magic: int = WHEEL_REWARD_MAGIC,
    build_number: int | None = None,
    enable_transitions: bool = False,
    game_id: int | None = None,
    mmc3_standalone: bool = False,
) -> bytes:
    """Build 8KB loader bank 0 ($8000-$9FFF): copies $8100-$84FF -> $7800-$7BFF and jumps to WHEEL_BOOT."""
    bank0 = bytearray(b'\xFF' * 8192)
    a = Asm6502(0x8000)
    if standalone_stub:
        a.emit(0x78, 0xD8)                                      # SEI; CLD
    a.emit(0xA9, 0x80 if mmc3_standalone else wram_bank, 0x8D, 0x01, 0xA0)
    a.emit(0xA9, 0x00, 0x85, 0x00, 0x85, 0x02)                  # $00=0, $02=0
    a.emit(0xA9, 0x81, 0x85, 0x01)                              # $01=$81
    a.emit(0xA9, 0x78, 0x85, 0x03)                              # $03=$78
    a.emit(0xA2, 0x04, 0xA0, 0x00)                              # 4 pages ($8100-$84FF -> $7800-$7BFF)
    a.label('cp')
    a.emit(0xB1, 0x00, 0x91, 0x02, 0xC8)
    a.branch(0xD0, 'cp')
    a.emit(0xE6, 0x01, 0xE6, 0x03, 0xCA)
    a.branch(0xD0, 'cp')
    a.emit(0x4C, WHEEL_BOOT & 0xFF, WHEEL_BOOT >> 8)            # JMP WHEEL_BOOT ($7AE0)
    loader = a.finish()
    assert len(loader) <= 0xF0
    bank0[0 : len(loader)] = loader
    if standalone_stub:
        # $80F0: infinite loop target for standalone WHEEL_RETURN verification
        stub = bytes([0x4C, STANDALONE_RESTORE_ADDR & 0xFF, STANDALONE_RESTORE_ADDR >> 8])
        off = STANDALONE_RESTORE_ADDR - 0x8000
        bank0[off : off + len(stub)] = stub
    bank0[0x100 : 0x500] = make_wheel_wram_code(
        restore_addr,
        base_5ff0=base_5ff0,
        base_5ff1=base_5ff1,
        restore_r6=restore_r6,
        restore_r7=restore_r7,
        reward_addr=reward_addr,
        reward_magic=reward_magic,
        build_number=build_number,
        enable_transitions=enable_transitions,
        game_id=game_id,
        mmc3_standalone=mmc3_standalone,
        standalone_stub=standalone_stub,
    )
    return bytes(bank0)


def build_wheel_prize_bank(wheel_bytes: bytes, z2_bytes: bytes | None = None) -> bytes:
    """Build 8KB MMC3 Bank 2 ($8000-$9FFF) holding the 6x60-tile Bonus Prize artworks."""
    if z2_bytes is None:
        root_dir = Path(__file__).resolve().parent.parent
        z2_bytes = (root_dir / 'roms' / 'z2.nes').read_bytes()
    assets_dict = wheel_art.build_wheel_prize_assets(z2_bytes, wheel_bytes)
    bank = bytearray(b'\xFF' * 8192)
    base_off = 0x8162 - 0x8000
    for i, chunk in enumerate(assets_dict['chr_chunks']):  # type: ignore[arg-type]
        off = base_off + i * 0x3C0
        assert off + len(chunk) <= 8192
        bank[off : off + len(chunk)] = chunk
    return bytes(bank)


def patch_wheel(
    wheel_bytes: bytes,
    *,
    base_5ff1: int = 0x00,
    z2_bytes: bytes | None = None,
    build_number: int | None = None,
    mmc3_standalone: bool = False,
    standalone_stub: bool = False,
    wram_assets_out: bytearray | None = None,
) -> list[bytes]:
    """Verify and patch Wheel of Fortune -> Wheel of Barba (AxROM, 4x32KB PRG) -> [bank0..bank3]."""
    assert wheel_bytes[:4] == b'NES\x1a', 'Not an iNES ROM'
    assert wheel_bytes[4] == 8 and wheel_bytes[5] == 0, (
        f'Expected AxROM 128KB PRG + CHR-RAM (8x16KB, 0 CHR), got {wheel_bytes[4]}x16KB, {wheel_bytes[5]}'
    )
    mapper = (wheel_bytes[6] >> 4) | (wheel_bytes[7] & 0xF0)
    assert mapper == 7, f'Expected Mapper 7 (AxROM), got {mapper}'

    root_dir = Path(__file__).resolve().parent.parent
    if z2_bytes is None:
        z2_bytes = (root_dir / 'roms' / 'z2.nes').read_bytes()

    roar_out_dir = root_dir / 'build' / 'subgames' / 'wheel_roar'
    roar_out_dir.mkdir(parents=True, exist_ok=True)
    roar_dmc, roar_info = roar_sample.convert(root_dir / 'assets' / 'roar.wav', roar_out_dir)
    assert len(roar_dmc) <= (0xF532 - WHEEL_ROAR_DMC_ADDR), f'roar.dmc too large: {len(roar_dmc)}'
    dmc_addr_reg = (WHEEL_ROAR_DMC_ADDR - 0xC000) >> 6
    dmc_len_reg = (len(roar_dmc) - 1) >> 4
    dmc_rate_reg = roar_info['rate_index'] & 0x0F

    banks: list[bytes] = []
    for b in range(4):
        prg = bytearray(wheel_bytes[16 + b * 32768 : 16 + (b + 1) * 32768])
        assert len(prg) == 32768

        def patch(addr: int, new: bytes, expected: bytes, buf: bytearray = prg) -> None:
            off = addr - 0x8000
            assert bytes(buf[off : off + len(expected)]) == expected, (
                f'Unexpected Wheel bytes in bank {b} at ${addr:04X}: '
                f'{bytes(buf[off : off + len(expected)]).hex(" ")}'
            )
            buf[off : off + len(new)] = new

        # 1. NMI vector ($FFFA) -> WHEEL_NMI_HOOK ($7850)
        orig_nmi = WHEEL_ORIG_NMIS[b]
        patch(
            0xFFFA,
            bytes([WHEEL_NMI_HOOK & 0xFF, WHEEL_NMI_HOOK >> 8]),
            bytes([orig_nmi & 0xFF, orig_nmi >> 8]),
        )

        # 2. Virtualize all $8000 AxROM latch writes
        for addr, op in AXROM_WRITE_SITES[b]:
            target = WHEEL_SET_BANK_X if op == 0x8E else WHEEL_SET_BANK
            patch(
                addr,
                bytes([0x20, target & 0xFF, target >> 8]),
                bytes([op, 0x00, 0x80]),
            )

        # 3. Shadow all $2000 PPUCTRL writes to preserve virtualized nametable bit 0
        for addr, op in PPUCTRL_WRITE_SITES[b]:
            target = WHEEL_PPUCTRL_X if op == 0x8E else WHEEL_PPUCTRL_A
            patch(
                addr,
                bytes([0x20, target & 0xFF, target >> 8]),
                bytes([op, 0x00, 0x20]),
            )

        # 4. Common 16B bank switcher at $FE14 (FK23C $5FF1 in all banks, or MMC3 R6/R7 in Bank 0)
        if not mmc3_standalone:
            rom_5ff1 = bytes([
                0x48,                                               # PHA
                0xA9, 0x80, 0x8D, 0x01, 0xA0,                       # LDA #$80; STA $A001 (unlock $5FFx)
                0x68, 0x8D, 0xF1, 0x5F,                             # PLA; STA $5FF1
                0xA9, 0xA3, 0x8D, 0x01, 0xA0,                       # LDA #$A3; STA $A001 (WRAM bank 3)
                0x60,                                               # RTS
            ])
            patch(WHEEL_ROM_5FF1, rom_5ff1, b'\xFF' * 16)

        # 5. Bonus Round win hook in Bank 0 ($C988) -> JMP WHEEL_WIN_HOOK ($78A0)
        if b == 0:
            if not standalone_stub:
                patch(
                    WHEEL_WIN_PATCH_ADDR,
                    bytes([0x4C, WHEEL_WIN_HOOK & 0xFF, WHEEL_WIN_HOOK >> 8]),
                    bytes.fromhex('a2 3e a0'),
                )
            # 5b. Per-screen Vertical-mirroring scroll fix: $B774/$926B use X=$F8 wrapping onto NT1/NT0.
            patch(
                0xB776,
                bytes([0x20, WHEEL_PPUSCROLL_NT1 & 0xFF, WHEEL_PPUSCROLL_NT1 >> 8]),
                bytes([0x8D, 0x05, 0x20]),
            )
            for addr in (0x8DA3, 0xA4C1, 0xC335, 0xC4E5, 0xC9B4):
                patch(
                    addr,
                    bytes([0x20, WHEEL_PPUSCROLL_NT0 & 0xFF, WHEEL_PPUSCROLL_NT0 >> 8]),
                    bytes([0x8D, 0x05, 0x20]),
                )
            # 5b2. Compensate Sprite-0 -> $2000=$18 delay loops ($939F, $B794: LDX #$30 -> #$28)
            #      for the ~48 cycles added by two JSR WHEEL_PPUCTRL_A calls so the split lands
            #      centered in SL=137 HBlank (dot ~272..292) instead of SL=138 visible pixels.
            for addr in (0x93A0, 0xB795):
                patch(addr, bytes([0x28]), bytes([0x30]))
            # 5b2b. Wait for Sprite-0 hit flag ($2002 bit 6) to clear (pre-render SL=261) before waiting
            #       for Sprite-0 hit so fast VBlank/Barba frames reaching $9393 at SL=260 never
            #       trigger on the previous frame's stale hit flag ($FF50..$FF73, 36B, zero post-hit overhead).
            a_spr0 = Asm6502(0xFF50)
            for label_name, resume_addr in (('spr0_main', 0x939F), ('spr0_menu', 0xB794)):
                a_spr0.label(label_name)
                a_spr0.emit(0x2C, 0x02, 0x20, 0x70, 0xFB)  # wait_clr: BIT $2002; BVS wait_clr
                a_spr0.emit(0x2C, 0x02, 0x20, 0x50, 0xFB)  # wait_hit: BIT $2002; BVC wait_hit
                a_spr0.emit(0xA9, 0x08, 0x20, WHEEL_PPUCTRL_A & 0xFF, WHEEL_PPUCTRL_A >> 8)
                a_spr0.emit(0x4C, resume_addr & 0xFF, resume_addr >> 8)
            spr0_bytes = a_spr0.finish()
            assert len(spr0_bytes) <= 0x30, f'spr0_bytes overflow: {len(spr0_bytes)}'
            patch(0xFF50, spr0_bytes, b'\xFF' * len(spr0_bytes))
            spr0_main_addr = 0xFF50 + a_spr0.labels['spr0_main'] - 0xFF50
            spr0_menu_addr = 0xFF50 + a_spr0.labels['spr0_menu'] - 0xFF50
            patch(
                0x9393,
                bytes([0x4C, spr0_main_addr & 0xFF, spr0_main_addr >> 8, 0xEA, 0xEA, 0xEA, 0xEA]),
                bytes.fromhex('a9 40 2c 02 20 f0 fb'),
            )
            patch(
                0xB788,
                bytes([0x4C, spr0_menu_addr & 0xFF, spr0_menu_addr >> 8, 0xEA, 0xEA, 0xEA, 0xEA]),
                bytes.fromhex('a9 40 2c 02 20 f0 fb'),
            )
            # 5b3. Fast unrolled $B911 bottom-box writer ($B67C when $52 >= 8) using a 128B lookup
            #      table at $FE80..$FEFF (saves ~370+ cycles so $B67C + $0505 turn banner fits in VBlank).
            b911_tbl = bytes(
                0xD4 if c == 0x00 else (0xD5 if c == 0x27 else (0xD7 if c < 0x40 else (c + 0xA4) & 0xFF))
                for c in range(128)
            )
            patch(0xFE80, b911_tbl, b'\xFF' * 128)
            a_b9 = Asm6502(0xFD00)
            for i in range(13):
                addr_lo = (0x0525 + i) & 0xFF
                addr_hi = (0x0525 + i) >> 8
                a_b9.emit(0xBC, addr_lo, addr_hi)                       # LDY $0525+i,X
                a_b9.branch(0x30, f'hi_{i}')                            # BMI hi_i
                a_b9.emit(0xB9, 0x80, 0xFE)                             # LDA $FE80,Y
                a_b9.branch(0x30, f'wr_{i}')                            # BMI wr_i (always >= $80)
                a_b9.label(f'hi_{i}')
                a_b9.emit(0xA9, 0xC5)                                   # LDA #$C5
                a_b9.label(f'wr_{i}')
                a_b9.emit(0x8D, 0x07, 0x20)                             # STA $2007
            a_b9.emit(0x60)                                             # RTS
            b911_fast = a_b9.finish()
            assert len(b911_fast) <= 0xC4, f'b911_fast too large: {len(b911_fast)}'
            patch(0xFD00, b911_fast, b'\xFF' * len(b911_fast))
            patch(0xB911, bytes([0x4C, 0x00, 0xFD]), bytes([0xA0, 0x0D, 0xBD]))

            # 5b4. Unroll $9239 ($0505 turn banner, 14 bytes: 7 in-place + 7 at $FDE0) + fast $926B NT1/PPUCTRL=$18 tail in $FDC4
            #      (saves ~52 cycles in $917C VBlank so $AC=03/04 + $B6 + $0505 stays before SL=-1 dot 304).
            a_tail = Asm6502(0xFDC4)
            a_tail.label('fast_nt1_ctrl18')
            a_tail.emit(0xA9, 0x01, 0x8D, WHEEL_NT_XOR & 0xFF, WHEEL_NT_XOR >> 8)
            a_tail.emit(0xAD, WHEEL_AX_SHADOW & 0xFF, WHEEL_AX_SHADOW >> 8, 0x29, 0x10)
            a_tail.branch(0xF0, 'nt1_z')
            a_tail.emit(0xA9, 0x01)
            a_tail.label('nt1_z')
            a_tail.emit(0x4D, WHEEL_NT_XOR & 0xFF, WHEEL_NT_XOR >> 8)
            a_tail.emit(0x8D, WHEEL_NT_BIT & 0xFF, WHEEL_NT_BIT >> 8)
            a_tail.emit(0x09, 0x18, 0x8D, 0x00, 0x20)
            a_tail.emit(0xA9, 0x18, 0x8D, WHEEL_PPUCTRL & 0xFF, WHEEL_PPUCTRL >> 8)
            a_tail.emit(0x60)
            a_tail.label('fast_banner_hi')
            for i in range(7, 14):
                addr_lo = (0x0505 + i) & 0xFF
                addr_hi = (0x0505 + i) >> 8
                a_tail.emit(0xBD, addr_lo, addr_hi, 0x8D, 0x07, 0x20)
            a_tail.emit(0x4C, 0x6B, 0x92)
            tail_bytes = a_tail.finish()
            assert 0xFDC4 + len(tail_bytes) <= 0xFE14, f'tail_bytes overflow: ${0xFDC4 + len(tail_bytes):04X}'
            patch(0xFDC4, tail_bytes, b'\xFF' * len(tail_bytes))
            nt1_ctrl18_addr = 0xFDC4 + a_tail.labels['fast_nt1_ctrl18'] - 0xFDC4
            fast_banner_hi_addr = 0xFDC4 + a_tail.labels['fast_banner_hi'] - 0xFDC4
            a_ban_lo = Asm6502(0x9239)
            for i in range(7):
                addr_lo = (0x0505 + i) & 0xFF
                addr_hi = (0x0505 + i) >> 8
                a_ban_lo.emit(0xBD, addr_lo, addr_hi, 0x8D, 0x07, 0x20)
            a_ban_lo.emit(0x4C, fast_banner_hi_addr & 0xFF, fast_banner_hi_addr >> 8)
            ban_lo_bytes = a_ban_lo.finish()
            assert len(ban_lo_bytes) <= (0x926B - 0x9239)
            patch(0x9239, ban_lo_bytes, b'\xbd\x05\x05\x8d\x07\x20\xbd\x06')
            patch(0x9275, bytes([0x20, nt1_ctrl18_addr & 0xFF, nt1_ctrl18_addr >> 8, 0xEA, 0xEA]), bytes([0xA9, 0x18, 0x20, WHEEL_PPUCTRL_A & 0xFF, WHEEL_PPUCTRL_A >> 8]))
            # 5c. Fast Bank0->Bank1($8CC8)->Bank0 VBlank CHR helper for $917C (saves ~130 cycles before SL=-1 dot 304)
            if mmc3_standalone:
                a_fb = Asm6502(0xFE24)
                a_fb.emit(0xA9, 0x01, 0x8D, WHEEL_AX_SHADOW & 0xFF, WHEEL_AX_SHADOW >> 8)
                a_fb.emit(0xA9, 0x04, 0x8D, WHEEL_CUR_R6 & 0xFF, WHEEL_CUR_R6 >> 8)
                a_fb.emit(0xA9, 0x05, 0x8D, WHEEL_CUR_R7 & 0xFF, WHEEL_CUR_R7 >> 8)
                a_fb.emit(0xA9, 0x06, 0x8D, 0x00, 0x80, 0xA9, 0x04, 0x8D, 0x01, 0x80)
                a_fb.emit(0xA9, 0x07, 0x8D, 0x00, 0x80, 0xA9, 0x05, 0x8D, 0x01, 0x80)
                a_fb.emit(0x20, 0xC8, 0x8C)                           # JSR $8CC8 (Bank 1)
                a_fb.emit(0xA9, 0x00, 0x8D, WHEEL_AX_SHADOW & 0xFF, WHEEL_AX_SHADOW >> 8)
                a_fb.emit(0x8D, WHEEL_CUR_R6 & 0xFF, WHEEL_CUR_R6 >> 8)
                a_fb.emit(0xA9, 0x01, 0x8D, WHEEL_CUR_R7 & 0xFF, WHEEL_CUR_R7 >> 8)
                a_fb.emit(0xA9, 0x06, 0x8D, 0x00, 0x80, 0xA9, 0x00, 0x8D, 0x01, 0x80)
                a_fb.emit(0xA9, 0x07, 0x8D, 0x00, 0x80, 0xA9, 0x01, 0x8D, 0x01, 0x80)
                a_fb.emit(0x60)
                fb_bytes = a_fb.finish()
                assert len(fb_bytes) <= 0x4C, f'fast_b0 mmc3 overflow: {len(fb_bytes)}'
                patch(0xFE24, fb_bytes, b'\xFF' * len(fb_bytes))
                # Bank 0 $FFE0 is fixed in MMC3; route JSR $FFE0 ($B722) to fast_b0 ($FE24) instead of recursing.
                prg[0xFFE0 - 0x8000 : 0xFFE3 - 0x8000] = bytes([0x4C, 0x24, 0xFE])
            else:
                fast_b0 = Asm6502(0xFE24)
                fast_b0.emit(0xA9, 0x01, 0x8D, WHEEL_AX_SHADOW & 0xFF, WHEEL_AX_SHADOW >> 8)
                fast_b0.emit(0xA9, 0x80, 0x8D, 0x01, 0xA0)
                fast_b0.emit(0xA9, (base_5ff1 + 0x10) & 0xFF, 0x8D, 0xF1, 0x5F)
                fast_b0_bytes = fast_b0.finish()
                b1_resume_addr = 0xFE24 + len(fast_b0_bytes)
                patch(0xFE24, fast_b0_bytes, b'\xFF' * len(fast_b0_bytes))
                # Resume in Bank 0 after Bank 1 switches $5FF1 back to base_5ff1
                # Bank 1 runs: A9 A3 8D 01 A0 / 20 C8 8C / A9 00 8D FD 7F / A9 80 8D 01 A0 / A9 <base> 8D F1 5F (23 bytes)
                b0_resume_addr = b1_resume_addr + 23
                patch(b0_resume_addr, bytes([0xA9, 0xA3, 0x8D, 0x01, 0xA0, 0x60]), b'\xFF' * 6)
            patch(0x917C, bytes([0x20, 0x24, 0xFE]), bytes([0x20, 0xE0, 0xFF]))

            # 5d. Relocate Bonus Prize pictures to MMC3 Bank 2 ($8162-$97E1)
            #     so Bank 0 $E200-$F531 holds roar.dmc in fixed $E000-$FFFF space.
            wheel_art.apply_prize_art_patches_bank0(prg)

            # Embed roar.dmc at $E200 in Bank 0
            dmc_off = WHEEL_ROAR_DMC_ADDR - 0x8000
            prg[dmc_off : dmc_off + len(roar_dmc)] = roar_dmc

            # Assemble Bank 0 helpers at $FC48..$FCE0
            a_b0 = Asm6502(WHEEL_PLAY_ROAR)
            a_b0.emit(0x48)                                             # PHA
            a_b0.emit(0xA9, dmc_rate_reg, 0x8D, 0x10, 0x40)             # STA $4010
            a_b0.emit(0xA9, 0x40, 0x8D, 0x11, 0x40)                     # STA $4011 (DAC center)
            a_b0.emit(0xA9, dmc_addr_reg, 0x8D, 0x12, 0x40)             # STA $4012
            a_b0.emit(0xA9, dmc_len_reg, 0x8D, 0x13, 0x40)              # STA $4013
            a_b0.emit(0xA9, 0x0F, 0x8D, 0x15, 0x40)                     # STA $4015 (reset DMC)
            a_b0.emit(0xA9, 0x1F, 0x8D, 0x15, 0x40)                     # STA $4015 (start DMC)
            a_b0.emit(0x68, 0x60)                                       # PLA; RTS
            assert a_b0.base + len(a_b0.buf) == WHEEL_ROAR_SOLVE, f'Expected ${WHEEL_ROAR_SOLVE:04X}, got ${a_b0.base + len(a_b0.buf):04X}'
            a_b0.emit(0x20, 0x41, 0xF5)                                 # JSR $F541 (music/fanfare)
            a_b0.emit(0x4C, WHEEL_PLAY_ROAR & 0xFF, WHEEL_PLAY_ROAR >> 8)
            assert a_b0.base + len(a_b0.buf) == WHEEL_BIG_SPIN_ROAR, f'Expected ${WHEEL_BIG_SPIN_ROAR:04X}, got ${a_b0.base + len(a_b0.buf):04X}'
            a_b0.emit(0x20, 0xC9, 0xAA)                                 # JSR $AAC9 (build wedge HUD)
            a_b0.emit(0xAD, 0xFB, 0x04, 0xC9, 0xEA)                     # LDA $04FB; CMP #'F' (FREE SPIN)
            a_b0.branch(0xF0, 'spin_roar')
            a_b0.emit(0xA5, 0x6A, 0xC9, 0x1E)                           # LDA $6A; CMP #30 ($500+ wedge)
            a_b0.branch(0xB0, 'spin_roar')
            a_b0.emit(0x60)                                             # RTS
            a_b0.label('spin_roar')
            a_b0.emit(0x4C, WHEEL_PLAY_ROAR & 0xFF, WHEEL_PLAY_ROAR >> 8)
            assert a_b0.base + len(a_b0.buf) <= WHEEL_PRIZE_COPY, f'Overlap at ${a_b0.base + len(a_b0.buf):04X} > ${WHEEL_PRIZE_COPY:04X}'
            while a_b0.base + len(a_b0.buf) < WHEEL_PRIZE_COPY:
                a_b0.emit(0xEA)
            # WHEEL_PRIZE_COPY ($FC84): swap R6=2, copy 60 tiles from ($14),Y, restore R6
            bank0_r6 = 0x00 if mmc3_standalone else WHEEL_BANK0_R6
            a_b0.emit(0xA9, 0x06, 0x8D, 0x00, 0x80, 0xA9, WHEEL_PRIZE_BANK, 0x8D, 0x01, 0x80)
            a_b0.emit(0xA5, 0xCA, 0x0A, 0xA8)                           # LDA $CA; ASL A; TAY
            a_b0.emit(0xB9, 0x24, 0xE1, 0x85, 0x14)                     # LDA $E124,Y; STA $14
            a_b0.emit(0xB9, 0x25, 0xE1, 0x85, 0x15)                     # LDA $E125,Y; STA $15
            a_b0.emit(0xA9, 0x3C, 0x85, 0x18)                           # LDA #$3C; STA $18
            a_b0.emit(0xA9, 0x11, 0x8D, 0x06, 0x20, 0xA9, 0x00, 0x8D, 0x06, 0x20)
            a_b0.emit(0xA0, 0x00)                                       # LDY #$00
            a_b0.label('p_tile')
            a_b0.emit(0xA2, 0x10)                                       # LDX #$10
            a_b0.label('p_byte')
            a_b0.emit(0xB1, 0x14, 0x8D, 0x07, 0x20, 0xC8)               # LDA ($14),Y; STA $2007; INY
            a_b0.branch(0xD0, 'p_same')
            a_b0.emit(0xE6, 0x15)                                       # INC $15
            a_b0.label('p_same')
            a_b0.emit(0xCA)                                             # DEX
            a_b0.branch(0xD0, 'p_byte')
            a_b0.emit(0xC6, 0x18)                                       # DEC $18
            a_b0.branch(0xD0, 'p_tile')
            a_b0.emit(0xA9, 0x06, 0x8D, 0x00, 0x80, 0xA9, bank0_r6, 0x8D, 0x01, 0x80)
            a_b0.emit(0x60)                                             # RTS
            # Prize-selection streaming copy ($C262 -> $FCC2): swap R6=2, copy 7x16B, restore R6, JMP $C2D4
            prize_stream_addr = a_b0.base + len(a_b0.buf)
            a_b0.emit(0xA9, 0x06, 0x8D, 0x00, 0x80, 0xA9, WHEEL_PRIZE_BANK, 0x8D, 0x01, 0x80)
            a_b0.emit(0xA2, 0x07)                                       # LDX #$07
            a_b0.label('ps_tile')
            a_b0.emit(0xA0, 0x00)                                       # LDY #$00
            a_b0.label('ps_byte')
            a_b0.emit(0xB1, 0xD0, 0x8D, 0x07, 0x20, 0xC8)               # LDA ($D0),Y; STA $2007; INY
            a_b0.emit(0xC0, 0x10)                                       # CPY #$10
            a_b0.branch(0xD0, 'ps_byte')                                # BNE ps_byte
            a_b0.emit(0xA5, 0xD0, 0x18, 0x69, 0x10, 0x85, 0xD0)         # LDA $D0; CLC; ADC #$10; STA $D0
            a_b0.emit(0xA5, 0xD1, 0x69, 0x00, 0x85, 0xD1)               # LDA $D1; ADC #$00; STA $D1
            a_b0.emit(0xCA)                                             # DEX
            a_b0.branch(0xD0, 'ps_tile')                                # BNE ps_tile
            a_b0.emit(0xA9, 0x06, 0x8D, 0x00, 0x80, 0xA9, bank0_r6, 0x8D, 0x01, 0x80)
            a_b0.emit(0x4C, 0xD7, 0xC2)                                 # JMP $C2D7 (DEC $CD; skip DEX/BNE)
            b0_helpers = a_b0.finish()
            patch(WHEEL_PLAY_ROAR, b0_helpers, b'\xFF' * len(b0_helpers))
            patch(0xE130, bytes([0x4C, WHEEL_PRIZE_COPY & 0xFF, WHEEL_PRIZE_COPY >> 8]), bytes.fromhex('a5 ca 0a'))
            patch(0xC264, bytes([0x4C, prize_stream_addr & 0xFF, prize_stream_addr >> 8]), bytes.fromhex('a2 07 a0'))

            # 5e. Roar triggers on Puzzle Solve ($9750, $9A9D), Round/Match Win ($999B), and Big Spin ($A660)
            patch(0x9750, bytes([0x4C, WHEEL_ROAR_SOLVE & 0xFF, WHEEL_ROAR_SOLVE >> 8]), bytes.fromhex('4c 41 f5'))
            patch(0x9A9D, bytes([0x20, WHEEL_ROAR_SOLVE & 0xFF, WHEEL_ROAR_SOLVE >> 8]), bytes.fromhex('20 41 f5'))
            patch(0x999B, bytes([0x20, WHEEL_ROAR_SOLVE & 0xFF, WHEEL_ROAR_SOLVE >> 8]), bytes.fromhex('20 41 f5'))
            patch(0xA660, bytes([0x20, WHEEL_BIG_SPIN_ROAR & 0xFF, WHEEL_BIG_SPIN_ROAR >> 8]), bytes.fromhex('20 c9 aa'))

            # 5e2. Mirror Screen 2 marquee column writes ($820B/$821D) to NT1 ($2760+col)
            #      so Vertical mirroring wraps horizontally just like AxROM 1-screen mirroring.
            marquee_base = 0xFFA0
            a_mq = Asm6502(marquee_base)
            a_mq.label('save_top')
            a_mq.emit(0x8D, 0x07, 0x20)                                 # STA $2007 (NT0 top)
            a_mq.emit(0x8D, WHEEL_MARQUEE_TOP & 0xFF, WHEEL_MARQUEE_TOP >> 8)
            a_mq.emit(0x60)                                             # RTS
            a_mq.label('mirror_nt1')
            a_mq.emit(0x8D, 0x07, 0x20)                                 # STA $2007 (NT0 bottom)
            a_mq.emit(0xA8)                                             # TAY (bottom tile)
            a_mq.emit(0xA9, 0x27, 0x8D, 0x06, 0x20)                     # LDA #$27; STA $2006
            a_mq.emit(0xA5, 0x0A, 0x4A, 0x4A, 0x4A, 0x09, 0x60)         # LDA $0A; LSR x3; ORA #$60
            a_mq.emit(0x8D, 0x06, 0x20)                                 # STA $2006 ($2760 + col)
            a_mq.emit(0xAD, WHEEL_MARQUEE_TOP & 0xFF, WHEEL_MARQUEE_TOP >> 8)
            a_mq.emit(0x8D, 0x07, 0x20)                                 # STA $2007 (NT1 top)
            a_mq.emit(0x8C, 0x07, 0x20)                                 # STY $2007 (NT1 bottom)
            a_mq.emit(0x60)                                             # RTS
            mq_bytes = a_mq.finish()
            assert len(mq_bytes) <= 0x40, f'mq_bytes too large: {len(mq_bytes)}'
            patch(marquee_base, mq_bytes, b'\xFF' * len(mq_bytes))
            save_top_addr = marquee_base + a_mq.labels['save_top'] - marquee_base
            mirror_nt1_addr = marquee_base + a_mq.labels['mirror_nt1'] - marquee_base
            patch(0x820B, bytes([0x20, save_top_addr & 0xFF, save_top_addr >> 8]), bytes([0x8D, 0x07, 0x20]))
            patch(0x821D, bytes([0x20, mirror_nt1_addr & 0xFF, mirror_nt1_addr >> 8]), bytes([0x8D, 0x07, 0x20]))

            # 5f. Apply Zelda II / Barba puzzles, categories, contestants, palettes, and UI text in Bank 0
            wheel_puzzles.apply_puzzle_patches_bank0(prg)
            wheel_art.apply_art_patches_bank0(prg)
            if build_number is not None:
                patch(0x8DA9, bytes.fromhex('20 a0 7b'), bytes.fromhex('ad 00 03'))
        elif b == 1:
            if not mmc3_standalone:
                # Matching Bank 1 half of fast $917C -> $8CC8 -> Bank 0 return trampoline
                b1_start = 0xFE24 + 15  # exact length of fast_b0_bytes (5+5+5)
                fast_b1 = bytes([
                    0xA9, 0xA3, 0x8D, 0x01, 0xA0,                           # LDA #$A3; STA $A001
                    0x20, 0xC8, 0x8C,                                       # JSR $8CC8
                    0xA9, 0x00, 0x8D, WHEEL_AX_SHADOW & 0xFF, WHEEL_AX_SHADOW >> 8,
                    0xA9, 0x80, 0x8D, 0x01, 0xA0,                           # LDA #$80; STA $A001
                    0xA9, base_5ff1 & 0xFF, 0x8D, 0xF1, 0x5F,               # STA $5FF1 -> back to Bank 0
                ])
                assert len(fast_b1) == 23
                patch(b1_start, fast_b1, b'\xFF' * len(fast_b1))

            # Remove VBlank delay loops (JSR $FF99) in $8C9F ($AC=06) and $8CA9 ($AC=07)
            # that otherwise push $917C past scanline 0..3 under FK23C/MMC3 trampoline overhead.
            patch(0x8C9F, bytes([0x4C, 0x32, 0x8C]), bytes.fromhex('a2 00 a0'))
            patch(0x8CA9, bytes([0x4C, 0xB0, 0x8C]), bytes.fromhex('a2 80 a0'))

            # Fast 2x-unrolled $8CFC puzzle-letter CHR uploader ($8CDA/$8CEE, saves 80 cycles in $917C)
            # Header + d23_2x fit in-place at $8CFC..$8DAF (180B); d6b_2x sits at $FE4A (leaves $FECE..$FF7F free).
            b1_d6b_2x = 0xFE4A
            a_d6b = Asm6502(b1_d6b_2x)
            for sub in range(2):
                base_a3 = 0xA361 + sub * 8
                for k in range(8):
                    a_d6b.emit(0xB9, (base_a3 + k) & 0xFF, (base_a3 + k) >> 8)
                    if k <= 4:
                        eor_addr = 0x04CF + k
                        a_d6b.emit(0x5D, eor_addr & 0xFF, eor_addr >> 8)
                    a_d6b.emit(0x8D, 0x07, 0x20)
            a_d6b.emit(0x98, 0x18, 0x69, 0x10, 0xA8, 0x60)              # TYA; CLC; ADC #$10; TAY; RTS
            d6b_bytes = a_d6b.finish()
            assert b1_d6b_2x + len(d6b_bytes) <= 0xFF40, f'd6b_bytes overflow: ${b1_d6b_2x + len(d6b_bytes):04X}'
            patch(b1_d6b_2x, d6b_bytes, b'\xFF' * len(d6b_bytes))

            a_chr = Asm6502(0x8CFC)
            a_chr.abs_ref(0x20, 'd23_2x')                               # JSR d23_2x (2x $8D23)
            a_chr.emit(0x8A, 0x18, 0x69, 0x0B, 0xAA)                    # TXA; CLC; ADC #$0B; TAX
            a_chr.abs_ref(0x20, 'd23_2x')                               # JSR d23_2x (2x $8D23)
            a_chr.emit(0x8A, 0x38, 0xE9, 0x05, 0xAA)                    # TXA; SEC; SBC #$05; TAX
            a_chr.emit(0x20, b1_d6b_2x & 0xFF, b1_d6b_2x >> 8)          # JSR d6b_2x (2x $8D6B)
            a_chr.emit(0x8A, 0x18, 0x69, 0x0B, 0xAA)                    # TXA; CLC; ADC #$0B; TAX
            a_chr.emit(0x4C, b1_d6b_2x & 0xFF, b1_d6b_2x >> 8)          # JMP d6b_2x (2x $8D6B)
            a_chr.label('d23_2x')
            for sub in range(2):
                base_a3 = 0xA361 + sub * 8
                for k in range(8):
                    a_chr.emit(0xB9, (base_a3 + k) & 0xFF, (base_a3 + k) >> 8)
                    if k >= 2:
                        eor_addr = 0x04CF + (k - 2)
                        a_chr.emit(0x5D, eor_addr & 0xFF, eor_addr >> 8)
                    a_chr.emit(0x8D, 0x07, 0x20)
            a_chr.emit(0x98, 0x18, 0x69, 0x10, 0xA8, 0x60)              # TYA; CLC; ADC #$10; TAY; RTS
            chr_bytes = a_chr.finish()
            assert 0x8CFC + len(chr_bytes) <= 0x8DB0, f'chr_bytes overflow: ${0x8CFC + len(chr_bytes):04X}'
            prg[0x8CFC - 0x8000 : 0x8CFC - 0x8000 + len(chr_bytes)] = chr_bytes

            # Replace Vanna CHR frames ($8FB6 / $C1B1+) with Barba + Villainous Link and mirror roar.dmc
            if mmc3_standalone:
                assert wram_assets_out is not None
                walk_b, helper_addr = wheel_art.apply_art_patches_bank1(
                    prg, z2_bytes,
                    wram_fast_walk=0x6000,
                    mmc3_q2_upload_addr=0xA200,
                    wram_upload_stub=0x6030,
                    wram_init_stub=0x6050,
                )
                assert len(walk_b) <= 0x30
                wram_assets_out[0x000 : len(walk_b)] = walk_b
                for stub_addr, target in ((0x6030, 0xA200), (0x6050, helper_addr)):
                    asub = Asm6502(stub_addr)
                    asub.emit(0xA9, 6, 0x8D, WHEEL_CUR_R7 & 0xFF, WHEEL_CUR_R7 >> 8)
                    asub.emit(0xA2, 0x07, 0x8E, 0x00, 0x80, 0x8D, 0x01, 0x80)
                    asub.emit(0x20, target & 0xFF, target >> 8)
                    asub.emit(0xA9, 5, 0x8D, WHEEL_CUR_R7 & 0xFF, WHEEL_CUR_R7 >> 8)
                    asub.emit(0xA2, 0x07, 0x8E, 0x00, 0x80, 0x8D, 0x01, 0x80)
                    asub.emit(0x60)
                    sb = asub.finish()
                    assert len(sb) <= 0x20
                    off = stub_addr - 0x6000
                    wram_assets_out[off : off + len(sb)] = sb
            else:
                wheel_art.apply_art_patches_bank1(prg, z2_bytes)
            dmc_off = WHEEL_ROAR_DMC_ADDR - 0x8000
            prg[dmc_off : dmc_off + len(roar_dmc)] = roar_dmc
        elif b == 2:
            wheel_puzzles.apply_puzzle_patches_bank2(prg)
            if mmc3_standalone:
                assert wram_assets_out is not None
                _relocate_bank2_for_mmc3(prg, wram_assets_out)
            else:
                wheel_art.apply_art_patches_bank2(prg)
        elif b == 3:
            import hashlib
            clip_off = wheel_title_audio.CLIP2_ADDR - 0x8000
            clip_end = clip_off + wheel_title_audio.CLIP2_PACKED_LEN
            assert hashlib.sha256(prg[clip_off:clip_end]).hexdigest() == wheel_title_audio.ORIG_FORTUNE_SHA256, (
                'Unexpected Wheel Bank 3 $CD48 title audio bytes'
            )
            title_wav = root_dir / 'assets' / 'wheel_barba_title.wav'
            if title_wav.exists():
                prg[clip_off:clip_end] = wheel_title_audio.build_barba_title_packed(title_wav)
            if mmc3_standalone:
                assert wram_assets_out is not None
                _patch_bank3_for_mmc3(prg, wram_assets_out)

        banks.append(prg)

    wheel_art.patch_s2_wheel_barba(banks[1], banks[2])
    return [bytes(b) for b in banks]


def _relocate_bank2_for_mmc3(prg: bytearray, wram_assets_out: bytearray) -> None:
    """Relocate Bank 2 Q2/Q3 routines ($DAE2, $DD1F, $EAB8/$EAE9) + Barba art into WRAM ($6B30-$6FAF)."""
    # 1. $DAE2 (45B -> $6B30): maps R7=10 (Bank 2 Q2 at $A000-$BFFF), reads $BB0F..$BD1E, restores R7=9
    a_dae = Asm6502(0x6B30)
    a_dae.emit(0xA9, 10, 0x8D, WHEEL_CUR_R7 & 0xFF, WHEEL_CUR_R7 >> 8)
    a_dae.emit(0xA2, 0x07, 0x8E, 0x00, 0x80, 0x8D, 0x01, 0x80)
    a_dae.emit(0xA9, 0x00, 0x8D, 0x06, 0x20, 0xA9, 0x10, 0x8D, 0x06, 0x20)
    a_dae.emit(0xA9, 0x21, 0x85, 0x18)
    a_dae.emit(0xA9, 0x0F, 0x85, 0x14, 0xA9, 0xBB, 0x85, 0x15)  # $DB0F - $2000 = $BB0F
    a_dae.emit(0xA0, 0x00)
    a_dae.label('d_tile')
    a_dae.emit(0xA2, 0x10)
    a_dae.label('d_byte')
    a_dae.emit(0xB1, 0x14, 0x8D, 0x07, 0x20, 0xE6, 0x14)
    a_dae.branch(0xD0, 'd_same')
    a_dae.emit(0xE6, 0x15)
    a_dae.label('d_same')
    a_dae.emit(0xCA)
    a_dae.branch(0xD0, 'd_byte')
    a_dae.emit(0xC6, 0x18)
    a_dae.branch(0xD0, 'd_tile')
    a_dae.emit(0xA9, 9, 0x8D, WHEEL_CUR_R7 & 0xFF, WHEEL_CUR_R7 >> 8)
    a_dae.emit(0xA2, 0x07, 0x8E, 0x00, 0x80, 0x8D, 0x01, 0x80)
    a_dae.emit(0x60)
    dae_bytes = a_dae.finish()
    assert len(dae_bytes) <= 0x60
    wram_assets_out[0xB30 : 0xB30 + len(dae_bytes)] = dae_bytes

    # 2. $DD1F..$DE53 (309B -> $6B90)
    dd_base = 0x6B90
    dd_buf = bytearray(prg[0xDD1F - 0x8000 : 0xDE54 - 0x8000])
    dd_delta = dd_base - 0xDD1F
    for src_pc in (0xDD27, 0xDD2C, 0xDD39, 0xDD40, 0xDD47, 0xDDA9, 0xDDE6):
        off = src_pc - 0xDD1F + 1
        old_val = dd_buf[off] | (dd_buf[off + 1] << 8)
        new_val = old_val + dd_delta
        dd_buf[off] = new_val & 0xFF
        dd_buf[off + 1] = new_val >> 8
    art_bytes = wheel_art.apply_art_patches_bank2(
        prg, wram_art_base=0x6A00, wram_dd1f_buf=dd_buf, wram_dd1f_base=dd_base,
    )
    assert len(dd_buf) <= 0x140 and len(art_bytes) <= 0x130
    wram_assets_out[0xB90 : 0xB90 + len(dd_buf)] = dd_buf
    wram_assets_out[0xA00 : 0xA00 + len(art_bytes)] = art_bytes

    # 3. $EAB8..$ECEF (568B -> $6D50)
    ea_base = 0x6D50
    ea_buf = bytearray(prg[0xEAB8 - 0x8000 : 0xECF0 - 0x8000])
    ea_delta = ea_base - 0xEAB8
    for src_pc in (0xEB06, 0xEB09, 0xEB4D, 0xEBFC, 0xEC44, 0xEC5A):
        off = src_pc - 0xEAB8 + 1
        old_val = ea_buf[off] | (ea_buf[off + 1] << 8)
        new_val = old_val + ea_delta
        ea_buf[off] = new_val & 0xFF
        ea_buf[off + 1] = new_val >> 8
    assert len(ea_buf) <= 0x260
    wram_assets_out[0xD50 : 0xD50 + len(ea_buf)] = ea_buf

    # Patch Bank 2 Q0 jump table entries JT[6], JT[9], JT[12], JT[18]
    jt_patches = (
        (0x8006, 0x6B30),
        (0x8009, 0x6D50 + (0xEAE9 - 0xEAB8)),
        (0x800C, 0x6D50),
        (0x8012, 0x6B90),
    )
    for addr, target in jt_patches:
        off = addr - 0x8000
        assert prg[off] == 0x4C
        prg[off + 1] = target & 0xFF
        prg[off + 2] = target >> 8


def _patch_bank3_for_mmc3(prg: bytearray, wram_assets_out: bytearray) -> None:
    """Add $6FB0 MMC3 R7 bank-window reader for Bank 3 voice sample streaming."""
    a = Asm6502(0x6FB0)
    a.emit(0xA0, 0x00, 0xA5, 0xC1, 0x85, 0xC8)              # LDY #0; LDA $C1; STA $C8
    a.emit(0xA5, 0xC2, 0xC9, 0xA0)                          # LDA $C2; CMP #$A0
    a.branch(0xB0, 'hi_bank')
    a.emit(0x85, 0xC9, 0xB1, 0xC8, 0x60)                    # STA $C9; LDA ($C8),Y; RTS
    a.label('hi_bank')
    a.emit(0x29, 0x1F, 0x09, 0xA0, 0x85, 0xC9)              # ($C2 & $1F) | $A0 -> $C9
    a.emit(0xA5, 0xC2, 0x4A, 0x4A, 0x4A, 0x4A, 0x4A)        # ($C2 >> 5) = 5, 6, 7
    a.emit(0x18, 0x69, 8)                                   # bank 13, 14, 15
    a.emit(0xCD, WHEEL_CUR_R7 & 0xFF, WHEEL_CUR_R7 >> 8)
    a.branch(0xF0, 'skip_r7')
    a.emit(0x8D, WHEEL_CUR_R7 & 0xFF, WHEEL_CUR_R7 >> 8)
    a.emit(0xA2, 0x07, 0x8E, 0x00, 0x80, 0x8D, 0x01, 0x80)
    a.label('skip_r7')
    a.emit(0xB1, 0xC8, 0x60)                                # LDA ($C8),Y; RTS
    b3_helper = a.finish()
    assert len(b3_helper) <= 0x80
    wram_assets_out[0xFB0 : 0xFB0 + len(b3_helper)] = b3_helper

    # Patch $80B5 (LDY #0; LDA ($C1),Y -> JSR $6FB0; NOP) and $80C5 (LDA ($C1),Y -> LDA ($C8),Y)
    assert prg[0x80B5 - 0x8000 : 0x80B9 - 0x8000] == bytes([0xA0, 0x00, 0xB1, 0xC1])
    prg[0x80B5 - 0x8000 : 0x80B9 - 0x8000] = bytes([0x20, 0xB0, 0x6F, 0xEA])
    assert prg[0x80C5 - 0x8000 : 0x80C7 - 0x8000] == bytes([0xB1, 0xC1])
    prg[0x80C5 - 0x8000 : 0x80C7 - 0x8000] = bytes([0xB1, 0xC8])


def patch_wheel_for_combined(
    wheel_bytes: bytes,
    restore_addr: int,
    *,
    base_5ff0: int = 0x29,
    base_5ff1: int = 0x00,
    reward_addr: int = WHEEL_REWARD_ADDR,
    reward_magic: int = WHEEL_REWARD_MAGIC,
    z2_bytes: bytes | None = None,
    enable_transitions: bool = False,
    game_id: int | None = None,
    standalone_stub: bool = False,
) -> bytes:
    """Build 1024KB PRG (4 x 256KB outer blocks) for Wheel of Barba inside barba.nes."""
    banks = patch_wheel(wheel_bytes, base_5ff1=base_5ff1, z2_bytes=z2_bytes)
    prg1024 = bytearray(b'\xFF' * (1024 * 1024))
    prg1024[0 : 8192] = make_wheel_boot_bank0(
        restore_addr,
        base_5ff0=base_5ff0,
        base_5ff1=base_5ff1,
        restore_r6=0x0C,
        restore_r7=0x0D,
        reward_addr=reward_addr,
        reward_magic=reward_magic,
        enable_transitions=enable_transitions,
        game_id=game_id,
    )
    prg1024[WHEEL_PRIZE_BANK * 8192 : (WHEEL_PRIZE_BANK + 1) * 8192] = build_wheel_prize_bank(wheel_bytes, z2_bytes=z2_bytes)
    for b in range(4):
        base = b * (256 * 1024) + 28 * 8192
        prg1024[base : base + 32768] = banks[b]
    return bytes(prg1024)


def build_standalone(
    out_path: Path,
    wheel_path: Path = Path('roms/wheel.nes'),
    z2_path: Path | None = None,
    *,
    mapper: str = '176',
    build_number: int | None = None,
) -> Path:
    """Wrap Wheel of Barba in a standalone Mapper 176 (FK23C) or Mapper 4 (MMC3) ROM."""
    if mapper not in ('176', 'mmc3'):
        raise ValueError(f'Unsupported mapper {mapper!r}; expected "176" or "mmc3"')
    if build_number is None:
        from build_history import HISTORY_FILE, build_subgame_if_changed
        build_subgame_if_changed(
            HISTORY_FILE, 'wheel', mapper,
            lambda bnum: build_standalone(out_path, wheel_path, z2_path, mapper=mapper, build_number=bnum).read_bytes(),
            out_path,
            compat=(mapper == 'mmc3'),
        )
        return out_path
    wheel_bytes = wheel_path.read_bytes()
    z2_bytes = z2_path.read_bytes() if z2_path is not None else None

    if mapper == 'mmc3':
        wram_assets = bytearray(b'\xFF' * 8192)
        banks = patch_wheel(
            wheel_bytes,
            z2_bytes=z2_bytes,
            build_number=build_number,
            mmc3_standalone=True,
            standalone_stub=True,
            wram_assets_out=wram_assets,
        )
        # Cold-boot reset stub in Bank 0 Q3 ($FF00, fixed at $E000-$FFFF on MMC3 power-on)
        stub_addr = 0xFF00
        cold_stub = bytes([
            0x78, 0xD8,                                             # SEI; CLD
            0xA9, 0x80, 0x8D, 0x01, 0xA0,                           # enable WRAM
            0xA9, 0x06, 0x8D, 0x00, 0x80, 0xA9, 0x03, 0x8D, 0x01, 0x80,  # R6 = 3 (boot bank)
            0x4C, 0x00, 0x80,                                       # JMP $8000
        ])
        b0 = bytearray(banks[0])
        off = stub_addr - 0x8000
        assert b0[off : off + len(cold_stub)] == b'\xFF' * len(cold_stub)
        b0[off : off + len(cold_stub)] = cold_stub
        rst_off = 0xFFFC - 0x8000
        assert b0[rst_off : rst_off + 2] == bytes([WHEEL_ORIG_RESET & 0xFF, WHEEL_ORIG_RESET >> 8])
        b0[rst_off : rst_off + 2] = bytes([stub_addr & 0xFF, stub_addr >> 8])
        banks[0] = bytes(b0)

        prg256 = bytearray(b'\xFF' * (256 * 1024))
        # Banks 0, 1 = Bank 0 Q0, Q1
        prg256[0 : 16384] = banks[0][0 : 16384]
        # Bank 2 = WHEEL_PRIZE_BANK
        prg256[2 * 8192 : 3 * 8192] = build_wheel_prize_bank(wheel_bytes, z2_bytes=z2_bytes)
        # Bank 3 = WHEEL_BOOT_BANK
        prg256[3 * 8192 : 4 * 8192] = make_wheel_boot_bank0(
            STANDALONE_RESTORE_ADDR,
            restore_r6=0x03,
            restore_r7=0x01,
            standalone_stub=True,
            build_number=build_number,
            mmc3_standalone=True,
        )
        # Banks 4..15 = Wheel Banks 1, 2, 3
        for b in (1, 2, 3):
            base = (b * 4) * 8192
            prg256[base : base + 32768] = banks[b]
        # Bank 29 = WRAM assets ($6000-$67FF)
        prg256[29 * 8192 : 30 * 8192] = wram_assets
        # Banks 30, 31 = Bank 0 Q2, Q3 (fixed $C000-$FFFF)
        prg256[30 * 8192 : 32 * 8192] = banks[0][16384 : 32768]

        # Standard iNES 1.0 Mapper 4 (MMC3), 256KB PRG, 0KB CHR (8KB CHR-RAM), Vertical + Battery
        hdr = bytearray(16)
        hdr[0:4] = b'NES\x1a'
        hdr[4] = 16     # 16 * 16KB = 256KB PRG
        hdr[5] = 0      # 0 CHR-ROM (8KB CHR-RAM)
        hdr[6] = 0x43   # Mapper 4 low=4, Vertical + Battery
        hdr[7] = 0x00   # iNES 1.0
        rom_bytes = bytes(hdr) + bytes(prg256)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(rom_bytes)
        return out_path

    banks = patch_wheel(wheel_bytes, z2_bytes=z2_bytes, build_number=build_number, standalone_stub=True)

    # Patch standalone reset vector ($FFFC) in Bank 0, Bank 1 (504..512KB power-on!), and Bank 3.
    cold_ram = bytes.fromhex(
        'a9 80 8d 01 a0 '        # $A001 = $80 (unlock $5FFx)
        'a9 21 8d f0 5f '        # $5FF0 = $21 (CHR-RAM + 256KB MMC3)
        'a9 00 8d f1 5f 8d f2 5f '  # $5FF1 = 0, $5FF2 = 0
        'a9 06 8d 00 80 a9 00 8d 01 80 '  # R6 = 0 (boot_bank0)
        '4c 00 80'               # JMP $8000
    )
    def make_cold_stub(addr: int) -> bytes:
        a_cold = Asm6502(addr)
        a_cold.emit(0x78, 0xD8, 0xA2, len(cold_ram) - 1)
        a_cold.label('cp')
        a_cold.abs_ref(0xBD, 'data')
        a_cold.emit(0x9D, 0x00, 0x03, 0xCA)
        a_cold.branch(0x10, 'cp')
        a_cold.emit(0x4C, 0x00, 0x03)
        a_cold.label('data')
        a_cold.emit(*cold_ram)
        return a_cold.finish()

    stub_len = len(make_cold_stub(0xFE00))
    rst_off = 0xFFFC - 0x8000
    for b_idx in (1, 3):
        bm = bytearray(banks[b_idx])
        idx = bm.find(b'\xFF' * stub_len, 0xFC00 - 0x8000, 0xFF80 - 0x8000)
        assert idx != -1, f'No {stub_len}B free in Bank {b_idx} $FC00-$FF7F'
        stub_addr = 0x8000 + idx
        bm[idx : idx + stub_len] = make_cold_stub(stub_addr)
        bm[rst_off : rst_off + 2] = bytes([stub_addr & 0xFF, stub_addr >> 8])
        banks[b_idx] = bytes(bm)

    b0_mut = bytearray(banks[0])
    assert b0_mut[rst_off : rst_off + 2] == bytes([WHEEL_ORIG_RESET & 0xFF, WHEEL_ORIG_RESET >> 8])
    b0_mut[rst_off : rst_off + 2] = bytes([0x00, 0x80])
    banks[0] = bytes(b0_mut)

    # Place each 32KB Wheel bank at the top 32KB (banks 28..31) of its own 256KB outer block.
    prg1024 = bytearray(b'\xFF' * (1024 * 1024))
    prg1024[0 : 8192] = make_wheel_boot_bank0(
        STANDALONE_RESTORE_ADDR,
        restore_r6=0x00,
        restore_r7=0x01,
        standalone_stub=True,
        build_number=build_number,
    )
    prg1024[WHEEL_PRIZE_BANK * 8192 : (WHEEL_PRIZE_BANK + 1) * 8192] = build_wheel_prize_bank(wheel_bytes, z2_bytes=z2_bytes)
    for b in range(4):
        base = b * (256 * 1024) + 28 * 8192
        prg1024[base : base + 32768] = banks[b]

    # NES 2.0 Mapper 176 (FK23C), 1024KB PRG, 32KB CHR-RAM (byte 11 = 0x09), 32KB PRG-RAM, Vertical mirroring
    hdr = bytearray(16)
    hdr[0:4] = b'NES\x1a'
    hdr[4] = 64     # 64 * 16KB = 1024KB PRG
    hdr[5] = 0      # 0 CHR-ROM (CHR-RAM)
    hdr[6] = 0x03   # Vertical mirroring + battery, mapper low = 0
    hdr[7] = 0xB8   # NES 2.0 + mapper mid = $B0 (176)
    hdr[10] = 0x90  # 32KB battery PRG-RAM
    hdr[11] = 0x09  # 32KB CHR-RAM

    rom_bytes = bytes(hdr) + bytes(prg1024)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(rom_bytes)
    return out_path


if __name__ == '__main__':
    root = Path(__file__).resolve().parent.parent
    out = build_standalone(root / 'build/subgames/wheel.nes', root / 'roms/wheel.nes')
    rom = out.read_bytes()
    assert len(rom) == 16 + 1024 * 1024
    assert rom[0:4] == b'NES\x1a'
    assert rom[4] == 64 and rom[5] == 0
    assert rom[11] == 0x09
    assert ((rom[6] >> 4) | (rom[7] & 0xF0)) == 176
    # Verify patched NMI vector in Bank 0 and cold-boot reset vector in Bank 3
    b0_end = 16 + 256 * 1024
    assert rom[b0_end - 6 : b0_end - 4] == bytes([WHEEL_NMI_HOOK & 0xFF, WHEEL_NMI_HOOK >> 8])
    assert rom[b0_end - 4 : b0_end - 2] == bytes([0x00, 0x80])
    assert rom[-4:-2] != bytes([WHEEL_ORIG_RESET & 0xFF, WHEEL_ORIG_RESET >> 8])
    print(f'Built {out} ({len(rom)} bytes) - all assertions passed.')
