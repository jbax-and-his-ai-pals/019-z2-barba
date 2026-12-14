"""Build-time Z2-derived CHR compiler for Super Barba Bros. (32 KB MMC3 CHR).

All Zelda II pixels are extracted at build time from ``roms/z2.nes`` (no
original game pixels are committed). Combines SMB1 base CHR with multi-bank
MMC3 CHR banks for:
  - R0=0  (2KB): Wyrmling (Small Barba) + shared fireballs, Bit/Bot, items, vanilla flag
  - R0=2  (2KB): Super Barba (16x32 dragon) + shared $64..$7D
  - R0=12 (2KB): Inferno Barba (flame-crowned 16x32) + shared $64..$7D
  - R0=14 (2KB): Roaring Barba (open-jaw roar/fire) + shared $64..$7D
  - R0=24 (2KB): Roaring Wyrmling (open-jaw small) + shared $64..$7D
  - R1=16 (2KB): World Enemies (Stalfos, Ironknuckle, Geldarm, Wizzrobe, Bubble, Tome, Triforce Star)
  - R1=38 (2KB): Overworld Enemies (Orange Moblin + Ironknuckle, Geldarm, Wizzrobe, Bubble, Tome, Triforce Star)
  - R1=18 (2KB): Castle Boss & Captives (Villainous Link, Sword Beam, Bomb, Caged Zelda/Fairy/Toad)
  - R2=4    (1KB): BG HUD + Bricks + vanilla Flagpole ($2F/$3D)
  - R3=5/10/11 (1KB): BG Scenery + Castle Triforce/Crystal Axe ($7B-$7E) shimmer pair
  - R4=6, R5=7 (2KB): BG Castle/Pipes/Title Screen RLE ($1EC0-$1FFF preserved)
"""
from __future__ import annotations

import json
from pathlib import Path

from assets import encounter_connector_rows, encounter_trail_rows
from boss_art import make_frames, resize_x, source_head, source_pair
from nes import CHR_OFFSET, decode_tile, encode_tile, write_png


# MMC3 CHR bank indices (1 KB units inside the 32 KB CHR buffer)
CHR_R0_WYRMLING      = 0
CHR_R0_BARBA         = 2
CHR_R2_WORLD_A       = 4
CHR_R3_WORLD         = 5
CHR_R4_BG            = 6
CHR_R5_BG            = 7
CHR_R2_WORLD_B       = 8
CHR_R3_WORLD_B       = 9
CHR_R3_CASTLE_A      = 10
CHR_R3_CASTLE_B      = 11
CHR_R0_INFERNO       = 12
CHR_R0_ROAR          = 14
CHR_R1_ENEMIES       = 16
CHR_R1_CASTLE        = 18
CHR_R4_OVERWORLD     = 20
CHR_R4_TITLE         = 21
CHR_R4_BG_1          = 22
CHR_R4_BG_2          = 23
CHR_R0_WYRMLING_ROAR = 24
CHR_R4_OVERWORLD_1   = 26
CHR_R4_OVERWORLD_2   = 27
CHR_R5_BG_1          = 28
CHR_R5_BG_2          = 29
CHR_R3_UG            = 30
CHR_R4_UG            = 31
CHR_R4_UG_1          = 32
CHR_R4_UG_2          = 33
CHR_R4_CASTLE        = 34
CHR_R4_CASTLE_1      = 35
CHR_R4_CASTLE_2      = 36
CHR_R1_OVERWORLD     = 38

SMB_CHR_SIZE = 64 * 1024


def _flip_h(rows: list[str]) -> list[str]:
    return [r[::-1] for r in rows]


def _flip_v(rows: list[str]) -> list[str]:
    return list(reversed(rows))


def _z2_pair(z2: bytes, bank4k: int, tid: int) -> list[str]:
    return source_pair(z2, tid & 0xFE, bank4k)


def _z2_grid(z2: bytes, bank4k: int, grid: list[list[int | None]], *, flip_h: bool = False) -> list[str]:
    out: list[str] = []
    for row in grid:
        cols = [
            (['0' * 8] * 16) if tid is None else _z2_pair(z2, bank4k, tid)
            for tid in row
        ]
        for y in range(16):
            line = ''.join(c[y] for c in cols)
            out.append(line[::-1] if flip_h else line)
    return out


