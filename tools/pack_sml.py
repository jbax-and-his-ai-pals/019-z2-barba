"""Assemble and pack Super Mario Land (GB -> NES, MMC3 / Mapper 176)."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from gb2nes import GbTo6502Emitter, convert_gb_chr_block, lbl_name, trace_reachable
from subgame_pack import make_rom_header

ROOT = _TOOLS_DIR.parent
DEFAULT_GB_ROM = ROOT / 'roms/sml.gb'


def _find_cc65(name: str) -> str:
    local = ROOT / f'.tools/cc65/bin/{name}.exe'
    result = str(local) if local.exists() else shutil.which(name)
    if not result:
        raise ValueError(f'{name} is missing. Install cc65; see docs/BUILD.md.')
    return result


def build_sml_chr(gb_rom: bytes) -> bytes:
    """Extract SML Title & World 1 2bpp tiles from roms/sml.gb into 32 KB NES CHR-ROM."""
    b2 = gb_rom[2 * 0x4000:3 * 0x4000]
    # Gameplay / World 1 tileset (matches state $0E at 0:0343):
    #   $0000-$0FFF: OBJ ($4032..$5031, with $8800-$8970 from $7E1A)
    #   $1000-$12BF: Shared HUD/font ($5032, $2C0 B)
    #   $1300-$17FF: World 1 BG ($791A, $500 B)
    #   $1800-$1FFF: BG $80..$FF ($4832..$5031)
    obj_raw = bytearray(b2[0x0032:0x1032])
    obj_raw[0x0800:0x0970] = b2[0x3E1A:0x3F8A]
    obj_chr = convert_gb_chr_block(bytes(obj_raw))

    bg_lo_raw = bytearray(0x0800)
    bg_lo_raw[0x0000:0x02C0] = b2[0x1032:0x1032 + 0x02C0]
    bg_lo_raw[0x0300:0x0800] = b2[0x391A:0x391A + 0x0500]
    bg_lo = convert_gb_chr_block(bytes(bg_lo_raw))
    bg_hi = convert_gb_chr_block(b2[0x0832:0x1032])

    bank0 = obj_chr + bg_lo + bg_hi
    assert len(bank0) == 0x2000
    return bank0 * 4


def generate_sml_asm(gb_rom: bytes, out_dir: Path) -> list[int]:
    """Translate reachable SML Bank 0 code into build/sml/sml_gen.inc across BANK30 + BANK8..15."""
    out_dir.mkdir(parents=True, exist_ok=True)
    # Main state-machine jump table at 0:02A5 (states $00..$14)
    state_tbl = [
        int.from_bytes(gb_rom[0x02A6 + i * 2:0x02A8 + i * 2], 'little')
        for i in range(21)
    ]
    rst28_tables = {(0, 0x02A5): state_tbl}
    insns, targets = trace_reachable(
        gb_rom,
        [(0, 0x0040), (0, 0x0048), (0, 0x0050), (0, 0x0100), (0, 0x0150)],
        rst28_tables=rst28_tables,
    )
    # Partition: < $0600 in fixed BANK30; remaining Bank 0..3 instructions grouped by
    # JP/JR/fallthrough connected components into BANK8..BANK23 (~800 insns/bank)
    # so jumps/fallthroughs never cross between switched banks.
    all_keys = sorted(insns)
    bank_groups: dict[int, list[tuple[int, int]]] = {30: []}
    rest_set: set[tuple[int, int]] = set()
    for k in all_keys:
        if k[0] == 0 and k[1] < 0x0600:
            bank_groups[30].append(k)
        else:
            rest_set.add(k)

    parent = {k: k for k in rest_set}

    def find(x: tuple[int, int]) -> tuple[int, int]:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: tuple[int, int], b: tuple[int, int]) -> None:
        if a in parent and b in parent:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[ra] = rb

    for k in rest_set:
        ins = insns[k]
        op = ins.op
        if op in (0xC3, 0xC2, 0xCA, 0xD2, 0xDA):
            t = (0 if ins.imm16 < 0x4000 else k[0], ins.imm16)
            union(k, t)
        elif op in (0x18, 0x20, 0x28, 0x30, 0x38):
            t = (0 if ins.rel_target < 0x4000 else k[0], ins.rel_target)
            union(k, t)
        if op not in (0xC3, 0x18, 0xC9, 0xD9, 0xE9, 0xEF, 0xFF):
            nk_addr = k[1] + ins.length
            nk = (0 if nk_addr < 0x4000 else k[0], nk_addr)
            union(k, nk)

    comp_map: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for k in sorted(rest_set):
        comp_map.setdefault(find(k), []).append(k)
    components = sorted(comp_map.values(), key=lambda c: c[0])

    extra_banks: list[int] = []
    cur_b = 8
    bank_groups[cur_b] = []
    for comp in components:
        if bank_groups[cur_b] and len(bank_groups[cur_b]) + len(comp) > 850:
            extra_banks.append(cur_b)
            cur_b += 1
            if cur_b > 23:
                raise RuntimeError('SML overflowed BANK8..BANK23')
            bank_groups[cur_b] = []
        bank_groups[cur_b].extend(comp)
    if bank_groups[cur_b]:
        extra_banks.append(cur_b)

    label_to_bank: dict[str, int] = {}
    for b_num, keys in bank_groups.items():
        for k in keys:
            label_to_bank[lbl_name(*k)] = b_num

    # Ensure bank-boundary fallthrough targets have labels
    for idx_b, b_num in enumerate(extra_banks[:-1]):
        next_b = extra_banks[idx_b + 1]
        if bank_groups[next_b]:
            targets.add(bank_groups[next_b][0])
    if extra_banks and bank_groups[30]:
        # BANK30 ends at < 0x0322; if it falls through, ensure first insn of BANK8 has a label
        targets.add(bank_groups[extra_banks[0]][0])

    emitter = GbTo6502Emitter(
        hooks={(0, 0x3ED1): 'SmlHook_3ED1'},
        rst28_tables=rst28_tables,
        label_to_bank=label_to_bank,
    )
    order = [30] + extra_banks
    for idx_b, b_num in enumerate(order):
        emitter.cur_bank = b_num
        emitter.emit(f'.segment "BANK{b_num}"')
        for k in bank_groups[b_num]:
            emitter.translate_insn(insns[k], targets)
        if idx_b + 1 < len(order):
            next_b = order[idx_b + 1]
            next_k = bank_groups[next_b][0]
            emitter.emit(f'    jsr GbFarJmp\n    .byte {next_b}\n    .word {lbl_name(*next_k)}')

    emitter.cur_bank = 30
    emitter.emit('.segment "BANK30"')
    # Emit dynamic GB_BANK dispatchers for any cross-bank targets referenced by Bank 0
    far_addrs = sorted({addr for b, addr in targets if addr >= 0x4000})
    for addr in far_addrs:
        emitter.emit(f'gb_far_{addr:04X}:')
        if addr == 0xFFB6:
            emitter.emit('    jmp gb_b0_FFB6')
            continue
        for b_idx in (1, 2, 3):
            if (b_idx, addr) in insns:
                tb = label_to_bank[lbl_name(b_idx, addr)]
                emitter.emit(f'    lda GB_BANK\n    cmp #{b_idx}\n    bne @skip_{b_idx}_{addr:04X}')
                emitter.emit(f'    jsr GbFarCall\n    .byte {tb}\n    .word {lbl_name(b_idx, addr)}\n    rts')
                emitter.emit(f'@skip_{b_idx}_{addr:04X}:')
        emitter.emit('    rts')

    # Emit stub labels for any targets not decoded (except kernel-provided $FFB6)
    for b, addr in sorted(targets):
        if (b, addr) not in insns and (b, addr) != (0, 0xFFB6):
            emitter.emit(f'gb_b{b}_{addr:04X}:\n    rts')

    (out_dir / 'sml_gen.inc').write_text('\n'.join(emitter.lines) + '\n', encoding='utf-8')
    return extra_banks


def assemble_sml(out_dir: Path, extra_banks: list[int]) -> tuple[dict[int, bytes], bytes, bytes]:
    """Assemble src/sml_kernel.asm via ca65/ld65 and return (extra_bank_bins, bank30, bank31)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    obj = out_dir / 'sml.o'
    lbl = out_dir / 'sml.lbl'
    subprocess.run(
        [_find_cc65('ca65'), '-g', str(ROOT / 'src/sml_kernel.asm'), '-I', str(out_dir), '-o', str(obj)],
        cwd=out_dir,
        check=True,
    )
    subprocess.run(
        [_find_cc65('ld65'), '-C', str(ROOT / 'src/sml.cfg'), str(obj), '-Ln', str(lbl)],
        cwd=out_dir,
        check=True,
    )
    extra_bins = {b: (out_dir / f'sml-bank{b}.bin').read_bytes() for b in extra_banks}
    b30 = (out_dir / 'sml-bank30.bin').read_bytes()
    b31 = (out_dir / 'sml-bank31.bin').read_bytes()
    assert len(b30) == 8192 and len(b31) == 8192
    return extra_bins, b30, b31


