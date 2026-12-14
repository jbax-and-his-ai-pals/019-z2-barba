"""Single source of truth for Barba Edition WRAM ($6000-$7FFF) allocations.

Generates `src/wram_layout.inc` (ca65 equates) and keeps `barba_owned` in
`tools/ownership_map.json` synchronized, with compile-time overlap and
room-buffer ($6000-$633F) boundary checks.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WRAM_INC_PATH = ROOT / 'src' / 'wram_layout.inc'
OWNERSHIP_MAP_PATH = ROOT / 'tools' / 'ownership_map.json'

# Vanilla area/room buffer occupies $6000-$633F (guarded by RoomTile3).
VANILLA_ROOM_BUF_END = 0x633F


VALID_SCOPES = frozenset({'persistent', 'overworld', 'sideview', 'title', 'modal'})


def _scopes_conflict(a: str, b: str) -> bool:
    if a == 'persistent' or b == 'persistent':
        return True
    return a == b


@dataclass(frozen=True)
class WramRegion:
    name: str
    start: int
    end: int
    why: str
    equates: tuple[tuple[str, int], ...] = ()
    scope: str = 'persistent'

    def __post_init__(self) -> None:
        if self.scope not in VALID_SCOPES:
            raise ValueError(f'{self.name}: invalid scope {self.scope!r}')
        if self.start > self.end:
            raise ValueError(f'{self.name}: start ${self.start:04X} > end ${self.end:04X}')
        if self.start >= 0x6000 and self.start <= VANILLA_ROOM_BUF_END:
            raise ValueError(
                f'{self.name}: ${self.start:04X}-${self.end:04X} overlaps vanilla room buffer ($6000-$633F)'
            )


# Canonical Barba-owned RAM/WRAM regions.
# Order here is preserved in ownership_map.json; overlap is rejected.
WRAM_REGIONS: tuple[WramRegion, ...] = (
    WramRegion(
        'BARBA_RAM_HOLE', 0x05EA, 0x05FF,
        'Lava, scales, sampled roar, breath and renderer state; native reset intentionally clears this hole',
    ),
    WramRegion(
        'WRAM_SCENERY_REWARDS', 0x6340, 0x63FF,
        'Smoke, Souls bar, scenery, rewards and dialogue buffer',
    ),
    WramRegion(
        'WRAM_CORE_STATE', 0x6400, 0x64FF,
        'Extra fire, scratch, shouts, combo, portals, gear and IRQ/scenery state',
        equates=(
            ('IRQ_STAGE', 0x64D6),
            ('IRQ_COUNT', 0x64D7),
            ('IRQ_LINES', 0x64D8),
            ('IRQ_X', 0x64DC),
            ('IRQ_CTRL', 0x64E0),
            ('IRQ_MASK', 0x64E4),
            ('ROOM_HAS_LAVA', 0x64E8),
            ('LAST_LAVA_RM', 0x64E9),
            ('LAST_LAVA_WLD', 0x64EA),
            ('IRQ_TMP0', 0x64EB),
            ('IRQ_TMP1', 0x64EC),
            ('IRQ_TMP2', 0x64ED),
            ('OW_PARALLAX_LINE', 0x64EE),
            ('LAVA_CHR_BANK', 0x64EF),
            ('OW_HAS_GRASS', 0x64F0),
            ('OW_HAS_WATER', 0x64F1),
            ('IS_CLOUD_ROOM', 0x64F2),
            ('HALO_OAM_START', 0x64F3),
            ('CLOUD_OAM_START', 0x64F4),
            ('CLOUD_Y', 0x64F5),
            ('CLOUD_WIDTH', 0x64F6),
            ('CLOUD_ATTR', 0x64F7),
            ('CLOUD_TILE', 0x64F8),
            ('CLOUD_DRIFT_SUB', 0x64FB),
            ('CLOUD_DRIFT_X', 0x64FC),
            ('CLOUD_DRIFT_NT', 0x64FD),
        ),
    ),
    WramRegion(
        'OAM_SHADOW', 0x6500, 0x65FF,
        'Rebased DMA OAM shadow; composed by Barba',
    ),
    WramRegion(
        'DLG_ROW0', 0x6600, 0x6611,
        '18-byte DLG_ROW0 row buffer; src/dialog_box.inc:4,13',
    ),
    WramRegion(
        'SIGN_CENTER', 0x6620, 0x6629,
        'SIGN_CENTER/LINE_IDX plus four X and skip entries each; src/sign.inc:11-14',
    ),
    WramRegion(
        'DLG_METATILES', 0x6630, 0x6638,
        'Nine metatiles in expanded dialogue box; src/dialog_box.inc:8,14',
    ),
    WramRegion(
        'DLG_SAVED_ATTRS', 0x6640, 0x665D,
        'Six rows of five saved dialogue attributes; src/dialog_box.inc:9,15',
    ),
    WramRegion(
        'ARCADE_SPELLS', 0x6680, 0x66F7,
        'Arcade spells and pause menu state',
    ),
    WramRegion(
        'ARCADE_BARREL2', 0x66F8, 0x66FC,
        'BARREL2 fall/stage and burst coordinates; src/arcade_spells.inc:23-26',
    ),
    WramRegion(
        'ARCADE_DECOY_TGT', 0x66FD, 0x66FF,
        'DECOY target and menu attribute cursor',
    ),
    WramRegion(
        'SMOKE_VANQ_IRQ', 0x6700, 0x6759,
        'Smoke histogram, spell attributes, cave light and vanquished/IRQ state',
        equates=(
            ('VANQ_STATE', 0x6742),
            ('VANQ_TIMER', 0x6743),
            ('VANQ_FADE', 0x6744),
            ('VANQ_BOSS', 0x6745),
            ('VANQ_BAND_H', 0x6746),
            ('VANQ_SAVED_PAL', 0x6747),
            ('VANQ_PAL_VALID', 0x674B),
            ('VANQ_PAL_DIRTY', 0x674C),
            ('VANQ_CUR_PAL', 0x674D),
            ('VANQ_ENTER_Y', 0x6751),
            ('VANQ_EXIT_Y', 0x6752),
            ('VANQ_ENTER_VLO', 0x6753),
            ('VANQ_EXIT_VLO', 0x6754),
            ('VANQ_WORD', 0x6755),
            ('IRQ_GEN', 0x6756),
            ('DECOY_R4_CUR', 0x6757),
            ('DECOY_R4_WANT', 0x6758),
            ('DOWNSTAB_HAT_WANT', 0x6759),
        ),
    ),
    WramRegion(
        'CUR_PRG_BANK_ZONE', 0x675A, 0x675A,
        'Atomic active 16KB PRG bank shadow updated by SwapPRG ($FFCC) for lag-NMI restore',
        equates=(
            ('CUR_PRG_BANK', 0x675A),
        ),
    ),
    WramRegion(
        'BOSS_RUSH_ITEMS_A', 0x675B, 0x675F,
        'Boss Rush saved Hyrule item bytes 0..4',
        equates=(
            ('BR_SAVED_ITEMS_A', 0x675B),
        ),
    ),
    WramRegion(
        'PLAYER_CARD', 0x6760, 0x6781,
        'Player card snapshot and view',
    ),
    WramRegion(
        'BOSS_RUSH_STATE', 0x6782, 0x678F,
        'Boss Rush stage, room flags, gate, timer and scratch state',
        equates=(
            ('BR_STAGE', 0x6782),
            ('BR_ROOM_FLAGS', 0x6783),
            ('BR_STAGE_STEP', 0x6784),
            ('BR_ENTRY_REGION', 0x6785),
            ('BR_GATE_COL', 0x6786),
            ('BR_BOSS_DEAD', 0x6787),
            ('BR_HUD_DRAWN', 0x6788),
            ('BR_SAVED_KEYS', 0x6789),
            ('BR_RUN_FRAMES', 0x678A),
            ('BR_RUN_SEC', 0x678B),
            ('BR_RUN_MIN', 0x678C),
            ('BR_BOSS_SEEN', 0x678D),
            ('BR_TMP0', 0x678E),
            ('BR_TMP1', 0x678F),
        ),
    ),
    WramRegion(
        'RA_TELEMETRY', 0x6800, 0x683F,
        'Frozen RA telemetry',
    ),
    WramRegion(
        'SAVE_EXT', 0x6840, 0x689F,
        'Versioned post-2.0 Save Block (magic, checksum, options, palettes, trophies, run stats, Boss Rush)',
        equates=(
            ('SAVE_EXT_BASE', 0x6840),
            ('SAVE_EXT_MAGIC0', 0x6840),
            ('SAVE_EXT_MAGIC1', 0x6841),
            ('SAVE_EXT_VER', 0x6842),
            ('SAVE_EXT_CHK', 0x6843),
            ('OPT_FLAGS', 0x6844),
            ('PALETTE_SEL', 0x6845),
            ('PALETTE_UNLOCK_MASK', 0x6846),
            ('BOSS_RUSH_FLAGS', 0x6847),
            ('TROPHY_FLAGS', 0x6848),
            ('RUN_STATS_BASE', 0x6850),
            ('STAT_DEATHS', 0x6850),
            ('STAT_BURNS', 0x6852),
            ('STAT_BOSSES', 0x6854),
            ('SPEEDRUN_FRAMES', 0x6856),
            ('PALACE_SPLITS', 0x685A),
            ('BOSS_RUSH_TIMES', 0x6866),
            ('SECRET_FLAGS', 0x6876),
            ('MINIMAP_VISITED', 0x687A),
            ('SD_SHORTCUT_MAX', 0x6849),
            ('STAT_SD_DEEPEST', 0x684A),
            ('STAT_SD_PURE', 0x684B),
            ('STAT_SD_BOSSES', 0x684C),
            ('STAT_SD_ELITES', 0x684D),
            ('SD_REWARD_FLAGS', 0x684E),
            ('SAVE_EXT_END', 0x68A0),
        ),
    ),
    WramRegion(
        'PARTICLE_POOL', 0x68A0, 0x68DF,
        'Unified 8-slot ambient/FX particle pool (8 parallel 8-byte arrays)',
        equates=(
            ('PTCL_COUNT', 8),
            ('PTCL_KIND', 0x68A0),
            ('PTCL_TMR', 0x68A8),
            ('PTCL_X_LO', 0x68B0),
            ('PTCL_X_HI', 0x68B8),
            ('PTCL_Y', 0x68C0),
            ('PTCL_VX', 0x68C8),
            ('PTCL_VY', 0x68D0),
            ('PTCL_ATTR_TILE', 0x68D8),
        ),
    ),
    WramRegion(
        'IRQ_SPLIT_QUEUE', 0x68E0, 0x690F,
        'Unified table-driven scanline split queue (MAX_IRQ_SPLITS = 5)',
        equates=(
            ('MAX_IRQ_SPLITS', 5),
            ('IRQ_Q_COUNT', 0x68E0),
            ('IRQ_Q_IDX', 0x68E1),
            ('IRQ_Q_DELTA', 0x68E2),
            ('IRQ_Q_FLAGS', 0x68E7),
            ('IRQ_Q_SCROLLX', 0x68EC),
            ('IRQ_Q_CTRL', 0x68F1),
            ('IRQ_Q_MASK', 0x68F6),
            ('IRQ_Q_CHR_REG', 0x68FB),
            ('IRQ_Q_CHR_BANK', 0x6900),
            ('OAM_CURSOR', 0x6905),
            ('PTCL_ACTIVE', 0x6906),
            ('GAMEPLAY_R3', 0x6907),
        ),
    ),
    WramRegion(
        'PAL_ARBITER', 0x6910, 0x693F,
        'Centralized layered Palette Arbiter (base snapshot, dirty mask, layer flags)',
        equates=(
            ('PAL_BASE', 0x6910),
            ('PAL_DIRTY', 0x6930),
            ('PAL_LAYER_FLAGS', 0x6931),
            ('PAL_CUSTOM_IDX', 0x6932),
        ),
    ),
    WramRegion(
        'MODAL_STATE', 0x6940, 0x6947,
        'Unified modal/overlay dirty-row tracker for clean nametable/attribute restore',
        equates=(
            ('MODAL_DEPTH', 0x6940),
            ('MODAL_DIRTY_TOP', 0x6941),
            ('MODAL_DIRTY_BOT', 0x6942),
            ('MODAL_FLAGS', 0x6943),
        ),
    ),
    WramRegion(
        'PHASE1_FX', 0x6948, 0x694F,
        'Phase 1 gameplay particle state (airborne, turn, wade, cloud poof, ambient timer)',
        scope='sideview',
        equates=(
            ('FX_PREV_AIR', 0x6948),
            ('FX_AIR_FRAMES', 0x6949),
            ('FX_PREV_DIR', 0x694A),
            ('FX_FALSE_NEAR', 0x694B),
            ('FX_CLOUD_POOF', 0x694C),
            ('FX_AMB_TMR', 0x694D),
            ('FX_TMP0', 0x694E),
            ('FX_TMP1', 0x694F),
        ),
    ),
    WramRegion(
        'HUD_TIMER', 0x6950, 0x6951,
        'Side-view HUD speedrun timer display state (drawn flag and last rendered second)',
        scope='sideview',
        equates=(
            ('HUD_TMR_DRAWN', 0x6950),
            ('HUD_TMR_LAST_SEC', 0x6951),
        ),
    ),
    WramRegion(
        'BOSS_RUSH_ITEMS_B', 0x6952, 0x6956,
        'Boss Rush saved Hyrule item bytes 5..7 and scratch',
        equates=(
            ('BR_SAVED_ITEMS_B', 0x6952),
            ('BR_TMP2', 0x6955),
            ('BR_TMP3', 0x6956),
        ),
    ),
    WramRegion(
        'DRUNK_STATE', 0x6957, 0x695D,
        'Secret Bar drunk timer, wave phase, and APU period-low shadow bytes',
        equates=(
            ('DRUNK_TIMER', 0x6957),
            ('DRUNK_SUB', 0x6958),
            ('DRUNK_PHASE', 0x6959),
            ('DRUNK_LO_SQ1', 0x695A),
            ('DRUNK_LO_SQ2', 0x695B),
            ('DRUNK_LO_TRI', 0x695C),
            ('DRUNK_WAS_ON', 0x695D),
        ),
    ),
    WramRegion(
        'SUPERDUNGEON', 0x6790, 0x67FF,
        'Superdungeon active/floor/room flags, saved entry state, enemy/arena/bargain tracking, and 64-byte column map',
        scope='persistent',
        equates=(
            ('SD_ACTIVE', 0x6790),
            ('SD_FLOOR', 0x6791),
            ('SD_ROOM_FLAGS', 0x6792),
            ('SD_FLOOR_STEP', 0x6793),
            ('SD_ENTRY_REGION', 0x6794),
            ('SD_TMP0', 0x6795),
            ('SD_TMP1', 0x6796),
            ('SD_TMP2', 0x6797),
            ('SD_TMP3', 0x6798),
            ('SD_HUD_DRAWN', 0x6799),
            ('SD_RUN_SEED_LO', 0x679A),
            ('SD_RUN_SEED_HI', 0x679B),
            ('SD_START_FLOOR', 0x679C),
            ('SD_PURE_RUN', 0x679D),
            ('SD_RUN_BOONS', 0x679E),
            ('SD_BOSS_IDX', 0x679F),
            ('SD_SLOT_SEEN', 0x67A0),
            ('SD_SLOT_ELITE', 0x67A6),
            ('SD_ARENA_QUOTA', 0x67AC),
            ('SD_ARENA_LEFT', 0x67AD),
            ('SD_ARENA_GATE_COL', 0x67AE),
            ('SD_BARGAIN_STATE', 0x67AF),
            ('SD_SAVED_ITEMS', 0x67B0),
            ('SD_FLOOR_ROOMS', 0x67B8),
            ('SD_FLOOR_WORLD', 0x67B9),
            ('SD_FLOOR_REGION', 0x67BA),
            ('SD_FLOOR_CHR', 0x67BB),
            ('SD_EXIT_ROOM', 0x67BC),
            ('SD_EXIT_PAGE', 0x67BD),
            ('SD_SAVED_KEYS', 0x67BE),
            ('SD_DARK_ROOM', 0x67BF),
            ('SD_COL_MAP', 0x67C0),
        ),
    ),
    WramRegion(
        'ARCADE_NPCS', 0x73E0, 0x73E8,
        'Arcade staged NPC enemy list',
    ),
)


def validate_regions(regions: tuple[WramRegion, ...] = WRAM_REGIONS) -> None:
    """Raise ValueError if any two conflicting-scope regions overlap."""
    ordered = sorted(regions, key=lambda r: (r.start, r.end))
    for i, prev in enumerate(ordered):
        for curr in ordered[i + 1:]:
            if curr.start > prev.end:
                break
            if _scopes_conflict(prev.scope, curr.scope):
                raise ValueError(
                    f'WRAM overlap ({prev.scope}/{curr.scope}): {prev.name} (${prev.start:04X}-${prev.end:04X}) '
                    f'and {curr.name} (${curr.start:04X}-${curr.end:04X})'
                )


def render_wram_inc(regions: tuple[WramRegion, ...] = WRAM_REGIONS) -> str:
    validate_regions(regions)
    lines = [
        '; Auto-generated by tools/wram_schema.py. Do not edit by hand.',
        '',
    ]
    for reg in regions:
        if not reg.equates:
            continue
        lines.append(f'; {reg.name} (${reg.start:04X}-${reg.end:04X}): {reg.why}')
        for sym, val in reg.equates:
            if val >= 0x100:
                lines.append(f'{sym} = ${val:04X}')
            else:
                lines.append(f'{sym} = ${val:02X}')
        lines.append('')
    return '\n'.join(lines)


def sync_ownership_map(map_path: Path = OWNERSHIP_MAP_PATH, check_only: bool = False) -> bool:
    validate_regions()
    data = json.loads(map_path.read_text(encoding='utf-8'))
    desired = [
        {'start': f'{r.start:04X}', 'end': f'{r.end:04X}', 'why': r.why}
        for r in WRAM_REGIONS
    ]
    if check_only:
        return data.get('barba_owned') == desired
    data['barba_owned'] = desired
    map_path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    return True


def write_all() -> None:
    validate_regions()
    WRAM_INC_PATH.write_text(render_wram_inc(), encoding='utf-8')
    sync_ownership_map(check_only=False)


def check_all() -> list[str]:
    errors: list[str] = []
    try:
        validate_regions()
    except ValueError as exc:
        errors.append(str(exc))
    expected_inc = render_wram_inc()
    if not WRAM_INC_PATH.exists() or WRAM_INC_PATH.read_text(encoding='utf-8') != expected_inc:
        errors.append('src/wram_layout.inc is out of date; run `python tools/wram_schema.py --write`')
    if not sync_ownership_map(check_only=True):
        errors.append('tools/ownership_map.json barba_owned is out of date; run `python tools/wram_schema.py --write`')
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description='Generate/verify Barba WRAM layout and ownership map.')
    parser.add_argument('--write', action='store_true', help='Write src/wram_layout.inc and sync ownership_map.json')
    parser.add_argument('--check', action='store_true', help='Verify generated files are up to date')
    args = parser.parse_args()
    if args.write:
        write_all()
        print('Updated src/wram_layout.inc and tools/ownership_map.json')
        return 0
    errors = check_all()
    if errors:
        for err in errors:
            print(f'ERROR: {err}')
        return 1
    print('WRAM schema OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
