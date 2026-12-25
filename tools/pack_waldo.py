"""Pack Barba + Where's Waldo? into a single NES 2.0 Mapper 176 ROM."""
from __future__ import annotations

from pathlib import Path

import build_waldo
from roar_sample import SAMPLE_ADDRESS, SAMPLE_CAPACITY


def make_waldo_nmi_hook() -> tuple[bytes, bytes]:
    """Assemble Waldo's split NMI return hook ($F8FB and $F922; Start+Select after 60 frames)."""
    # Part A at $F8FB (17 bytes):
    # 00: 48          PHA
    # 01: AD FF 7F    LDA $7FFF
    # 04: C9 3C       CMP #$3C
    # 06: B0 06       BCS +6 -> 0E (@go_pad)
    # 08: EE FF 7F    INC $7FFF
    # 0B: 4C 2A F9    JMP $F92A (@normal_nmi)
    # 0E (@go_pad):
    # 0E: 4C 22 F9    JMP $F922 (@check_pad)
    part_a = bytes.fromhex(
        '48 ad ff 7f c9 3c b0 06 ee ff 7f '
        '4c 2a f9 4c 22 f9'
    )
    # Part B at $F922 (15 bytes):
    # 00 ($F922): A5 06 29 0C C9 0C   LDA $06; AND #$0C; CMP #$0C
    # 06 ($F928): F0 04               BEQ +4 -> 0C ($F92E @do_return)
    # 08 ($F92A @normal_nmi): 68 4C 37 E2  PLA; JMP $E237
    # 0C ($F92E @do_return):  4C 7B F6     JMP $F67B (stage)
    part_b = bytes.fromhex(
        'a5 06 29 0c c9 0c f0 04 '
        '68 4c 37 e2 '
        '4c 7b f6'
    )
    return part_a, part_b


def make_waldo_win_hook() -> bytes:
    """Assemble Waldo's Moon Ending hook at $F941 (SEI, set Barba WRAM $648B=$57, $6804=1, then melt out)."""
    # 78          SEI
    # A9 A0       LDA #$A0
    # 8D 01 A0    STA $A001      ; WRAM bank 0 (keep $5FF0-$5FF3 locked)
    # A9 57       LDA #$57
    # 8D 8B 64    STA $648B      ; WALDO_HAT = WALDO_HAT_MAGIC
    # A9 01       LDA #$01
    # 8D 04 68    STA $6804      ; RA_LAST_WIN_GAME = 1 (waldo)
    # 4C 7B F6    JMP $F67B      ; melt-out & return ($F67B/$8C00 never reads WRAM)
    return bytes.fromhex('78 a9 a0 8d 01 a0 a9 57 8d 8b 64 a9 01 8d 04 68 4c 7b f6')


def make_waldo_seed_rng() -> tuple[bytes, bytes, bytes]:
    """Assemble Waldo's split boot RNG seeder ($F964, $F984, and $F9CA)."""
    # Part A1 at $F964 (20 bytes):
    # AD F0 7F    LDA $7FF0
    # D0 03       BNE +3 -> store
    # 4C CA F9    JMP $F9CA (@keep_hash)
    # 8D 00 02    STA $0200
    # AD F1 7F    LDA $7FF1
    # 8D 01 02    STA $0201
    # 4C 84 F9    JMP $F984
    part_a1 = bytes.fromhex(
        'ad f0 7f d0 03 4c ca f9 '
        '8d 00 02 ad f1 7f 8d 01 02 4c 84 f9'
    )
    # Part A2 at $F984 (7 bytes):
    # AD F2 7F    LDA $7FF2
    # 8D 02 02    STA $0202
    # 60          RTS
    part_a2 = bytes.fromhex('ad f2 7f 8d 02 02 60')
    # Part B at $F9CA (13 bytes):
    # @keep_hash:
    # AD 00 07    LDA $0700
    # 8D 00 02    STA $0200
    # AD 01 07    LDA $0701
    # 8D 01 02    STA $0201
    # 60          RTS
    part_b = bytes.fromhex('ad 00 07 8d 00 02 ad 01 07 8d 01 02 60')
    return part_a1, part_a2, part_b