def _shrink_y(rows: list[str], target_h: int) -> list[str]:
    old_h = len(rows)
    return [rows[min(old_h - 1, (y * old_h + target_h // 2) // target_h)] for y in range(target_h)]


def _split_tiles(rows: list[str], cols: int, tile_rows: int) -> list[list[str]]:
    out: list[list[str]] = []
    for ty in range(tile_rows):
        for tx in range(cols):
            out.append([rows[ty * 8 + y][tx * 8 : (tx + 1) * 8] for y in range(8)])
    return out


def _stamp(canvas: list[list[str]], rows: list[str], ox: int, oy: int) -> None:
    h, w = len(canvas), len(canvas[0])
    for y, row in enumerate(rows):
        ny = oy + y
        if 0 <= ny < h:
            for x, ch in enumerate(row):
                nx = ox + x
                if ch != '0' and 0 <= nx < w:
                    canvas[ny][nx] = ch


def _put_tile(buf: bytearray, bank1k: int, tid_in_bank: int, rows: list[str]) -> None:
    assert 0 <= tid_in_bank < 64
    off = bank1k * 1024 + tid_in_bank * 16
    buf[off : off + 16] = encode_tile(rows)


def _put_sprite_tile(buf: bytearray, bank2k: int, tid: int, rows: list[str]) -> None:
    """Write one 8x8 tile at sprite tile index $00..$7F inside a 2 KB sprite bank."""
    assert 0 <= tid < 128, f'Sprite tile ${tid:02X} out of 2KB bank range'
    off = bank2k * 1024 + tid * 16
    buf[off : off + 16] = encode_tile(rows)


def _put_grid(buf: bytearray, bank2k: int, tids: list[int], rows: list[str], cols: int, tile_rows: int) -> None:
    tiles = _split_tiles(rows, cols, tile_rows)
    assert len(tiles) == len(tids)
    for tid, t in zip(tids, tiles):
        _put_sprite_tile(buf, bank2k, tid, t)


def _remap_rows(rows: list[str], mapping: dict[str, str]) -> list[str]:
    return [''.join(mapping.get(c, c) for c in r) for r in rows]


def _make_wyrmling_poses(z2: bytes, *, roaring: bool = False) -> dict[str, list[str]]:
    """Build 16x16 RIGHT-facing Small Barba poses from Zelda 2's overworld Barba sprite."""
    art_path = Path(__file__).resolve().parents[1] / 'assets' / 'barba.json'
    art = json.loads(art_path.read_text())
    small = list(art['small'])
    small_step = list(art['small_step'])
    front = list(art['front'])
    front_step = list(art['front_step'])

    def open_jaw(rows: list[str]) -> list[str]:
        out = [list(r) for r in rows]
        # Open the snout/jaw on the right side (rows 4..7, cols 11..15) for roar frames
        for y, row_patch in ((4, '22230'), (5, '20000'), (6, '10030'), (7, '11110')):
            for dx, ch in enumerate(row_patch):
                if 11 + dx < 16:
                    out[y][11 + dx] = ch
        return [''.join(r) for r in out]

    s0 = open_jaw(small) if roaring else small
    s1 = open_jaw(small_step) if roaring else small_step
    return {
        'stand': s0,
        'walk1': s0,
        'walk2': s1,
        'walk3': s0,
        'jump': s1,
        'skid': s1,
        'swim1': s0,
        'swim2': s1,
        'climb1': front,
        'climb2': front_step,
        'death': open_jaw(small),
    }


def _make_barba_poses(z2: bytes, *, inferno: bool = False, roaring: bool = False) -> dict[str, list[str]]:
    """Build 24px-wide Full Body Barba poses + 16x16 bend, horizontal torso, tail tip, and crouch."""
    f24 = make_frames(z2, 24)

    def adapt_32(pose_name: str, *, flame_crest: bool = False) -> list[str]:
        src = _flip_h(f24[pose_name])  # 24x48 RIGHT-facing (neck in cols 0..15, snout in cols 16..23)
        rows = src[0:32]
        canvas = [list(r) for r in rows]
        if flame_crest:
            for y, x, c in ((0, 4, '3'), (0, 6, '2'), (1, 3, '2'), (1, 5, '3'), (2, 2, '3')):
                if canvas[y][x] == '0':
                    canvas[y][x] = c
        return [''.join(r) for r in canvas]

    head_pose = 'attack' if roaring else ('windup' if inferno else 'idle')
    walk_head = 'attack' if roaring else ('windup' if inferno else 'walk0')
    poses = {
        'stand': adapt_32(head_pose, flame_crest=inferno),
        'walk1': adapt_32(walk_head, flame_crest=inferno),
        'walk2': adapt_32('attack' if roaring else 'walk1', flame_crest=inferno),
        'walk3': adapt_32('attack' if roaring else 'walk2', flame_crest=inferno),
        'skid':  adapt_32('hurt' if roaring else 'windup', flame_crest=inferno),
        'jump':  adapt_32('attack' if roaring else 'jump', flame_crest=inferno),
        'swim1': adapt_32(walk_head, flame_crest=inferno),
        'swim2': adapt_32('attack' if roaring else 'walk2', flame_crest=inferno),
        'climb1': adapt_32('up', flame_crest=inferno),
        'climb2': adapt_32('attack' if roaring else 'up', flame_crest=inferno),
        'fire':  adapt_32('attack', flame_crest=True),
    }

    # Build authentic Z2 16x16 bend, horizontal torso chunk, and tapered tail tip from the upright neck
    idle_left = f24['idle']  # 24x48 LEFT-facing; neck is cols 8..23, rows 16..31
    neck_16 = [r[8:24] for r in idle_left[16:32]]
    pair_06 = encode_tile([r[0:8] for r in neck_16[0:8]]) + encode_tile([r[0:8] for r in neck_16[8:16]])
    pair_08 = encode_tile([r[8:16] for r in neck_16[0:8]]) + encode_tile([r[8:16] for r in neck_16[8:16]])
    gfx = {0x06: pair_06, 0x08: pair_08}
    bend_r = _flip_h(encounter_connector_rows(gfx))      # 16x16 RIGHT-facing elbow bend
    trail_r = _flip_h(encounter_trail_rows(gfx))         # 32x16 RIGHT-facing (tail_tip + horiz_torso)
    poses['bend'] = bend_r
    poses['torso'] = [r[16:32] for r in trail_r]
    poses['tail'] = [r[0:16] for r in trail_r]
    poses['crouch_bend'] = bend_r[0:8]                   # 16x8 corridor bend for crouching
    poses['vert_torso'] = [r[0:16] for r in _flip_h(f24['idle'])[32:48]]  # 16x16 lower vertical torso for pipes
    return poses


def _write_barba_bank(
    buf: bytearray,
    bank2k: int,
    z2: bytes,
    shared_tiles: dict[int, list[str]],
    *,
    inferno: bool = False,
    roaring: bool = False,
) -> None:
    """Populate a 2 KB R0 sprite bank for 24px-wide Full Body Super / Inferno / Roaring Barba."""
    poses = _make_barba_poses(z2, inferno=inferno, roaring=roaring)

    def head_24x16(pose_rows: list[str]) -> list[str]:
        return pose_rows[0:16]

    def neck_16x16(pose_rows: list[str]) -> list[str]:
        return [r[0:16] for r in pose_rows[16:32]]

    # Heads (3x2 = 6 tiles each)
    _put_grid(buf, bank2k, list(range(0x00, 0x06)), head_24x16(poses['stand']), 3, 2)   # $00..$05: normal head
    _put_grid(buf, bank2k, list(range(0x06, 0x0C)), head_24x16(poses['fire']), 3, 2)    # $06..$0B: fire/attack head
    _put_grid(buf, bank2k, list(range(0x0C, 0x12)), head_24x16(poses['climb1']), 3, 2)  # $0C..$11: climb head
    _put_grid(buf, bank2k, list(range(0x12, 0x18)), head_24x16(poses['skid']), 3, 2)    # $12..$17: skid/windup head

    # Upright Necks (2x2 = 4 tiles each, cols 0..15)
    _put_grid(buf, bank2k, list(range(0x18, 0x1C)), neck_16x16(poses['walk1']), 2, 2)   # $18..$1B: walk1 neck
    _put_grid(buf, bank2k, list(range(0x1C, 0x20)), neck_16x16(poses['stand']), 2, 2)   # $1C..$1F: stand/walk2 neck
    _put_grid(buf, bank2k, list(range(0x20, 0x24)), neck_16x16(poses['walk3']), 2, 2)   # $20..$23: walk3 neck
    _put_grid(buf, bank2k, list(range(0x24, 0x28)), neck_16x16(poses['jump']), 2, 2)    # $24..$27: jump neck
    _put_grid(buf, bank2k, list(range(0x28, 0x2C)), neck_16x16(poses['climb1']), 2, 2)  # $28..$2B: climb1 neck
    _put_grid(buf, bank2k, list(range(0x2C, 0x30)), neck_16x16(poses['climb2']), 2, 2)  # $2C..$2F: climb2 neck

    # Bend ($30..$33), Horizontal Torso Chunk ($34..$37), Tail Tip ($38..$3B), Crouch Bend ($3C..$3D),
    # Lower Vertical Torso ($3E..$41, used in vertical pipe transitions)
    _put_grid(buf, bank2k, list(range(0x30, 0x34)), poses['bend'], 2, 2)
    _put_grid(buf, bank2k, list(range(0x34, 0x38)), poses['torso'], 2, 2)
    _put_grid(buf, bank2k, list(range(0x38, 0x3C)), poses['tail'], 2, 2)
    _put_grid(buf, bank2k, [0x3C, 0x3D], poses['crouch_bend'], 2, 1)
    _put_grid(buf, bank2k, list(range(0x3E, 0x42)), poses['vert_torso'], 2, 2)

    # Grow intermediates ($4A..$4E)
    grow_tiles = _split_tiles(neck_16x16(poses['stand']), 2, 2)
    _put_sprite_tile(buf, bank2k, 0x4C, grow_tiles[0])
    _put_sprite_tile(buf, bank2k, 0x4D, grow_tiles[1])
    _put_sprite_tile(buf, bank2k, 0x4E, grow_tiles[3])
    _put_grid(buf, bank2k, [0x4A, 0x4B], [r[0:16] for r in poses['stand'][24:32]], 2, 1)

    for tid, rows in shared_tiles.items():
        _put_sprite_tile(buf, bank2k, tid, rows)


def _write_wyrmling_bank(
    buf: bytearray,
    bank2k: int,
    z2: bytes,
    shared_tiles: dict[int, list[str]],
    *,
    roaring: bool = False,
) -> None:
    """Populate a 2 KB R0 sprite bank for Small Barba (Zelda 2 overworld graphic)."""
    poses = _make_wyrmling_poses(z2, roaring=roaring)
    # Stand ($32..$35)
    _put_grid(buf, bank2k, [0x32, 0x33, 0x34, 0x35], poses['stand'], 2, 2)
    # Walk1 ($36..$39)
    _put_grid(buf, bank2k, [0x36, 0x37, 0x38, 0x39], poses['walk1'], 2, 2)
    # Walk2 ($3A, $46, $3B, $3C -> full 16x16 step frame without sharing $37)
    w2 = _split_tiles(poses['walk2'], 2, 2)
    _put_sprite_tile(buf, bank2k, 0x3A, w2[0])
    _put_sprite_tile(buf, bank2k, 0x46, w2[1])
    _put_sprite_tile(buf, bank2k, 0x3B, w2[2])
    _put_sprite_tile(buf, bank2k, 0x3C, w2[3])
    # Walk3 ($3D..$40)
    _put_grid(buf, bank2k, [0x3D, 0x3E, 0x3F, 0x40], poses['walk3'], 2, 2)
    # Skid ($41..$43, shares $32)
    sk = _split_tiles(poses['skid'], 2, 2)
    _put_sprite_tile(buf, bank2k, 0x41, sk[1])
    _put_sprite_tile(buf, bank2k, 0x42, sk[2])
    _put_sprite_tile(buf, bank2k, 0x43, sk[3])
    # Jump ($44, $45)
    jp = _split_tiles(poses['jump'], 2, 2)
    _put_sprite_tile(buf, bank2k, 0x44, jp[2])
    _put_sprite_tile(buf, bank2k, 0x45, jp[3])
    # Swim ($47, $48, $49)
    sw1 = _split_tiles(poses['swim1'], 2, 2)
    sw2 = _split_tiles(poses['swim2'], 2, 2)
    _put_sprite_tile(buf, bank2k, 0x47, sw1[3])
    _put_sprite_tile(buf, bank2k, 0x48, sw2[2])
    _put_sprite_tile(buf, bank2k, 0x49, sw2[3])
    # Climb ($51..$54) & Death ($55..$58) & Grow ($4F) — preserves $50 ("00" score) and $5B (girder/vine)
    _put_grid(buf, bank2k, [0x51, 0x52], poses['climb1'][8:16], 2, 1)
    _put_grid(buf, bank2k, [0x53, 0x54], poses['climb2'][8:16], 2, 1)
    _put_grid(buf, bank2k, [0x55, 0x56, 0x57, 0x58], poses['death'], 2, 2)
    _put_sprite_tile(buf, bank2k, 0x4F, _split_tiles(poses['walk2'], 2, 2)[2])

    for tid, rows in shared_tiles.items():
        _put_sprite_tile(buf, bank2k, tid, rows)


def _shared_r0_tiles(z2: bytes) -> dict[int, list[str]]:
    """Build tiles $64..$7F shared across all R0 sprite banks."""
    tiles: dict[int, list[str]] = {}

    # $60..$63: Classic Zelda 1 8x16 Rupee (top 8x8 mirrored V-flipped by DrawCoin $E682)
    # Drawn flashing Pal 1 ($2C/$30/$0F Blue) <-> Pal 2 ($16/$30/$0F Red) in Overworld/Underground:
    # 1 = gem body ($2C/$16), 2 = pure white bevel ($30), 3 = black outline & inner bar ($0F)
    tiles[0x60] = [
        '00033000',
        '00311300',
        '03211130',
        '32111113',
        '32131313',
        '32113113',
        '32113113',
        '31113113',
    ]
    tiles[0x61] = [
        '00033000',
        '00321300',
        '03221130',
        '32211113',
        '32131313',
        '32113113',
        '31113113',
        '31113113',
    ]
    tiles[0x62] = [
        '00033000',
        '00311300',
        '03111130',
        '32111113',
        '32131313',
        '32113113',
        '32113113',
        '32113113',
    ]
    tiles[0x63] = [
        '00033000',
        '00311300',
        '03211130',
        '32111113',
        '31131313',
        '31113113',
        '31113113',
        '31113113',
    ]

    # $64, $65: Flame-crowned Barba fireballs (8x8)
    tiles[0x64] = [
        '00300030',
        '01230120',
        '12331230',
        '12333221',
        '12333321',
        '01233210',
        '00122100',
        '00011000',
    ]
    tiles[0x65] = [
        '03003000',
        '01203210',
        '02313321',
        '12233321',
        '12333321',
        '01233210',
        '00122100',
        '00011000',
    ]
    # $66, $67, $68: Fireball flame burst explosion (for 2x2 mirrored burst)
    tiles[0x66] = [
        '00000010',
        '00000120',
        '00011230',
        '00122331',
        '01233332',
        '01233322',
        '00123210',
        '00012100',
    ]
    tiles[0x67] = [
        '00001000',
        '00102100',
        '01212200',
        '00223210',
        '11333210',
        '01232100',
        '00121000',
        '00010000',
    ]
    tiles[0x68] = [
        '01000010',
        '00100100',
        '00000000',
        '10000001',
        '00000000',
        '00100100',
        '01000010',
        '00000000',
    ]

    # $70..$73, $6D..$6F: Z2 Bot/Bit Slime (replacing Goomba!)
    # Z2 bank 0x14: 0xB2 is left half (8x16) of Bot Slime; H-flip forms symmetric 16x16 slime!
    # Raw Z2 uses 1=outline ($0F), 2=body, 3=eye white ($30).
    # Remap 1->3, 2->1, 3->2 so Overworld/Underground Spr Pal 1 ($2C,$30,$0F) = Z2 Blue Bot
    # and Spr Pal 2 ($16,$30,$0F) = Z2 Red Bot.
    bot_left = _remap_rows(_z2_pair(z2, 0x14, 0xB2), {'1': '3', '2': '1', '3': '2'})
    bot_raw = [r + r[::-1] for r in bot_left]
    bot_tiles = _split_tiles(bot_raw, 2, 2)
    # In SMB1 Goomba uses FC FC 70 71 72 73 (top row=70,71; bot row=72,73)
    tiles[0x70] = bot_tiles[0]
    tiles[0x71] = bot_tiles[1]
    tiles[0x72] = bot_tiles[2]
    tiles[0x73] = bot_tiles[3]
    # Squashed Bot ($6D..$6F -> bottom 8px flattened slime)
    squash_l = ['0' * 8] * 3 + bot_tiles[0][3:5] + bot_tiles[2][5:8]
    squash_r = ['0' * 8] * 3 + bot_tiles[1][3:5] + bot_tiles[3][5:8]
    tiles[0x6D] = squash_l
    tiles[0x6E] = squash_r
    tiles[0x6F] = ['0' * 8] * 8

    # $76..$79: Power-up Mushroom / 1-Up -> Z2 Red/Magic Jar (16x16, symmetric via flip)
    # $76,$77 left half (top, bottom); $78,$79 unused or right half -> Z2 Magic Jar (bank 0x00, 0x8A/0x8B)
    jar_rows = _z2_pair(z2, 0x00, 0x8A)  # 8x16 jar! Stretch/center to 16x16
    jar_16 = resize_x(jar_rows, 14)
    jar_canvas = [['0'] * 16 for _ in range(16)]
    _stamp(jar_canvas, jar_16, 1, 0)
    jar_tiles = _split_tiles([''.join(r) for r in jar_canvas], 2, 2)
    tiles[0x76] = jar_tiles[0]
    tiles[0x77] = jar_tiles[1]
    tiles[0x78] = jar_tiles[2]
    tiles[0x79] = jar_tiles[3]
    # Preserve $7E/$7F vanilla SMB1 flagpole flag
    return tiles


def _make_z2_fireball_item(z2: bytes) -> list[str]:
    """Build 16x16 RIGHT-flying Z2 fireball item from bank 0 tile $84 (Barba's flame shot)."""
    fb8 = _flip_h(_z2_pair(z2, 0x00, 0x84)[5:13])
    return [''.join(c * 2 for c in r) for r in fb8 for _ in range(2)]


def _build_enemies_bank(buf: bytearray, bank2k: int, z2: bytes, smb_chr0: bytes, *, overworld: bool = False) -> None:
    """Populate R1=16 (or R1=38 Overworld) with Z2 Stalfos/Orange Moblin, Ironknuckle, Geldarm, Wizzrobe, Bubble."""
    # Copy SMB1 base $80..$FF first so score popups ($F0..$F5), $FC blank, $FF Sprite 0 stay intact
    buf[bank2k * 1024 : bank2k * 1024 + 2048] = smb_chr0[2048:4096]

    def put(tid: int, rows: list[str]) -> None:
        assert 0x80 <= tid <= 0xFF
        off = bank2k * 1024 + (tid - 0x80) * 16
        buf[off : off + 16] = encode_tile(rows)

    def put_grid(tids: list[int], rows: list[str], cols: int, tile_rows: int) -> None:
        for tid, t in zip(tids, _split_tiles(rows, cols, tile_rows)):
            put(tid, t)

    z2_remap = {'1': '3', '2': '1', '3': '2'}
    if overworld:
        # 1. Orange Moblin (replaces Green Koopa $A0..$AB in Overworld, 16x24 facing LEFT)
        # Z2 bank 0x09: 0E, 10 (top), 16, 18 (walk1 bottom), 12, 14 (walk2 bottom) - raw Z2 faces LEFT
        # Pal 3 ($0F,$36,$27): 1=black ($0F), 2=peach/tan ($36), 3=orange ($27)
        mob_remap = {'1': '1', '2': '3', '3': '2'}
        mob_w1 = _remap_rows(_shrink_y(_z2_grid(z2, 0x09, [[0x0E, 0x10], [0x16, 0x18]]), 24), mob_remap)
        mob_w2 = _remap_rows(_shrink_y(_z2_grid(z2, 0x09, [[0x0E, 0x10], [0x12, 0x14]]), 24), mob_remap)
        put_grid([0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5], mob_w1, 2, 3)
        put_grid([0xA6, 0xA7, 0xA8, 0xA9, 0xAA, 0xAB], mob_w2, 2, 3)
        put_grid([0xAC, 0xAD, 0xAE, 0xAF], mob_w1[0:16], 2, 2)
    else:
        # 1. Stalfos (replaces Green Koopa $A0..$AB, 16x24 facing LEFT)
        # Z2 bank 0x14: F0, F2 (top), F4, F6 (walk1 bottom), F8, FA (walk2 bottom) - raw Z2 faces RIGHT, so flip_h=True
        st_w1 = _remap_rows(_shrink_y(_z2_grid(z2, 0x14, [[0xF0, 0xF2], [0xF4, 0xF6]], flip_h=True), 24), z2_remap)
        st_w2 = _remap_rows(_shrink_y(_z2_grid(z2, 0x14, [[0xF0, 0xF2], [0xF8, 0xFA]], flip_h=True), 24), z2_remap)
        put_grid([0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5], st_w1, 2, 3)
        put_grid([0xA6, 0xA7, 0xA8, 0xA9, 0xAA, 0xAB], st_w2, 2, 3)
        # Stalfos shell/skull pile ($AC, $AD, $AE, $AF)
        skull_16 = st_w1[0:16]
        put_grid([0xAC, 0xAD, 0xAE, 0xAF], skull_16, 2, 2)

    # 2. Ironknuckle (Red/Blue/Throwing Ironknuckle at $B0..$BB + shield $BC/$BD -> wait Wizzrobe is $B8..$BD!)
    # Use $B0..$B7 + $C0..$CB (Bowser slots unused outside castles!) for Ironknuckle!
    ik_w1 = _remap_rows(_shrink_y(_z2_grid(z2, 0x15, [[0x41, 0x43], [0x49, 0x4B]]), 24), z2_remap)
    ik_w2 = _remap_rows(_shrink_y(_z2_grid(z2, 0x15, [[0x4D, 0x43], [0x51, 0x4B]]), 24), z2_remap)
    put_grid([0xC0, 0xC1, 0xC2, 0xC3, 0xC4, 0xC5], ik_w1, 2, 3)
    put_grid([0xC6, 0xC7, 0xC8, 0xC9, 0xCA, 0xCB], ik_w2, 2, 3)
    # Ironknuckle crouched shield/helmet ($CC, $CD, $CE, $CF)
    put_grid([0xCC, 0xCD, 0xCE, 0xCF], ik_w1[0:16], 2, 2)

    # 3. Geldarm (replaces Piranha Plant $E5, $E6, $EB, $EC, $ED, $EE, 16x24)
    # Z2 bank 0x08: 0x62 (8x16 head with antennae), 0x64 (8x16 body)
    g_head_8 = _remap_rows(_z2_pair(z2, 0x08, 0x62), z2_remap)
    g_body_8 = _remap_rows(_z2_pair(z2, 0x08, 0x64), z2_remap)
    # Widen to 12px centered in 16px, or mirrored left+right to 16px!
    g_head_16 = resize_x(g_head_8, 14)
    g_body_16 = resize_x(g_body_8, 14)
    geld_a = [['0'] * 16 for _ in range(24)]
    _stamp(geld_a, g_head_16, 1, 0)
    _stamp(geld_a, g_body_16[0:8], 1, 16)
    geld_b = [['0'] * 16 for _ in range(24)]
    _stamp(geld_b, g_head_16, 1, 2)
    _stamp(geld_b, g_body_16[4:12], 1, 18)
    g_tiles_a = _split_tiles([''.join(r) for r in geld_a], 2, 3)
    g_tiles_b = _split_tiles([''.join(r) for r in geld_b], 2, 3)
    # SMB1 Piranha uses: closed (E5 E5 E6 E6 EB EB) / open (EC EC ED ED EE EE)
    # Place Geldarm in unused World tiles ($90-$93, $9E-$9F and $BC-$BF, $E5-$E6)
    # so $80..$87 (bouncing coin, brick chunk, bouncing block) remain vanilla SMB1!
    put_grid([0x90, 0x91, 0x92, 0x93, 0x9E, 0x9F], [''.join(r) for r in geld_a], 2, 3)
    put_grid([0xBC, 0xBD, 0xBE, 0xBF, 0xE5, 0xE6], [''.join(r) for r in geld_b], 2, 3)

    # 4. Wizzrobe (replaces Lakitu $B8..$BD, 16x24 facing LEFT)
    # Z2 bank 0x14: D0, D2 (top), D4, D6 (bottom) -> 16x32, shrink to 16x24; D8, DA for cast frame
    wiz_1 = _remap_rows(_shrink_y(_z2_grid(z2, 0x14, [[0xD0, 0xD2], [0xD4, 0xD6]]), 24), z2_remap)
    wiz_2 = _remap_rows(_shrink_y(_z2_grid(z2, 0x14, [[0xD8, 0xDA], [0xD4, 0xD6]]), 24), z2_remap)
    put_grid([0xB0, 0xB1, 0xB2, 0xB3, 0xB4, 0xB5], wiz_1, 2, 3)
    put_grid([0xB6, 0xB7, 0xB8, 0xB9, 0xBA, 0xBB], wiz_2, 2, 3)

    # 5. Bubble (replaces Spiny & Spiny Egg $8E..$9D, 16x16 flaming skull)
    # Z2 bank 0x09: 0x3C (skull) composited inside bank 0x14: 0xDC (flaming aura)!
    bub_aura = _remap_rows(_z2_pair(z2, 0x14, 0xDC), z2_remap)
    bub_skull = _remap_rows(_z2_pair(z2, 0x09, 0x3C), z2_remap)
    bub_base = [list(r + r[::-1]) for r in bub_aura]
    _stamp(bub_base, bub_skull, 4, 0)
    bub_16 = [''.join(r) for r in bub_base]
    bub_16_flicker = [r[::-1] if y < 6 else r for y, r in enumerate(bub_16)]
    put_grid([0x96, 0x97, 0x98, 0x99], bub_16, 2, 2)
    put_grid([0x9A, 0x9B, 0x9C, 0x9D], bub_16_flicker, 2, 2)
    # Spiny egg / Podoboo ($8E..$91 and $D0, $D7) -> flaming Bubble
    put_grid([0x8E, 0x8F, 0x94, 0x95], bub_16, 2, 2)
    put(0xD0, _split_tiles(bub_16, 2, 2)[0])
    put(0xD7, _split_tiles(bub_16, 2, 2)[2])

    # 6. Fire Flower ($EB..$EE) -> Z2 Barba/Flame fireball (bank 0 tile $84, 2x to 16x16)
    put_grid([0xEB, 0xEC, 0xED, 0xEE], _make_z2_fireball_item(z2), 2, 2)

    # 7. Starman ($8D, $E4) -> Golden Triforce
    tri_top = [
        '00000001',
        '00000012',
        '00000122',
        '00001232',
        '00012332',
        '00123322',
        '01233222',
        '12222222',
    ]
    tri_bot = [
        '00000001',
        '00000012',
        '00000122',
        '00001232',
        '00012332',
        '00123322',
        '01233222',
        '11111111',
    ]
    # SMB1 Starman mirrors $8D (top) and $E4 (bottom) left+right via H-flip!
    put(0x8D, tri_top)
    put(0xE4, tri_bot)

    # 8. Keep $84/$85 vanilla in World bank R1=16 (brick chunk & bouncing block).
    # Z2 Bomb ($84/$85) is placed in Castle bank R1=18 for Villainous Link.

    # 9. Sprite 0 ($FF): tucked strictly behind the thinner 5x7 HUD Rupee ($2E rows 5..6)
    put(0xFF, _SPRITE0_RUPEE)


_SPRITE0_RUPEE = [
    '00000000',
    '00000000',
    '00000000',
    '00000000',
    '00000000',
    '00111000',
    '00010000',
    '00000000',
]


def _build_castle_bank(buf: bytearray, bank2k: int, z2: bytes, smb_chr0: bytes) -> None:
    """Populate R1=18 (tiles $80..$FF) with Villainous Link, Sword Beam, Bomb, Zelda/Fairy/Toad."""
    buf[bank2k * 1024 : bank2k * 1024 + 2048] = smb_chr0[2048:4096]

    def put(tid: int, rows: list[str]) -> None:
        assert 0x80 <= tid <= 0xFF
        off = bank2k * 1024 + (tid - 0x80) * 16
        buf[off : off + 16] = encode_tile(rows)

    def put_grid(tids: list[int], rows: list[str], cols: int, tile_rows: int) -> None:
        for tid, t in zip(tids, _split_tiles(rows, cols, tile_rows)):
            put(tid, t)

    # 1. Villainous Link (32x24 across front/back halves, facing LEFT toward Barba!)
    # Z2 Link (bank 0x02) already faces LEFT natively (shield left, cap tail right):
    #   Stand: [[0x00, 0x02], [0x04, 0x06]]
    #   Walk:  [[0x08, 0x0A], [0x0C, 0x0E]]
    # Pal 1 ($8D28/$8D4F): 1=$17 dark brown (hair/boots/outline), 2=$36 peach/steel, 3=$2A Hylian green.
    link_stand = _shrink_y(_z2_grid(z2, 0x02, [[0x00, 0x02], [0x04, 0x06]]), 24)
    link_walk  = _shrink_y(_z2_grid(z2, 0x02, [[0x08, 0x0A], [0x0C, 0x0E]]), 24)

    def build_vlink_32x24(body16: list[str], *, sword_up: bool = False) -> tuple[list[str], list[str]]:
        canvas = [['0'] * 32 for _ in range(24)]
        _stamp(canvas, body16, 8, 0)
        # Extended villainous blade attached to Link's front hand (x=0..8, facing left)
        if sword_up:
            sword = [
                '020000000',
                '122000000',
                '012200000',
                '001220000',
                '000122000',
                '000013100',
                '000001310',
                '000000110',
            ]
            _stamp(canvas, sword, 0, 3)
        else:
            blade = [
                '000000100',
                '022222311',
                '122222310',
                '000000100',
            ]
            _stamp(canvas, blade, 0, 11)
        # Flowing dark-edged Hylian cape behind Link (x=22..29)
        cape = [
            '11000000',
            '13100000',
            '13310000',
            '11331000',
            '01333100',
            '01133100',
            '00133310',
            '00113310',
            '00013310',
            '00011310',
            '00001110',
            '00000100',
        ]
        _stamp(canvas, cape, 22, 8)
        # Store RIGHT-facing so SMB1 $F282 ($03=2 left H-flips, $03=1 right unflipped) renders both halves seamlessly
        mirrored = [r[::-1] for r in canvas]
        back  = [''.join(r[0:16]) for r in mirrored]
        front = [''.join(r[16:32]) for r in mirrored]
        return front, back

    vf1, vb1 = build_vlink_32x24(link_stand, sword_up=False)
    vf2, vb2 = build_vlink_32x24(link_walk, sword_up=False)
    vfa, vba = build_vlink_32x24(link_walk, sword_up=True)
    # Front idle/walk1 ($BF..$C4), Front walk2 ($B0..$B5), Front attack ($B6..$BB)
    put_grid([0xBF, 0xC0, 0xC1, 0xC2, 0xC3, 0xC4], vf1, 2, 3)
    put_grid([0xB0, 0xB1, 0xB2, 0xB3, 0xB4, 0xB5], vf2, 2, 3)
    put_grid([0xB6, 0xB7, 0xB8, 0xB9, 0xBA, 0xBB], vfa, 2, 3)
    # Back idle/walk1 ($C5..$CA), Back walk2 ($90..$95), Back attack ($96..$9B)
    put_grid([0xC5, 0xC6, 0xC7, 0xC8, 0xC9, 0xCA], vb1, 2, 3)
    put_grid([0x90, 0x91, 0x92, 0x93, 0x94, 0x95], vb2, 2, 3)
    put_grid([0x96, 0x97, 0x98, 0x99, 0x9A, 0x9B], vba, 2, 3)

    # 2. Link's Horizontal Sword Beam (replaces Bowser Flame $80..$83)
    beam_16 = _z2_pair(z2, 0x02, 0x32)  # 8x16 with beam in rows 10..13
    beam_rows = beam_16[8:16]           # 8x8 horizontal beam
    beam_tail = ['00000000', '00000000', '01122333', '02233333', '01122333', '00000000', '00000000', '00000000']
    beam_tip  = ['00000000', '00010000', '12332100', '33333320', '12332100', '00010000', '00000000', '00000000']
    put(0x80, beam_tip)
    put(0x81, beam_tail)
    put(0x82, _flip_v(beam_tip))
    put(0x83, _flip_v(beam_tail))

    # 3. Lit Bomb (replaces Hammer $84, $85)
    put(0x84, [
        '00002320',
        '00001200',
        '00111100',
        '01221110',
        '12321111',
        '12211111',
        '01111110',
        '00111100',
    ])
    put(0x85, [
        '00032030',
        '00001300',
        '00111100',
        '01221110',
        '12321111',
        '12211111',
        '01111110',
        '00111100',
    ])

    # 4. Caged Zelda ($DA..$DF), Caged Fairy ($CC..$CF + $DC..$DD), Caged Toad (keeps $CD..$CF or overlaid cage!)
    # Z2 Princess Zelda (bank 0x03: 70, 72, 74, 76 -> 16x32 -> shrink_y to 16x24 + iron cage bars)
    zelda_24 = _shrink_y(_z2_grid(z2, 0x03, [[0x70, 0x72], [0x74, 0x76]]), 24)
    # Overlay thin iron cage frame (border + top bar + 2 thin bars)
    def add_cage(rows24: list[str]) -> list[str]:
        c = [list(r) for r in rows24]
        for x in range(16):
            c[0][x] = '1'
            c[23][x] = '1'
        for y in range(24):
            c[y][0] = '1'
            c[y][15] = '1'
            if y in (1, 2, 3, 20, 21, 22):
                c[y][5] = '1'
                c[y][10] = '1'
        return [''.join(r) for r in c]

    put_grid([0xD8, 0xD9, 0xDA, 0xDB, 0xDC, 0xDD], add_cage(zelda_24), 2, 3)

    # Caged Fairy (bank 0x00: 0x68, 0x6A -> 8x16 each, centered in 16x24 cage!)
    fairy_a = _z2_pair(z2, 0x00, 0x68)
    fairy_b = _z2_pair(z2, 0x00, 0x6A)
    def fairy_in_cage(f8: list[str]) -> list[str]:
        c = [['0'] * 16 for _ in range(24)]
        _stamp(c, resize_x(f8, 12), 2, 4)
        return add_cage([''.join(r) for r in c])

    put_grid([0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5], fairy_in_cage(fairy_a), 2, 3)
    put_grid([0xA6, 0xA7, 0xA8, 0xA9, 0xAA, 0xAB], fairy_in_cage(fairy_b), 2, 3)

    # Caged Toad ($CC..$CF + $AE..$AF: wrap SMB1's Toad $CD,$CE,$CF in cage!)
    toad_top = list(''.join(str(v) for v in r) for r in decode_tile(smb_chr0[2048 + (0xCD - 0x80) * 16 : 2048 + (0xCE - 0x80) * 16]))
    toad_mid = list(''.join(str(v) for v in r) for r in decode_tile(smb_chr0[2048 + (0xCE - 0x80) * 16 : 2048 + (0xCF - 0x80) * 16]))
    toad_bot = list(''.join(str(v) for v in r) for r in decode_tile(smb_chr0[2048 + (0xCF - 0x80) * 16 : 2048 + (0xD0 - 0x80) * 16]))
    toad_24 = [r + r[::-1] for r in (toad_top + toad_mid + toad_bot)]
    put_grid([0xE0, 0xE1, 0xE2, 0xE3, 0xE4, 0xE5], add_cage(toad_24), 2, 3)

    # Also keep $D0/$D7 Bubble (Podoboo in castle!)
    bub_half = _z2_pair(z2, 0x14, 0xDC)
    bub_16 = [r + r[::-1] for r in bub_half]
    put(0xD0, _split_tiles(bub_16, 2, 2)[0])
    put(0xD7, _split_tiles(bub_16, 2, 2)[2])

    # 5. Fire item ($EB..$EE) -> Z2 Barba/Flame fireball (same slots as world bank)
    put_grid([0xEB, 0xEC, 0xED, 0xEE], _make_z2_fireball_item(z2), 2, 2)

    # 6. Sprite 0 ($FF): tucked strictly behind the thinner 5x7 HUD Rupee ($2E rows 5..6)
    put(0xFF, _SPRITE0_RUPEE)


def _build_overworld_scenery(buf: bytearray, z2: bytes) -> None:
    """Populate Z2-themed Overworld scenery in CHR_R2_WORLD_A (bushes/hills) and CHR_R4_OVERWORLD (clouds/ground)."""
    # 1. R4 Overworld bank (bank 20): copy vanilla R4 ($80..$BF), then install Z2 clouds & grass ground
    buf[CHR_R4_OVERWORLD * 1024 : CHR_R4_OVERWORLD * 1024 + 1024] = (
        buf[CHR_R4_BG * 1024 : CHR_R4_BG * 1024 + 1024]
    )

    # Z2 Grass Encounter Ground ($36 left col, $37 right col in Z2 4KB bank 3) -> $B4..$B7
    # SMB1 metatile $54 ($8BEC) uses [TL=$B4, BL=$B6, TR=$B5, BR=$B7] (column-major, matching Z2's $36,$36,$37,$37).
    z2_ground_l = _z2_pair(z2, 0x03, 0x36)[0:8]
    z2_ground_r = _z2_pair(z2, 0x03, 0x36)[8:16]
    _put_tile(buf, CHR_R4_OVERWORLD, 0xB4 - 0x80, z2_ground_l)
    _put_tile(buf, CHR_R4_OVERWORLD, 0xB5 - 0x80, z2_ground_r)
    _put_tile(buf, CHR_R4_OVERWORLD, 0xB6 - 0x80, z2_ground_l)
    _put_tile(buf, CHR_R4_OVERWORLD, 0xB7 - 0x80, z2_ground_r)

    # Z2 Clouds ($B3..$B8 in Z2 4KB bank 3) -> unused Overworld slots $B8..$BD in R4
    for i, z2_tid in enumerate(range(0xB3, 0xB9)):
        pair = _z2_pair(z2, 0x03, z2_tid & 0xFE)
        tile_rows = pair[0:8] if (z2_tid & 1) == 0 else pair[8:16]
        _put_tile(buf, CHR_R4_OVERWORLD, (0xB8 + i) - 0x80, tile_rows)

    # Snapshot R4 Overworld for the Title Screen before Parapa Palace tiles overwrite $95..$98
    buf[CHR_R4_TITLE * 1024 : CHR_R4_TITLE * 1024 + 1024] = (
        buf[CHR_R4_OVERWORLD * 1024 : CHR_R4_OVERWORLD * 1024 + 1024]
    )

    # 2. R2 Overworld bank (bank 4): exact Z2 Grass Encounter short grass (bank 3 $4C/$4D) & tall grass (bank 3 $4E/$4F)
    z2_fringe_top = _z2_pair(z2, 0x03, 0x4C)[0:8]
    z2_fringe_bot = _z2_pair(z2, 0x03, 0x4C)[8:16]
    z2_sprig_top = _z2_pair(z2, 0x03, 0x4E)[0:8]
    z2_sprig_bot = _z2_pair(z2, 0x03, 0x4E)[8:16]

    z2_scenery_tiles = {
        0x30: z2_fringe_top,
        0x31: z2_fringe_bot,
        0x32: z2_sprig_top,
        0x33: z2_sprig_bot,
    }
    for tid, rows in z2_scenery_tiles.items():
        _put_tile(buf, CHR_R2_WORLD_A, tid, rows)

    # 3. Parapa Palace tiles in CHR_R4_OVERWORLD (Pal 2: $30 white, $10 gray, $0F black)
    def z2_bg_tile(bank4k: int, tid: int) -> list[str]:
        off = CHR_OFFSET + bank4k * 4096 + tid * 16
        return [''.join(str(c) for c in r) for r in decode_tile(z2[off : off + 16])]

    palace_brick_l = [
        '33333333',
        '32222222',
        '32222222',
        '32222222',
        '32222222',
        '32222222',
        '32222222',
        '11111111',
    ]
    palace_brick_r = [
        '33333331',
        '22222221',
        '22222221',
        '22222221',
        '22222221',
        '22222221',
        '22222221',
        '11111111',
    ]

    palace_tiles = {
        0x95: palace_brick_l,            # Palace brick left half (white top/left bevel)
        0x96: palace_brick_r,            # Palace brick right half (black right mortar)
        0x97: z2_bg_tile(0x0B, 0x5C),  # Palace square block TL
        0x98: z2_bg_tile(0x0B, 0x5D),  # Palace square block BL
        0x9A: z2_bg_tile(0x0B, 0x5E),  # Palace square block TR
        0x9B: z2_bg_tile(0x0B, 0x5F),  # Palace square block BR
        0x9C: z2_bg_tile(0x07, 0xA5),  # Palace pillar shaft left
        0x9D: z2_bg_tile(0x07, 0xA6),  # Palace pillar shaft right
        0x9E: z2_bg_tile(0x07, 0x8E),  # Palace pillar capital TL
        0x9F: z2_bg_tile(0x07, 0x8F),  # Palace pillar capital BL
        0xA9: z2_bg_tile(0x07, 0x90),  # Palace pillar capital TR
        0xAA: z2_bg_tile(0x07, 0x91),  # Palace pillar capital BR
    }
    for tid, rows in palace_tiles.items():
        _put_tile(buf, CHR_R4_OVERWORLD, tid - 0x80, rows)


def _build_bg_banks(buf: bytearray, smb_chr1: bytes, z2: bytes) -> None:
    """Populate 1KB BG banks 4..11 (R2/R3/R4/R5 + Castle Triforce variants)."""
    # Base 4KB ($1000-$1FFF) in banks 4, 5, 6, 7 (preserves vanilla flagpole ball $2F/$3D in R2=4)
    buf[CHR_R2_WORLD_A * 1024 : (CHR_R5_BG + 1) * 1024] = smb_chr1[:4096]
    buf[CHR_R2_WORLD_B * 1024 : CHR_R2_WORLD_B * 1024 + 1024] = buf[CHR_R2_WORLD_A * 1024 : CHR_R2_WORLD_A * 1024 + 1024]

    # Copy R3=5 -> R3=9, 10, 11
    r3_base = buf[CHR_R3_WORLD * 1024 : CHR_R3_WORLD * 1024 + 1024]
    for b in (CHR_R3_WORLD_B, CHR_R3_CASTLE_A, CHR_R3_CASTLE_B):
        buf[b * 1024 : b * 1024 + 1024] = r3_base

    # Castle Axe ($7B, $7C, $7D, $7E -> tiles $3B..$3E in R3) -> Golden Triforce!
    # SMB1 metatile $8CA0: top-left=$7B, bot-left=$7D, top-right=$7C, bot-right=$7E
    tri_16_a = [
        '0000000330000000',
        '0000003223000000',
        '0000032332300000',
        '0000323223230000',
        '0003232222323000',
        '0032322222232300',
        '0323222222223230',
        '3233333333333323',
        '0003300000033000',
        '0032230000322300',
        '0323323003233230',
        '3232232332322323',
        '3222222332222223',
        '3222222332222223',
        '3333333333333333',
        '0000000000000000',
    ]
    tri_16_b = [
        '0000000220000000',
        '0000002332000000',
        '0000023113200000',
        '0000231331320000',
        '0002313333132000',
        '0023133333313200',
        '0231333333331320',
        '2322222222222232',
        '0002200000022000',
        '0023320000233200',
        '0231132002311320',
        '2313313223133132',
        '2333333223333332',
        '2333333223333332',
        '2222222222222222',
        '0000000000000000',
    ]
    ta = _split_tiles(tri_16_a, 2, 2)
    tb = _split_tiles(tri_16_b, 2, 2)
    for b, tset in ((CHR_R3_WORLD, ta), (CHR_R3_CASTLE_A, ta), (CHR_R3_CASTLE_B, tb)):
        _put_tile(buf, b, 0x7B - 0x40, tset[0])
        _put_tile(buf, b, 0x7C - 0x40, tset[1])
        _put_tile(buf, b, 0x7D - 0x40, tset[2])
        _put_tile(buf, b, 0x7E - 0x40, tset[3])

    _patch_title_sign_rle(buf)
    _build_overworld_scenery(buf, z2)
    _patch_rupee_bg_tiles(buf)
    _build_underground_forest(buf, z2)
    _build_castle_parapa_palace(buf, z2)


def _z2_bg_tile(z2: bytes, bank4k: int, tid: int) -> list[str]:
    off = CHR_OFFSET + bank4k * 4096 + tid * 16
    return [''.join(str(c) for c in r) for r in decode_tile(z2[off : off + 16])]


def _build_underground_forest(buf: bytearray, z2: bytes) -> None:
    """Populate Z2 Forest Encounter graphics for Underground (1-2, 4-2, bonus rooms)."""
    # 1. R3 Underground (bank 30): copy R3 World, replace Bricks ($45/$47) with Z2 Forest canopy/bark
    buf[CHR_R3_UG * 1024 : CHR_R3_UG * 1024 + 1024] = (
        buf[CHR_R3_WORLD * 1024 : CHR_R3_WORLD * 1024 + 1024]
    )
    _put_tile(buf, CHR_R3_UG, 0x45 - 0x40, _z2_bg_tile(z2, 0x03, 0x44))
    _put_tile(buf, CHR_R3_UG, 0x47 - 0x40, _z2_bg_tile(z2, 0x03, 0x45))

    # 2. R4 Underground (banks 31..33): copy R4_BG animation set (preserves Rupee shimmer & pipes),
    #    replace Ground ($B4..$B7) with Z2 Encounter ground ($03 $36/$37, Pal 0 green)
    #    and Solid/Staircase Block ($AB..$AE) with Z2 Forest tree trunk ($03 $A4/$A5, Pal 1 brown).
    z2_ground_l = _z2_pair(z2, 0x03, 0x36)[0:8]
    z2_ground_r = _z2_pair(z2, 0x03, 0x36)[8:16]
    trunk_l = _z2_bg_tile(z2, 0x03, 0xA4)
    trunk_r = _z2_bg_tile(z2, 0x03, 0xA5)
    for dst, src in (
        (CHR_R4_UG, CHR_R4_BG),
        (CHR_R4_UG_1, CHR_R4_BG_1),
        (CHR_R4_UG_2, CHR_R4_BG_2),
    ):
        buf[dst * 1024 : dst * 1024 + 1024] = buf[src * 1024 : src * 1024 + 1024]
        for tid, tile_rows in (
            (0xB4, z2_ground_l), (0xB6, z2_ground_l), (0xB5, z2_ground_r), (0xB7, z2_ground_r),
            (0xAB, trunk_l), (0xAC, trunk_l), (0xAD, trunk_r), (0xAE, trunk_r),
        ):
            _put_tile(buf, dst, tid - 0x80, tile_rows)


def _build_castle_parapa_palace(buf: bytearray, z2: bytes) -> None:
    """Populate Z2 Parapa Palace interior graphics for Castle levels (1-4..8-4)."""
    # 1. R3 Castle A/B (banks 10..11): replace Bricks ($45/$47) with Z2 Parapa Palace bricks
    brick_a = _z2_bg_tile(z2, 0x07, 0x9A)
    brick_b = _z2_bg_tile(z2, 0x07, 0x9B)
    for r3_bank in (CHR_R3_CASTLE_A, CHR_R3_CASTLE_B):
        _put_tile(buf, r3_bank, 0x45 - 0x40, brick_a)
        _put_tile(buf, r3_bank, 0x47 - 0x40, brick_b)

    # 2. R4 Castle (banks 34..36): copy R4_BG animation set, replace Castle Block ($AB..$AE)
    #    and Ground ($B4..$B7) with Z2 Parapa Palace square stone block ($0B $5C..$5F).
    sq_tl = _z2_bg_tile(z2, 0x0B, 0x5C)
    sq_bl = _z2_bg_tile(z2, 0x0B, 0x5D)
    sq_tr = _z2_bg_tile(z2, 0x0B, 0x5E)
    sq_br = _z2_bg_tile(z2, 0x0B, 0x5F)
    for dst, src in (
        (CHR_R4_CASTLE, CHR_R4_BG),
        (CHR_R4_CASTLE_1, CHR_R4_BG_1),
        (CHR_R4_CASTLE_2, CHR_R4_BG_2),
    ):
        buf[dst * 1024 : dst * 1024 + 1024] = buf[src * 1024 : src * 1024 + 1024]
        for tid, tile_rows in (
            (0xB4, sq_tl), (0xB6, sq_bl), (0xB5, sq_tr), (0xB7, sq_br),
            (0xAB, sq_tl), (0xAC, sq_bl), (0xAD, sq_tr), (0xAE, sq_br),
        ):
            _put_tile(buf, dst, tid - 0x80, tile_rows)


def _patch_rupee_bg_tiles(buf: bytearray) -> None:
    """Replace HUD coin ($2E), on-screen BG coins ($A5..$A8), and underwater coins ($C2..$C5) with animated Rupees."""
    # Copy base BG banks to animation frame banks before writing rupee frames
    for dst, src in (
        (CHR_R4_BG_1, CHR_R4_BG),
        (CHR_R4_BG_2, CHR_R4_BG),
        (CHR_R4_OVERWORLD_1, CHR_R4_OVERWORLD),
        (CHR_R4_OVERWORLD_2, CHR_R4_OVERWORLD),
        (CHR_R5_BG_1, CHR_R5_BG),
        (CHR_R5_BG_2, CHR_R5_BG),
    ):
        buf[dst * 1024 : dst * 1024 + 1024] = buf[src * 1024 : src * 1024 + 1024]

    # HUD Rupee ($2E in R2): classic 5x7 Zelda 1 green Rupee with left bevel & center facet bar.
    # Uses BG Pal 0 ($29/$19/$09 bright Zelda green) in Overworld/Underground via $882E hook.
    hud_rupee = [
        '00030000',
        '00313000',
        '03211300',
        '03231300',
        '03131300',
        '00323000',
        '00030000',
        '00000000',
    ]
    for r2_bank in (CHR_R2_WORLD_A, CHR_R2_WORLD_B):
        _put_tile(buf, r2_bank, 0x2E, hud_rupee)

    # On-screen 16x16 BG Rupee ($A5..$A8 in R4): classic 8x16 Zelda 1 green Rupee, 3-frame shimmer + sparkle.
    # Metatile $C2 ($8C94) maps [TL=$A5, BL=$A7, TR=$A6, BR=$A8]; uses BG Pal 0 ($29/$19/$09 green)
    # in Overworld/Underground via $88D2 hook, and BG Pal 3 ($27 shimmer) in Castle.
    bg_rupee_16 = [
        '0000000330000000',
        '0000003113000000',
        '0000032111300000',
        '0000321111130000',
        '0000321313130000',
        '0000321131130000',
        '0000321131130000',
        '0000321131130000',
        '0000321131130000',
        '0000311131130000',
        '0000321131130000',
        '0000321313130000',
        '0000312111130000',
        '0000031111300000',
        '0000003113000000',
        '0000000330000000',
    ]
    bg_rupee_16_1 = [
        '0000000330000000',
        '0000003113000000',
        '0010031121300000',
        '0111311222130000',
        '0010311323230000',
        '0000311232130000',
        '0000321132230000',
        '0000321131230000',
        '0000321131130000',
        '0000322131130000',
        '0000322131130000',
        '0000322313130000',
        '0000322111130000',
        '0000032111300000',
        '0000003213000000',
        '0000000330000000',
    ]
    bg_rupee_16_2 = [
        '0000000330000000',
        '0000003113000000',
        '0000032211300000',
        '0000322221130000',
        '0000322323130000',
        '0000322231130000',
        '0000322231130000',
        '0000322231130000',
        '0000322231130000',
        '0000322131130000',
        '0000321131230000',
        '0000321313230100',
        '0000311112231110',
        '0000031122300100',
        '0000003123000000',
        '0000000330000000',
    ]
    r4_frames = [
        _split_tiles(bg_rupee_16, 2, 2),
        _split_tiles(bg_rupee_16_1, 2, 2),
        _split_tiles(bg_rupee_16_2, 2, 2),
    ]
    for r4_banks in (
        (CHR_R4_BG, CHR_R4_BG_1, CHR_R4_BG_2),
        (CHR_R4_OVERWORLD, CHR_R4_OVERWORLD_1, CHR_R4_OVERWORLD_2),
    ):
        for frame_idx, r4_bank in enumerate(r4_banks):
            for idx, tid in enumerate((0xA5, 0xA6, 0xA7, 0xA8)):
                _put_tile(buf, r4_bank, tid - 0x80, r4_frames[frame_idx][idx])
    for idx, tid in enumerate((0xA5, 0xA6, 0xA7, 0xA8)):
        _put_tile(buf, CHR_R4_TITLE, tid - 0x80, r4_frames[0][idx])

    # Underwater 16x16 BG Rupee ($C2..$C5 in R5): classic 8x16 Zelda 1 Rupee on water fill (color 2 = $12).
    # Metatile $C3 ($8C98) maps [TL=$C2, BL=$C4, TR=$C3, BR=$C5] on BG Pal 3.
    water_rupee_16 = [
        '2222222332222222',
        '2222223113222222',
        '2222231111322222',
        '2222311111132222',
        '2222311313132222',
        '2222311131132222',
        '2222311131132222',
        '2222311131132222',
        '2222311131132222',
        '2222311131132222',
        '2222311131132222',
        '2222311313132222',
        '2222311111132222',
        '2222231111322222',
        '2222223113222222',
        '2222222332222222',
    ]
    water_rupee_16_1 = [
        '2222222332222222',
        '2222223113222222',
        '2212231111322222',
        '2111311111132222',
        '2212311313132222',
        '2222311111132222',
        '2222311111132222',
        '2222311111132222',
        '2222311111132222',
        '2222311111132222',
        '2222311111132222',
        '2222311313132222',
        '2222311111132222',
        '2222231111322222',
        '2222223113222222',
        '2222222332222222',
    ]
    water_rupee_16_2 = [
        '2222222332222222',
        '2222223113222222',
        '2222231111322222',
        '2222311111132222',
        '2222311333132222',
        '2222311333132222',
        '2222311131132222',
        '2222311131132222',
        '2222311131132222',
        '2222311131132222',
        '2222311333132222',
        '2222311333132122',
        '2222311111131112',
        '2222231111322122',
        '2222223113222222',
        '2222222332222222',
    ]
    r5_frames = [
        _split_tiles(water_rupee_16, 2, 2),
        _split_tiles(water_rupee_16_1, 2, 2),
        _split_tiles(water_rupee_16_2, 2, 2),
    ]
    for frame_idx, r5_bank in enumerate((CHR_R5_BG, CHR_R5_BG_1, CHR_R5_BG_2)):
        for idx, tid in enumerate((0xC2, 0xC3, 0xC4, 0xC5)):
            _put_tile(buf, r5_bank, tid - 0xC0, r5_frames[frame_idx][idx])


def _patch_title_sign_rle(buf: bytearray) -> None:
    """Rewrite SMB1 title nametable RLE at $1EC0..$1FFF so the sign reads SUPER BARBA BROS."""
    base = CHR_R5_BG * 1024 + 0x02C0  # CHR $1EC0 inside 1KB bank 7 ($1C00-$1FFF)
    end_limit = (CHR_R5_BG + 1) * 1024
    pos = base
    packets: list[bytes] = []
    while pos < end_limit:
        hi = buf[pos]
        if hi == 0:
            break
        ctrl = buf[pos + 2]
        is_rle = bool(ctrl & 0x40)
        cnt = ctrl & 0x3F
        pkt_len = 4 if is_rle else (3 + cnt)
        packets.append(bytes(buf[pos : pos + pkt_len]))
        pos += pkt_len
    assert buf[pos] == 0x00 and pos == 0x1FF0, f'Unexpected SMB title RLE end: ${pos:04X}'

    # Replace MARIO (cols 6..15, 10 tiles) with BARBA using vanilla SMB1 bevel/shadow tiles.
    # Rows $2126/$2146/$2186/$21A6 are 20B raw packets; $2166+$216C merge into one 20B raw packet;
    # $21C5 is the 22B sign-bottom shadow row ($5F followed by cols 6..15).
    replacements = {
        (0x21, 0x26, 0x14): (
            bytes.fromhex('d0 e8 d1 d0 d1 de d1 d8 d0 d1'),
            bytes.fromhex('de d1 d0 d1 de d1 de d1 d0 d1'),
        ),
        (0x21, 0x46, 0x14): (
            bytes.fromhex('db 42 42 db 42 db 42 db db 42'),
            bytes.fromhex('db 42 db 42 db 42 db 42 db 42'),
        ),
        (0x21, 0x86, 0x14): (
            bytes.fromhex('db db db de 43 db e0 db db db'),
            bytes.fromhex('db e3 de 43 db e0 db e3 de 43'),
        ),
        (0x21, 0xA6, 0x14): (
            bytes.fromhex('db db db db 42 db db db d4 d9'),
            bytes.fromhex('db d9 db 42 db db db d9 db 42'),
        ),
        (0x21, 0xC5, 0x16): (
            bytes.fromhex('5f 95 95 95 95 95 95 95 95 97 98'),
            bytes.fromhex('5f 95 96 95 95 95 95 95 96 95 95'),
        ),
    }

    r11_old_a = bytes.fromhex('21 66 46 db')
    r11_old_b = bytes.fromhex('21 6c 0e df db db db 26 db df db df db db e4 e5 26')
    r11_new = bytes.fromhex('21 66 14 db df db db db df db df db db 26 db df db df db db e4 e5 26')

    out_packets: list[bytes] = []
    i = 0
    saw_r11 = False
    matched_rows: set[tuple[int, int, int]] = set()
    while i < len(packets):
        pkt = packets[i]
        if pkt == r11_old_a and i + 1 < len(packets) and packets[i + 1] == r11_old_b:
            out_packets.append(r11_new)
            saw_r11 = True
            i += 2
            continue
        key = (pkt[0], pkt[1], pkt[2])
        if key in replacements:
            exp_prefix, new_prefix = replacements[key]
            assert pkt[3 : 3 + len(exp_prefix)] == exp_prefix, (
                f'Unexpected SMB title row ${key[0]:02X}{key[1]:02X}: {pkt[3 : 3 + len(exp_prefix)].hex(" ")}'
            )
            out_packets.append(pkt[:3] + new_prefix + pkt[3 + len(exp_prefix) :])
            matched_rows.add(key)
        else:
            out_packets.append(pkt)
        i += 1

    assert saw_r11 and len(matched_rows) == len(replacements), 'Missing expected SMB title RLE packets'
    rebuilt = b''.join(out_packets) + b'\x00'
    assert base + len(rebuilt) <= end_limit - 8, f'SMB title RLE overflow: ${base + len(rebuilt):04X}'
    buf[base : end_limit] = rebuilt.ljust(end_limit - base, b'\xFF')


def build_smb_barba_chr(smb_bytes: bytes, z2_bytes: bytes) -> bytes:
    """Compile the full 32 KB multi-bank MMC3 CHR ROM for Super Barba Bros."""
    smb_chr = smb_bytes[16 + 32768 : 16 + 32768 + 8192]
    smb_chr0 = smb_chr[:4096]
    smb_chr1 = smb_chr[4096:]

    buf = bytearray(b'\x00' * SMB_CHR_SIZE)
    shared_r0 = _shared_r0_tiles(z2_bytes)

    # Seed R0 sprite banks with SMB1 base $00..$7F first so any untouched fallback tile stays valid
    for r0_bank in (CHR_R0_WYRMLING, CHR_R0_BARBA, CHR_R0_INFERNO, CHR_R0_ROAR, CHR_R0_WYRMLING_ROAR):
        buf[r0_bank * 1024 : r0_bank * 1024 + 2048] = smb_chr0[:2048]

    _write_wyrmling_bank(buf, CHR_R0_WYRMLING, z2_bytes, shared_r0, roaring=False)
    _write_wyrmling_bank(buf, CHR_R0_WYRMLING_ROAR, z2_bytes, shared_r0, roaring=True)
    _write_barba_bank(buf, CHR_R0_BARBA, z2_bytes, shared_r0, inferno=False, roaring=False)
    _write_barba_bank(buf, CHR_R0_INFERNO, z2_bytes, shared_r0, inferno=True, roaring=False)
    _write_barba_bank(buf, CHR_R0_ROAR, z2_bytes, shared_r0, inferno=True, roaring=True)

    _build_enemies_bank(buf, CHR_R1_ENEMIES, z2_bytes, smb_chr0, overworld=False)
    _build_enemies_bank(buf, CHR_R1_OVERWORLD, z2_bytes, smb_chr0, overworld=True)
    _build_castle_bank(buf, CHR_R1_CASTLE, z2_bytes, smb_chr0)
    _build_bg_banks(buf, smb_chr1, z2_bytes)

    return bytes(buf)


def render_chr_preview(chr_bytes: bytes, out_path: Path) -> Path:
    """Render key 2KB sprite & 1KB BG banks into a single contact sheet PNG for visual audit."""
    colors = [(20, 22, 28), (194, 43, 25), (255, 168, 57), (255, 243, 205)]
    banks = [
        CHR_R0_WYRMLING,
        CHR_R0_BARBA,
        CHR_R0_INFERNO,
        CHR_R0_ROAR,
        CHR_R1_ENEMIES,
        CHR_R1_CASTLE,
    ]
    # Each 2KB bank = 128 tiles (8 rows x 16 cols)
    row_h = 8 * 9 + 4
    w = 16 * 9
    h = len(banks) * row_h
    pixels = [[(45, 48, 58)] * w for _ in range(h)]
    for b_idx, bank2k in enumerate(banks):
        y_base = b_idx * row_h
        for tid in range(128):
            off = bank2k * 1024 + tid * 16
            tile = decode_tile(chr_bytes[off : off + 16])
            tx, ty = tid % 16, tid // 16
            for y, row in enumerate(tile):
                for x, v in enumerate(row):
                    pixels[y_base + ty * 9 + y][tx * 9 + x] = colors[v]
    write_png(out_path, pixels, 3)
    return out_path


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    smb = (root / 'roms/smb.nes').read_bytes()
    z2 = (root / 'roms/z2.nes').read_bytes()
    chr_data = build_smb_barba_chr(smb, z2)
    out = render_chr_preview(chr_data, root / 'build/subgames/smb_art_preview.png')
    print(f'Rendered {out} ({len(chr_data)} bytes)')