def pack_sml(mapper: str = '176', out_path: Path | None = None) -> Path:
    gb_rom = DEFAULT_GB_ROM.read_bytes()
    build_dir = ROOT / 'build/sml'
    extra_banks = generate_sml_asm(gb_rom, build_dir)
    extra_bins, b30, b31 = assemble_sml(build_dir, extra_banks)

    # 256 KB PRG (32 x 8 KB banks):
    #   Banks 0..7   : verbatim 64 KB sml.gb (for R6 $8000-$9FFF data reads)
    #   Banks 8..15  : translated Bank 0 code ($A000-$BFFF)
    #   Bank 30      : sml-bank30.bin ($C000-$DFFF)
    #   Bank 31      : sml-bank31.bin ($E000-$FFFF)
    prg = bytearray(b'\xff' * (32 * 8192))
    prg[0:len(gb_rom)] = gb_rom
    for b, data in extra_bins.items():
        prg[b * 8192:(b + 1) * 8192] = data
    prg[30 * 8192:31 * 8192] = b30
    prg[31 * 8192:32 * 8192] = b31

    hdr = make_rom_header(
        len(prg),
        0,
        mapper=mapper,
        vertical_mirroring=True,
        battery=True,
        chr_ram_kb=8,
    )
    rom_bytes = hdr + bytes(prg)

    if out_path is None:
        if mapper == '176':
            out_path = ROOT / 'build/subgames/sml.nes'
        else:
            out_path = ROOT / 'play/compat/nes/sml-compat.nes'
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(rom_bytes)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description='Assemble & pack Super Mario Land (GB -> NES).')
    parser.add_argument('--mapper', choices=('176', 'mmc3'), default='176')
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()
    out = pack_sml(mapper=args.mapper, out_path=args.out)
    print(f'Wrote {out} ({out.stat().st_size} bytes)')


if __name__ == '__main__':
    main()