def make_waldo_melt_out() -> bytes:
    """Assemble Waldo's 30-frame bottom-up wavy melt-out at $8F10 (Bank 17)."""
    # Uses ZP $08=frame, $09=wipe, $0A=band, $0B=nt; reads wave table at $8F00.
    base = 0x8F10
    buf = bytearray()
    labels: dict[str, int] = {}
    fixups: list[tuple[int, str, str]] = []

    def emit(*b: int) -> None:
        buf.extend(b)

    def label(name: str) -> None:
        labels[name] = base + len(buf)

    def branch(op: int, target: str) -> None:
        emit(op, 0)
        fixups.append(('rel', len(buf) - 1, target))

    def jmp(target: str) -> None:
        emit(0x4C, 0, 0)
        fixups.append(('abs', len(buf) - 2, target))

    emit(0x78, 0xA9, 0x00, 0x8D, 0x15, 0x40, 0x8D, 0x11, 0x40, 0x8D, 0x00, 0xE0, 0x85, 0x08)  # SEI; $4015=0; $4011=0; $E000=0; $08=0
    emit(0xA9, 0x40, 0x8D, 0x17, 0x40)                                      # $4017 = $40 (silence APU frame IRQ)
    label('frame_loop')
    emit(0xA9, 30, 0x38, 0xE5, 0x08, 0x85, 0x09)                            # $09 = 30 - frame
    emit(0x2C, 0x02, 0x20)                                                  # BIT $2002
    label('vb_wait')
    emit(0x2C, 0x02, 0x20)
    branch(0x10, 'vb_wait')                                                 # BPL @vb_wait
    emit(0xA5, 0x00, 0x29, 0x7C, 0x8D, 0x00, 0x20)                          # $2000 = $00 & $7C
    emit(0x2C, 0x02, 0x20, 0xA9, 0x00, 0x8D, 0x06, 0x20, 0x8D, 0x06, 0x20)  # BIT $2002; $2006 = 0
    emit(0xA5, 0x03, 0x8D, 0x05, 0x20, 0xA5, 0x04, 0x8D, 0x05, 0x20)        # $2005 = $03, $04
    emit(0xA5, 0x01, 0x09, 0x18, 0x8D, 0x01, 0x20)                          # $2001 = $01 | $18
    emit(0xA2, 21)                                                          # LDX #21
    label('pre_sl')
    emit(0xA0, 21)                                                          # LDY #21
    label('pre_in')
    emit(0x88)                                                              # DEY
    branch(0xD0, 'pre_in')
    emit(0xEA, 0xCA)                                                        # NOP; DEX
    branch(0xD0, 'pre_sl')
    emit(0xA9, 0x00, 0x85, 0x0A)                                            # band = 0
    label('band_loop')
    emit(0xA5, 0x0A, 0xC5, 0x09)                                            # CMP $09
    branch(0x90, 'band_vis')                                                # BCC @band_vis
    emit(0xA9, 0x00, 0x8D, 0x01, 0x20)                                      # $2001 = 0
    emit(0xA9, 0x3F, 0x8D, 0x06, 0x20, 0xA9, 0x00, 0x8D, 0x06, 0x20)        # $2006 = $3F00
    jmp('next_frame')
    label('band_vis')
    emit(0xA5, 0x0A, 0x18, 0x65, 0x08, 0x29, 0x0F, 0xAA, 0xBD, 0x00, 0x8F)  # LDA $8F00,X
    emit(0xA6, 0x08, 0xE0, 8)
    branch(0x90, 'scale_half')
    emit(0xE0, 16)
    branch(0x90, 'scale_done')
    emit(0xE0, 24)
    branch(0x90, 'scale_2x')
    emit(0x0A)                                                              # ASL A
    label('scale_2x')
    emit(0x0A)                                                              # ASL A
    jmp('scale_done')
    label('scale_half')
    emit(0xC9, 0x80, 0x6A)                                                  # CMP #$80; ROR A
    label('scale_done')
    emit(0xAA, 0xA5, 0x00, 0x29, 0x7F, 0x85, 0x0B, 0x8A)                    # TAX; $0B = $00 & $7F; TXA
    branch(0x30, 'neg_shear')                                               # BMI @neg_shear
    emit(0x18, 0x65, 0x03)                                                  # CLC; ADC $03
    branch(0x90, 'write_scroll')                                            # BCC @write_scroll
    emit(0xAA, 0xA5, 0x0B, 0x49, 0x01, 0x85, 0x0B, 0x8A)                    # flip NT bit 0
    jmp('write_scroll')
    label('neg_shear')
    emit(0x18, 0x65, 0x03)                                                  # CLC; ADC $03
    branch(0xB0, 'write_scroll')                                            # BCS @write_scroll
    emit(0xAA, 0xA5, 0x0B, 0x49, 0x01, 0x85, 0x0B, 0x8A)                    # flip NT bit 0
    label('write_scroll')
    emit(0xA6, 0x0B, 0x8E, 0x00, 0x20, 0x8D, 0x05, 0x20, 0xA9, 0x00, 0x8D, 0x05, 0x20)
    emit(0xA0, 158)                                                         # LDY #158
    label('band_wait')
    emit(0x88)                                                              # DEY
    branch(0xD0, 'band_wait')
    emit(0xE6, 0x0A, 0xA5, 0x0A, 0xC9, 30)                                  # INC band; CMP #30
    branch(0xB0, 'next_frame')                                              # BCS @next_frame
    jmp('band_loop')
    label('next_frame')
    emit(0xE6, 0x08, 0xA5, 0x08, 0xC9, 30)                                  # INC frame; CMP #30
    branch(0xB0, 'done')                                                    # BCS @done
    jmp('frame_loop')
    label('done')
    emit(0xA9, 0x00, 0x8D, 0x00, 0x20, 0x8D, 0x01, 0x20, 0x60)              # $2000=0; $2001=0; RTS

    for kind, pos, target in fixups:
        addr = labels[target]
        if kind == 'rel':
            rel = addr - (base + pos + 1)
            assert -128 <= rel <= 127, f'Branch out of range to {target}: {rel}'
            buf[pos] = rel & 0xFF
        else:
            buf[pos] = addr & 0xFF
            buf[pos + 1] = (addr >> 8) & 0xFF
    return bytes(buf)


