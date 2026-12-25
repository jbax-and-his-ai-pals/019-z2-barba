"""Single source of truth for Mapper 176 (FK23C) combined ROM PRG/CHR partitions.

Validates non-overlapping PRG (4 MB) and CHR (2 MB) allocations, checks
consistency with `tools/portal_pool.py` (`SUBGAME_POOL`), and exposes free
PRG/CHR gap reports.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass

MAX_PRG_BYTES = 4096 * 1024
MAX_CHR_BYTES = 2048 * 1024
KB = 1024


@dataclass(frozen=True)
class RomPartition:
    id: str
    prg_offset: int
    prg_size: int
    chr_offset: int
    chr_size: int
    wram_bank: int
    reg_5ff0: int
    reg_5ff1: int
    reg_5ff2: int
    notes: str = ''
    active: bool = True
    wram_persistent: bool = False


PARTITIONS: tuple[RomPartition, ...] = (
    RomPartition('z2', 0 * KB, 256 * KB, 0 * KB, 256 * KB, 0xA0, 0x01, 0x00, 0x00,
                 'Zelda II: Barba Edition (Banks 0..15)', active=True, wram_persistent=True),
    RomPartition('waldo', 256 * KB, 256 * KB, 1792 * KB, 256 * KB, 0xA2, 0x01, 0x10, 0xE0,
                 "There's Barba! (Where's Waldo?)", active=True),
    RomPartition('f13', 512 * KB, 256 * KB, 384 * KB, 64 * KB, 0xA3, 0x11, 0x20, 0x30,
                 'Friday the 13th: Barba Edition', active=True),
    RomPartition('mm2', 768 * KB, 0, 0, 0, 0xA3, 0x21, 0x30, 0x00,
                 'Barba Man 2 (CHR-RAM, archived)', active=False),
    RomPartition('sml', 768 * KB, 256 * KB, 0, 0, 0xA3, 0x21, 0x30, 0x00,
                 'Super Mario Land (GB -> NES, CHR-RAM)', active=True),
    RomPartition('feud', 1024 * KB, 512 * KB, 1024 * KB, 128 * KB, 0xA3, 0x01, 0x40, 0x80,
                 "Barba's Beef (Family Feud) + roar bank", active=True),
    RomPartition('smb', 1536 * KB, 256 * KB, 640 * KB, 128 * KB, 0xA3, 0x11, 0x60, 0x50,
                 'Super Barba Bros.', active=True),
    RomPartition('dk', 1792 * KB, 256 * KB, 512 * KB, 128 * KB, 0xA3, 0x01, 0x70, 0x40,
                 'Barba Kong (Donkey Kong)', active=True),
    RomPartition('wheel', 2048 * KB, 1024 * KB, 0, 0, 0xA3, 0x29, 0x00, 0x00,
                 'Wheel of Barba (CHR-RAM)', active=True),
    RomPartition('duck', 3072 * KB, 256 * KB, 768 * KB, 128 * KB, 0xA3, 0x09, 0x40, 0x60,
                 "Barba's Hunt (Duck Hunt)", active=True),
    RomPartition('snake', 3328 * KB, 256 * KB, 256 * KB, 128 * KB, 0xA3, 0x09, 0x50, 0x20,
                 'Barba Snake (Original 2D MMC3)', active=True),
    RomPartition('zelda', 3584 * KB, 256 * KB, 0, 0, 0xA3, 0x29, 0x60, 0x00,
                 'The Legend of Barba (CHR-RAM, archived)', active=False),
    RomPartition('mtpo', 3840 * KB, 256 * KB, 1152 * KB, 128 * KB, 0xA3, 0x19, 0x70, 0x90,
                 "Barba's Punch-Out!! (archived)", active=False),
)

PARTITIONS_BY_ID: dict[str, RomPartition] = {p.id: p for p in PARTITIONS}


def _check_non_overlapping(spans: list[tuple[int, int, str]], limit: int, label: str) -> None:
    for start, size, name in spans:
        if size <= 0:
            continue
        if start < 0 or start + size > limit:
            raise ValueError(f'{label} {name}: range 0x{start:X}..0x{start + size:X} exceeds 0x{limit:X}')
    ordered = sorted((s, s + sz, n) for s, sz, n in spans if sz > 0)
    for (s0, e0, n0), (s1, e1, n1) in zip(ordered, ordered[1:]):
        if s1 < e0:
            raise ValueError(
                f'{label} overlap: {n0} (0x{s0:X}..0x{e0:X}) and {n1} (0x{s1:X}..0x{e1:X})'
            )


def _free_gaps(spans: list[tuple[int, int]], limit: int) -> list[tuple[int, int]]:
    ordered = sorted((s, s + sz) for s, sz in spans if sz > 0)
    gaps: list[tuple[int, int]] = []
    cur = 0
    for s, e in ordered:
        if s > cur:
            gaps.append((cur, s - cur))
        cur = max(cur, e)
    if cur < limit:
        gaps.append((cur, limit - cur))
    return gaps


def free_prg_gaps(partitions: tuple[RomPartition, ...] = PARTITIONS) -> list[tuple[int, int]]:
    return _free_gaps([(p.prg_offset, p.prg_size) for p in partitions], MAX_PRG_BYTES)


def free_chr_gaps(partitions: tuple[RomPartition, ...] = PARTITIONS) -> list[tuple[int, int]]:
    return _free_gaps([(p.chr_offset, p.chr_size) for p in partitions if p.chr_size > 0], MAX_CHR_BYTES)


def validate_layout(partitions: tuple[RomPartition, ...] = PARTITIONS) -> None:
    seen: set[str] = set()
    for p in partitions:
        if p.id in seen:
            raise ValueError(f'Duplicate partition id: {p.id}')
        seen.add(p.id)
    _check_non_overlapping(
        [(p.prg_offset, p.prg_size, p.id) for p in partitions],
        MAX_PRG_BYTES,
        'PRG',
    )
    _check_non_overlapping(
        [(p.chr_offset, p.chr_size, p.id) for p in partitions if p.chr_size > 0],
        MAX_CHR_BYTES,
        'CHR',
    )
    persistent_wram: dict[int, str] = {}
    for p in partitions:
        if p.active and p.wram_persistent:
            prev = persistent_wram.get(p.wram_bank)
            if prev is not None:
                raise ValueError(
                    f'WRAM bank 0x{p.wram_bank:02X} persistent conflict: {prev} and {p.id}'
                )
            persistent_wram[p.wram_bank] = p.id
    for p in partitions:
        if p.prg_size > 0 and (p.reg_5ff0 & 0x07) <= 2:
            prg_inner_mask = 0x3F >> (p.reg_5ff0 & 0x07)
            prg_base = ((p.reg_5ff0 & 0x80) << 1) | ((p.reg_5ff0 & 0x08) << 4) | (p.reg_5ff1 & 0x7F)
            hw_prg_offset = (((prg_base << 1) & ~prg_inner_mask) * 8192) % MAX_PRG_BYTES
            if hw_prg_offset != p.prg_offset:
                raise ValueError(
                    f'PRG {p.id}: FK23C registers ($5FF0=0x{p.reg_5ff0:02X}, $5FF1=0x{p.reg_5ff1:02X}) '
                    f'map to 0x{hw_prg_offset:X}, expected 0x{p.prg_offset:X}'
                )
        if p.chr_size > 0:
            select_chr_ram = (p.reg_5ff0 & 0x20) != 0
            if select_chr_ram or (p.reg_5ff0 & 0x40) != 0:
                raise ValueError(
                    f'CHR {p.id}: $5FF0=0x{p.reg_5ff0:02X} does not select MMC3 CHR-ROM mode'
                )
            chr_inner_mask = 0x7F if (p.reg_5ff0 & 0x10) else 0xFF
            chr_window_bytes = (chr_inner_mask + 1) * 1024
            if p.chr_size > chr_window_bytes:
                raise ValueError(
                    f'CHR {p.id}: chr_size 0x{p.chr_size:X} exceeds FK23C window 0x{chr_window_bytes:X} '
                    f'($5FF0=0x{p.reg_5ff0:02X})'
                )
            hw_chr_offset = (((p.reg_5ff2 << 3) & ~chr_inner_mask) * 1024) % MAX_CHR_BYTES
            if hw_chr_offset != p.chr_offset:
                raise ValueError(
                    f'CHR {p.id}: FK23C registers ($5FF0=0x{p.reg_5ff0:02X}, $5FF2=0x{p.reg_5ff2:02X}) '
                    f'map to 0x{hw_chr_offset:X}, expected 0x{p.chr_offset:X}'
                )


def check_portal_pool_sync(partitions: tuple[RomPartition, ...] = PARTITIONS) -> list[str]:
    import portal_pool

    by_id = {p.id: p for p in partitions}
    errors: list[str] = []
    for spec in portal_pool.SUBGAME_POOL:
        part = by_id.get(spec.id)
        if part is None:
            errors.append(f'portal_pool {spec.id}: missing from rom_layout.PARTITIONS')
            continue
        for field in ('wram_bank', 'reg_5ff0', 'reg_5ff1', 'reg_5ff2'):
            pv = getattr(part, field)
            sv = getattr(spec, field)
            if pv != sv:
                errors.append(
                    f'{spec.id}.{field}: rom_layout=0x{pv:02X} != portal_pool=0x{sv:02X}'
                )
    return errors


def check_all() -> list[str]:
    errors: list[str] = []
    try:
        validate_layout()
    except ValueError as exc:
        errors.append(str(exc))
    errors.extend(check_portal_pool_sync())
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description='Validate Mapper 176 combined ROM partitions.')
    parser.add_argument('--check', action='store_true', help='Verify layout and portal_pool sync')
    parser.add_argument('--gaps', action='store_true', help='Print free PRG/CHR gaps')
    args = parser.parse_args()
    errors = check_all()
    if errors:
        for err in errors:
            print(f'ERROR: {err}')
        return 1
    if args.gaps:
        arch_prg = sum(p.prg_size for p in PARTITIONS if not p.active) // KB
        arch_chr = sum(p.chr_size for p in PARTITIONS if not p.active) // KB
        print('Free PRG gaps:', [(f'0x{s:X}', f'{sz // KB} KB') for s, sz in free_prg_gaps()])
        print('Free CHR gaps:', [(f'0x{s:X}', f'{sz // KB} KB') for s, sz in free_chr_gaps()])
        print(f'Reclaimable archived: PRG {arch_prg} KB, CHR {arch_chr} KB')
    else:
        print('ROM layout OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
