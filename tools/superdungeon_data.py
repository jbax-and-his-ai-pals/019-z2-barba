"""Declarative Superdungeon floor/room/enemy compiler.

Generates `src/superdungeon_data.inc` (`.segment "BANK13"`) from Python
floor/room definitions, with `--write` and `--check` modes.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_INC_PATH = ROOT / 'src' / 'superdungeon_data.inc'

# Bank 4 Type A enemy IDs (World 3)
ENEMY_BOT = 0x04
ENEMY_SLOW_BUBBLE = 0x06
ENEMY_FAST_BUBBLE = 0x0E
ENEMY_ORANGE_IRONKNUCKLE = 0x18
ENEMY_RED_IRONKNUCKLE = 0x19
ENEMY_BLUE_IRONKNUCKLE = 0x1A
ENEMY_MAGO = 0x1D
ENEMY_GUMA = 0x1E
ENEMY_RED_STALFOS = 0x1F
ENEMY_BLUE_STALFOS = 0x23

# Bank 4 Type B enemy IDs (World 4)
ENEMY_MOA_W4 = 0x07
ENEMY_WIZZROBE = 0x1D
ENEMY_DOOMKNOCKER = 0x1E

# Bank 5 Great Palace enemy IDs (World 5)
ENEMY_MOA_W5 = 0x06
ENEMY_GP_SLOW_BUBBLE = 0x14
ENEMY_GP_FAST_BUBBLE = 0x15
ENEMY_RA = 0x16
ENEMY_BIG_BUBBLE = 0x17
ENEMY_RED_FOKKA = 0x19
ENEMY_BLUE_FOKKA = 0x1A
ENEMY_FOKKERU = 0x1D
ENEMY_GIANT_BOT = 0x1E

# Connectivity sentinels
CONN_DESCEND = 0xF8
CONN_ASCEND = 0xF9

# Room flags
FLAG_OUTDOOR_CLOUDS = 0x01
FLAG_ELEV_DOWN = 0x04
FLAG_ELEV_UP = 0x08
FLAG_UNLIT = 0x10
FLAG_ARENA = 0x20
FLAG_BOSS_ROOM = 0x40

# Verified Y indices ($D5FB = [$30,$50,$60,$70,$80,$90,$A0,$B0])
Y_CEIL = 1   # $50
Y_MID = 3    # $70
Y_LOW = 5    # $90
Y_FLOOR = 7  # $B0

# Aerial enemy IDs per world (immune to floor/pit/lava requirement, still cannot spawn inside '#')
_AERIAL_ENEMIES: dict[int, set[int]] = {
    3: {ENEMY_SLOW_BUBBLE, ENEMY_FAST_BUBBLE},
    4: {ENEMY_SLOW_BUBBLE, ENEMY_FAST_BUBBLE, ENEMY_MOA_W4},
    5: {ENEMY_MOA_W5, ENEMY_GP_SLOW_BUBBLE, ENEMY_GP_FAST_BUBBLE, ENEMY_RA, ENEMY_BIG_BUBBLE},
}


@dataclass(frozen=True)
class EnemySpawn:
    page: int
    x: int
    y_idx: int
    enemy_id: int

    def encode(self) -> tuple[int, int]:
        if not 0 <= self.page <= 3:
            raise ValueError(f'Invalid enemy page {self.page}')
        if not 0 <= self.x <= 15:
            raise ValueError(f'Invalid enemy x {self.x}')
        if not 0 <= self.y_idx <= 7:
            raise ValueError(f'Invalid enemy y_idx {self.y_idx}')
        if not 0 <= self.enemy_id <= 0x3F:
            raise ValueError(f'Invalid enemy_id 0x{self.enemy_id:02X}')
        b1 = ((self.y_idx & 7) << 4) | (self.x & 0x0F)
        b2 = ((self.page & 3) << 6) | (self.enemy_id & 0x3F)
        return (b1, b2)


@dataclass(frozen=True)
class RoomOp:
    kind: str
    x: int
    y: int = 0
    size: int = 1
    cf: int = 0
    no_ceiling: bool = False


def op_cf(x: int, cf: int, *, no_ceiling: bool = False) -> RoomOp:
    return RoomOp(kind='cf', x=x, y=0xD, cf=cf & 0x0F, no_ceiling=no_ceiling)


def op_bricks_1h(x: int, y: int, w: int) -> RoomOp:
    assert 1 <= w <= 16
    return RoomOp(kind='bricks_1h', x=x, y=y, size=w)


def op_breakable_1h(x: int, y: int, w: int) -> RoomOp:
    assert 1 <= w <= 16
    return RoomOp(kind='breakable_1h', x=x, y=y, size=w)


def op_pedestal_1h(x: int, y: int, w: int) -> RoomOp:
    assert 1 <= w <= 16
    return RoomOp(kind='pedestal_1h', x=x, y=y, size=w)


def op_crumbly_bridge_1h(x: int, y: int, w: int) -> RoomOp:
    assert 1 <= w <= 16
    return RoomOp(kind='crumbly_bridge_1h', x=x, y=y, size=w)


def op_bridge_2h(x: int, y: int, w: int) -> RoomOp:
    assert 1 <= w <= 16
    return RoomOp(kind='bridge_2h', x=x, y=y, size=w)


def op_bricks_2h(x: int, y: int, w: int) -> RoomOp:
    assert 1 <= w <= 16
    return RoomOp(kind='bricks_2h', x=x, y=y, size=w)


def op_curtains_2h(x: int, y: int, w: int) -> RoomOp:
    assert 1 <= w <= 16
    return RoomOp(kind='curtains_2h', x=x, y=y, size=w)


def op_column(x: int, y: int, h: int) -> RoomOp:
    assert 1 <= h <= 16
    return RoomOp(kind='column', x=x, y=y, size=h)


def op_window(x: int, y: int) -> RoomOp:
    return RoomOp(kind='window', x=x, y=y)


def op_ironknuckle_statue(x: int, y: int) -> RoomOp:
    return RoomOp(kind='statue', x=x, y=y)


def op_cloud_long(x: int, y: int) -> RoomOp:
    return RoomOp(kind='cloud_long', x=x, y=y)


def op_cloud_short(x: int, y: int) -> RoomOp:
    return RoomOp(kind='cloud_short', x=x, y=y)


def op_lava_pit(x: int, w: int) -> RoomOp:
    assert 1 <= w <= 16
    return RoomOp(kind='lava_pit', x=x, y=0xF, size=w)


def op_pit(x: int, w: int) -> RoomOp:
    assert 1 <= w <= 16
    return RoomOp(kind='pit', x=x, y=0x8, size=w)


def op_elevator(x: int) -> RoomOp:
    return RoomOp(kind='elevator', x=x, y=0xF)


def op_elev_shaft_down(x: int) -> RoomOp:
    return RoomOp(kind='elev_down', x=x, y=0x8, size=2)


def op_elev_shaft_up(x: int) -> RoomOp:
    return RoomOp(kind='elev_up', x=x, y=0x0, size=2)


def op_drop_shaft(x: int) -> RoomOp:
    return RoomOp(kind='drop_shaft', x=x, y=0x0, size=2)


def _encode_op_pairs(op: RoomOp, world: int) -> list[tuple[int, int, int, int | None]]:
    """Return list of (x, y, obj, cf_update) tuples for the given world (3, 4, or 5)."""
    w1 = op.size - 1
    if op.kind == 'cf':
        val = ((1 if op.no_ceiling else 0) << 7) | (op.cf & 0x0F)
        return [(op.x, 0xD, val, val)]
    if op.kind == 'bricks_1h':
        return [(op.x, op.y, 0x20 | w1, None)]
    if op.kind == 'breakable_1h':
        return [(op.x, op.y, 0x30 | w1, None)]
    if op.kind == 'pedestal_1h':
        return [(op.x, op.y, 0x40 | w1, None)]
    if op.kind == 'window':
        return [(op.x, op.y, 0x00, None)]
    if op.kind == 'cloud_long':
        return [(op.x, op.y, 0x07, None)]
    if op.kind == 'cloud_short':
        return [(op.x, op.y, 0x08, None)]
    if op.kind == 'lava_pit':
        return [(op.x, 0xF, 0x10 | w1, None)]
    if op.kind == 'elevator':
        return [(op.x, 0xF, 0x50, None)]

    if world == 5:
        if op.kind == 'crumbly_bridge_1h':
            return [(op.x, op.y, 0x70 | w1, None)]
        if op.kind == 'bridge_2h':
            return [(op.x, op.y, 0x80 | w1, None)]
        if op.kind == 'bricks_2h':
            return [(op.x, op.y, 0x90 | w1, None)]
        if op.kind == 'curtains_2h':
            return [(op.x, op.y, 0xA0 | w1, None)]
        if op.kind == 'column':
            return [(op.x, op.y, 0xF0 | w1, None)]
        if op.kind == 'statue':
            return [(op.x, op.y, 0x0A, None)]
        if op.kind == 'pit':
            return [(op.x + i, 0x8, 0x06, None) for i in range(op.size)]
        if op.kind == 'elev_down':
            return [(op.x, 0xF, 0x50, None), (op.x, 0x8, 0x06, None), (op.x + 1, 0x8, 0x06, None)]
        if op.kind == 'elev_up':
            return [
                (op.x, 0x0, 0x06, None),
                (op.x, 0xF, 0x50, None),
                (op.x, 0xB, 0x90, None),
                (op.x + 1, 0x0, 0x06, None),
                (op.x + 1, 0xB, 0x90, None),
            ]
        if op.kind == 'drop_shaft':
            return [
                (op.x, 0x0, 0x06, None),
                (op.x, 0xB, 0x90, None),
                (op.x + 1, 0x0, 0x06, None),
                (op.x + 1, 0xB, 0x90, None),
            ]
    else:
        if op.kind == 'crumbly_bridge_1h':
            return [(op.x, op.y, 0x50 | w1, None)]
        if op.kind == 'bridge_2h':
            return [(op.x, op.y, 0x60 | w1, None)]
        if op.kind == 'bricks_2h':
            return [(op.x, op.y, 0x70 | w1, None)]
        if op.kind == 'curtains_2h':
            return [(op.x, op.y, 0x80 | w1, None)]
        if op.kind == 'column':
            return [(op.x, op.y, 0xC0 | w1, None)]
        if op.kind == 'statue':
            return [(op.x, op.y, 0x09, None)]
        if op.kind == 'pit':
            return [(op.x, 0x8, 0xF0 | w1, None)]
        if op.kind == 'elev_down':
            return [(op.x, 0x8, 0xF1, None), (op.x, 0xF, 0x50, None)]
        if op.kind == 'elev_up':
            return [(op.x, 0x0, 0xF1, None), (op.x, 0xF, 0x50, None), (op.x, 0xB, 0x71, None)]
        if op.kind == 'drop_shaft':
            return [(op.x, 0x0, 0xF1, None), (op.x, 0xB, 0x71, None)]

    raise ValueError(f'Unsupported RoomOp kind={op.kind!r} for world={world}')


# Vanilla ceiling/floor masks ($C735): rows 0..12 solid per cf (0..15).
_CF_SOLID_ROWS: dict[int, tuple[int, ...]] = {
    0x00: (0, 11, 12),
    0x01: (0, 10, 11, 12),
    0x02: (0, 9, 10, 11, 12),
    0x03: (0, 8, 9, 10, 11, 12),
    0x04: (0, 7, 8, 9, 10, 11, 12),
    0x05: (0, 6, 7, 8, 9, 10, 11, 12),
    0x06: (0, 5, 6, 7, 8, 9, 10, 11, 12),
    0x07: (0, 4, 5, 6, 7, 8, 9, 10, 11, 12),
    0x08: (0, 1, 11, 12),
    0x09: (0, 1, 2, 11, 12),
    0x0A: (0, 1, 2, 3, 11, 12),
    0x0B: (0, 1, 2, 3, 4, 11, 12),
    0x0C: (0, 1, 2, 3, 4, 5, 11, 12),
    0x0D: (0, 1, 2, 3, 4, 5, 6, 11, 12),
    0x0E: (0, 1, 2, 3, 4, 5, 6, 7, 11, 12),
    0x0F: tuple(range(13)),
}


def build_room_grid(room: 'RoomDef', world: int) -> list[list[str]]:
    """Simulate the 13xN tile grid for spawn/elevator validation."""
    width = (room.width_screens_minus_1 + 1) * 16
    grid = [['.' for _ in range(width)] for _ in range(13)]

    def apply_cf(start_col: int, cf: int, no_ceiling: bool) -> None:
        rows = _CF_SOLID_ROWS.get(cf, (0, 1, 11, 12))
        for c in range(start_col, width):
            for r in range(13):
                grid[r][c] = '.'
            for r in rows:
                if no_ceiling and r < 4 and cf != 0x0F:
                    continue
                grid[r][c] = '#'

    apply_cf(0, room.init_cf, room.no_ceiling)

    for op in room.ops:
        if op.kind == 'cf':
            apply_cf(op.x, op.cf, op.no_ceiling)
        elif op.kind in ('bricks_1h', 'breakable_1h', 'pedestal_1h', 'crumbly_bridge_1h'):
            if 0 <= op.y < 13:
                for c in range(op.x, min(width, op.x + op.size)):
                    grid[op.y][c] = '#'
        elif op.kind in ('bridge_2h', 'bricks_2h'):
            for r in (op.y, op.y + 1):
                if 0 <= r < 13:
                    for c in range(op.x, min(width, op.x + op.size)):
                        grid[r][c] = '#'
        elif op.kind in ('pit', 'elev_down'):
            for r in range(op.y, 13):
                for c in range(op.x, min(width, op.x + op.size)):
                    grid[r][c] = 'P'
        elif op.kind in ('elev_up', 'drop_shaft'):
            for r in range(0, 11):
                for c in range(op.x, min(width, op.x + op.size)):
                    grid[r][c] = '.'
            for r in (11, 12):
                for c in range(op.x, min(width, op.x + op.size)):
                    grid[r][c] = '#'
        elif op.kind == 'lava_pit':
            start_r = 10 if world == 5 else 11
            for r in range(start_r, 13):
                for c in range(op.x, min(width, op.x + op.size)):
                    grid[r][c] = 'L'
    return grid


def validate_room_spawns(room: 'RoomDef', world: int, *, is_final_floor: bool = False) -> None:
    """Reject enemies inside solid blocks/pits/lava/elevators, and validate elevator shafts."""
    width = (room.width_screens_minus_1 + 1) * 16
    grid = build_room_grid(room, world)
    aerial = _AERIAL_ENEMIES.get(world, set())

    has_elev_up = any(op.kind in ('elev_up', 'drop_shaft') for op in room.ops)
    if not has_elev_up:
        for c in range(3):
            if grid[11][c] != '#':
                raise ValueError(f'{room.name}: entry col {c} lacks solid floor at row 11')
            for r in (8, 9, 10):
                if grid[r][c] != '.':
                    raise ValueError(f'{room.name}: entry col {c} row {r} blocked ({grid[r][c]})')

    # Elevator & drop shaft validation
    elev_guard_cols: set[int] = set()
    for op in room.ops:
        if op.kind in ('elevator', 'elev_down', 'elev_up', 'drop_shaft'):
            ex = op.x
            if ex % 16 != 7:
                raise ValueError(f'{room.name}: shaft at x={ex} must have x % 16 == 7')
            if ex < 3 or ex + 1 >= width:
                raise ValueError(f'{room.name}: shaft at x={ex} out of bounds')
            elev_guard_cols.update((ex - 1, ex, ex + 1, ex + 2))
            if op.kind in ('elevator', 'elev_down'):
                for c in (ex, ex + 1):
                    if grid[11][c] != 'P' or grid[12][c] != 'P':
                        raise ValueError(f'{room.name}: down elevator at x={ex} lacks pit at col {c}')
                    if grid[0][c] != '#' or grid[1][c] != '#':
                        raise ValueError(f'{room.name}: down elevator at x={ex} lacks solid ceiling at col {c}')
                if grid[11][ex - 1] != '#' or any(grid[r][ex - 1] != '.' for r in (8, 9, 10)):
                    raise ValueError(f'{room.name}: down elevator at x={ex} lacks clear landing at col {ex - 1}')
                if not (room.flags & FLAG_ELEV_DOWN):
                    raise ValueError(f'{room.name}: down elevator room must set FLAG_ELEV_DOWN')
                if not is_final_floor and room.conn[1] != CONN_DESCEND:
                    raise ValueError(f'{room.name}: down elevator room must have conn[1] == 0x{CONN_DESCEND:02X}')
            else:  # elev_up / drop_shaft
                for c in (ex, ex + 1):
                    if any(grid[r][c] != '.' for r in range(11)):
                        raise ValueError(f'{room.name}: entry shaft at x={ex} blocked at col {c}')
                    if grid[11][c] != '#':
                        raise ValueError(f'{room.name}: entry shaft at x={ex} lacks solid floor at col {c}')
                if grid[11][ex + 2] != '#' or any(grid[r][ex + 2] != '.' for r in (8, 9, 10)):
                    raise ValueError(f'{room.name}: entry shaft at x={ex} lacks clear landing at col {ex + 2}')
                if op.kind == 'elev_up':
                    if not (room.flags & FLAG_ELEV_UP):
                        raise ValueError(f'{room.name}: up elevator room must set FLAG_ELEV_UP')
                    if room.conn[2] != CONN_ASCEND:
                        raise ValueError(f'{room.name}: up elevator room must have conn[2] == 0x{CONN_ASCEND:02X}')

    # Enemy spawn validation
    for idx, e in enumerate(room.enemies):
        col = e.page * 16 + e.x
        if not 0 <= col < width:
            raise ValueError(f'{room.name}: enemy #{idx} col {col} out of room width {width}')
        if col in elev_guard_cols:
            raise ValueError(f'{room.name}: enemy #{idx} at col {col} overlaps elevator shaft/landing')
        if e.enemy_id in aerial:
            if has_elev_up and e.page == 0:
                raise ValueError(f'{room.name}: aerial enemy #{idx} (0x{e.enemy_id:02X}) on page 0 of elev_up room')
            row_map = {Y_CEIL: 3, Y_MID: 5, Y_FLOOR: 10}
            r = row_map.get(e.y_idx, 5)
            if grid[r][col] == '#':
                raise ValueError(f'{room.name}: aerial enemy #{idx} (0x{e.enemy_id:02X}) inside solid at col={col}, row={r}')
        else:
            if grid[11][col] != '#':
                raise ValueError(
                    f'{room.name}: grounded enemy #{idx} (0x{e.enemy_id:02X}) at col={col} lacks floor at row 11 (found {grid[11][col]!r})'
                )
            for r in (9, 10):
                if grid[r][col] != '.':
                    raise ValueError(
                        f'{room.name}: grounded enemy #{idx} (0x{e.enemy_id:02X}) at col={col} blocked at row {r} (found {grid[r][col]!r})'
                    )


def validate_floor(floor: 'FloorDef', *, is_final_floor: bool = False) -> None:
    for rm in floor.rooms:
        validate_room_spawns(rm, floor.world, is_final_floor=is_final_floor)


@dataclass(frozen=True)
class RoomDef:
    name: str
    width_screens_minus_1: int
    init_cf: int
    ground_type: int
    no_ceiling: bool
    bg_pal: int
    spr_pal: int
    bg_map: int
    flags: int
    conn: tuple[int, int, int, int]  # (left, down, up, right)
    ops: tuple[RoomOp, ...]
    enemies: tuple[EnemySpawn, ...]

    def encode_area(self, world: int = 3) -> bytes:
        cur_x = 0
        cur_cf = ((1 if self.no_ceiling else 0) << 7) | (self.init_cf & 0x0F)
        body: list[int] = []
        width_cols = (self.width_screens_minus_1 + 1) * 16
        for op in self.ops:
            for ox, oy, obj, cf_upd in _encode_op_pairs(op, world):
                if ox < cur_x:
                    raise ValueError(f'{self.name}: op x={ox} < cursor {cur_x}')
                if ox >= width_cols:
                    raise ValueError(f'{self.name}: op x={ox} exceeds room width')
                while ox - cur_x > 15:
                    body.extend((0xDF, cur_cf))
                    cur_x += 15
                dx = ox - cur_x
                cur_x = ox
                body.append(((oy & 0x0F) << 4) | (dx & 0x0F))
                body.append(obj & 0xFF)
                if cf_upd is not None:
                    cur_cf = cf_upd
        total_len = 4 + len(body)
        if total_len > 255:
            raise ValueError(f'{self.name}: area data length {total_len} > 255')
        hdr = [
            total_len,
            (self.width_screens_minus_1 & 3) << 5,
            ((1 if self.no_ceiling else 0) << 7) | ((self.ground_type & 7) << 4) | (self.init_cf & 0x0F),
            ((self.spr_pal & 3) << 6) | ((self.bg_pal & 7) << 3) | (self.bg_map & 7),
        ]
        return bytes(hdr + body)

    def encode_enemies(self) -> bytes:
        out = [1 + 2 * len(self.enemies)]
        for e in self.enemies:
            out.extend(e.encode())
        return bytes(out)


@dataclass(frozen=True)
class FloorDef:
    name: str
    world: int
    chr_bank: int
    palette: tuple[int, ...]
    rooms: tuple[RoomDef, ...]

    def __post_init__(self) -> None:
        if len(self.palette) != 16:
            raise ValueError(f'{self.name}: palette must be 16 bytes')
        if not self.rooms:
            raise ValueError(f'{self.name}: must have at least 1 room')

    def elev_down_loc(self) -> tuple[int, int]:
        for r_idx, rm in enumerate(self.rooms):
            for op in rm.ops:
                if op.kind in ('elev_down', 'elevator'):
                    return (r_idx, op.x // 16)
        return (0, 0)

    def elev_up_page(self) -> int:
        for op in self.rooms[0].ops:
            if op.kind == 'elev_up':
                return op.x // 16
        return 0


# Floor 0: Stock Palace Exterior Entrance (World 3, CHR $04, Blue Sky + Clouds + Down Elevator)
FLOOR_0 = FloorDef(
    name='floor0',
    world=3,
    chr_bank=0x04,
    palette=(
        0x22, 0x30, 0x12, 0x16,  # HUD on classic sky blue $22
        0x22, 0x0F, 0x04, 0x24,  # Palace stone against sky
        0x22, 0x27, 0x17, 0x0F,  # Sandstone & gold trim
        0x22, 0x30, 0x10, 0x00,  # Crisp white clouds
    ),
    rooms=(
        RoomDef(
            name='f0_entrance',
            width_screens_minus_1=1,
            init_cf=0x00,
            ground_type=1,
            no_ceiling=True,
            bg_pal=0,
            spr_pal=0,
            bg_map=0,
            flags=FLAG_OUTDOOR_CLOUDS | FLAG_ELEV_DOWN,
            conn=(0xFC, CONN_DESCEND, 0x00, 0xFC),  # L=exit to OW, D=FL-1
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
                op_elev_shaft_down(23),
                op_cf(25, 0x0F),
            ),
            enemies=(),
        ),
    ),
)

# FL-1: World 3, CHR $04 (P1), Obsidian-Amethyst & Gold
FLOOR_1 = FloorDef(
    name='floor1',
    world=3,
    chr_bank=0x04,
    palette=(
        0x0F, 0x30, 0x12, 0x16,  # HUD
        0x0F, 0x04, 0x14, 0x34,  # Obsidian-amethyst masonry (dark/mid/lavender highlight)
        0x0F, 0x04, 0x16, 0x30,  # Crimson-violet + fiery red/white trim
        0x0F, 0x38, 0x27, 0x07,  # Burnished gold columns, statues, windows
    ),
    rooms=(
        RoomDef(
            name='f1_room0',
            width_screens_minus_1=1,
            init_cf=0x0F,
            ground_type=0,
            no_ceiling=False,
            bg_pal=1,
            spr_pal=0,
            bg_map=0,
            flags=FLAG_ELEV_UP,
            conn=(0xFC, 0x04, CONN_ASCEND, 0x04),  # U=Entrance, R=Room 1
            ops=(
                op_elev_shaft_up(7),
                op_cf(9, 0x08),
                op_bricks_2h(9, 2, 1),
                op_bricks_2h(9, 4, 1),
                op_bricks_2h(9, 6, 1),
                op_curtains_2h(11, 2, 6),
                op_column(12, 2, 9),
                op_pedestal_1h(15, 10, 2),
                op_ironknuckle_statue(15, 8),
                op_column(18, 2, 9),
                op_curtains_2h(20, 2, 6),
                op_column(25, 2, 9),
                op_cf(28, 0x0D),
            ),
            enemies=(
                EnemySpawn(page=0, x=0x0D, y_idx=Y_FLOOR, enemy_id=ENEMY_BOT),
                EnemySpawn(page=1, x=0x04, y_idx=Y_CEIL, enemy_id=ENEMY_RED_STALFOS),
                EnemySpawn(page=1, x=0x0B, y_idx=Y_MID, enemy_id=ENEMY_SLOW_BUBBLE),
            ),
        ),
        RoomDef(
            name='f1_room1',
            width_screens_minus_1=1,
            init_cf=0x0D,
            ground_type=0,
            no_ceiling=False,
            bg_pal=1,
            spr_pal=0,
            bg_map=0,
            flags=FLAG_ELEV_DOWN,
            conn=(0x01, CONN_DESCEND, 0x00, 0xFC),  # L=Room 0, D=FL-2
            ops=(
                op_cf(3, 0x08),
                op_column(5, 2, 9),
                op_window(8, 4),
                op_bricks_1h(10, 7, 5),
                op_lava_pit(11, 2),
                op_column(17, 2, 9),
                op_window(20, 4),
                op_elev_shaft_down(23),
                op_cf(25, 0x0F),
            ),
            enemies=(
                EnemySpawn(page=0, x=0x08, y_idx=Y_FLOOR, enemy_id=ENEMY_ORANGE_IRONKNUCKLE),
                EnemySpawn(page=1, x=0x00, y_idx=Y_CEIL, enemy_id=ENEMY_RED_STALFOS),
                EnemySpawn(page=1, x=0x04, y_idx=Y_FLOOR, enemy_id=ENEMY_RED_IRONKNUCKLE),
            ),
        ),
    ),
)

# FL-2: World 3, CHR $0B (P5), Crimson Bloodstone & Marble-Ivory
FLOOR_2 = FloorDef(
    name='floor2',
    world=3,
    chr_bank=0x0B,
    palette=(
        0x0F, 0x30, 0x12, 0x16,  # HUD
        0x0F, 0x06, 0x16, 0x26,  # Bloodstone crimson -> coral highlight
        0x0F, 0x06, 0x27, 0x30,  # Ember & bone trim
        0x0F, 0x30, 0x10, 0x00,  # Marble-ivory columns & pedestals
    ),
    rooms=(
        RoomDef(
            name='f2_room0',
            width_screens_minus_1=1,
            init_cf=0x0F,
            ground_type=0,
            no_ceiling=False,
            bg_pal=1,
            spr_pal=0,
            bg_map=0,
            flags=FLAG_ELEV_UP,
            conn=(0xFC, 0x04, CONN_ASCEND, 0x04),
            ops=(
                op_elev_shaft_up(7),
                op_cf(9, 0x08),
                op_bricks_2h(9, 2, 1),
                op_bricks_2h(9, 4, 1),
                op_bricks_2h(9, 6, 1),
                op_crumbly_bridge_1h(11, 10, 3),
                op_lava_pit(11, 3),
                op_bricks_1h(15, 7, 3),
                op_column(18, 2, 9),
                op_crumbly_bridge_1h(19, 10, 3),
                op_lava_pit(19, 3),
                op_window(24, 4),
                op_cf(28, 0x0D),
            ),
            enemies=(
                EnemySpawn(page=1, x=0x00, y_idx=Y_FLOOR, enemy_id=ENEMY_MAGO),
                EnemySpawn(page=1, x=0x04, y_idx=Y_MID, enemy_id=ENEMY_FAST_BUBBLE),
                EnemySpawn(page=1, x=0x09, y_idx=Y_CEIL, enemy_id=ENEMY_BLUE_STALFOS),
            ),
        ),
        RoomDef(
            name='f2_room1',
            width_screens_minus_1=1,
            init_cf=0x0D,
            ground_type=0,
            no_ceiling=False,
            bg_pal=1,
            spr_pal=0,
            bg_map=0,
            flags=FLAG_ELEV_DOWN,
            conn=(0x01, CONN_DESCEND, 0x00, 0xFC),
            ops=(
                op_cf(3, 0x08),
                op_bricks_1h(5, 8, 5),
                op_ironknuckle_statue(7, 6),
                op_breakable_1h(13, 8, 1),
                op_breakable_1h(13, 9, 1),
                op_breakable_1h(13, 10, 1),
                op_column(16, 2, 9),
                op_window(19, 4),
                op_elev_shaft_down(23),
                op_cf(25, 0x0F),
            ),
            enemies=(
                EnemySpawn(page=0, x=0x09, y_idx=Y_FLOOR, enemy_id=ENEMY_GUMA),
                EnemySpawn(page=1, x=0x01, y_idx=Y_FLOOR, enemy_id=ENEMY_RED_IRONKNUCKLE),
                EnemySpawn(page=1, x=0x04, y_idx=Y_FLOOR, enemy_id=ENEMY_MAGO),
            ),
        ),
    ),
)

# FL-3: World 4 Type B, CHR $0A (P4), Seafoam Teal & Aged Bronze
FLOOR_3 = FloorDef(
    name='floor3',
    world=4,
    chr_bank=0x0A,
    palette=(
        0x0F, 0x30, 0x12, 0x16,  # HUD
        0x0F, 0x0C, 0x1C, 0x2C,  # Deep teal -> bright cyan-teal stone
        0x0F, 0x07, 0x16, 0x30,  # Crimson lava/windows & white trim
        0x0F, 0x37, 0x27, 0x07,  # Aged bronze pedestals & curtains
    ),
    rooms=(
        RoomDef(
            name='f3_room0',
            width_screens_minus_1=1,
            init_cf=0x0F,
            ground_type=0,
            no_ceiling=False,
            bg_pal=1,
            spr_pal=0,
            bg_map=0,
            flags=FLAG_ELEV_UP,
            conn=(0xFC, 0x04, CONN_ASCEND, 0x04),
            ops=(
                op_elev_shaft_up(7),
                op_cf(9, 0x08),
                op_bricks_2h(9, 2, 1),
                op_bricks_2h(9, 4, 1),
                op_bricks_2h(9, 6, 1),
                op_bricks_2h(10, 7, 4),
                op_window(12, 4),
                op_cf(14, 0x0D),
                op_lava_pit(15, 3),
                op_cf(18, 0x08),
                op_column(20, 2, 9),
                op_window(23, 4),
                op_cf(28, 0x0D),
            ),
            enemies=(
                EnemySpawn(page=1, x=0x03, y_idx=Y_MID, enemy_id=ENEMY_MOA_W4),
                EnemySpawn(page=1, x=0x04, y_idx=Y_FLOOR, enemy_id=ENEMY_WIZZROBE),
                EnemySpawn(page=1, x=0x09, y_idx=Y_FLOOR, enemy_id=ENEMY_RED_IRONKNUCKLE),
            ),
        ),
        RoomDef(
            name='f3_room1',
            width_screens_minus_1=1,
            init_cf=0x0D,
            ground_type=0,
            no_ceiling=False,
            bg_pal=1,
            spr_pal=0,
            bg_map=0,
            flags=FLAG_ELEV_DOWN,
            conn=(0x01, CONN_DESCEND, 0x00, 0xFC),
            ops=(
                op_cf(3, 0x08),
                op_column(5, 2, 9),
                op_bridge_2h(8, 6, 7),
                op_column(16, 2, 9),
                op_window(19, 4),
                op_elev_shaft_down(23),
                op_cf(25, 0x0F),
            ),
            enemies=(
                EnemySpawn(page=0, x=0x0A, y_idx=Y_FLOOR, enemy_id=ENEMY_DOOMKNOCKER),
                EnemySpawn(page=1, x=0x01, y_idx=Y_FLOOR, enemy_id=ENEMY_WIZZROBE),
                EnemySpawn(page=1, x=0x04, y_idx=Y_FLOOR, enemy_id=ENEMY_BLUE_IRONKNUCKLE),
            ),
        ),
    ),
)

# FL-4: World 5 Great Palace, CHR $06 (GP), Royal Sapphire & Gold
FLOOR_4 = FloorDef(
    name='floor4',
    world=5,
    chr_bank=0x06,
    palette=(
        0x0F, 0x30, 0x12, 0x16,  # HUD
        0x0F, 0x02, 0x22, 0x31,  # Sapphire -> bright cobalt -> ice-blue bevel
        0x0F, 0x02, 0x16, 0x30,  # Crimson barriers/lava & white trim
        0x0F, 0x38, 0x28, 0x07,  # Gold Fokka statues & pedestals
    ),
    rooms=(
        RoomDef(
            name='f4_room0',
            width_screens_minus_1=1,
            init_cf=0x0F,
            ground_type=0,
            no_ceiling=False,
            bg_pal=1,
            spr_pal=0,
            bg_map=0,
            flags=FLAG_ELEV_UP,
            conn=(0xFC, 0x04, CONN_ASCEND, 0x04),
            ops=(
                op_elev_shaft_up(7),
                op_cf(9, 0x08),
                op_bricks_2h(9, 2, 1),
                op_bricks_2h(9, 4, 1),
                op_bricks_2h(9, 6, 1),
                op_ironknuckle_statue(10, 9),
                op_crumbly_bridge_1h(12, 9, 5),
                op_lava_pit(13, 3),
                op_column(18, 2, 9),
                op_ironknuckle_statue(21, 9),
                op_column(25, 2, 9),
                op_cf(28, 0x0D),
            ),
            enemies=(
                EnemySpawn(page=0, x=0x0B, y_idx=Y_FLOOR, enemy_id=ENEMY_GIANT_BOT),
                EnemySpawn(page=1, x=0x03, y_idx=Y_MID, enemy_id=ENEMY_GP_FAST_BUBBLE),
                EnemySpawn(page=1, x=0x09, y_idx=Y_FLOOR, enemy_id=ENEMY_RED_FOKKA),
            ),
        ),
        RoomDef(
            name='f4_room1',
            width_screens_minus_1=1,
            init_cf=0x0D,
            ground_type=0,
            no_ceiling=False,
            bg_pal=1,
            spr_pal=0,
            bg_map=0,
            flags=0x00,
            conn=(0x01, 0xFC, 0x00, 0xFC),  # Final room: sealed right wall, no elevator
            ops=(
                op_cf(3, 0x08),
                op_column(5, 2, 9),
                op_bricks_1h(7, 7, 5),
                op_window(9, 4),
                op_column(15, 2, 9),
                op_bricks_1h(18, 7, 5),
                op_ironknuckle_statue(20, 5),
                op_column(25, 2, 9),
                op_cf(30, 0x0F),
            ),
            enemies=(
                EnemySpawn(page=0, x=0x09, y_idx=Y_FLOOR, enemy_id=ENEMY_FOKKERU),
                EnemySpawn(page=1, x=0x04, y_idx=Y_FLOOR, enemy_id=ENEMY_BLUE_FOKKA),
                EnemySpawn(page=1, x=0x0A, y_idx=Y_FLOOR, enemy_id=ENEMY_GIANT_BOT),
            ),
        ),
    ),
)

FLOORS: tuple[FloorDef, ...] = (FLOOR_0, FLOOR_1, FLOOR_2, FLOOR_3, FLOOR_4)

# ---- Procedural Superdungeon Tables (compiled into BANK13) ----

# Palettes: 16 bytes each (BG0..3). Indexed by SdPalTable + idx*16.
# All procedural/sanctuary palettes (2..30) use $0F black palace-interior backgrounds.
# 0 = Entrance (exterior sky), 1 = Dark Unlit, 2 = Sanctuary,
# 3..30 = 28 curated procedural palace-interior palettes (mixed per floor by run seed).
SD_PAL_ENTRANCE = 0
SD_PAL_DARK = 1
SD_PAL_SANCTUARY = 2
SD_PROC_PAL_START = 3
SD_PROC_PAL_COUNT = 28
SD_PALETTES: tuple[tuple[int, ...], ...] = (
    FLOOR_0.palette,  # 0: Entrance (outdoor sky)
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x12, 0x01, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F),  # 1: Dark Unlit (vanilla cave blue & black)
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x07, 0x17, 0x27, 0x0F, 0x07, 0x28, 0x30, 0x0F, 0x38, 0x27, 0x07),  # 2: Sanctuary
    # 3..30: 28 high-contrast palace-interior palettes across all NES hues
    FLOOR_1.palette,  # 3: Obsidian-Amethyst & Gold
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x0A, 0x1A, 0x2A, 0x0F, 0x07, 0x16, 0x30, 0x0F, 0x37, 0x27, 0x07),  # 4: Emerald & Amber
    FLOOR_3.palette,  # 5: Seafoam Teal & Aged Bronze
    FLOOR_2.palette,  # 6: Crimson Bloodstone & Marble
    FLOOR_4.palette,  # 7: Royal Sapphire & Gold
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x03, 0x13, 0x33, 0x0F, 0x03, 0x15, 0x30, 0x0F, 0x34, 0x24, 0x04),  # 8: Amethyst & Rose
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x07, 0x17, 0x27, 0x0F, 0x06, 0x16, 0x30, 0x0F, 0x3C, 0x1C, 0x0C),  # 9: Copper-Bronze & Verdigris
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x01, 0x21, 0x31, 0x0F, 0x07, 0x27, 0x30, 0x0F, 0x30, 0x1C, 0x0C),  # 10: Abyssal Azure & Amber
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x04, 0x24, 0x34, 0x0F, 0x05, 0x16, 0x30, 0x0F, 0x38, 0x28, 0x08),  # 11: Plum-Violet & Pale Gold
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x05, 0x25, 0x35, 0x0F, 0x06, 0x27, 0x38, 0x0F, 0x30, 0x10, 0x00),  # 12: Garnet & Marble
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x06, 0x16, 0x27, 0x0F, 0x06, 0x28, 0x30, 0x0F, 0x37, 0x17, 0x07),  # 13: Volcanic Crimson & Flame
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x06, 0x26, 0x37, 0x0F, 0x07, 0x28, 0x30, 0x0F, 0x30, 0x10, 0x00),  # 14: Molten Scarlet & Silver
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x07, 0x27, 0x38, 0x0F, 0x06, 0x16, 0x30, 0x0F, 0x30, 0x10, 0x00),  # 15: Charred Bronze & Gold
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x00, 0x10, 0x30, 0x0F, 0x06, 0x16, 0x27, 0x0F, 0x37, 0x16, 0x06),  # 16: Obsidian-Slate & Hellfire
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x08, 0x28, 0x38, 0x0F, 0x06, 0x16, 0x30, 0x0F, 0x37, 0x26, 0x06),  # 17: Ashen Gold & Crimson
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x09, 0x19, 0x29, 0x0F, 0x06, 0x16, 0x27, 0x0F, 0x30, 0x10, 0x00),  # 18: Jade-Moss & Bone
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x09, 0x1A, 0x3A, 0x0F, 0x07, 0x26, 0x30, 0x0F, 0x38, 0x27, 0x07),  # 19: Forest-Pine & Brass
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x0B, 0x1B, 0x2B, 0x0F, 0x06, 0x16, 0x30, 0x0F, 0x37, 0x26, 0x06),  # 20: Lagoon-Turquoise & Coral
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x0B, 0x2B, 0x3B, 0x0F, 0x04, 0x15, 0x30, 0x0F, 0x34, 0x14, 0x04),  # 21: Mint-Beryl & Violet
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x01, 0x1C, 0x3C, 0x0F, 0x07, 0x27, 0x38, 0x0F, 0x38, 0x27, 0x07),  # 22: Midnight-Cyan & Gold
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x02, 0x12, 0x32, 0x0F, 0x05, 0x16, 0x30, 0x0F, 0x30, 0x12, 0x02),  # 23: Twilight-Indigo & Silver
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x02, 0x11, 0x21, 0x0F, 0x07, 0x16, 0x27, 0x0F, 0x37, 0x17, 0x07),  # 24: Cobalt & Terracotta
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x03, 0x23, 0x32, 0x0F, 0x06, 0x27, 0x30, 0x0F, 0x3C, 0x1C, 0x0C),  # 25: Royal-Iris & Teal
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x05, 0x15, 0x25, 0x0F, 0x07, 0x27, 0x38, 0x0F, 0x38, 0x28, 0x08),  # 26: Ruby-Wine & Gold
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x07, 0x16, 0x36, 0x0F, 0x06, 0x27, 0x30, 0x0F, 0x3C, 0x2C, 0x0C),  # 27: Rust-Iron & Cyan
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x08, 0x18, 0x28, 0x0F, 0x06, 0x16, 0x30, 0x0F, 0x30, 0x10, 0x00),  # 28: Olive-Sandstone & Crimson
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x00, 0x20, 0x31, 0x0F, 0x06, 0x16, 0x27, 0x0F, 0x32, 0x12, 0x02),  # 29: Moonstone-Silver & Indigo
    (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x00, 0x10, 0x20, 0x0F, 0x04, 0x14, 0x24, 0x0F, 0x34, 0x13, 0x03),  # 30: Basalt-Charcoal & Violet
)

# Enemy pools (8 bytes each; bit 7 = aerial enemy).
# Matched to each palace CHR bank so every enemy renders with valid native tiles.
SD_ENEMY_POOLS: dict[str, tuple[int, ...]] = {
    'W3Easy': (0x04, 0x04, 0x1F, 0x1F, 0x18, 0x86, 0x04, 0x19),  # FL 1..4 (CHR $04): Bots, Red Stalfos, Slow Bubble, Orange/Red IK
    'W3A':    (0x04, 0x1F, 0x23, 0x18, 0x19, 0x1A, 0x86, 0x8E),  # W3 CHR $04 (FL 5+)
    'W3B':    (0x04, 0x1F, 0x23, 0x18, 0x19, 0x1D, 0x1E, 0x8E),  # W3 CHR $05/$0B (includes Mago & Guma)
    'W4':     (0x1F, 0x23, 0x19, 0x1A, 0x1D, 0x1E, 0x87, 0x8E),  # W4 CHR $0A/$0C (includes Moa, Wizzrobe, Doomknocker)
    'W5':     (0x1E, 0x19, 0x1A, 0x1D, 0x86, 0x95, 0x96, 0x97),  # W5 CHR $06 (Giant Bot, Fokka, Fokkeru, Moa, GP Bubbles, Ra, Big Bubble)
}

# 7 Milestone Bosses: (world, region, chr_bank, enemy_id, souls_idx, req_spell_lo_or_FF, pal_idx, template_kind, y_idx)
# template_kind: 0=W3/W4 std, 1=LavaLink W4, 2=W5 std
# y_idx selects $D5FB[y_idx] (2=$60, 6=$A0, 7=$B0) matching vanilla boss heights.
SD_BOSSES: tuple[tuple[int, int, int, int, int, int, int, int, int], ...] = (
    (3, 0, 0x05, 0x20, 0, 0xFF, 3, 0, 6),   # 0: Horsehead (48px tall -> $A0)
    (3, 0, 0x05, 0x21, 1, 0xFF, 6, 0, 7),   # 1: Helmethead (32px tall -> $B0)
    (4, 0, 0x09, 0x20, 2, 0xFF, 5, 0, 7),   # 2: Rebonack ($B0; init sets $AC)
    (3, 2, 0x0B, 0x21, 4, 0xFF, 6, 0, 6),   # 3: Gooma (48px tall -> $A0)
    (4, 0, 0x0A, 0x22, 3, 0x81, 5, 0, 6),   # 4: Carock (requires Reflect $0781, else Gooma -> $A0)
    (4, 0, 0x0C, 0x21, 5, 0xFF, 6, 1, 7),   # 5: Lava Link ($B0 -> rises)
    (5, 0, 0x06, 0x22, 6, 0x82, 7, 2, 2),   # 6: Thunderbird (requires Thunder $0782, else Rebonack -> $60)
)


def _make_boss_room(name: str, world: int, *, lava_link: bool = False) -> RoomDef:
    shaft_ops = (
        op_elev_shaft_up(7),
        op_cf(9, 0x08),
        op_bricks_2h(9, 2, 1),
        op_bricks_2h(9, 4, 1),
        op_bricks_2h(9, 6, 1),
    )
    if lava_link:
        ops = shaft_ops + (
            op_column(12, 2, 9),
            op_lava_pit(14, 8),
            op_bricks_1h(22, 10, 5),
            op_bricks_1h(22, 11, 5),
            op_lava_pit(27, 6),
            op_column(35, 2, 9),
            op_bricks_1h(44, 8, 1),
            op_bricks_1h(44, 9, 1),
            op_bricks_1h(44, 10, 1),
            op_cf(46, 0x0D),
        )
    else:
        ops = shaft_ops + (
            op_column(12, 2, 9),
            op_window(16, 4),
            op_column(22, 2, 9),
            op_window(27, 4),
            op_column(33, 2, 9),
            op_bricks_1h(44, 8, 1),
            op_bricks_1h(44, 9, 1),
            op_bricks_1h(44, 10, 1),
            op_cf(46, 0x0D),
        )
    return RoomDef(
        name=name,
        width_screens_minus_1=2,
        init_cf=0x0F,
        ground_type=0,
        no_ceiling=False,
        bg_pal=1,
        spr_pal=0,
        bg_map=0,
        flags=FLAG_ELEV_UP | FLAG_BOSS_ROOM,
        conn=(0xFC, 0x04, CONN_ASCEND, 0x04),
        ops=ops,
        enemies=(),
    )


def _make_sanctuary_room(name: str, world: int) -> RoomDef:
    return RoomDef(
        name=name,
        width_screens_minus_1=1,
        init_cf=0x0D,
        ground_type=0,
        no_ceiling=False,
        bg_pal=1,
        spr_pal=0,
        bg_map=0,
        flags=FLAG_ELEV_DOWN,
        conn=(0x01, CONN_DESCEND, 0x00, 0xFC),
        ops=(
            op_cf(3, 0x08),
            op_column(5, 2, 9),
            op_curtains_2h(7, 2, 4),
            op_curtains_2h(15, 2, 5),
            op_column(21, 2, 9),
            op_elev_shaft_down(23),
            op_cf(25, 0x0F),
        ),
        enemies=(
            EnemySpawn(page=0, x=8, y_idx=Y_LOW, enemy_id=0x00),   # Fairy (reachable at chest height)
            EnemySpawn(page=0, x=12, y_idx=Y_FLOOR, enemy_id=0x01), # Red Jar
        ),
    )


SD_BOSS_TEMPLATES: tuple[tuple[str, int, RoomDef], ...] = (
    ('boss_w3', 3, _make_boss_room('boss_w3', 3)),
    ('boss_w4', 4, _make_boss_room('boss_w4', 4)),
    ('boss_lavalink', 4, _make_boss_room('boss_lavalink', 4, lava_link=True)),
    ('boss_w5', 5, _make_boss_room('boss_w5', 5)),
)

SD_SANCTUARY_TEMPLATES: tuple[tuple[str, int, RoomDef], ...] = (
    ('sanc_w3', 3, _make_sanctuary_room('sanc_w3', 3)),
    ('sanc_w4', 4, _make_sanctuary_room('sanc_w4', 4)),
    ('sanc_w5', 5, _make_sanctuary_room('sanc_w5', 5)),
)


def _fmt_bytes(data: bytes | list[int] | tuple[int, ...]) -> str:
    return '    .byte ' + ', '.join(f'${b:02X}' for b in data)


def render_data_inc(floors: tuple[FloorDef, ...] = FLOORS) -> str:
    for idx, f in enumerate(floors):
        validate_floor(f, is_final_floor=(idx == len(floors) - 1))

    exit_locs = [f.elev_down_loc() for f in floors]
    entry_pages = [f.elev_up_page() for f in floors]

    lines: list[str] = [
        '; Auto-generated by tools/superdungeon_data.py. Do not edit by hand.',
        '.segment "BANK13"',
        '',
        f'SD_FLOOR_COUNT = {len(floors)}',
        '',
        'SdFloorWorld:',
        _fmt_bytes([f.world for f in floors]),
        'SdFloorChr:',
        _fmt_bytes([f.chr_bank for f in floors]),
        'SdFloorRoomCount:',
        _fmt_bytes([len(f.rooms) for f in floors]),
        'SdFloorConnLen:',
        _fmt_bytes([4 * len(f.rooms) for f in floors]),
        'SdFloorExitRoom:',
        _fmt_bytes([loc[0] for loc in exit_locs]),
        'SdFloorExitPage:',
        _fmt_bytes([loc[1] for loc in exit_locs]),
        'SdFloorEntryPage:',
        _fmt_bytes(entry_pages),
        '',
        'SdFloorConnLo:',
        '    .byte ' + ', '.join(f'<Sd{f.name.capitalize()}Conn' for f in floors),
        'SdFloorConnHi:',
        '    .byte ' + ', '.join(f'>Sd{f.name.capitalize()}Conn' for f in floors),
        'SdFloorEnemyBlobLo:',
        '    .byte ' + ', '.join(f'<Sd{f.name.capitalize()}Enemies' for f in floors),
        'SdFloorEnemyBlobHi:',
        '    .byte ' + ', '.join(f'>Sd{f.name.capitalize()}Enemies' for f in floors),
    ]

    enemy_blobs: list[bytes] = []
    enemy_offsets_per_floor: list[list[int]] = []
    for f in floors:
        blob = bytearray()
        offsets: list[int] = []
        for rm in f.rooms:
            offsets.append(len(blob))
            blob.extend(rm.encode_enemies())
        if len(blob) > 255:
            raise ValueError(f'{f.name}: enemy blob {len(blob)} B > 255 B')
        enemy_blobs.append(bytes(blob))
        enemy_offsets_per_floor.append(offsets)

    lines.extend([
        'SdFloorEnemyBlobLen:',
        _fmt_bytes([len(b) for b in enemy_blobs]),
        'SdFloorPalLo:',
        '    .byte ' + ', '.join(f'<Sd{f.name.capitalize()}Pal' for f in floors),
        'SdFloorPalHi:',
        '    .byte ' + ', '.join(f'>Sd{f.name.capitalize()}Pal' for f in floors),
        'SdFloorRoomTblLo:',
        '    .byte ' + ', '.join(f'<Sd{f.name.capitalize()}RoomTbl' for f in floors),
        'SdFloorRoomTblHi:',
        '    .byte ' + ', '.join(f'>Sd{f.name.capitalize()}RoomTbl' for f in floors),
        'SdFloorEnemyPtrTblLo:',
        '    .byte ' + ', '.join(f'<Sd{f.name.capitalize()}EnemyPtrTbl' for f in floors),
        'SdFloorEnemyPtrTblHi:',
        '    .byte ' + ', '.join(f'>Sd{f.name.capitalize()}EnemyPtrTbl' for f in floors),
        'SdFloorRoomFlagsLo:',
        '    .byte ' + ', '.join(f'<Sd{f.name.capitalize()}RoomFlags' for f in floors),
        'SdFloorRoomFlagsHi:',
        '    .byte ' + ', '.join(f'>Sd{f.name.capitalize()}RoomFlags' for f in floors),
        '',
    ])

    for f, blob, offsets in zip(floors, enemy_blobs, enemy_offsets_per_floor):
        cap = f.name.capitalize()
        lines.append(f'Sd{cap}Pal:')
        lines.append(_fmt_bytes(f.palette))
        lines.append(f'Sd{cap}Conn:')
        conn_bytes: list[int] = []
        for rm in f.rooms:
            conn_bytes.extend(rm.conn)
        lines.append(_fmt_bytes(conn_bytes))
        lines.append(f'Sd{cap}Enemies:')
        lines.append(_fmt_bytes(blob))
        lines.append(f'Sd{cap}RoomFlags:')
        lines.append(_fmt_bytes([rm.flags for rm in f.rooms]))
        lines.append(f'Sd{cap}RoomTbl:')
        for rm in f.rooms:
            lines.append(f'    .word SdRoom_{rm.name}')
        lines.append(f'Sd{cap}EnemyPtrTbl:')
        for off in offsets:
            lines.append(f'    .word ${0x7000 + off:04X}')
        for rm in f.rooms:
            area = rm.encode_area(f.world)
            lines.append(f'SdRoom_{rm.name}:')
            lines.append(_fmt_bytes(area))
        lines.append('')

    lines.append('; ---- Procedural Superdungeon Tables ----')
    lines.append(f'SD_PROC_PAL_START = {SD_PROC_PAL_START}')
    lines.append(f'SD_PROC_PAL_COUNT = {SD_PROC_PAL_COUNT}')
    lines.append('SdPalTable:')
    for pal in SD_PALETTES:
        lines.append(_fmt_bytes(pal))
    lines.append('')
    for pname, pool in SD_ENEMY_POOLS.items():
        lines.append(f'SdPool_{pname}:')
        lines.append(_fmt_bytes(pool))
    lines.append('')
    lines.append('SdBossWorld:    ' + _fmt_bytes([b[0] for b in SD_BOSSES]).strip())
    lines.append('SdBossRegion:   ' + _fmt_bytes([b[1] for b in SD_BOSSES]).strip())
    lines.append('SdBossChr:      ' + _fmt_bytes([b[2] for b in SD_BOSSES]).strip())
    lines.append('SdBossEnemy:    ' + _fmt_bytes([b[3] for b in SD_BOSSES]).strip())
    lines.append('SdBossSoulsIdx: ' + _fmt_bytes([b[4] for b in SD_BOSSES]).strip())
    lines.append('SdBossReqSpell: ' + _fmt_bytes([b[5] for b in SD_BOSSES]).strip())
    lines.append('SdBossPalIdx:   ' + _fmt_bytes([b[6] for b in SD_BOSSES]).strip())
    lines.append('SdBossTmplIdx:  ' + _fmt_bytes([b[7] for b in SD_BOSSES]).strip())
    lines.append('SdBossSpawnXY:  ' + _fmt_bytes([((b[8] & 7) << 4) | 13 for b in SD_BOSSES]).strip())
    lines.append('')
    for tname, tworld, trm in SD_BOSS_TEMPLATES:
        validate_room_spawns(trm, tworld)
        lines.append(f'SdRoom_{tname}:')
        lines.append(_fmt_bytes(trm.encode_area(tworld)))
    for sname, sworld, srm in SD_SANCTUARY_TEMPLATES:
        validate_room_spawns(srm, sworld)
        lines.append(f'SdRoom_{sname}:')
        lines.append(_fmt_bytes(srm.encode_area(sworld)))
        lines.append(f'SdEnemies_{sname}:')
        lines.append(_fmt_bytes(srm.encode_enemies()))
    lines.append('')

    return '\n'.join(lines)


def write_all() -> None:
    DATA_INC_PATH.write_text(render_data_inc(), encoding='utf-8')


def check_all() -> list[str]:
    errors: list[str] = []
    try:
        expected = render_data_inc()
    except ValueError as exc:
        return [str(exc)]
    if not DATA_INC_PATH.exists() or DATA_INC_PATH.read_text(encoding='utf-8') != expected:
        errors.append('src/superdungeon_data.inc is out of date; run `python tools/superdungeon_data.py --write`')
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description='Generate/verify Superdungeon BANK13 data.')
    parser.add_argument('--write', action='store_true', help='Write src/superdungeon_data.inc')
    parser.add_argument('--check', action='store_true', help='Verify src/superdungeon_data.inc is up to date')
    args = parser.parse_args()
    if args.write:
        write_all()
        print('Updated src/superdungeon_data.inc')
        return 0
    errors = check_all()
    if errors:
        for err in errors:
            print(f'ERROR: {err}')
        return 1
    print('Superdungeon data OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
