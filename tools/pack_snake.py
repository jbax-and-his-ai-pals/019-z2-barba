"""Assemble and pack Barba Snake (original 2D grid Snake, MMC3 / Mapper 176)."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from asm6502 import Asm6502
from build_history import HISTORY_FILE, build_subgame_if_changed
from nes import load_source
from portal_transitions import TransitionAsm, build_return_helper, emit_clean_apu_mute, emit_wavy_transition
import roar_sample
from snake_art import build_snake_chr, compile_dragon_logo, extract_z2_stage_maps
from subgame_pack import make_rom_header

ROOT = _TOOLS_DIR.parent

# Fixed WRAM entry points ($7800-$7BFF)
SNAKE_WRAM_CODE_BASE = 0x7800
SNAKE_NMI_HOOK       = 0x7840
SNAKE_WIN_HOOK       = 0x7870
SNAKE_RETURN         = 0x7960
SNAKE_BOOT           = 0x7AE0

# Guest WRAM state ($7FD0-$7FFF)
SNAKE_WIPE_DONE      = 0x7FD0
SNAKE_TR_FRAME       = 0x7FD1
SNAKE_TR_CUT         = 0x7FD2
SNAKE_TR_BAND        = 0x7FD3
SNAKE_TR_DIR         = 0x7FD4
SNAKE_PORTAL_ARG     = 0x7FFC
SNAKE_WIN_FLAG       = 0x7FFE
SNAKE_DEBOUNCE       = 0x7FFF

SNAKE_PAD1_ZP        = 0x13
SNAKE_START_SELECT   = 0x30
SNAKE_REWARD_ADDR    = 0x63BB
SNAKE_REWARD_MAGIC   = 0x01


def _find_cc65(name: str) -> str:
    local = ROOT / f'.tools/cc65/bin/{name}.exe'
    result = str(local) if local.exists() else shutil.which(name)
    if not result:
        raise ValueError(f'{name} is missing. Install cc65; see docs/BUILD.md.')
    return result


def assemble_snake(out_dir: Path) -> tuple[bytearray, bytearray, bytearray, dict[str, int]]:
    """Assemble src/snake.asm via ca65/ld65 and return (bank0, bank30, bank31, labels)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    obj = out_dir / 'snake.o'
    lbl = out_dir / 'snake.lbl'
    subprocess.run(
        [_find_cc65('ca65'), str(ROOT / 'src/snake.asm'), '-I', str(ROOT / 'src'), '-o', str(obj)],
        cwd=out_dir,
        check=True,
    )
    subprocess.run(
        [_find_cc65('ld65'), '-C', str(ROOT / 'src/snake.cfg'), str(obj), '-Ln', str(lbl)],
        cwd=out_dir,
        check=True,
    )
    labels: dict[str, int] = {}
    for line in lbl.read_text(encoding='utf-8').splitlines():
        parts = line.split()
        if len(parts) >= 3 and not parts[2].startswith('.@'):
            labels[parts[2].lstrip('.')] = int(parts[1], 16)
    b0 = bytearray((out_dir / 'snake-bank0.bin').read_bytes())
    b30 = bytearray((out_dir / 'snake-bank30.bin').read_bytes())
    b31 = bytearray((out_dir / 'snake-bank31.bin').read_bytes())
    assert len(b0) == 8192 and len(b30) == 8192 and len(b31) == 8192
    return b0, b30, b31, labels


