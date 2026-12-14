"""Declarative Boss Rush stage/room/palette/boss compiler.

Generates `src/boss_rush_data.inc` (`.segment "BANK14"`) from Python
definitions, with `--write` and `--check` modes.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from superdungeon_data import (
    CONN_DESCEND,
    FLAG_BOSS_ROOM,
    FLAG_OUTDOOR_CLOUDS,
    RoomDef,
    op_bricks_1h,
    op_bricks_2h,
    op_cf,
    op_cloud_long,
    op_cloud_short,
    op_column,
    op_drop_shaft,
    op_ironknuckle_statue,
    op_lava_pit,
    op_pedestal_1h,
    op_pit,
    op_window,
    validate_room_spawns,
)

ROOT = Path(__file__).resolve().parent.parent
DATA_INC_PATH = ROOT / 'src' / 'boss_rush_data.inc'

# Stage 0: Boss Rush Lobby (World 3, CHR $04, Royal Twilight Indigo sky + Crimson/Gold trim)
BR_LOBBY_PALETTE: tuple[int, ...] = (
    0x02, 0x30, 0x12, 0x16,  # HUD on twilight indigo sky $02
    0x02, 0x07, 0x17, 0x27,  # Warm sandstone & gold palace masonry
    0x02, 0x06, 0x16, 0x30,  # Crimson banner trim & crisp white highlights
    0x02, 0x30, 0x10, 0x00,  # Crisp white clouds
)

BR_LOBBY_ROOM = RoomDef(
    name='br0_lobby',
    width_screens_minus_1=1,
    init_cf=0x00,
    ground_type=1,
    no_ceiling=True,
    bg_pal=0,
    spr_pal=0,
    bg_map=0,
    flags=FLAG_OUTDOOR_CLOUDS,
    conn=(0xFC, CONN_DESCEND, 0x00, 0xFC),
    ops=(
        op_cloud_long(2, 2),
        op_cloud_short(6, 4),
        op_pedestal_1h(6, 10, 2),
        op_ironknuckle_statue(6, 8),
        op_cloud_long(10, 1),
        op_bricks_1h(11, 1, 2),
        op_bricks_2h(11, 2, 10),
        op_bricks_2h(11, 4, 10),
        op_column(11, 6, 5),
        op_column(14, 6, 5),
        op_bricks_1h(15, 1, 2),
        op_column(17, 6, 5),
        op_bricks_1h(19, 1, 2),
        op_cf(20, 0x0D),
        op_column(21, 4, 7),
        op_pit(23, 2),
        op_cf(25, 0x0F),
    ),
    enemies=(),
)

# Per-stage palettes: index 0 = Lobby, indices 1..8 = Bosses 1..8
BR_PALETTES: tuple[tuple[int, ...], ...] = (
    BR_LOBBY_PALETTE,
    # 1: Horsehead (W3 CHR $05) - Royal Azure & Gold
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x01, 0x11, 0x31, 0x0F, 0x06, 0x16, 0x30, 0x0F, 0x37, 0x27, 0x07),
    # 2: Helmethead (W3 CHR $05) - Emerald & Burnished Bronze
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x0A, 0x1A, 0x2A, 0x0F, 0x07, 0x16, 0x30, 0x0F, 0x38, 0x27, 0x07),
    # 3: Rebonack (W4 CHR $09) - Seafoam Teal & Marble
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x0C, 0x1C, 0x2C, 0x0F, 0x07, 0x16, 0x30, 0x0F, 0x30, 0x10, 0x00),
    # 4: Carock (W4 CHR $0A) - Obsidian-Amethyst & Gold
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x04, 0x14, 0x34, 0x0F, 0x04, 0x16, 0x30, 0x0F, 0x38, 0x27, 0x07),
    # 5: Gooma (W3 CHR $0B) - Bloodstone Crimson & Ivory
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x06, 0x16, 0x26, 0x0F, 0x06, 0x27, 0x30, 0x0F, 0x30, 0x10, 0x00),
    # 6: Lava Link (W4 CHR $0C) - Charred Basalt & Molten Ember
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x00, 0x10, 0x30, 0x0F, 0x06, 0x16, 0x27, 0x0F, 0x37, 0x16, 0x06),
    # 7: Thunderbird (W5 CHR $06) - Sapphire & Imperial Gold
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x02, 0x22, 0x31, 0x0F, 0x02, 0x16, 0x30, 0x0F, 0x38, 0x28, 0x07),
    # 8: Dark Barba (W5 CHR $06) - Ashen Silver & Crimson (transitions to $0D dark void on fight start)
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x03, 0x13, 0x23, 0x0F, 0x06, 0x16, 0x30, 0x0F, 0x30, 0x10, 0x00),
)

# 8 Boss Rush stages (1..8):
# (world, region, chr_bank, enemy_id, souls_idx, tmpl_idx, y_idx)
# tmpl_idx: 0=rush_w3, 1=rush_w4, 2=rush_lavalink, 3=rush_w5, 4=rush_darkbarba
BR_BOSSES: tuple[tuple[int, int, int, int, int, int, int], ...] = (
    (3, 0, 0x05, 0x20, 0, 0, 6),  # 1: Horsehead (48px tall -> $A0)
    (3, 0, 0x05, 0x21, 1, 0, 7),  # 2: Helmethead (32px tall -> $B0)
    (4, 0, 0x09, 0x20, 2, 1, 7),  # 3: Rebonack ($B0; init sets $AC)
    (4, 0, 0x0A, 0x22, 3, 1, 6),  # 4: Carock ($A0)
    (3, 2, 0x0B, 0x21, 4, 0, 6),  # 5: Gooma (48px tall -> $A0)
    (4, 0, 0x0C, 0x21, 5, 2, 7),  # 6: Lava Link ($B0 -> rises)
    (5, 2, 0x06, 0x22, 6, 3, 2),  # 7: Thunderbird ($60, Region 2 -> R*5+W=$0F)
    (5, 2, 0x06, 0x23, 7, 4, 7),  # 8: Dark Barba ($B0, Region 2 -> R*5+W=$0F)
)


def _make_rush_boss_room(
    name: str,
    *,
    lava_link: bool = False,
    final_boss: bool = False,
) -> RoomDef:
    shaft_ops = (
        op_drop_shaft(7),
        op_cf(9, 0x08),
        op_bricks_2h(9, 2, 1),
        op_bricks_2h(9, 4, 1),
        op_bricks_2h(9, 6, 1),
    )
    if lava_link:
        mid_ops = (
            op_column(12, 2, 9),
            op_lava_pit(14, 8),
            op_bricks_1h(22, 10, 5),
            op_bricks_1h(22, 11, 5),
            op_lava_pit(27, 6),
            op_column(35, 2, 9),
        )
    else:
        mid_ops = (
            op_column(12, 2, 9),
            op_window(16, 4),
            op_column(22, 2, 9),
            op_window(27, 4),
            op_column(33, 2, 9),
        )

    if final_boss:
        tail_ops = (
            op_window(38, 4),
            op_column(42, 2, 9),
            op_cf(46, 0x0F),
        )
        flags = FLAG_BOSS_ROOM
        conn = (0xFC, 0x04, 0xFC, 0xFC)
    else:
        tail_ops = (
            op_bricks_2h(37, 2, 1),
            op_bricks_2h(37, 4, 1),
            op_bricks_2h(37, 6, 1),
            op_pedestal_1h(37, 8, 1),
            op_pedestal_1h(37, 9, 1),
            op_pedestal_1h(37, 10, 1),
            op_pit(39, 2),
            op_cf(41, 0x0F),
        )
        flags = FLAG_BOSS_ROOM
        conn = (0xFC, CONN_DESCEND, 0xFC, 0xFC)

    return RoomDef(
        name=name,
        width_screens_minus_1=2,
        init_cf=0x0F,
        ground_type=0,
        no_ceiling=False,
        bg_pal=1,
        spr_pal=0,
        bg_map=0,
        flags=flags,
        conn=conn,
        ops=shaft_ops + mid_ops + tail_ops,
        enemies=(),
    )


BR_ARENA_TEMPLATES: tuple[tuple[str, int, RoomDef], ...] = (
    ('br_arena_w3', 3, _make_rush_boss_room('br_arena_w3')),
    ('br_arena_w4', 4, _make_rush_boss_room('br_arena_w4')),
    ('br_arena_lavalink', 4, _make_rush_boss_room('br_arena_lavalink', lava_link=True)),
    ('br_arena_w5', 5, _make_rush_boss_room('br_arena_w5')),
    ('br_arena_darkbarba', 5, _make_rush_boss_room('br_arena_darkbarba', final_boss=True)),
)


def _fmt_bytes(data: bytes | list[int] | tuple[int, ...]) -> str:
    return '    .byte ' + ', '.join(f'${b:02X}' for b in data)


def render_data_inc() -> str:
    validate_room_spawns(BR_LOBBY_ROOM, 3)
    for _name, tworld, trm in BR_ARENA_TEMPLATES:
        validate_room_spawns(trm, tworld, is_final_floor=(_name == 'br_arena_darkbarba'))
    for idx, pal in enumerate(BR_PALETTES):
        if len(pal) != 16:
            raise ValueError(f'BR_PALETTES[{idx}] length {len(pal)} != 16')
        if idx >= 1 and pal[0] != 0x0F:
            raise ValueError(f'BR_PALETTES[{idx}] must use $0F palace interior bg')

    lines: list[str] = [
        '; Auto-generated by tools/boss_rush_data.py. Do not edit by hand.',
        '.segment "BANK14"',
        '',
        f'BR_STAGE_COUNT = {len(BR_BOSSES)}',
        '',
        'BrPalTable:',
    ]
    for pal in BR_PALETTES:
        lines.append(_fmt_bytes(pal))

    lines.extend([
        '',
        'BrBossWorld:   ' + _fmt_bytes([b[0] for b in BR_BOSSES]).strip(),
        'BrBossRegion:  ' + _fmt_bytes([b[1] for b in BR_BOSSES]).strip(),
        'BrBossChr:     ' + _fmt_bytes([b[2] for b in BR_BOSSES]).strip(),
        'BrBossEnemy:   ' + _fmt_bytes([b[3] for b in BR_BOSSES]).strip(),
        'BrBossSouls:   ' + _fmt_bytes([b[4] for b in BR_BOSSES]).strip(),
        'BrBossTmplIdx: ' + _fmt_bytes([b[5] for b in BR_BOSSES]).strip(),
        'BrBossSpawnXY: ' + _fmt_bytes([((b[6] & 7) << 4) | 13 for b in BR_BOSSES]).strip(),
        '',
        'BrBossTmplLo:  .byte ' + ', '.join(f'<BrRoom_{t[0]}' for t in BR_ARENA_TEMPLATES),
        'BrBossTmplHi:  .byte ' + ', '.join(f'>BrRoom_{t[0]}' for t in BR_ARENA_TEMPLATES),
        '',
        f'BrRoom_{BR_LOBBY_ROOM.name}:',
        _fmt_bytes(BR_LOBBY_ROOM.encode_area(3)),
    ])
    for tname, tworld, trm in BR_ARENA_TEMPLATES:
        lines.append(f'BrRoom_{tname}:')
        lines.append(_fmt_bytes(trm.encode_area(tworld)))
    lines.append('')
    return '\n'.join(lines)


def write_all() -> None:
    DATA_INC_PATH.write_text(render_data_inc(), encoding='utf-8')


def check_all() -> list[str]:
    try:
        expected = render_data_inc()
    except ValueError as exc:
        return [str(exc)]
    if not DATA_INC_PATH.exists() or DATA_INC_PATH.read_text(encoding='utf-8') != expected:
        return ['src/boss_rush_data.inc is out of date; run `python tools/boss_rush_data.py --write`']
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description='Generate/verify Boss Rush BANK14 data.')
    parser.add_argument('--write', action='store_true', help='Write src/boss_rush_data.inc')
    parser.add_argument('--check', action='store_true', help='Verify src/boss_rush_data.inc is up to date')
    args = parser.parse_args()
    if args.write:
        write_all()
        print('Updated src/boss_rush_data.inc')
        return 0
    errors = check_all()
    if errors:
        for err in errors:
            print(f'ERROR: {err}')
        return 1
    print('Boss Rush data OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
