"""Declarative 1 KB CHR bank allocator and collision guard for Barba Edition.

Manages extended 1 KB CHR banks (104..255) within the 256-bank (256 KB) MMC3
hardware ceiling, enforces vanilla-tile collision rules, and generates
`src/chr_banks.inc` for ca65.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHR_INC_PATH = ROOT / 'src' / 'chr_banks.inc'
MAX_MMC3_CHR_1K_BANKS = 256
FREE_VANILLA_BLANK_BANKS = frozenset({67})  # Unused CHR 10 R5 zero-filled window in roms/z2.nes


@dataclass(frozen=True)
class ChrBankAlloc:
    name: str
    bank_id: int
    mode: str  # 'dedicated' or 'clone'
    notes: str
    count: int = 1


# Canonical extended 1 KB CHR bank allocations (104..255).
# Vanilla banks 0..103 and 120..127 are reserved/read-only (except 1:1 Link->Barba).
CHR_ALLOCATIONS: tuple[ChrBankAlloc, ...] = (
    ChrBankAlloc('DECOY_DIGIT_BASE', 104, 'clone', 'DECOY countdown R4 variants 104..115', count=12),
    ChrBankAlloc('DECOY_POP_BASE', 116, 'clone', 'DECOY pop shockwave R4 variants 116..119', count=4),
    ChrBankAlloc('ARCADE_R0', 128, 'dedicated', 'Arcade BG R0 (2KB: 128..129)', count=2),
    ChrBankAlloc('ARCADE_R1', 130, 'dedicated', 'Arcade BG R1 (2KB: 130..131)', count=2),
    ChrBankAlloc('DYN_R4_W0', 132, 'clone', 'Dynamic W0 R4 spell bank (BARREL/LOCK)'),
    ChrBankAlloc('DYN_R4_W3', 133, 'clone', 'Dynamic W3 R4 spell bank (BARREL/LOCK)'),
    ChrBankAlloc('SV_LIQUID_BASE', 134, 'clone', 'Side-view liquid ripples 134..145', count=12),
    ChrBankAlloc('SARIA_SAND_BASE', 146, 'clone', 'Saria room $06 quicksand R1 146..153', count=8),
    ChrBankAlloc('TITLE_PARTICLES', 154, 'dedicated', 'Title screen bubble/ember R5 bank'),
    ChrBankAlloc('WALDO_HAT_R2', 155, 'clone', 'Side-view Barba + Waldo hat R2'),
    ChrBankAlloc('WALDO_MASK_R2', 67, 'clone', 'Side-view Barba + Hockey Mask R2 (CHR 10 R5 blank bank)'),
    ChrBankAlloc('SOULS_BAR_0', 156, 'dedicated', 'Souls boss bar R1 bank 0'),
    ChrBankAlloc('SOULS_BAR_1', 157, 'dedicated', 'Souls boss bar R1 bank 1'),
    ChrBankAlloc('PALACE_LIQUID_0', 158, 'clone', 'Palace liquid ripples 158..169', count=12),
    ChrBankAlloc('TOWN_BUSH', 170, 'clone', 'Town bush R0 sway variants 170..173', count=4),
    ChrBankAlloc('LAVA_LINK_R5', 174, 'clone', 'Palace 6 Lava Link + crystal R5'),
    ChrBankAlloc('SOULS_BOSS_R5', 175, 'clone', 'Souls boss R5 sprite remaps 175..180', count=6),
    ChrBankAlloc('DYN_R4_W5', 181, 'clone', 'Dynamic W5 R4 spell bank (BARREL/LOCK)'),
    ChrBankAlloc('TOWN_R3', 182, 'clone', 'Town-only R3 (shouts/combo/BARREL)'),
    ChrBankAlloc('TOWN_INDOOR_R4', 183, 'clone', 'Indoor town-only R4 (combo/LOCK/BARREL)'),
    ChrBankAlloc('DYN_R4_W4', 184, 'clone', 'Dynamic W4 R4 spell bank (BARREL/LOCK)'),
    ChrBankAlloc('HUD_SPR', 185, 'dedicated', 'Immutable HUD sprite bank (scanlines 0..30, vanilla $6E/$70)'),
    ChrBankAlloc('ARCADE_RUG_R0', 186, 'dedicated', 'Arcade rug R0 (2KB: 186..187)', count=2),
    ChrBankAlloc('PALACE_LIQUID_1', 188, 'clone', 'Palace liquid ripples 188..205', count=18),
    ChrBankAlloc('WEST_GRASS_BASE', 206, 'clone', 'West Hyrule grass R0 206..213', count=8),
    ChrBankAlloc('FLAME_BASE', 214, 'clone', 'Candle shimmer R3 clones 214..227', count=14),
    ChrBankAlloc('PALACE_CLOUDS', 228, 'clone', 'Palace clouds R4'),
    ChrBankAlloc('TOWN_OUTDOOR_R4', 229, 'clone', 'Outdoor town clouds/smoke/combo/LOCK/BARREL R4'),
    ChrBankAlloc('OW_WATER_BASE', 230, 'clone', 'Overworld water/swamp R0 230..237', count=8),
    ChrBankAlloc('TITLE_LAVA_BASE', 238, 'clone', 'Title lava R0 238..245', count=8),
    ChrBankAlloc('EAST_GRASS_BASE', 246, 'clone', 'East Hyrule grass R0 246..253', count=8),
    ChrBankAlloc('DOWNSTAB_HAT_R2', 254, 'clone', 'Downstab-only Waldo hat R2'),
    ChrBankAlloc('DYN_R4_GP', 255, 'clone', 'Dynamic Great Palace R4 spell bank'),
)


@dataclass(frozen=True)
class ChrTileAlloc:
    bank_group: str
    start_tile: int
    count: int
    owner: str
    contexts: tuple[str, ...]
    notes: str = ''


# Tile-slot manifest for shared/extended sprite and BG banks.
# Any two entries in the same bank_group whose tile ranges overlap AND whose
# contexts intersect are rejected at build time.
CHR_TILE_ALLOCATIONS: tuple[ChrTileAlloc, ...] = (
    # HUD meter fill sprites ($6E/$70) protected in all side-view contexts
    ChrTileAlloc('side_r3', 0x6E, 2, 'HUD_SPRITE_PAIRS', ('town_outdoor', 'town_indoor', 'palace', 'encounter'),
                 'Vanilla HUD magic meter fill ($6E/$6F)'),
    ChrTileAlloc('side_r3', 0x70, 2, 'HUD_SPRITE_PAIRS', ('town_outdoor', 'town_indoor', 'palace', 'encounter'),
                 'Vanilla HUD life meter fill ($70/$71)'),
    # Town R3 bank 182 ($40-$7F)
    ChrTileAlloc('town_r3_182', 0x52, 2, 'COMBO_DIGIT_3', ('town_outdoor', 'town_indoor'),
                 'Combo digit 3 (palace candle flame slot, unused in towns)'),
    ChrTileAlloc('town_r3_182', 0x66, 2, 'SHOUT_TILE_2', ('town_outdoor', 'town_indoor'),
                 'Shout/combo glyph 2'),
    ChrTileAlloc('town_r3_182', 0x6A, 2, 'COMBO_GLYPH_6A', ('town_outdoor', 'town_indoor'),
                 'Combo banner glyph'),
    ChrTileAlloc('town_r3_182', 0x6C, 2, 'BARREL_BASE_TOWN', ('town_outdoor', 'town_indoor'),
                 'BARREL baseline rolling barrel'),
    ChrTileAlloc('town_r3_182', 0x6E, 2, 'HUD_SPRITE_PAIRS', ('town_outdoor', 'town_indoor'),
                 'HUD magic meter fill'),
    ChrTileAlloc('town_r3_182', 0x70, 2, 'HUD_SPRITE_PAIRS', ('town_outdoor', 'town_indoor'),
                 'HUD life meter fill'),
    ChrTileAlloc('town_r3_182', 0x72, 2, 'COMBO_DIGIT_4', ('town_outdoor', 'town_indoor'),
                 'Combo digit 4 (P-bag slot, towns never drop items)'),
    ChrTileAlloc('town_r3_182', 0x78, 6, 'SHOUT_TILES_34H', ('town_outdoor', 'town_indoor'),
                 'Shout/combo glyphs $78-$7D'),
    # Town R4 banks 183 (indoor) / 229 (outdoor) ($80-$BF)
    ChrTileAlloc('town_r4', 0x82, 2, 'BARREL_WOBBLE_TOWN', ('town_outdoor', 'town_indoor'),
                 'BARREL wobble'),
    ChrTileAlloc('town_r4', 0x8C, 2, 'LOCK_CROSSHAIR_INDOOR', ('town_indoor',),
                 'LOCK crosshair in indoor town R4 183 (keeps Magic Key $9A vanilla)'),
    ChrTileAlloc('town_r4', 0x8C, 6, 'TOWN_CLOUDS_OUTDOOR', ('town_outdoor',),
                 'Outdoor town cloud sprites $8C-$91 in R4 229'),
    ChrTileAlloc('town_r4', 0x94, 6, 'COMBO_GLYPHS_94', ('town_outdoor', 'town_indoor'),
                 'Combo banner glyphs $94-$99'),
    ChrTileAlloc('town_r4', 0x9A, 2, 'LOCK_CROSSHAIR_OUTDOOR', ('town_outdoor',),
                 'LOCK crosshair in outdoor town R4 229'),
    ChrTileAlloc('town_r4', 0xA8, 2, 'SHOUT_TILE_D', ('town_outdoor', 'town_indoor'),
                 'Shout glyph D'),
    ChrTileAlloc('town_r4', 0xAA, 6, 'COMBO_GLYPHS_AA', ('town_outdoor', 'town_indoor'),
                 'Combo banner glyphs $AA-$AF'),
    ChrTileAlloc('town_r4', 0xB2, 4, 'SMOKE_PUFFS', ('town_outdoor',),
                 'Chimney smoke puffs $B2-$B5 in outdoor town R4 229'),
    # Bank 7 ($00-$27 reserved for vanilla town villagers)
    ChrTileAlloc('bank7_spr', 0x00, 0x28, 'TOWN_SPRITE_PAIRS', ('town_outdoor', 'town_indoor'),
                 'Vanilla town villager 8x16 sprites ($00-$27)'),
    ChrTileAlloc('bank7_spr', 0x32, 2, 'SHOUT_TILE_32', ('town_outdoor', 'town_indoor'),
                 'Shout glyph'),
    ChrTileAlloc('bank7_spr', 0x34, 2, 'DLG_PUNCT', ('town_outdoor', 'town_indoor', 'palace', 'encounter'),
                 'Dialogue ? ($34) and apostrophe ($35)'),
    ChrTileAlloc('bank7_spr', 0x7E, 4, 'SHOUT_TILES_7E_80', ('town_outdoor', 'town_indoor'),
                 'Shout glyphs $7E-$81'),
    # Dynamic non-town R4 spell banks (132/133/181/255 for W0/3/5, 184 for W4)
    ChrTileAlloc('dyn_r4_w035', 0x8E, 2, 'VANILLA_GLOVE', ('palace', 'encounter', 'pause'),
                 'Vanilla Power Glove ($8E/$8F) kept intact'),
    ChrTileAlloc('dyn_r4_w035', 0x90, 4, 'BARREL_W035', ('palace', 'encounter'),
                 'BARREL baseline $90 + wobble $92'),
    ChrTileAlloc('dyn_r4_w035', 0x9A, 2, 'LOCK_W035', ('palace', 'encounter'),
                 'LOCK crosshair $9A'),
    ChrTileAlloc('dyn_r4_w035', 0xA6, 2, 'DECOY_DIGIT', ('palace', 'encounter'),
                 'DECOY countdown digit / pop crescent over XP glyph $A6'),
    ChrTileAlloc('dyn_r4_w035', 0xAA, 2, 'LAVA_EMBER', ('palace', 'encounter'),
                 'Subtle 2-px lava ambience ember ($AA/$AB)'),
    ChrTileAlloc('dyn_r4_w4', 0x8C, 4, 'BARREL_W4', ('palace', 'encounter'),
                 'BARREL baseline $8C + wobble $8E (keeps Raft/Boots/Cross intact)'),
    ChrTileAlloc('dyn_r4_w4', 0x9A, 2, 'LOCK_W4', ('palace', 'encounter'),
                 'LOCK crosshair $9A'),
    ChrTileAlloc('dyn_r4_w4', 0xAA, 2, 'LAVA_EMBER', ('palace', 'encounter'),
                 'Subtle 2-px lava ambience ember ($AA/$AB)'),
)


def validate_tile_allocations(tile_allocs: tuple[ChrTileAlloc, ...] = CHR_TILE_ALLOCATIONS) -> None:
    by_group: dict[str, list[ChrTileAlloc]] = {}
    for ta in tile_allocs:
        if ta.count < 1:
            raise ValueError(f'{ta.owner}: tile count must be >= 1, got {ta.count}')
        if not (0 <= ta.start_tile and ta.start_tile + ta.count <= 256):
            raise ValueError(f'{ta.owner}: tile range 0x{ta.start_tile:02X}..0x{ta.start_tile + ta.count - 1:02X} out of 0..255')
        for prev in by_group.get(ta.bank_group, ()):
            if ta.start_tile < prev.start_tile + prev.count and prev.start_tile < ta.start_tile + ta.count:
                shared_ctx = set(ta.contexts) & set(prev.contexts)
                if shared_ctx:
                    raise ValueError(
                        f'CHR tile collision in {ta.bank_group} ({sorted(shared_ctx)}): '
                        f'{prev.owner} (0x{prev.start_tile:02X}..0x{prev.start_tile + prev.count - 1:02X}) '
                        f'overlaps {ta.owner} (0x{ta.start_tile:02X}..0x{ta.start_tile + ta.count - 1:02X})'
                    )
        by_group.setdefault(ta.bank_group, []).append(ta)


def validate_allocations(allocs: tuple[ChrBankAlloc, ...] = CHR_ALLOCATIONS) -> None:
    seen_ids: dict[int, str] = {}
    seen_names: set[str] = set()
    for a in allocs:
        if a.name in seen_names:
            raise ValueError(f'Duplicate CHR allocation name: {a.name}')
        seen_names.add(a.name)
        if a.count < 1:
            raise ValueError(f'{a.name}: count must be >= 1, got {a.count}')
        for bid in range(a.bank_id, a.bank_id + a.count):
            if not ((a.count == 1 and bid in FREE_VANILLA_BLANK_BANKS) or 104 <= bid < MAX_MMC3_CHR_1K_BANKS):
                raise ValueError(f'{a.name}: bank_id {bid} outside 104..{MAX_MMC3_CHR_1K_BANKS - 1}')
            if bid in seen_ids:
                raise ValueError(f'Duplicate CHR bank_id {bid}: {seen_ids[bid]} and {a.name}')
            seen_ids[bid] = a.name


def render_chr_inc(allocs: tuple[ChrBankAlloc, ...] = CHR_ALLOCATIONS) -> str:
    validate_allocations(allocs)
    lines = [
        '; Auto-generated by tools/chr_allocator.py. Do not edit by hand.',
        '',
    ]
    for a in allocs:
        lines.append(f'CHR_BANK_{a.name} = {a.bank_id} ; {a.notes}')
    lines.append('')
    return '\n'.join(lines)


def write_all() -> None:
    validate_allocations()
    CHR_INC_PATH.write_text(render_chr_inc(), encoding='utf-8')


class ChrOverlay:
    """Build-time guarded 128 KB extended CHR writer (1 KB banks 128..255)."""

    def __init__(self, allocs: tuple[ChrBankAlloc, ...] = CHR_ALLOCATIONS,
                 tile_allocs: tuple[ChrTileAlloc, ...] = CHR_TILE_ALLOCATIONS) -> None:
        validate_allocations(allocs)
        validate_tile_allocations(tile_allocs)
        self._buf = bytearray(128 * 1024)
        self._declared: set[int] = set()
        for a in allocs:
            for bid in range(a.bank_id, a.bank_id + a.count):
                if bid >= 128:
                    self._declared.add(bid)
        self._bank_owners: dict[int, str] = {}
        self._tile_owners: dict[tuple[int, int], str] = {}
        self._tile_allocs = tile_allocs

    def _check_bank(self, bank_id: int) -> None:
        if not (128 <= bank_id < MAX_MMC3_CHR_1K_BANKS):
            raise ValueError(f'ChrOverlay: bank_id {bank_id} outside 128..255')
        if bank_id not in self._declared:
            raise ValueError(f'ChrOverlay: bank_id {bank_id} is not declared in CHR_ALLOCATIONS')

    def write_bank(self, bank_id: int, data: bytes | bytearray, owner: str,
                   *, count: int = 1, allow_overwrite: bool = False) -> None:
        if count < 1:
            raise ValueError(f'ChrOverlay.write_bank({owner}): count must be >= 1')
        if len(data) != count * 1024:
            raise ValueError(
                f'ChrOverlay.write_bank({owner}): expected {count * 1024} bytes for bank {bank_id}, got {len(data)}'
            )
        for bid in range(bank_id, bank_id + count):
            self._check_bank(bid)
            prev = self._bank_owners.get(bid)
            if prev is not None and not allow_overwrite:
                raise ValueError(
                    f'ChrOverlay: bank {bid} already written by {prev!r} (attempted by {owner!r})'
                )
            self._bank_owners[bid] = owner
        off = (bank_id - 128) * 1024
        self._buf[off : off + len(data)] = data

    def patch_tiles(self, bank_id: int, tile_offset: int, data: bytes | bytearray, owner: str,
                    *, bank_group: str | None = None) -> None:
        self._check_bank(bank_id)
        if len(data) == 0 or len(data) % 16 != 0:
            raise ValueError(f'ChrOverlay.patch_tiles({owner}): data length {len(data)} must be a non-zero multiple of 16')
        tile_count = len(data) // 16
        if not (0 <= tile_offset and tile_offset + tile_count <= 64):
            raise ValueError(
                f'ChrOverlay.patch_tiles({owner}): tiles {tile_offset}..{tile_offset + tile_count - 1} out of 0..63'
            )
        if bank_group is not None:
            covered = any(
                ta.bank_group == bank_group
                and (ta.start_tile & 0x3F) <= tile_offset
                and tile_offset + tile_count <= (ta.start_tile & 0x3F) + ta.count
                for ta in self._tile_allocs
            )
            if not covered:
                raise ValueError(
                    f'ChrOverlay.patch_tiles({owner}): bank {bank_id} tiles {tile_offset}..{tile_offset + tile_count - 1} '
                    f'not covered by CHR_TILE_ALLOCATIONS[{bank_group!r}]'
                )
        for t in range(tile_offset, tile_offset + tile_count):
            prev = self._tile_owners.get((bank_id, t))
            if prev is not None and prev != owner:
                raise ValueError(
                    f'ChrOverlay: bank {bank_id} tile {t} collision between {prev!r} and {owner!r}'
                )
            self._tile_owners[(bank_id, t)] = owner
        off = (bank_id - 128) * 1024 + tile_offset * 16
        self._buf[off : off + len(data)] = data

    def to_bytes(self) -> bytes:
        return bytes(self._buf)


def audit_duplicate_banks(rom_path: Path) -> tuple[int, list[tuple[int, int, str]]]:
    """Return (total_ext_banks, list of (bank_a, bank_b, note)) for identical 1 KB banks in 128..255."""
    data = rom_path.read_bytes()
    if data[:4] != b'NES\x1a':
        raise ValueError(f'{rom_path}: not an iNES/NES2.0 ROM')
    prg_banks = data[4] | ((data[9] & 0x0F) << 8)
    prg_size = prg_banks * 16384
    chr_start = 16 + prg_size
    ext_start = chr_start + 128 * 1024
    ext_end = ext_start + 128 * 1024
    if len(data) < ext_end:
        raise ValueError(f'{rom_path}: ROM too small for extended CHR banks 128..255')
    ext = data[ext_start:ext_end]
    seen: dict[bytes, int] = {}
    dupes: list[tuple[int, int, str]] = []
    for idx in range(128):
        bank_id = 128 + idx
        chunk = ext[idx * 1024 : (idx + 1) * 1024]
        if chunk in seen:
            first = seen[chunk]
            note = '2KB-pair-half' if (first ^ 1) == bank_id else 'cross-bank'
            dupes.append((first, bank_id, note))
        else:
            seen[chunk] = bank_id
    return 128, dupes


def check_all() -> list[str]:
    errors: list[str] = []
    try:
        validate_allocations()
        validate_tile_allocations()
    except ValueError as exc:
        errors.append(str(exc))
    expected = render_chr_inc()
    if not CHR_INC_PATH.exists() or CHR_INC_PATH.read_text(encoding='utf-8') != expected:
        errors.append('src/chr_banks.inc is out of date; run `python tools/chr_allocator.py --write`')
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description='Generate/verify Barba CHR bank allocations.')
    parser.add_argument('--write', action='store_true', help='Write src/chr_banks.inc')
    parser.add_argument('--check', action='store_true', help='Verify src/chr_banks.inc is up to date')
    parser.add_argument('--audit-dupes', nargs='?', const=str(ROOT / 'build' / 'barba.nes'),
                        metavar='ROM', help='Audit byte-identical 1 KB banks in extended CHR 128..255')
    args = parser.parse_args()
    if args.audit_dupes is not None:
        total, dupes = audit_duplicate_banks(Path(args.audit_dupes))
        pair_dupes = sum(1 for _, _, n in dupes if n == '2KB-pair-half')
        print(f'Extended CHR banks audited: {total} (identical: {len(dupes)}, 2KB-pair-halves: {pair_dupes})')
        for a, b, note in dupes:
            print(f'  bank {a} == bank {b} ({note})')
        return 0
    if args.write:
        write_all()
        print('Updated src/chr_banks.inc')
        return 0
    errors = check_all()
    if errors:
        for err in errors:
            print(f'ERROR: {err}')
        return 1
    print('CHR allocator OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