def assemble_snake_transitions(base_addr: int, orig_nmi: int) -> tuple[bytes, dict[str, int]]:
    """Assemble 30-frame wavy enter/exit transition routines in Bank 31."""
    a = TransitionAsm(base_addr)
    a.label('snake_trans_core')
    emit_wavy_transition(
        a,
        prefix='snk',
        frame_addr=SNAKE_TR_FRAME,
        cut_addr=SNAKE_TR_CUT,
        band_addr=SNAKE_TR_BAND,
        dir_addr=SNAKE_TR_DIR,
        ppuctrl_addr=0x08,
        ppuctrl_mask=0x7C,
        ppumask_addr=0x09,
        end_on_vblank=False,
    )
    a.label('snake_wipe_check')
    a.lda(SNAKE_WIPE_DONE)
    a.branch(0xD0, 'swc_orig')
    a.lda(0x09)
    a.and_imm(0x08)
    a.branch(0xF0, 'swc_orig')
    a.lda(SNAKE_DEBOUNCE)
    a.cmp_imm(0x02)
    a.branch(0x90, 'swc_orig')
    a.emit(0x8A, 0x48, 0x98, 0x48)  # TXA; PHA; TYA; PHA
    a.inc(SNAKE_WIPE_DONE)
    a.lda_imm(0x01)
    a.abs_ref(0x20, 'snake_trans_core')
    a.lda(0x08)
    a.sta(0x2000)
    a.emit(0x68, 0xA8, 0x68, 0xAA)  # PLA; TAY; PLA; TAX
    a.label('swc_orig')
    a.emit(0x68)                    # PLA (saved A from SNAKE_NMI_HOOK)
    a.jmp_abs(orig_nmi)
    code = a.finish()
    assert len(code) <= 0x180, f'Snake transitions overflow 384-byte slot ({len(code)} B)'
    return code, dict(a.labels)


def make_snake_wram_code(
    restore_addr: int,
    orig_nmi: int,
    start_addr: int,
    *,
    reward_addr: int = SNAKE_REWARD_ADDR,
    reward_magic: int = SNAKE_REWARD_MAGIC,
    standalone_stub: bool = False,
    enable_transitions: bool = False,
    game_id: int | None = None,
    trans_syms: dict[str, int] | None = None,
) -> bytes:
    """Assemble the 1024-byte ($7800-$7BFF) WRAM resident helper."""
    out = bytearray(b'\xFF' * 0x400)

    def place(addr: int, data: bytes, limit: int) -> None:
        off = addr - SNAKE_WRAM_CODE_BASE
        assert off + len(data) <= limit - SNAKE_WRAM_CODE_BASE, (
            f'Overflow at ${addr:04X}: {off + len(data)} > {limit - SNAKE_WRAM_CODE_BASE}'
        )
        out[off : off + len(data)] = data

    # 1. SNAKE_NMI_HOOK ($7840): 60-frame guard in $7FFF, Start+Select -> SNAKE_RETURN
    a = Asm6502(SNAKE_NMI_HOOK)
    a.emit(0x48)                                                # PHA
    a.emit(0xAD, SNAKE_DEBOUNCE & 0xFF, SNAKE_DEBOUNCE >> 8)
    a.emit(0xC9, 0x3C)                                          # CMP #$3C
    a.branch(0xB0, 'check_pad')
    a.emit(0xEE, SNAKE_DEBOUNCE & 0xFF, SNAKE_DEBOUNCE >> 8)
    a.branch(0xD0, 'normal_nmi')
    a.label('check_pad')
    if not standalone_stub:
        a.emit(0xA5, SNAKE_PAD1_ZP, 0x29, SNAKE_START_SELECT, 0xC9, SNAKE_START_SELECT)
        a.branch(0xF0, 'do_return')
    a.label('normal_nmi')
    if enable_transitions:
        assert trans_syms is not None
        chk = trans_syms['snake_wipe_check']
        a.emit(0x4C, chk & 0xFF, chk >> 8)
    else:
        a.emit(0x68, 0x4C, orig_nmi & 0xFF, orig_nmi >> 8)
    a.label('do_return')
    a.emit(0x68)
    a.emit(0xA9, 0x00, 0x8D, SNAKE_WIN_FLAG & 0xFF, SNAKE_WIN_FLAG >> 8)
    a.emit(0x4C, SNAKE_RETURN & 0xFF, SNAKE_RETURN >> 8)
    place(SNAKE_NMI_HOOK, a.finish(), SNAKE_WIN_HOOK)

    # 2. SNAKE_WIN_HOOK ($7870): Stage 4 clear win exit
    a = Asm6502(SNAKE_WIN_HOOK)
    a.emit(0xA9, reward_magic)
    a.emit(0x8D, SNAKE_WIN_FLAG & 0xFF, SNAKE_WIN_FLAG >> 8)
    a.emit(0x4C, SNAKE_RETURN & 0xFF, SNAKE_RETURN >> 8)
    place(SNAKE_WIN_HOOK, a.finish(), SNAKE_RETURN)

    # 3. SNAKE_RETURN ($7960): melt-out + copy $0300 trampoline -> restore Barba
    a = Asm6502(SNAKE_RETURN)
    a.emit(0x78)                                                # SEI
    if enable_transitions:
        assert trans_syms is not None
        core = trans_syms['snake_trans_core']
        ta = TransitionAsm(SNAKE_RETURN)
        ta.buf = a.buf
        ta.lda(0x08)
        ta.and_imm(0x7F)
        ta.sta(0x2000)
        emit_clean_apu_mute(ta)
        ta.jsr_abs(core)
    a.emit(0xA9, 0x00)
    a.emit(0x8D, 0x00, 0x20)
    a.emit(0x8D, 0x01, 0x20)
    if not enable_transitions:
        a.emit(0x8D, 0x15, 0x40)
        a.emit(0x8D, 0x00, 0xE0)
    a.emit(0xAE, SNAKE_WIN_FLAG & 0xFF, SNAKE_WIN_FLAG >> 8)
    tramp = build_return_helper(
        restore_addr,
        reward_addr,
        game_id=game_id,
        win_reg='x',
    )
    a.emit(0xA0, len(tramp) - 1)
    a.label('cp_tramp')
    a.abs_ref(0xB9, 'tramp_data')
    a.emit(0x99, 0x00, 0x03)
    a.emit(0x88)
    a.branch(0x10, 'cp_tramp')
    a.emit(0x4C, 0x00, 0x03)
    a.label('tramp_data')
    a.emit(*tramp)
    place(SNAKE_RETURN, a.finish(), SNAKE_BOOT)

    # 4. SNAKE_BOOT ($7AE0): init MMC3 PRG R6=0, R7=1, portal flag, JMP SnakeStart
    a = Asm6502(SNAKE_BOOT)
    a.emit(0x78, 0xD8)
    a.emit(0xA9, 0x00)
    a.emit(0x8D, 0x00, 0x20, 0x8D, 0x01, 0x20, 0x8D, 0x15, 0x40, 0x8D, 0x00, 0xE0)
    a.emit(0x8D, 0x00, 0xA0)                                    # Vertical mirroring
    a.emit(0xA9, 0x06, 0x8D, 0x00, 0x80, 0xA9, 0x00, 0x8D, 0x01, 0x80)
    a.emit(0xA9, 0x07, 0x8D, 0x00, 0x80, 0xA9, 0x01, 0x8D, 0x01, 0x80)
    a.emit(0xA9, 0x00)
    a.emit(0x8D, SNAKE_DEBOUNCE & 0xFF, SNAKE_DEBOUNCE >> 8)
    a.emit(0x8D, SNAKE_WIN_FLAG & 0xFF, SNAKE_WIN_FLAG >> 8)
    if enable_transitions:
        a.emit(0x8D, SNAKE_WIPE_DONE & 0xFF, SNAKE_WIPE_DONE >> 8)
    a.emit(0xA9, 0x00 if standalone_stub else 0x01)
    a.emit(0x8D, SNAKE_PORTAL_ARG & 0xFF, SNAKE_PORTAL_ARG >> 8)
    a.emit(0x4C, start_addr & 0xFF, start_addr >> 8)
    place(SNAKE_BOOT, a.finish(), 0x7C00)

    return bytes(out)