def pack_combined(barba: bytes, restore_addr: int, waldo: bytes,
                  alternate_laugh_data: bytes | None = None,
                  f13: bytes | None = None,
                  extra_ids: list[str] | None = None,
                  roms_dir: Path | None = None,
                  portal_bank: bytes | None = None,
                  card_bank: bytes | None = None,
                  extra_prg_banks: dict[int, bytes] | None = None) -> bytes:
    """Combine a waldo_portal-enabled Barba ROM and modded Waldo ROM into Mapper 176."""
    assert waldo[:4] == b'NES\x1a' and waldo[4] in (8, 16) and waldo[5] in (0x10, 0x20)
    w_prg_size = waldo[4] * 16384

    b_prg = bytearray(barba[16 : 16 + 128 * 1024])
    b_chr = barba[16 + 128 * 1024 :]

    # Patch Barba's $FF81 WRAM enable from $80 -> $A0 (WRAM bank 0 + lock $5FF0-$5FF3)
    off_ff81 = 7 * 16384 + 0x3F81
    assert b_prg[off_ff81 : off_ff81 + 5] == bytes.fromhex('a9 80 8d 01 a0')
    b_prg[off_ff81 + 1] = 0xA0

    w_prg = bytearray(waldo[16 : 16 + w_prg_size])
    w_chr = waldo[16 + w_prg_size :]
    e000_off = w_prg_size - 0x2000

    # Patch Waldo's $E031 WRAM enable from $80 -> $A2 (WRAM bank 2 + lock $5FF0-$5FF3)
    assert w_prg[e000_off + 0x0031 : e000_off + 0x0036] == bytes.fromhex('a9 80 8d 01 a0')
    w_prg[e000_off + 0x0032] = 0xA2

    # Skip Waldo's first (copyright/splash) screen ($E0E9: JSR $A045 -> NOP NOP NOP)
    assert w_prg[e000_off + 0x00E9 : e000_off + 0x00EC] == bytes.fromhex('20 45 a0')
    w_prg[e000_off + 0x00E9 : e000_off + 0x00EC] = bytes.fromhex('ea ea ea')

    # Skip Waldo's difficulty selection screen ($E114: JSR $AB85 -> JSR $F69B)
    # and explicitly set $0600 = 0 (Easy) and $0603 = 0 (normal game) since
    # Waldo's RESET only clears $0000-$05FF (leaving Zelda II WRAM at $0600 stale),
    # plus call $E557 with A=$09 (which $AB8F did) so sprite CHR banks R2-R5
    # ($09/$0A/$0B/$19) are mapped for the Ticket screen's 4-digit timer ($D0-$F7).
    assert w_prg[e000_off + 0x0114 : e000_off + 0x0117] == bytes.fromhex('20 85 ab')
    w_prg[e000_off + 0x0114 : e000_off + 0x0117] = bytes.fromhex('20 9b f6')
    diff_init = bytes.fromhex('a9 00 8d 00 06 8d 03 06 a9 09 20 57 e5 18 60')
    assert all(x == 0 for x in w_prg[e000_off + 0x169B : e000_off + 0x169B + len(diff_init)])
    w_prg[e000_off + 0x169B : e000_off + 0x169B + len(diff_init)] = diff_init

    # Replace Title Screen's JSR $E79C at $A025 (Bank 3) with JSR $C881 (Bank 16 trampoline -> Bank 17 $D000)
    assert w_prg[0x06025:0x06028] == bytes.fromhex('20 9c e7')
    w_prg[0x06025:0x06028] = bytes.fromhex('20 81 c8')

    # Patch Waldo's NMI hook ($F8FB/$F922), RNG seeder ($F964/$F984/$F9CA), and Moon win hook ($F941)
    nmi_a, nmi_b = make_waldo_nmi_hook()
    win_hook = make_waldo_win_hook()
    seed_a1, seed_a2, seed_b = make_waldo_seed_rng()
    assert len(nmi_a) <= 18 and len(nmi_b) <= 18
    assert len(seed_a1) <= 21 and len(seed_a2) <= 21 and len(seed_b) <= 13 and len(win_hook) <= 19
    assert all(x == 0 for x in w_prg[e000_off + 0x18FB : e000_off + 0x18FB + len(nmi_a)])
    assert all(x == 0 for x in w_prg[e000_off + 0x1922 : e000_off + 0x1922 + len(nmi_b)])
    assert all(x == 0 for x in w_prg[e000_off + 0x1964 : e000_off + 0x1964 + len(seed_a1)])
    assert all(x == 0 for x in w_prg[e000_off + 0x1984 : e000_off + 0x1984 + len(seed_a2)])
    assert all(x == 0 for x in w_prg[e000_off + 0x19CA : e000_off + 0x19CA + len(seed_b)])
    assert all(x == 0 for x in w_prg[e000_off + 0x1941 : e000_off + 0x1941 + len(win_hook)])
    w_prg[e000_off + 0x18FB : e000_off + 0x18FB + len(nmi_a)] = nmi_a
    w_prg[e000_off + 0x1922 : e000_off + 0x1922 + len(nmi_b)] = nmi_b
    w_prg[e000_off + 0x1964 : e000_off + 0x1964 + len(seed_a1)] = seed_a1
    w_prg[e000_off + 0x1984 : e000_off + 0x1984 + len(seed_a2)] = seed_a2
    w_prg[e000_off + 0x19CA : e000_off + 0x19CA + len(seed_b)] = seed_b
    w_prg[e000_off + 0x1941 : e000_off + 0x1941 + len(win_hook)] = win_hook
    assert w_prg[e000_off + 0x1FFA : e000_off + 0x1FFC] == bytes.fromhex('37 e2')
    w_prg[e000_off + 0x1FFA : e000_off + 0x1FFC] = bytes.fromhex('fb f8')

    # Seed Waldo's RNG ($0200-$0202) from Barba's $7FF0-$7FF2 at boot ($E09A)
    assert w_prg[e000_off + 0x009A : e000_off + 0x00A6] == bytes.fromhex('ad 00 07 8d 00 02 ad 01 07 8d 01 02')
    w_prg[e000_off + 0x009A : e000_off + 0x00A6] = bytes.fromhex('20 64 f9') + b'\xEA' * 9

    # Hook end of Moon Ending ($A1B3 in Bank 0: JMP $E4EC -> JMP $F941) so it sets WALDO_HAT and waves out to Barba
    assert w_prg[0x01B3:0x01B6] == bytes.fromhex('4c ec e4')
    w_prg[0x01B3:0x01B6] = bytes.fromhex('4c 41 f9')

    # Hook end of Game Over ($E1D9 in Fixed Bank: JMP $E0F2 -> JMP $F67B) so it skips the main menu and returns to Barba
    assert w_prg[e000_off + 0x01D9 : e000_off + 0x01DC] == bytes.fromhex('4c f2 e0')
    w_prg[e000_off + 0x01D9 : e000_off + 0x01DC] = bytes.fromhex('4c 7b f6')

    # Disable PPU NMI before the melt waits for its first VBlank. The shortcut
    # enters here from NMI, and a second NMI would restart the melt every frame.
    # Keep Waldo's other PPUCTRL bits during the transition.
    stage = bytes.fromhex(
        'a5 00 29 7f 8d 00 20 '          # PPUCTRL = $00 & $7F
        'a9 06 8d 00 80 a9 11 8d 01 80 ' # Map bank 17 at $8000
        '20 10 8f '                      # JSR WaldoMeltOut ($8F10)
        '4c 00 8e'                       # JMP return trampoline loader ($8E00)
    )
    assert len(stage) <= 24
    assert all(x == 0 for x in w_prg[e000_off + 0x167B : e000_off + 0x167B + len(stage)])
    w_prg[e000_off + 0x167B : e000_off + 0x167B + len(stage)] = stage

    # Build 512KB PRG:
    #   0..128KB   : Barba
    #   128..144KB : Barba Bank 8 (PORTAL_BANK)
    #   240..256KB : Barba fixed bank ($C000-$FFFF)
    #   256..512KB : Where's Barba? (banks 0..13, bank 16 DPCM+roar+wipe+tramp, banks 30..31 fixed)
    prg512 = bytearray(b'\xFF' * (512 * 1024))
    prg512[0 : 128 * 1024] = b_prg
    if portal_bank is not None:
        assert len(portal_bank) <= 16 * 1024
        prg512[128 * 1024 : 128 * 1024 + len(portal_bank)] = portal_bank
    if card_bank is not None:
        # PRG Bank 9 (144..160 KB): Barba's Arcade player card (CARD_BANK).
        assert len(card_bank) <= 16 * 1024
        assert all(x == 0xFF for x in prg512[144 * 1024 : 160 * 1024])
        prg512[144 * 1024 : 144 * 1024 + len(card_bank)] = card_bank
    if extra_prg_banks:
        for bank_idx, bank_data in extra_prg_banks.items():
            assert 9 <= bank_idx <= 14, f'Invalid extra PRG bank {bank_idx}'
            assert len(bank_data) <= 16 * 1024, f'PRG bank {bank_idx} exceeds 16 KB'
            start_off = bank_idx * 16 * 1024
            if bank_idx == 9 and card_bank is not None:
                continue
            assert all(x == 0xFF for x in prg512[start_off : start_off + 16 * 1024])
            prg512[start_off : start_off + len(bank_data)] = bank_data
    prg512[240 * 1024 : 256 * 1024] = b_prg[112 * 1024 : 128 * 1024]
    if alternate_laugh_data is not None:
        assert len(alternate_laugh_data) == SAMPLE_CAPACITY
        # Pages 14/15 and 30/31 mirror each other except for the DMC allocation.
        start = 112 * 1024 + SAMPLE_ADDRESS - 0xC000
        prg512[start : start + SAMPLE_CAPACITY] = alternate_laugh_data
    if w_prg_size == 128 * 1024:
        prg512[256 * 1024 : 384 * 1024] = w_prg
        prg512[496 * 1024 : 512 * 1024] = w_prg[112 * 1024 : 128 * 1024]
    else:
        prg512[256 * 1024 : 512 * 1024] = w_prg

    tramp = (
        bytes.fromhex(
            'a9 80 8d 01 a0 '
            'a9 01 8d f0 5f '
            'a9 00 8d f1 5f 8d f2 5f '
            'a9 06 8d 00 80 a9 0c 8d 01 80 '
            'a9 07 8d 00 80 a9 0d 8d 01 80 '
            '4c'
        )
        + restore_addr.to_bytes(2, 'little')
    )
    # Bank 17 $8E00/$8E10 (offset 0x0E00/0x0E10, in Bank 17 free region $CD1A-$DFFF)
    bank17_loader = bytes([0xA2, len(tramp) - 1]) + bytes.fromhex('bd 10 8e 9d 00 03 ca 10 f7 4c 00 03')
    assert all(x == 0xFF for x in prg512[392 * 1024 + 0x0E00 : 392 * 1024 + 0x0E10 + len(tramp)])
    prg512[392 * 1024 + 0x0E00 : 392 * 1024 + 0x0E00 + len(bank17_loader)] = bank17_loader
    prg512[392 * 1024 + 0x0E10 : 392 * 1024 + 0x0E10 + len(tramp)] = tramp

    # TitleWipeIn in Bank 17 at $D000 (offset 0x1000) + wave table at $CF00/$8F00 (offset 0x0F00)
    title_wipe = bytes.fromhex(
        'a0 11 b1 1a 99 32 00 88 10 f8 a5 02 c5 02 f0 fc ea ea '                 # $D000: setup_nt ($1A/$1B already set) + wait NMI ($02)
        '78 a9 08 8d 00 20 a9 1d 85 08 '                                        # $D012: SEI; frame = 29
        'a9 1e 38 e5 08 85 09 '                                                 # $D01C (@frame_loop): reveal_band = 30 - frame
        '2c 02 20 2c 02 20 10 fb '                                              # $D023: wait VBlank
        'a9 40 8d 00 80 a5 38 8d 01 80 '                                        # $D02B: R0 = $38
        'a9 41 8d 00 80 a5 3e 8d 01 80 '                                        # $D035: R1 = $3E
        'a9 08 8d 00 20 2c 02 20 a9 00 8d 06 20 8d 06 20 8d 05 20 8d 05 20 a9 1e 8d 01 20 '  # $D03F: reset v/scroll; render on
        'a2 15 a0 15 88 d0 fd ea ca d0 f7 '                                     # $D05A: wait 21 scanlines
        'a9 00 85 0a '                                                          # $D065: band = 0
        'a5 0a c9 10 d0 14 '                                                    # $D069 (@band_loop): if band == 16
        'a9 40 8d 00 80 a5 39 8d 01 80 '                                        # $D06F: R0 = $39
        'a9 41 8d 00 80 a5 3f 8d 01 80 '                                        # $D079: R1 = $3F
        'a5 0a c5 09 90 12 '                                                    # $D083: if band >= reveal_band
        'a9 00 8d 01 20 a9 3f 8d 06 20 a9 01 8d 06 20 '                         # $D089: $2001=0; $2006=$3F01 (black)
        '4c c8 d0 '                                                             # $D098: JMP $D0C8 (@next_frame)
        '18 65 08 29 0f aa bd 00 cf '                                           # $D09B: LDA $CF00,X (wave)
        'a6 08 e0 08 90 06 0a e0 10 90 01 0a '                                  # $D0A4: scale wave by frame
        '8d 05 20 a9 00 8d 05 20 '                                              # $D0B0: $2005 = shear, $2005 = 0
        'a0 a0 88 d0 fd '                                                       # $D0B8: wait 8 scanlines
        'e6 0a a5 0a c9 1e b0 03 4c 69 d0 '                                     # $D0BD: band++; if < 30 JMP $D069
        'c6 08 10 03 4c d2 d0 4c 1c d0 '                                        # $D0C8 (@next_frame): frame--; if >= 0 JMP $D01C
        '2c 02 20 10 fb '                                                       # $D0D2 (@done): wait VBlank
        'a9 00 8d 03 20 8d 06 20 8d 06 20 8d 05 20 8d 05 20 '                   # $D0D7: OAMADDR=0; reset $2006/$2005
        'a9 07 8d 14 40 '                                                       # $D0E8: OAM DMA $0700 (restores OAM[0..1] after mid-frame $2001=0)
        'a9 1e 85 01 a9 ff 85 30 a9 88 85 00 8d 00 20 58 60'                    # $D0ED: enable NMI/IRQ; CLI; RTS
    )
    assert len(title_wipe) <= 0x100
    wave_tbl = bytes.fromhex('00 02 04 05 06 05 04 02 00 fe fc fb fa fb fc fe')
    title_wipe_tramp = bytes.fromhex(
        '86 1a 85 1b '                          # STX $1A; STA $1B
        '78 a9 46 8d 00 80 a9 11 8d 01 80 58 '  # SEI; R6 = Bank 17 ($C000-$DFFF); CLI
        '20 00 d0 '                             # JSR TitleWipeIn ($D000)
        '78 a9 46 8d 00 80 a9 10 8d 01 80 58 '  # SEI; R6 = Bank 16 ($C000-$DFFF); CLI
        '60'                                    # RTS
    )
    assert all(x == 0xFF for x in prg512[384 * 1024 + 0x0881 : 384 * 1024 + 0x0881 + len(title_wipe_tramp)])
    assert all(x == 0xFF for x in prg512[392 * 1024 + 0x0881 : 392 * 1024 + 0x0881 + len(title_wipe_tramp)])
    prg512[384 * 1024 + 0x0881 : 384 * 1024 + 0x0881 + len(title_wipe_tramp)] = title_wipe_tramp
    prg512[392 * 1024 + 0x0881 : 392 * 1024 + 0x0881 + len(title_wipe_tramp)] = title_wipe_tramp
    melt_out = make_waldo_melt_out()
    assert len(melt_out) <= 0x1000 - 0x0F10
    assert all(x == 0xFF for x in prg512[392 * 1024 + 0x0F00 : 392 * 1024 + 0x0F10 + len(melt_out)])
    assert all(x == 0xFF for x in prg512[392 * 1024 + 0x1000 : 392 * 1024 + 0x1000 + len(title_wipe)])
    prg512[392 * 1024 + 0x0F00 : 392 * 1024 + 0x0F00 + len(wave_tbl)] = wave_tbl
    prg512[392 * 1024 + 0x0F10 : 392 * 1024 + 0x0F10 + len(melt_out)] = melt_out
    prg512[392 * 1024 + 0x1000 : 392 * 1024 + 0x1000 + len(title_wipe)] = title_wipe

    # Cold-boot stub in 504..512KB (power-on starts in 512KB mode):
    # Place 16-byte RAM stub and 16-byte loader in the first two >=16B zero runs in $E000-$FFFF.
    off_504 = 504 * 1024
    boot_ram = bytes.fromhex('a9 01 8d f0 5f a9 00 8d f1 5f 8d f2 5f 6c fc ff')

    def _alloc_zero_run(size: int) -> int:
        run = 0
        for i in range(0x2000):
            if prg512[off_504 + i] == 0:
                run += 1
                if run == size:
                    return 0xE000 + i - run + 1
            else:
                run = 0
        raise AssertionError(f'No {size}-byte zero run in $E000-$FFFF')

    ram_src = _alloc_zero_run(len(boot_ram))
    prg512[off_504 + (ram_src - 0xE000) : off_504 + (ram_src - 0xE000) + len(boot_ram)] = boot_ram
    # 14-byte loader (hardware RESET already sets I=1, and Z2 RESET runs SEI; CLD)
    boot = bytes.fromhex('a2 0f bd') + ram_src.to_bytes(2, 'little') + bytes.fromhex('9d 00 03 ca 10 f7 4c 00 03')
    boot_addr = _alloc_zero_run(len(boot))
    prg512[off_504 + (boot_addr - 0xE000) : off_504 + (boot_addr - 0xE000) + len(boot)] = boot
    prg512[off_504 + 0x1FFC : off_504 + 0x1FFE] = boot_addr.to_bytes(2, 'little')

    # 512KB CHR: 0..256KB Barba, 256..384KB Waldo, 384..416KB F13 (if provided), 416..512KB free
    chr512 = bytearray(b'\xFF' * (512 * 1024))
    chr512[0 : 256 * 1024] = b_chr
    chr512[256 * 1024 : 384 * 1024] = w_chr[: 128 * 1024]
    if len(w_chr) > 128 * 1024:
        # 4KB Bank 48 ($C0..$C3) -> 1KB banks 448..451 (448KB..452KB), above 64KB f13_chr (384..448KB)
        chr512[448 * 1024 : 452 * 1024] = w_chr[48 * 4096 : 49 * 4096]
        # 1KB Bank 196 ($C4) -> 1KB bank 452 (452KB..453KB) for search-level Barba & fireballs
        chr512[452 * 1024 : 453 * 1024] = w_chr[196 * 1024 : 197 * 1024]
        # 1KB Bank 198 ($C6) -> 1KB bank 454 (454KB..455KB) for Title Screen Stamp Barba sprite overlay
        chr512[454 * 1024 : 455 * 1024] = w_chr[198 * 1024 : 199 * 1024]
        # 4KB Banks 50..54 ($C8..$DB) -> 1KB banks 456..475 (456KB..476KB) for Vanilla Title/sprite CHR
        chr512[456 * 1024 : 476 * 1024] = w_chr[200 * 1024 : 220 * 1024]

    extras = [
        sid for sid in (extra_ids or ())
        if sid in ('feud', 'dk', 'smb', 'duck', 'mm2', 'wheel', 'zelda', 'mtpo', 'snake', 'sml')
    ]
    has_chr_ram = any(sid in extras for sid in ('feud', 'mm2', 'wheel', 'zelda', 'sml'))

    if extras:
        import rom_layout
        assert roms_dir is not None, 'roms_dir is required when packing extra subgames'
        prg4096 = bytearray(b'\xFF' * (4096 * 1024))
        prg4096[0 : 512 * 1024] = prg512
        chr2048 = bytearray(b'\xFF' * (2048 * 1024))
        # Copy only Barba's 0..256KB CHR; Waldo's full 256KB CHR lives at $5FF2=$E0 (1792..2048KB).
        chr2048[0 : 256 * 1024] = chr512[0 : 256 * 1024]
        waldo_part = rom_layout.PARTITIONS_BY_ID['waldo']
        assert len(w_chr) <= waldo_part.chr_size
        chr2048[waldo_part.chr_offset : waldo_part.chr_offset + len(w_chr)] = w_chr
        if f13 is not None:
            import pack_f13
            f13_extra, f13_prg, f13_chr = pack_f13.patch_f13(f13)
            f13_bank0 = pack_f13.make_f13_bank0(restore_addr, reward_addr=0x63B1, reward_magic=0x01)
            prg4096[512 * 1024 : 520 * 1024] = f13_bank0
            prg4096[712 * 1024 : 736 * 1024] = f13_extra
            prg4096[736 * 1024 : 768 * 1024] = f13_prg
            assert 384 * 1024 + len(f13_chr) <= 448 * 1024
            chr2048[384 * 1024 : 384 * 1024 + len(f13_chr)] = f13_chr
        z2_orig = (roms_dir / 'z2.nes').read_bytes()
        if 'dk' in extras:
            import pack_dk
            dk_part = rom_layout.PARTITIONS_BY_ID['dk']
            dk_prg, dk_chr = pack_dk.patch_dk_for_combined(
                (roms_dir / 'dk.nes').read_bytes(), z2_orig, restore_addr, reward_addr=0x63B3, reward_magic=0x01,
                enable_transitions=True, game_id=4,
            )
            prg4096[dk_part.prg_offset : dk_part.prg_offset + len(dk_prg)] = dk_prg
            chr2048[dk_part.chr_offset : dk_part.chr_offset + len(dk_chr)] = dk_chr
        if 'smb' in extras:
            import pack_smb
            smb_part = rom_layout.PARTITIONS_BY_ID['smb']
            smb_prg, smb_chr = pack_smb.patch_smb_for_combined(
                (roms_dir / 'smb.nes').read_bytes(), z2_orig, restore_addr, reward_addr=0x63B4, reward_magic=0x01,
                enable_transitions=True, game_id=5,
            )
            prg4096[smb_part.prg_offset : smb_part.prg_offset + len(smb_prg)] = smb_prg
            chr2048[smb_part.chr_offset : smb_part.chr_offset + len(smb_chr)] = smb_chr
        if 'duck' in extras:
            import pack_duck
            duck_part = rom_layout.PARTITIONS_BY_ID['duck']
            duck_prg, duck_chr = pack_duck.patch_duck_for_combined(
                (roms_dir / 'duck.nes').read_bytes(), z2_orig, restore_addr, reward_addr=0x63B5, reward_magic=0x01,
                enable_transitions=True, game_id=6,
            )
            prg4096[duck_part.prg_offset : duck_part.prg_offset + len(duck_prg)] = duck_prg
            chr2048[duck_part.chr_offset : duck_part.chr_offset + len(duck_chr)] = duck_chr
        if 'snake' in extras:
            import pack_snake
            snake_part = rom_layout.PARTITIONS_BY_ID['snake']
            snake_prg, snake_chr = pack_snake.patch_snake_for_combined(
                z2_orig, restore_addr, reward_addr=0x63BB, reward_magic=0x01,
                enable_transitions=True, game_id=11,
            )
            prg4096[snake_part.prg_offset : snake_part.prg_offset + len(snake_prg)] = snake_prg
            chr2048[snake_part.chr_offset : snake_part.chr_offset + len(snake_chr)] = snake_chr
        if 'sml' in extras:
            import pack_sml
            sml_part = rom_layout.PARTITIONS_BY_ID['sml']
            sml_prg = pack_sml.patch_sml_for_combined(
                (roms_dir / 'sml.gb').read_bytes(),
                restore_addr,
                reward_addr=0x63BC,
                game_id=12,
            )
            prg4096[sml_part.prg_offset : sml_part.prg_offset + len(sml_prg)] = sml_prg
        if 'mm2' in extras:
            import pack_mm2
            mm2_part = rom_layout.PARTITIONS_BY_ID['mm2']
            mm2_prg = pack_mm2.patch_mm2(
                (roms_dir / 'mm2.nes').read_bytes(), restore_addr, reward_addr=0x63B7, reward_magic=0x01, z2_bytes=z2_orig,
                enable_transitions=True, game_id=7,
            )
            prg4096[mm2_part.prg_offset : mm2_part.prg_offset + mm2_part.prg_size] = mm2_prg
        if 'wheel' in extras:
            import pack_wheel
            wheel_part = rom_layout.PARTITIONS_BY_ID['wheel']
            wheel_prg = pack_wheel.patch_wheel_for_combined(
                (roms_dir / 'wheel.nes').read_bytes(),
                restore_addr,
                base_5ff0=wheel_part.reg_5ff0,
                base_5ff1=wheel_part.reg_5ff1,
                reward_addr=0x63B8,
                reward_magic=0x01,
                enable_transitions=True,
                game_id=8,
            )
            prg4096[wheel_part.prg_offset : wheel_part.prg_offset + wheel_part.prg_size] = wheel_prg
        if 'feud' in extras:
            import pack_feud
            feud_part = rom_layout.PARTITIONS_BY_ID['feud']
            feud_prg, feud_roar, feud_chr = pack_feud.patch_feud_for_combined(
                (roms_dir / 'feud.nes').read_bytes(),
                (roms_dir / 'z2.nes').read_bytes(),
                restore_addr,
                base_5ff1=feud_part.reg_5ff1,
                roar_5ff1=feud_part.reg_5ff1 + 0x10,
                base_5ff2=feud_part.reg_5ff2,
                reward_addr=0x63B2,
                reward_magic=0x01,
                enable_transitions=True,
                game_id=3,
            )
            prg4096[feud_part.prg_offset : feud_part.prg_offset + 256 * 1024] = feud_prg
            prg4096[feud_part.prg_offset + 256 * 1024 : feud_part.prg_offset + feud_part.prg_size] = feud_roar
            chr2048[feud_part.chr_offset : feud_part.chr_offset + len(feud_chr)] = feud_chr
        if 'zelda' in extras:
            import pack_zelda
            z1_part = rom_layout.PARTITIONS_BY_ID['zelda']
            z1_prg = pack_zelda.patch_zelda(
                (roms_dir / 'zelda.nes').read_bytes(), restore_addr, reward_addr=0x63B9, reward_magic=0x01,
                enable_transitions=True, game_id=9,
            )
            prg4096[z1_part.prg_offset : z1_part.prg_offset + len(z1_prg)] = z1_prg
        if 'mtpo' in extras:
            import pack_mtpo
            mtpo_part = rom_layout.PARTITIONS_BY_ID['mtpo']
            mtpo_prg, mtpo_chr = pack_mtpo.patch_mtpo(
                (roms_dir / 'mtpo.nes').read_bytes(), restore_addr, reward_addr=0x63BA, reward_magic=0x01,
                enable_transitions=True, game_id=10,
            )
            prg4096[mtpo_part.prg_offset : mtpo_part.prg_offset + len(mtpo_prg)] = mtpo_prg
            chr2048[mtpo_part.chr_offset : mtpo_part.chr_offset + len(mtpo_chr)] = mtpo_chr
        prg_out = bytes(prg4096)
        chr_out = bytes(chr2048)
        prg_16k_count = 0x00   # 256 * 16KB = 4096KB (with hdr[9] bit 0 = 1)
        chr_8k_count = 0x00    # 256 * 8KB  = 2048KB (with hdr[9] bit 4 = 1)
        size_msb = 0x11
    elif f13 is not None:
        import pack_f13
        f13_extra, f13_prg, f13_chr = pack_f13.patch_f13(f13)
        f13_bank0 = pack_f13.make_f13_bank0(restore_addr, reward_addr=0x63B1, reward_magic=0x01)
        prg1024 = bytearray(b'\xFF' * (1024 * 1024))
        prg1024[0 : 512 * 1024] = prg512
        prg1024[512 * 1024 : 520 * 1024] = f13_bank0
        prg1024[712 * 1024 : 736 * 1024] = f13_extra
        prg1024[736 * 1024 : 768 * 1024] = f13_prg
        prg1024[1008 * 1024 : 1024 * 1024] = prg512[496 * 1024 : 512 * 1024]
        assert 384 * 1024 + len(f13_chr) <= 512 * 1024
        chr512[384 * 1024 : 384 * 1024 + len(f13_chr)] = f13_chr
        prg_out = bytes(prg1024)
        chr_out = bytes(chr512)
        prg_16k_count = 64
        chr_8k_count = 64
        size_msb = 0x00
    else:
        prg_out = bytes(prg512)
        chr_out = bytes(chr512)
        prg_16k_count = 32
        chr_8k_count = 64
        size_msb = 0x00

    # NES 2.0 Mapper 176 (FK23C), up to 4MB PRG, 2MB CHR, 32KB battery WRAM (+32KB CHR-RAM)
    hdr = bytearray(16)
    hdr[0:4] = b'NES\x1a'
    hdr[4] = prg_16k_count
    hdr[5] = chr_8k_count
    hdr[6] = 0x02
    hdr[7] = 0xB8
    hdr[9] = size_msb
    hdr[10] = 0x90
    if has_chr_ram:
        hdr[11] = 0x09

    return bytes(hdr) + prg_out + chr_out


def pack() -> Path:
    """Build the combined Barba + Waldo ROM as build/barba.nes and play/barba.nes."""
    from build import ROOT, build

    build(ROOT / 'roms/z2.nes', ROOT / 'build', ROOT / 'assets/roar.wav', waldo_portal=True)
    return ROOT / 'play/barba.nes'


if __name__ == '__main__':
    out = pack()
    print(f'Built {out} ({out.stat().st_size:,} bytes)')