def _build_snake_banks(
    z2_bytes: bytes,
    restore_addr: int,
    *,
    reward_addr: int,
    reward_magic: int,
    standalone_stub: bool,
    enable_transitions: bool,
    game_id: int | None,
    roar_wav: Path | None = None,
) -> tuple[bytes, bytes]:
    work_dir = ROOT / 'build' / 'subgames' / 'snake_asm'
    b0, b30, b31, labels = assemble_snake(work_dir)

    # Embed sampled roar DMC in Bank 30 ($C000)
    wav_path = roar_wav or (ROOT / 'assets' / 'roar.wav')
    if wav_path.is_file():
        dmc, _ = roar_sample.convert(wav_path, work_dir / 'roar')
        assert len(dmc) <= 0x0900, f'Snake roar DMC too large ({len(dmc)} B)'
        b30[0 : len(dmc)] = dmc
        len_reg = max(1, (len(dmc) - 1) >> 4)
        patch_off = labels['ROAR_LEN_PATCH'] - 0xE000
        b31[patch_off] = len_reg & 0xFF

    trans_syms: dict[str, int] | None = None
    if enable_transitions:
        trans_addr = labels['SNAKE_TRANS_SLOT']
        trans_code, trans_syms = assemble_snake_transitions(trans_addr, labels['SNAKE_ORIG_NMI'])
        t_off = trans_addr - 0xE000
        b31[t_off : t_off + len(trans_code)] = trans_code

    wram_code = make_snake_wram_code(
        restore_addr,
        labels['SNAKE_ORIG_NMI'],
        labels['SNAKE_START'],
        reward_addr=reward_addr,
        reward_magic=reward_magic,
        standalone_stub=standalone_stub,
        enable_transitions=enable_transitions,
        game_id=game_id,
        trans_syms=trans_syms,
    )
    b0[0x100 : 0x500] = wram_code

    # Patch 24x4 Zelda II-style DRAGON title tilemap into Bank 30
    _, dragon_map = compile_dragon_logo()
    dmap_off = labels['DRAGON_TITLE_MAP'] - 0xC000
    b30[dmap_off : dmap_off + len(dragon_map)] = bytes(dragon_map)

    # Patch 4x140 Zelda II overworld stage maps into Bank 30
    stage_maps = extract_z2_stage_maps(z2_bytes)
    smap_off = labels['STAGE_MAPS'] - 0xC000
    b30[smap_off : smap_off + len(stage_maps)] = stage_maps

    prg256 = bytearray(b'\xFF' * (256 * 1024))
    prg256[0 : 8192] = b0
    prg256[30 * 8192 : 31 * 8192] = b30
    prg256[31 * 8192 : 32 * 8192] = b31

    chr128 = build_snake_chr(z2_bytes)
    return bytes(prg256), chr128


def patch_snake_for_combined(
    z2_bytes: bytes,
    restore_addr: int,
    *,
    reward_addr: int = SNAKE_REWARD_ADDR,
    reward_magic: int = SNAKE_REWARD_MAGIC,
    enable_transitions: bool = True,
    game_id: int = 11,
) -> tuple[bytes, bytes]:
    """Return (prg256, chr128) for insertion into the Mapper 176 combined ROM."""
    return _build_snake_banks(
        z2_bytes,
        restore_addr,
        reward_addr=reward_addr,
        reward_magic=reward_magic,
        standalone_stub=False,
        enable_transitions=enable_transitions,
        game_id=game_id,
    )


def build_standalone(
    out_path: Path,
    z2_path: Path,
    *,
    mapper: str = '176',
    build_number: int | None = None,
) -> Path:
    """Build standalone Barba Snake ROM (Mapper 176 or Mapper 4 MMC3)."""
    del build_number  # reserved for build-history callback signature parity
    z2_bytes = load_source(z2_path)
    prg256, chr128 = _build_snake_banks(
        z2_bytes,
        restore_addr=0x8000,
        reward_addr=SNAKE_REWARD_ADDR,
        reward_magic=SNAKE_REWARD_MAGIC,
        standalone_stub=True,
        enable_transitions=False,
        game_id=None,
    )
    header = make_rom_header(len(prg256), len(chr128), mapper=mapper, vertical_mirroring=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(header + prg256 + chr128)
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description='Build standalone Barba Snake ROM.')
    parser.add_argument('--z2', type=Path, default=ROOT / 'roms/z2.nes')
    parser.add_argument('--out', type=Path, default=ROOT / 'build/subgames/snake.nes')
    parser.add_argument('--mapper', choices=('176', 'mmc3'), default='176')
    args = parser.parse_args()

    def _build_bytes(bnum: int) -> bytes:
        build_standalone(args.out, args.z2, mapper=args.mapper, build_number=bnum)
        return args.out.read_bytes()

    if args.out.resolve() == (ROOT / 'build/subgames/snake.nes').resolve() and args.mapper == '176':
        bnum, _rom, _ = build_subgame_if_changed(
            HISTORY_FILE, 'snake', '176', _build_bytes, args.out, compat=False,
        )
        print(f'Built Barba Snake (Mapper 176, build #{bnum}) -> {args.out}')
    else:
        build_standalone(args.out, args.z2, mapper=args.mapper)
        print(f'Built Barba Snake (Mapper {args.mapper}) -> {args.out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
