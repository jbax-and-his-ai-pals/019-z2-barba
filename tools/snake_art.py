"""Build-time 128 KB MMC3 CHR-ROM generator for Barba Snake (16x16 grid tiles).

Extracts Zelda II's HUD/box font ($CF-$F3), Palace 6 boss Barba head and torso
($A0/$A2) from `roms/z2.nes`, our hack's encounter torso/elbow/tip tiles, and
Barba Wyrmling sprites (`assets/barba.json`) at full 16x16 resolution so the
game runs on a crisp 14x10 (16x16 cell) grid. Zero original game pixels are
stored in git.
"""
from __future__ import annotations

import json
from pathlib import Path

from nes import CHR_OFFSET, decode_tile, encode_tile, load_source
import assets
import boss_art

ROOT = Path(__file__).resolve().parents[1]

# ---------------------------------------------------------------------------
# BG Tile indices (PPU $0000-$0FFF):
#   R0 ($00-$7F, static 2KB banks 0..1):
#     $00-$37: HUD, font, box borders, outer brick wall
#     $38-$7F: 18 x 16x16 Snake metatiles (4 tiles each: TL, TR, BL, BR)
#   R1 ($80-$FF, 4 animated 2KB banks 2..9):
#     $80-$8B: Animated 16x16 Lava, Torch, Sparkle (3 metatiles x 4 tiles)
#     $8C-$8D: Static 8x8 accents replicated across R1 frames (Title trim, speck)
#     $90-$AF: Static 16x16 Barba logo, 4 stage obstacles, 3 pickups (replicated)
# ---------------------------------------------------------------------------
TILE_EMPTY      = 0x00
TILE_BOX_TL     = 0x01
TILE_BOX_T      = 0x02
TILE_BOX_TR     = 0x03
TILE_BOX_L      = 0x04
TILE_BOX_R      = 0x05
TILE_BOX_BL     = 0x06
TILE_BOX_B      = 0x07
TILE_BOX_BR     = 0x08
TILE_DIVIDER    = 0x09
TILE_CURSOR     = 0x0A
TILE_HEART      = 0x0B
TILE_SOLID      = 0x0C
TILE_DOT        = 0x0D
TILE_COLON      = 0x0E
TILE_DASH       = 0x0F
TILE_SLASH      = 0x10
TILE_BANG       = 0x11
TILE_QMARK      = 0x12
TILE_DIGIT_0    = 0x13  # 0..9 -> $13..$1C
TILE_ALPHA_A    = 0x1D  # A..Z -> $1D..$36
TILE_BORDER_BRK = 0x37  # Arena outer wall 8x8 brick

# Snake 16x16 metatiles in R0 ($38-$7F; 4 tiles each, Dir: 0=U, 1=R, 2=D, 3=L):
META_HEAD_BASE  = 0x38  # $38, $3C, $40, $44
META_OPEN_BASE  = 0x48  # $48, $4C, $50, $54
META_BODY_H     = 0x58  # $58..$5B
META_BODY_V     = 0x5C  # $5C..$5F
META_CORNER_UL  = 0x60  # $60..$63
META_CORNER_UR  = 0x64  # $64..$67
META_CORNER_DL  = 0x68  # $68..$6B
META_CORNER_DR  = 0x6C  # $6C..$6F
META_TAIL_BASE  = 0x70  # $70, $74, $78, $7C

# R1 ($80-$FF): 16x16 animated banks (4 frames across 1KB banks 2/3, 4/5, 6/7, 8/9)
META_LAVA       = 0x80  # $80..$83 (animated 16x16)
META_TORCH      = 0x84  # $84..$87 (animated 16x16)
META_SPARKLE    = 0x88  # $88..$8B (animated 16x16)
TILE_TRIM_LAVA  = 0x8C  # 8x8 static trim replicated across R1 frames
TILE_FLOOR_DOT  = 0x8D  # 8x8 subtle floor speck
META_LOGO_BARBA = 0x90  # $90..$93 (Title/Victory 16x16 Barba)
META_WALL_GRASS = 0x94  # $94..$97 Stage 1: Hyrule bush
META_WALL_ROCK  = 0x98  # $98..$9B Stage 2: Death Mountain boulder
META_WALL_PAL   = 0x9C  # $9C..$9F Stage 3: Palace pillar
META_WALL_OBSID = 0xA0  # $A0..$A3 Stage 4: Great Palace obsidian block
META_FOOD_JAR   = 0xA4  # $A4..$A7 Primary pickup: Red Magic Jar
META_FOOD_FAIRY = 0xA8  # $A8..$AB Bonus pickup: Golden Fairy
META_FOOD_GEM   = 0xAC  # $AC..$AF Triforce Gem
META_FLOOR_GRASS = 0xB0  # $B0..$B3 Stage 0 Hyrule Field grass
META_FLOOR_PATH  = 0xB4  # $B4..$B7 Overworld winding road/path
META_FLOOR_ROCK  = 0xB8  # $B8..$BB Stage 1 Death Mountain gravel
META_FLOOR_TILE  = 0xBC  # $BC..$BF Stage 2/3 Palace flagstone floor
META_WALL_WATER  = 0xC0  # $C0..$C3 Animated Overworld water barrier (Pal 2: 1=$30 white, 2=$21 blue)
META_TITLE_WATER = 0xC4  # $C4..$C7 Title-only animated water (Pal 2: 3=$30 white, 2=$2C cyan)
META_FLOOR_GP    = 0xC8  # $C8..$CB Stage 3 Great Palace speckled stone floor
META_FLOOR_BRIDGE = 0xCC  # $CC..$CF Stage 3 Great Palace plank bridge / causeway
META_WALL_PAL_BLK = 0xD0  # $D0..$D3 Stage 2 Palace stone block barrier (Z2 Bank 21 $BA..$BD)
META_WALL_GP_ORB  = 0xD4  # $D4..$D7 Stage 3 Great Palace Teal Orb Pedestal (Z2 Bank 13 $5C..$5F)

# Title-only R1 banks (banks 14..21, phases 0..3): preserve $80-$8D, $90-$97, $A4-$A7;
# repurpose $8E-$8F, $98-$A3, and $A8-$FF for the Zelda II-style DRAGON title screen.
TILE_TITLE_STAR_A = 0x8E
TILE_TITLE_STAR_B = 0x8F
TILE_TITLE_STAR_C = 0x98
TILE_TITLE_STAR_D = 0x99
TILE_TITLE_PAL_T  = 0x9A
TILE_TITLE_PAL_B  = 0x9B
TILE_TITLE_PAL_L  = 0x9C
TILE_TITLE_PAL_R  = 0x9D
TILE_TITLE_PAL_CAP = 0x9E
TILE_TITLE_TRIM_L = 0x9F
TILE_TITLE_TRIM_M = 0xA0
TILE_TITLE_TRIM_R = 0xA1
TILE_TITLE_GEM    = 0xA2
TILE_TITLE_CREST  = 0xA3
TITLE_LOGO_POOL_START = 0xA8
TITLE_LOGO_POOL_END   = 0x100  # 88 unique tiles ($A8..$FF)

# OAM Sprite tile indices (PPU $1000-$1FFF, 8x16 mode, odd tile byte = $1000 table):
SPR_EMPTY       = 0x00
SPR_SPARKLE_0   = 0x02  # $02/$03 -> OAM $03
SPR_SPARKLE_1   = 0x04  # $04/$05 -> OAM $05
SPR_CRASH_0     = 0x06  # $06/$07 -> OAM $07
SPR_CRASH_1     = 0x08  # $08/$09 -> OAM $09
SPR_CURSOR_FB   = 0x0A  # $0A/$0B -> OAM $0B
SPR_WYRMLING    = 0x10  # 16x16 idle ($10..$13), step ($14..$17) [TL,BL,TR,BR]
SPR_FOOD_JAR    = 0x20  # $20..$23 [TL,BL,TR,BR]
SPR_FOOD_FAIRY  = 0x24  # $24..$27 [TL,BL,TR,BR]
SPR_FOOD_GEM    = 0x28  # $28..$2B [TL,BL,TR,BR]
SPR_SNAKE_BASE  = 0x40  # $40..$87 18 x 16x16 Snake metatiles [TL,BL,TR,BR]


def encode_char(ch: str) -> int:
    """Map ASCII character to Snake CHR tile index."""
    if ch == ' ':
        return TILE_EMPTY
    if '0' <= ch <= '9':
        return TILE_DIGIT_0 + (ord(ch) - ord('0'))
    if 'A' <= ch <= 'Z':
        return TILE_ALPHA_A + (ord(ch) - ord('A'))
    mapping = {
        '.': TILE_DOT,
        ':': TILE_COLON,
        '-': TILE_DASH,
        '/': TILE_SLASH,
        '!': TILE_BANG,
        '?': TILE_QMARK,
        '>': TILE_CURSOR,
        '*': TILE_HEART,
        '#': TILE_BORDER_BRK,
    }
    if ch in mapping:
        return mapping[ch]
    raise ValueError(f'Unsupported Barba Snake character: {ch!r}')


def encode_text(text: str) -> bytes:
    return bytes(encode_char(c) for c in text.upper())


def _rot_cw(rows: list[str]) -> list[str]:
    """Rotate any square N x N tile grid 90 degrees clockwise."""
    n = len(rows)
    return [''.join(rows[n - 1 - r][c] for r in range(n)) for c in range(n)]


def _flip_h(rows: list[str]) -> list[str]:
    return [r[::-1] for r in rows]


def _flip_v(rows: list[str]) -> list[str]:
    return list(reversed(rows))


def _encode_16x16(rows: list[str]) -> list[bytes]:
    """Encode a 16x16 '0'..'3' pixel grid into 4 8x8 BG tiles [TL, TR, BL, BR]."""
    assert len(rows) == 16 and all(len(r) == 16 for r in rows)
    return [
        encode_tile([r[0:8] for r in rows[0:8]]),
        encode_tile([r[8:16] for r in rows[0:8]]),
        encode_tile([r[0:8] for r in rows[8:16]]),
        encode_tile([r[8:16] for r in rows[8:16]]),
    ]


def _encode_16x16_spr(rows: list[str]) -> list[bytes]:
    """Encode a 16x16 '0'..'3' pixel grid into 4 8x8 8x16-sprite tiles [TL, BL, TR, BR]."""
    assert len(rows) == 16 and all(len(r) == 16 for r in rows)
    return [
        encode_tile([r[0:8] for r in rows[0:8]]),
        encode_tile([r[0:8] for r in rows[8:16]]),
        encode_tile([r[8:16] for r in rows[0:8]]),
        encode_tile([r[8:16] for r in rows[8:16]]),
    ]


def _build_snake_16x16_metas(z2_bytes: bytes) -> dict[int, list[str]]:
    """Return {bg_meta_base: 16x16_grid} for all 18 Barba Snake metatiles ($38..$7F)."""
    literal = extract_literal_barba_16x16(z2_bytes)
    metas: dict[int, list[str]] = {}
    for d, grid in enumerate(_orient_left_profile_16(literal['head_closed_l'])):
        metas[META_HEAD_BASE + d * 4] = grid
    for d, grid in enumerate(_orient_left_profile_16(literal['head_open_l'])):
        metas[META_OPEN_BASE + d * 4] = grid
    metas[META_BODY_H] = literal['torso_h']
    metas[META_BODY_V] = literal['torso_v']
    corner_ur = literal['corner_ur']
    corner_ul = _flip_h(corner_ur)
    metas[META_CORNER_UR] = corner_ur
    metas[META_CORNER_UL] = corner_ul
    metas[META_CORNER_DL] = _flip_v(corner_ul)
    metas[META_CORNER_DR] = _flip_v(corner_ur)
    tail_r = literal['tail_r']
    tail_l = _flip_h(tail_r)
    tail_u = _rot_cw(tail_l)
    tail_d = _flip_v(tail_u)
    for d, grid in enumerate((tail_u, tail_r, tail_d, tail_l)):
        metas[META_TAIL_BASE + d * 4] = grid
    return metas


def _make_directional_4(up_rows: list[str]) -> list[bytes]:
    """Return [Up, Right, Down, Left] encoded 8x8 tiles from an Up-facing 8x8 recipe."""
    right_rows = _rot_cw(up_rows)
    down_rows = _rot_cw(right_rows)
    left_rows = _rot_cw(down_rows)
    return [
        encode_tile(up_rows),
        encode_tile(right_rows),
        encode_tile(down_rows),
        encode_tile(left_rows),
    ]


def _orient_left_profile_16(left_rows: list[str]) -> list[list[str]]:
    """Return [Up, Right, Down, Left] 16x16 grids from a Left-facing side profile.

    Left/Right keep dorsal horns on top and jaw on bottom (horizontal flip).
    Up/Down rotate so belly/jaw faces left and dorsal crest faces right, aligning
    seamlessly with the vertical Palace 6 Barba torso ($A0/$A2).
    """
    right_rows = _flip_h(left_rows)
    up_rows = _rot_cw(left_rows)
    down_rows = _flip_v(up_rows)
    return [up_rows, right_rows, down_rows, left_rows]


def extract_literal_barba_16x16(z2_bytes: bytes) -> dict[str, list[str]]:
    """Extract full-resolution 16x16 Barba grids from CHR Bank 25 + hack recipes."""
    frames16 = boss_art.make_frames(z2_bytes, 16)
    frames24 = boss_art.make_frames(z2_bytes, 24)
    neck_pairs = assets.sprite_pairs(frames24['idle'][16:32])
    enc_graphics = {0x06: neck_pairs[1], 0x08: neck_pairs[2]}

    p_a0 = boss_art.source_pair(z2_bytes, 0xA0)
    p_a2 = boss_art.source_pair(z2_bytes, 0xA2)
    torso_v_raw = [p_a0[y] + p_a2[y] for y in range(16)]
    trail_rows = assets.encounter_trail_rows(enc_graphics)
    torso_h_raw = [r[:16] for r in trail_rows]
    tip_r_raw = [r[16:32] for r in trail_rows]
    elbow_ur_raw = assets.encounter_connector_rows(enc_graphics)

    return {
        'head_closed_l': frames16['idle'][:16],
        'head_open_l': frames16['attack'][:16],
        'head_closed_l_24mid': [r[0:16] for r in frames24['idle'][:16]],
        'head_open_l_24mid': [r[0:16] for r in frames24['attack'][:16]],
        'head_up_tilt': frames16['up'][:16],
        'torso_v': torso_v_raw,
        'torso_h': torso_h_raw,
        'corner_ur': elbow_ur_raw,
        'tail_r': tip_r_raw,
    }


def _build_static_tiles(z2_bytes: bytes) -> dict[int, bytes]:
    """Construct all static BG tiles ($00-$7F) for R0 (2 KB)."""
    tiles: dict[int, bytes] = {}
    tiles[TILE_EMPTY] = b'\x00' * 16

    z2_bank7 = CHR_OFFSET + 7 * 4096
    for i in range(10):
        off = z2_bank7 + (0xD0 + i) * 16
        tiles[TILE_DIGIT_0 + i] = z2_bytes[off : off + 16]
    for i in range(26):
        off = z2_bank7 + (0xDA + i) * 16
        tiles[TILE_ALPHA_A + i] = z2_bytes[off : off + 16]

    tiles[TILE_BOX_TL] = encode_tile([
        '00000000',
        '03333333',
        '03222222',
        '03211111',
        '03210000',
        '03210000',
        '03210000',
        '03210000',
    ])
    tiles[TILE_BOX_T] = encode_tile([
        '00000000',
        '33333333',
        '22222222',
        '11111111',
        '00000000',
        '00000000',
        '00000000',
        '00000000',
    ])
    tiles[TILE_BOX_TR] = encode_tile(_flip_h([
        '00000000',
        '03333333',
        '03222222',
        '03211111',
        '03210000',
        '03210000',
        '03210000',
        '03210000',
    ]))
    tiles[TILE_BOX_L] = encode_tile(['03210000'] * 8)
    tiles[TILE_BOX_R] = encode_tile(_flip_h(['03210000'] * 8))
    tiles[TILE_BOX_BL] = encode_tile(_flip_v([
        '00000000',
        '03333333',
        '03222222',
        '03211111',
        '03210000',
        '03210000',
        '03210000',
        '03210000',
    ]))
    tiles[TILE_BOX_B] = encode_tile(_flip_v([
        '00000000',
        '33333333',
        '22222222',
        '11111111',
        '00000000',
        '00000000',
        '00000000',
        '00000000',
    ]))
    tiles[TILE_BOX_BR] = encode_tile(_flip_v(_flip_h([
        '00000000',
        '03333333',
        '03222222',
        '03211111',
        '03210000',
        '03210000',
        '03210000',
        '03210000',
    ])))
    tiles[TILE_DIVIDER] = encode_tile([
        '00000000',
        '00000000',
        '00000000',
        '33333333',
        '22222222',
        '00000000',
        '00000000',
        '00000000',
    ])
    tiles[TILE_CURSOR] = encode_tile([
        '00000000',
        '03000000',
        '03300000',
        '03230000',
        '03223000',
        '03230000',
        '03300000',
        '03000000',
    ])
    tiles[TILE_HEART] = encode_tile([
        '00000000',
        '03300330',
        '31333333',
        '31333333',
        '33333333',
        '03333330',
        '00333300',
        '00033000',
    ])
    tiles[TILE_SOLID] = encode_tile(['11111111'] * 8)
    tiles[TILE_DOT] = z2_bytes[z2_bank7 + 0xCF * 16 : z2_bank7 + 0xD0 * 16]
    tiles[TILE_SLASH] = z2_bytes[z2_bank7 + 0xCE * 16 : z2_bank7 + 0xCF * 16]
    tiles[TILE_COLON] = encode_tile([
        '00000000',
        '00011000',
        '00011200',
        '00002000',
        '00011000',
        '00011200',
        '00002000',
        '00000000',
    ])
    tiles[TILE_DASH] = encode_tile([
        '00000000',
        '00000000',
        '00000000',
        '01111100',
        '01111120',
        '00222220',
        '00000000',
        '00000000',
    ])
    tiles[TILE_BANG] = encode_tile([
        '00011000',
        '00011200',
        '00011200',
        '00011200',
        '00012000',
        '00000000',
        '00011000',
        '00011200',
    ])
    tiles[TILE_QMARK] = encode_tile([
        '00111100',
        '01122110',
        '00000112',
        '00011120',
        '00011200',
        '00000000',
        '00011000',
        '00011200',
    ])
    tiles[TILE_BORDER_BRK] = encode_tile([
        '33313331',
        '22212221',
        '22212221',
        '11111111',
        '31333133',
        '21222122',
        '21222122',
        '11111111',
    ])

    def put_meta(base_idx: int, rows16: list[str]) -> None:
        for i, raw in enumerate(_encode_16x16(rows16)):
            tiles[base_idx + i] = raw

    # Full-resolution 16x16 literal Barba head/torso/elbow/tail metatiles ($38..$7F)
    for base_idx, grid in _build_snake_16x16_metas(z2_bytes).items():
        put_meta(base_idx, grid)

    return tiles


def _build_16x16_obstacles_and_pickups(z2_bytes: bytes) -> dict[int, list[str]]:
    """Build 16x16 grids for stage obstacles, pickups, lava, torch, sparkle."""
    def quad_mirror(tl: list[str]) -> list[str]:
        top = [r + r[::-1] for r in tl]
        return top + list(reversed(top))

    # Extract exact 16x16 Zelda II Overworld Forest ($68=TL, $69=BL, $6A=TR, $6B=BR in CHR Bank 17)
    # Z2 Overworld Pal 0: 0=$0F, 1=$30, 2=$29, 3=$19 -> remap to our Pal 1 ($0F, $19, $29, $30)
    z2_ow_bank = CHR_OFFSET + 17 * 4096
    ow_remap = {0: '0', 1: '3', 2: '2', 3: '1'}
    f_tl = decode_tile(z2_bytes[z2_ow_bank + 0x68 * 16 : z2_ow_bank + 0x69 * 16])
    f_bl = decode_tile(z2_bytes[z2_ow_bank + 0x69 * 16 : z2_ow_bank + 0x6A * 16])
    f_tr = decode_tile(z2_bytes[z2_ow_bank + 0x6A * 16 : z2_ow_bank + 0x6B * 16])
    f_br = decode_tile(z2_bytes[z2_ow_bank + 0x6B * 16 : z2_ow_bank + 0x6C * 16])
    grass_16 = (
        [''.join(ow_remap[v] for v in f_tl[r] + f_tr[r]) for r in range(8)]
        + [''.join(ow_remap[v] for v in f_bl[r] + f_br[r]) for r in range(8)]
    )
    # Extract exact 16x16 Zelda II Overworld Mountain ($64=TL, $65=BL, $66=TR, $67=BR in CHR Bank 17)
    # Z2 Overworld Pal 1: 0=$0F, 1=$30, 2=$28, 3=$17 -> remap to our Pal 3 ($0F, $17, $28, $30)
    m_tl = decode_tile(z2_bytes[z2_ow_bank + 0x64 * 16 : z2_ow_bank + 0x65 * 16])
    m_bl = decode_tile(z2_bytes[z2_ow_bank + 0x65 * 16 : z2_ow_bank + 0x66 * 16])
    m_tr = decode_tile(z2_bytes[z2_ow_bank + 0x66 * 16 : z2_ow_bank + 0x67 * 16])
    m_br = decode_tile(z2_bytes[z2_ow_bank + 0x67 * 16 : z2_ow_bank + 0x68 * 16])
    rock_16 = (
        [''.join(ow_remap[v] for v in m_tl[r] + m_tr[r]) for r in range(8)]
        + [''.join(ow_remap[v] for v in m_bl[r] + m_br[r]) for r in range(8)]
    )
    # Extract exact 16x16 Zelda II Palace Brick Block ($5C=TL, $5D=BL, $5E=TR, $5F=BR in CHR Bank 21)
    # and Palace Stone Floor ($64/$65 in CHR Bank 21, shifted down 1 level so floor stays dark & high-contrast)
    z2_pal_bank = CHR_OFFSET + 21 * 4096
    p_tl = decode_tile(z2_bytes[z2_pal_bank + 0x5C * 16 : z2_pal_bank + 0x5D * 16])
    p_bl = decode_tile(z2_bytes[z2_pal_bank + 0x5D * 16 : z2_pal_bank + 0x5E * 16])
    p_tr = decode_tile(z2_bytes[z2_pal_bank + 0x5E * 16 : z2_pal_bank + 0x5F * 16])
    p_br = decode_tile(z2_bytes[z2_pal_bank + 0x5F * 16 : z2_pal_bank + 0x60 * 16])
    palace_16 = (
        [''.join(ow_remap[v] for v in p_tl[r] + p_tr[r]) for r in range(8)]
        + [''.join(ow_remap[v] for v in p_bl[r] + p_br[r]) for r in range(8)]
    )
    # Extract exact 16x16 Zelda II Palace Stone Block ($BA=TL, $BB=BL, $BC=TR, $BD=BR in CHR Bank 21)
    # Native Z2 Palace indices already have top/left white highlight (3) and bottom/right shadow (1).
    pb_tl = decode_tile(z2_bytes[z2_pal_bank + 0xBA * 16 : z2_pal_bank + 0xBB * 16])
    pb_bl = decode_tile(z2_bytes[z2_pal_bank + 0xBB * 16 : z2_pal_bank + 0xBC * 16])
    pb_tr = decode_tile(z2_bytes[z2_pal_bank + 0xBC * 16 : z2_pal_bank + 0xBD * 16])
    pb_br = decode_tile(z2_bytes[z2_pal_bank + 0xBD * 16 : z2_pal_bank + 0xBE * 16])
    palace_blk_16 = (
        [''.join(str(v) for v in pb_tl[r] + pb_tr[r]) for r in range(8)]
        + [''.join(str(v) for v in pb_bl[r] + pb_br[r]) for r in range(8)]
    )

    # Stage 3 Great Palace beveled gold brick block (Z2 Bank 13 $64/$65, code $4C)
    z2_gp_bank = CHR_OFFSET + 13 * 4096
    gp_b64 = decode_tile(z2_bytes[z2_gp_bank + 0x64 * 16 : z2_gp_bank + 0x65 * 16])
    gp_b65 = decode_tile(z2_bytes[z2_gp_bank + 0x65 * 16 : z2_gp_bank + 0x66 * 16])
    obsid_16 = (
        [''.join(str(v) for v in gp_b64[r] + gp_b65[r]) for r in range(8)]
        + [''.join(str(v) for v in gp_b65[r] + gp_b64[r]) for r in range(8)]
    )
    # Stage 3 Great Palace teal orb pedestal block (Z2 Bank 13 $5C..$5F, code $C6)
    go_tl = decode_tile(z2_bytes[z2_gp_bank + 0x5C * 16 : z2_gp_bank + 0x5D * 16])
    go_bl = decode_tile(z2_bytes[z2_gp_bank + 0x5D * 16 : z2_gp_bank + 0x5E * 16])
    go_tr = decode_tile(z2_bytes[z2_gp_bank + 0x5E * 16 : z2_gp_bank + 0x5F * 16])
    go_br = decode_tile(z2_bytes[z2_gp_bank + 0x5F * 16 : z2_gp_bank + 0x60 * 16])
    gp_orb_16 = (
        [''.join(ow_remap[v] for v in go_tl[r] + go_tr[r]) for r in range(8)]
        + [''.join(ow_remap[v] for v in go_bl[r] + go_br[r]) for r in range(8)]
    )
    # Extract exact 8x16 Zelda II P-Bag ($72/$73 in CHR Bank 2, Pal $16/$27/$30)
    z2_bank2 = CHR_OFFSET + 2 * 4096
    pbag_top = decode_tile(z2_bytes[z2_bank2 + 0x72 * 16 : z2_bank2 + 0x73 * 16])
    pbag_bot = decode_tile(z2_bytes[z2_bank2 + 0x73 * 16 : z2_bank2 + 0x74 * 16])
    pbag_8x16 = [''.join(str(v) for v in row) for row in pbag_top + pbag_bot]
    pbag_16 = ['0000' + row + '0000' for row in pbag_8x16]
    fairy_16 = [
        '0003300000033000',
        '0032230000322300',
        '0323323113233230',
        '0322322332232230',
        '0032232222322300',
        '0003323333233000',
        '0000122112210000',
        '0000122222210000',
        '0000012222100000',
        '0003012222103000',
        '0032001221002300',
        '0003001221003000',
        '0000000110000000',
        '0000000000000000',
        '0000000000000000',
        '0000000000000000',
    ]
    gem_16 = [
        '0000000330000000',
        '0000003223000000',
        '0000032332300000',
        '0000323223230000',
        '0003232222323000',
        '0032322332232300',
        '0323223223223230',
        '3232222222222323',
        '3222222222222223',
        '0322222222222230',
        '0032222222222300',
        '0003222222223000',
        '0000322222230000',
        '0000032222300000',
        '0000003223000000',
        '0000000330000000',
    ]
    # Extract exact Zelda II Overworld Grass ($6D in CHR Bank 17) & Road ($FE in CHR Bank 17)
    g_8 = decode_tile(z2_bytes[z2_ow_bank + 0x6D * 16 : z2_ow_bank + 0x6E * 16])
    g_rows = [''.join(ow_remap[v] for v in r) for r in g_8]
    floor_grass_16 = [row + row for row in g_rows] * 2
    rd_8 = decode_tile(z2_bytes[z2_ow_bank + 0xFE * 16 : z2_ow_bank + 0xFF * 16])
    rd_rows = [''.join(ow_remap[v] for v in r) for r in rd_8]
    floor_path_16 = [row + row for row in rd_rows] * 2
    # Extract exact Zelda II Overworld Desert/Gravel ($6C in CHR Bank 17) for Death Mountain ground
    # Stage 1 Pal 1 ($0F/$07/$17/$27): main fill (2) -> '1' ($07 dark volcanic), specks (1) -> '2' ($17 brown)
    dm_8 = decode_tile(z2_bytes[z2_ow_bank + 0x6C * 16 : z2_ow_bank + 0x6D * 16])
    dm_remap = {0: '0', 1: '2', 2: '1', 3: '3'}
    dm_rows = [''.join(dm_remap[v] for v in r) for r in dm_8]
    floor_rock_16 = [row + row for row in dm_rows] * 2
    floor_dim_remap = {0: '0', 1: '0', 2: '1', 3: '2'}
    pf_l = decode_tile(z2_bytes[z2_pal_bank + 0x64 * 16 : z2_pal_bank + 0x65 * 16])
    pf_r = decode_tile(z2_bytes[z2_pal_bank + 0x65 * 16 : z2_pal_bank + 0x66 * 16])
    floor_tile_16 = (
        [''.join(floor_dim_remap[v] for v in pf_l[r] + pf_r[r]) for r in range(8)]
        + [''.join(floor_dim_remap[v] for v in pf_l[r] + pf_r[r]) for r in range(8)]
    )
    gp_f68 = decode_tile(z2_bytes[z2_gp_bank + 0x68 * 16 : z2_gp_bank + 0x69 * 16])
    gp_f69 = decode_tile(z2_bytes[z2_gp_bank + 0x69 * 16 : z2_gp_bank + 0x6A * 16])
    floor_gp_16 = (
        [''.join(str(v) for v in gp_f68[r] + gp_f69[r]) for r in range(8)]
        + [''.join(str(v) for v in gp_f69[r] + gp_f68[r]) for r in range(8)]
    )
    br_8 = decode_tile(z2_bytes[z2_gp_bank + 0x7E * 16 : z2_gp_bank + 0x7F * 16])
    gp_br_remap = {0: '0', 1: '2', 2: '1', 3: '0'}
    br_rows = [''.join(gp_br_remap[v] for v in r) for r in br_8]
    floor_bridge_16 = [row + row for row in br_rows] * 2
    return {
        META_WALL_GRASS: grass_16,
        META_WALL_ROCK: rock_16,
        META_WALL_PAL: palace_16,
        META_WALL_PAL_BLK: palace_blk_16,
        META_WALL_OBSID: obsid_16,
        META_WALL_GP_ORB: gp_orb_16,
        META_FOOD_JAR: pbag_16,
        META_FOOD_FAIRY: fairy_16,
        META_FOOD_GEM: gem_16,
        META_FLOOR_GRASS: floor_grass_16,
        META_FLOOR_PATH: floor_path_16,
        META_FLOOR_ROCK: floor_rock_16,
        META_FLOOR_TILE: floor_tile_16,
        META_FLOOR_GP: floor_gp_16,
        META_FLOOR_BRIDGE: floor_bridge_16,
    }


def _build_anim_bank(frame: int, barba_art: dict, z2_bytes: bytes) -> bytes:
    """Build one 2 KB (128-tile) R1 bank for animation phase 0..3."""
    bank = bytearray(2048)

    def put_r1(tile_idx: int, raw: bytes) -> None:
        off = (tile_idx - 0x80) * 16
        bank[off : off + 16] = raw

    def put_r1_meta(base_idx: int, rows16: list[str]) -> None:
        for i, raw in enumerate(_encode_16x16(rows16)):
            put_r1(base_idx + i, raw)

    # Extract exact Zelda II Overworld Lava ($6E in CHR Bank 17), scrolled across 4 frames
    # Gameplay Pal 0 ($0F/$16/$27/$30): 3=$16 crimson body, 1=$27 fiery amber ripples, 0=$0F black
    z2_ow_bank = CHR_OFFSET + 17 * 4096
    w_8 = decode_tile(z2_bytes[z2_ow_bank + 0x6E * 16 : z2_ow_bank + 0x6F * 16])
    shift = (frame * 2) % 8
    lava_remap = {0: '0', 1: '2', 2: '2', 3: '1'}
    lava_rows = [''.join(lava_remap[v] for v in r) for r in w_8]
    lava_shifted = [row[shift:] + row[:shift] for row in lava_rows]
    put_r1_meta(META_LAVA, [row + row for row in lava_shifted] * 2)

    # 16x16 flickering Palace Brazier / Torch (static pedestal + dancing flame)
    flames = [
        [
            '0000000330000000',
            '0000003223000000',
            '0000032332300000',
            '0000323223230000',
            '0000122222210000',
            '0000122332210000',
            '0000012222100000',
            '0000001111000000',
        ],
        [
            '0000003000000000',
            '0000032300000000',
            '0000323230000000',
            '0000322323000000',
            '0000122222100000',
            '0000123322100000',
            '0000012222100000',
            '0000001111000000',
        ],
        [
            '0000000003000000',
            '0000000032300000',
            '0000000323230000',
            '0000003232230000',
            '0000012222210000',
            '0000012233210000',
            '0000012222100000',
            '0000001111000000',
        ],
        [
            '0000000300000000',
            '0000003330000000',
            '0000032223000000',
            '0000123332100000',
            '0000122222100000',
            '0000012321000000',
            '0000012221000000',
            '0000001111000000',
        ],
    ]
    brazier_base = [
        '0001111111111000',
        '0001333223331000',
        '0000112222110000',
        '0000001221000000',
        '0000001221000000',
        '0000012222100000',
        '0000111111110000',
        '0000000000000000',
    ]
    put_r1_meta(META_TORCH, flames[frame] + brazier_base)

    # Subtle animated sparkle 16x16
    spk = ['0' * 16 for _ in range(16)]
    if frame in (0, 2):
        spk[7] = '0000003223000000'
        spk[8] = '0000003223000000'
    put_r1_meta(META_SPARKLE, spk)

    # Static R1 tiles replicated identically into all 4 R1 banks
    put_r1(TILE_TRIM_LAVA, encode_tile([
        '12321232',
        '23212321',
        '11221122',
        '22112211',
        '12321232',
        '23212321',
        '11221122',
        '22112211',
    ]))
    put_r1(TILE_FLOOR_DOT, encode_tile([
        '00000000',
        '00000000',
        '00000000',
        '00010000',
        '00000000',
        '00000000',
        '00000000',
        '00000000',
    ]))
    put_r1_meta(META_LOGO_BARBA, barba_art['small'])
    for base_idx, grid in _build_16x16_obstacles_and_pickups(z2_bytes).items():
        put_r1_meta(base_idx, grid)

    # Extract exact Zelda II Overworld Water ($6E in CHR Bank 17), scrolled across 4 frames
    # Gameplay Pal 2 ($0F/$30/$21/$16): 1=$30 white specks, 2=$21 Z2 blue, 0=$0F black
    # Title Pal 2 ($0F/$1C/$2C/$30): 3=$30 white specks, 2=$2C cyan-blue, 0=$0F black
    for meta_base, w_remap in (
        (META_WALL_WATER,  {0: '0', 1: '1', 2: '1', 3: '2'}),
        (META_TITLE_WATER, {0: '0', 1: '3', 2: '3', 3: '2'}),
    ):
        w_rows = [''.join(w_remap[v] for v in r) for r in w_8]
        w_shifted = [row[shift:] + row[:shift] for row in w_rows]
        put_r1_meta(meta_base, [row + row for row in w_shifted] * 2)

    return bytes(bank)


def _build_sprite_bank(barba_art: dict, z2_bytes: bytes) -> bytes:
    """Build 4 KB (R2..R5) 8x16 sprite pattern table at PPU $1000-$1FFF."""
    bank = bytearray(4096)

    def put_spr(idx: int, raw: bytes) -> None:
        bank[idx * 16 : (idx + 1) * 16] = raw

    def put_spr_16(base_idx: int, rows16: list[str]) -> None:
        for i, raw in enumerate(_encode_16x16_spr(rows16)):
            put_spr(base_idx + i, raw)

    put_spr(SPR_SPARKLE_0, encode_tile([
        '00030000',
        '00020000',
        '00333000',
        '32333230',
        '00333000',
        '00020000',
        '00030000',
        '00000000',
    ]))
    put_spr(SPR_SPARKLE_1, encode_tile([
        '00000000',
        '03000300',
        '00202000',
        '00030000',
        '00202000',
        '03000300',
        '00000000',
        '00000000',
    ]))
    put_spr(SPR_CRASH_0, encode_tile([
        '00300300',
        '03200230',
        '00233200',
        '32333323',
        '00233200',
        '03200230',
        '00300300',
        '00000000',
    ]))
    put_spr(SPR_CRASH_1, encode_tile([
        '30000003',
        '02000020',
        '00100100',
        '00022000',
        '00100100',
        '02000020',
        '30000003',
        '00000000',
    ]))
    put_spr(SPR_CURSOR_FB, encode_tile([
        '00011000',
        '00122300',
        '01233230',
        '12333331',
        '12333331',
        '01233230',
        '00122300',
        '00011000',
    ]))

    # 16x16 Wyrmling cursor (idle + step, 8x16 pairs [TL, BL, TR, BR])
    for base_idx, key in ((SPR_WYRMLING, 'small'), (SPR_WYRMLING + 4, 'small_step')):
        put_spr_16(base_idx, barba_art[key])

    # 16x16 Pickups (transparent background!) + all 18 Barba Snake 16x16 metatiles
    items = _build_16x16_obstacles_and_pickups(z2_bytes)
    put_spr_16(SPR_FOOD_JAR, items[META_FOOD_JAR])
    put_spr_16(SPR_FOOD_FAIRY, items[META_FOOD_FAIRY])
    put_spr_16(SPR_FOOD_GEM, items[META_FOOD_GEM])
    for bg_base, grid in _build_snake_16x16_metas(z2_bytes).items():
        put_spr_16(SPR_SNAKE_BASE + (bg_base - META_HEAD_BASE), grid)

    return bytes(bank)


def _dragon_letter_specs() -> dict[str, list[str]]:
    """Return 32x32 Zelda II-style slanted 3D block glyphs for D, R, A, G, O, N.

    Legend: '.'=0 (black), '@'=1 (deep teal shadow), '+'=2 (cyan bevel), '#'=3 (white face).
    Matches the bold slanted stroke weight and 4px bottom drop shadow of Zelda II's logo.
    """
    return {
        'D': [
            '................................',
            '................................',
            '................................',
            '................................',
            '........#################++@....',
            '........###################+@@..',
            '.......####################+@@..',
            '........@#################++@@..',
            '........@#######@@@@@######+@@..',
            '.......@#######@@@@@@######+@@..',
            '.......@#######@@@@..######+@@..',
            '.......########@@@...######+@@..',
            '......########@@@....######+@@..',
            '......########@@.....######+@@..',
            '......########@@.....######+@@..',
            '.....########@@@.....######+@@..',
            '.....########@@......######+@@..',
            '.....########@@.....#######+@@..',
            '....########@@@.....######+@@...',
            '....########@@......######+@@...',
            '....########@@.....######++@....',
            '...########@@@....#######+@@....',
            '...########@@....#######+@@.....',
            '.#######################+@@.....',
            '.######################++@......',
            '.####################+++@.......',
            '###################+++@@........',
            '#################+++@@..........',
            '.@@@@@@@@@@@@@@@@@@@@...........',
            '@@@@@@@@@@@@@@@@@@@@............',
            '@@@@@@@@@@@@@@@@@@@.............',
            '@@@@@@@@@@@@@@@@@@..............',
        ],
        'R': [
            '................................',
            '................................',
            '................................',
            '................................',
            '........#################++@....',
            '........###################+@@..',
            '.......####################+@@..',
            '........@#################++@@..',
            '........@#######@@@@@######+@@..',
            '.......@#######@@@@@@######+@@..',
            '.......@#######@@@@..######+@@..',
            '.......########@@@...######+@@..',
            '......########@@@...######++@@..',
            '......###################++@@...',
            '......##################++@@....',
            '.....###################+@@.....',
            '.....#################++@@......',
            '....########@#######++@@@.......',
            '....########@#######+@@.........',
            '....########@@######++@@........',
            '...########@@@#######+@@........',
            '...########@@@@#######+@@.......',
            '...########@@@@#######+@@.......',
            '.###########@@@#######++@@......',
            '.###########@@@@########+@@.....',
            '.###########@@.@@########++@....',
            '###########@@@.@#########++@@...',
            '###########@@@.@@########++@@...',
            '.@@@@@@@@@@@@@...@@@@@@@@@@@@...',
            '@@@@@@@@@@@@@@...@@@@@@@@@@@@...',
            '@@@@@@@@@@@@@....@@@@@@@@@@@....',
            '@@@@@@@@@@@@......@@@@@@@@@.....',
        ],
        'A': [
            '................................',
            '................................',
            '................................',
            '................................',
            '..............##########++@.....',
            '.............############+@@....',
            '.............############+@@....',
            '............#############+@@....',
            '............#############+@@....',
            '...........######@#######+@@....',
            '...........#############++@@....',
            '..........######@#######++@@....',
            '.........######@@#######+@@.....',
            '.........######@@#######+@@.....',
            '........######@@@#######+@@.....',
            '........######@@@#######+@@.....',
            '.......######@@@.#######+@@.....',
            '.......#################+@@.....',
            '......##################+@@.....',
            '......##################+@@.....',
            '.....###################+@@.....',
            '....######@@@@@@@#######+@@.....',
            '....######@@@@@@#######++@@.....',
            '.##########@@@@##########+@@....',
            '.##########@@@@##########+@@....',
            '##########@@@..##########+@@....',
            '##########@@@..##########+@@....',
            '#########@@@...##########+@@....',
            '.@@@@@@@@@@@@..@@@@@@@@@@@@.....',
            '.@@@@@@@@@@@...@@@@@@@@@@@@.....',
            '@@@@@@@@@@@....@@@@@@@@@@@......',
            '@@@@@@@@@@.....@@@@@@@@@@.......',
        ],
        'G': [
            '................................',
            '................................',
            '................................',
            '................................',
            '..........###############++@....',
            '.........#################++@...',
            '........###################+@...',
            '.......####################+@...',
            '.......#######@@@@@@@######+@...',
            '......#######@@@@@@@#######+@...',
            '......#######@@@@..@@@@@@@@@....',
            '.....########@@.................',
            '.....#######@@..................',
            '....########@@..................',
            '....#######@@...................',
            '....#######@@.....##########+@..',
            '...########@@....###########+@..',
            '...########@@....###########+@..',
            '...########@@.....@@@@######+@..',
            '...########@@........#######+@..',
            '...########@@........#######+@..',
            '....#######@@@.......#######+@..',
            '....########@@@.....########+@..',
            '.....#######################+@..',
            '......#####################++@..',
            '.......###################++@...',
            '........#################++@....',
            '.........###############++@.....',
            '..........@@@@@@@@@@@@@@@@......',
            '..........@@@@@@@@@@@@@@@.......',
            '...........@@@@@@@@@@@@@........',
            '............@@@@@@@@@@@.........',
        ],
        'O': [
            '................................',
            '................................',
            '................................',
            '................................',
            '..........###############++@....',
            '.........#################++@...',
            '........###################+@...',
            '.......####################+@...',
            '.......#######@@@@@@@######+@...',
            '......########@@@@@@#######+@...',
            '......#######@@@....#######+@...',
            '.....########@@.....#######+@...',
            '.....#######@@......#######+@...',
            '....########@@.....########+@...',
            '....#######@@......#######++@...',
            '....#######@@......#######+@@...',
            '...########@@.....########+@@...',
            '...########@@.....#######++@....',
            '...########@@.....#######+@@....',
            '...########@@....########+@@....',
            '...########@@....#######++@.....',
            '....#######@@@..########+@@.....',
            '....###################++@......',
            '.....##################++@......',
            '.....#################++@.......',
            '......################++@.......',
            '.......##############++@........',
            '........############++@.........',
            '.........@@@@@@@@@@@@@..........',
            '.........@@@@@@@@@@@@...........',
            '..........@@@@@@@@@@............',
            '...........@@@@@@@@.............',
        ],
        'N': [
            '................................',
            '................................',
            '................................',
            '................................',
            '.......######+@@....#######++@..',
            '.......#######+@@...#######++@..',
            '......#########+@..########++@..',
            '......##########+@@#######++@...',
            '.....###########+@@#######++@...',
            '.....###########++@#######+@....',
            '.....############+@#######+@....',
            '....#############+@#######+@....',
            '....#######@#############++@....',
            '...#######@@#############++@....',
            '...#######@@#############+@@....',
            '...#######@@@############+@@....',
            '..########@@@############+@@....',
            '..########@@.###########++@.....',
            '..#######@@@..##########+@@.....',
            '.########@@...##########+@@.....',
            '.########@@...#########++@......',
            '.#######@@@....########+@@......',
            '########@@.....########+@@......',
            '########@@......#######+@@......',
            '#######@@@......#######++@......',
            '#######@@.......#######++@......',
            '#######@@........######++@......',
            '######@@@........######++@......',
            '.@@@@@@@@.........@@@@@@@.......',
            '.@@@@@@@..........@@@@@@@.......',
            '@@@@@@@...........@@@@@@........',
            '@@@@@@............@@@@@.........',
        ],
    }


def compile_dragon_logo() -> tuple[dict[int, bytes], list[int]]:
    """Compile the 6-letter (24x4 tile) Zelda II-style DRAGON banner into Title R1 pool."""
    specs = _dragon_letter_specs()
    ch_map = {'.': '0', '@': '1', '+': '2', '#': '3'}
    blank = b'\x00' * 16
    by_bytes: dict[bytes, int] = {blank: TILE_EMPTY}
    tiles: dict[int, bytes] = {}
    next_tid = TITLE_LOGO_POOL_START
    word = 'DRAGON'
    letter_grids: dict[str, list[list[int]]] = {}

    for ch in word:
        rows = specs[ch]
        assert len(rows) == 32 and all(len(r) == 32 for r in rows)
        grid: list[list[int]] = []
        for tr in range(4):
            row_ids: list[int] = []
            for tc in range(4):
                sub = [''.join(ch_map[rows[tr * 8 + y][tc * 8 + x]] for x in range(8)) for y in range(8)]
                raw = encode_tile(sub)
                if raw not in by_bytes:
                    assert next_tid < TITLE_LOGO_POOL_END, (
                        f'DRAGON title logo exceeded {TITLE_LOGO_POOL_END - TITLE_LOGO_POOL_START} tile slots'
                    )
                    by_bytes[raw] = next_tid
                    tiles[next_tid] = raw
                    next_tid += 1
                row_ids.append(by_bytes[raw])
            grid.append(row_ids)
        letter_grids[ch] = grid

    tilemap: list[int] = []
    for tr in range(4):
        for ch in word:
            tilemap.extend(letter_grids[ch][tr])
    assert len(tilemap) == 24 * 4
    return tiles, tilemap


def _build_title_anim_bank(frame: int, barba_art: dict, dragon_tiles: dict[int, bytes], z2_bytes: bytes) -> bytes:
    """Build one 2 KB (128-tile) Title-only R1 bank for animation phase 0..3."""
    bank = bytearray(_build_anim_bank(frame, barba_art, z2_bytes))

    def put_r1(tile_idx: int, raw: bytes) -> None:
        off = (tile_idx - 0x80) * 16
        bank[off : off + 16] = raw

    # Animated twinkling stars across 4 phases (0..3)
    star_a = [
        ['00000000', '00300000', '00000000', '00000000', '00000000', '00000100', '00000000', '00000000'],
        ['00000000', '00200000', '00000000', '00000000', '00000000', '00000200', '00000000', '00000000'],
        ['00000000', '00100000', '00000000', '00000000', '00000000', '00000300', '00000000', '00000000'],
        ['00000000', '00200000', '00000000', '00000000', '00000000', '00000200', '00000000', '00000000'],
    ]
    star_b = [
        ['00000000', '00000000', '00000100', '00000000', '03000000', '00000000', '00000000', '00000000'],
        ['00000000', '00000000', '00000200', '00000000', '01000000', '00000000', '00000000', '00000000'],
        ['00000000', '00000000', '00000300', '00000000', '02000000', '00000000', '00000000', '00000000'],
        ['00000000', '00000000', '00000200', '00000000', '03000000', '00000000', '00000000', '00000000'],
    ]
    star_c = [
        ['00000000', '00000000', '00000000', '00200000', '00000000', '00000000', '00000030', '00000000'],
        ['00000000', '00000000', '00000000', '00300000', '00000000', '00000000', '00000020', '00000000'],
        ['00000000', '00000000', '00000000', '00200000', '00000000', '00000000', '00000010', '00000000'],
        ['00000000', '00000000', '00000000', '00100000', '00000000', '00000000', '00000020', '00000000'],
    ]
    star_d = [
        ['00000000', '00002000', '00033300', '00002000', '00000000', '00000000', '00000000', '00000000'],
        ['00000000', '00000000', '00003000', '00000000', '00000000', '00000000', '00000000', '00000000'],
        ['00000000', '00001000', '00012100', '00001000', '00000000', '00000000', '00000000', '00000000'],
        ['00000000', '00000000', '00002000', '00000000', '00000000', '00000000', '00000000', '00000000'],
    ]
    put_r1(TILE_TITLE_STAR_A, encode_tile(star_a[frame]))
    put_r1(TILE_TITLE_STAR_B, encode_tile(star_b[frame]))
    put_r1(TILE_TITLE_STAR_C, encode_tile(star_c[frame]))
    put_r1(TILE_TITLE_STAR_D, encode_tile(star_d[frame]))

    # Zelda II Carved Palace Stone Borders (Pal 3: 0=black, 1=silver $10, 2=white $30, 3=dark slate $00)
    put_r1(TILE_TITLE_PAL_T, encode_tile([
        '22222222',
        '11131113',
        '11131113',
        '33333333',
        '23222322',
        '13111311',
        '33333333',
        '00000000',
    ]))
    put_r1(TILE_TITLE_PAL_B, encode_tile([
        '00000000',
        '22222222',
        '11131113',
        '11131113',
        '33333333',
        '23222322',
        '13111311',
        '33333333',
    ]))
    put_r1(TILE_TITLE_PAL_L, encode_tile([
        '21332130',
        '21331130',
        '21331130',
        '21333330',
        '21322130',
        '21311130',
        '21311130',
        '21333330',
    ]))
    put_r1(TILE_TITLE_PAL_R, encode_tile(_flip_h([
        '21332130',
        '21331130',
        '21331130',
        '21333330',
        '21322130',
        '21311130',
        '21311130',
        '21333330',
    ])))
    put_r1(TILE_TITLE_PAL_CAP, encode_tile([
        '22222222',
        '21111113',
        '21222213',
        '21233213',
        '21233213',
        '21111113',
        '23333333',
        '33333333',
    ]))
    put_r1(TILE_TITLE_TRIM_L, encode_tile([
        '00000000',
        '00000000',
        '00000000',
        '00022222',
        '01111111',
        '00000000',
        '00000000',
        '00000000',
    ]))
    put_r1(TILE_TITLE_TRIM_M, encode_tile([
        '00000000',
        '00000000',
        '00000000',
        '22222222',
        '11111111',
        '00000000',
        '00000000',
        '00000000',
    ]))
    put_r1(TILE_TITLE_TRIM_R, encode_tile(_flip_h([
        '00000000',
        '00000000',
        '00000000',
        '00022222',
        '01111111',
        '00000000',
        '00000000',
        '00000000',
    ])))
    gems = [
        [
            '00000000',
            '00022000',
            '00211200',
            '02122120',
            '02111120',
            '00211200',
            '00033000',
            '00000000',
        ],
        [
            '00000000',
            '00022000',
            '00222200',
            '02211220',
            '02111120',
            '00211200',
            '00033000',
            '00000000',
        ],
        [
            '00000000',
            '00011000',
            '00122100',
            '01222210',
            '01222210',
            '00111100',
            '00033000',
            '00000000',
        ],
        [
            '00000000',
            '00022000',
            '00211200',
            '02122120',
            '02111120',
            '00211200',
            '00033000',
            '00000000',
        ],
    ]
    put_r1(TILE_TITLE_GEM, encode_tile(gems[frame]))
    put_r1(TILE_TITLE_CREST, encode_tile([
        '00030000',
        '00323000',
        '03232300',
        '32333230',
        '03232300',
        '00323000',
        '00030000',
        '00000000',
    ]))

    for tid, raw in dragon_tiles.items():
        put_r1(tid, raw)

    return bytes(bank)


def build_snake_chr(z2_bytes: bytes, barba_art: dict | None = None) -> bytes:
    """Build the 128 KB (128 x 1 KB banks) MMC3 CHR-ROM for Barba Snake."""
    if barba_art is None:
        barba_art = json.loads((ROOT / 'assets' / 'barba.json').read_text(encoding='utf-8'))

    chr_rom = bytearray(128 * 1024)

    # Banks 0..1 (2 KB R0): static BG tiles
    r0_buf = bytearray(2048)
    for idx, data in _build_static_tiles(z2_bytes).items():
        assert 0 <= idx < 0x80
        r0_buf[idx * 16 : (idx + 1) * 16] = data
    chr_rom[0 : 2048] = r0_buf

    # Banks 2..9 (4 x 2 KB R1 slots): animated lava / torch + static R1 obstacles/pickups
    for phase in range(4):
        base = (2 + phase * 2) * 1024
        chr_rom[base : base + 2048] = _build_anim_bank(phase, barba_art, z2_bytes)

    # Banks 10..13 (4 x 1 KB R2..R5): 8x16 OAM sprites
    chr_rom[10 * 1024 : 14 * 1024] = _build_sprite_bank(barba_art, z2_bytes)

    # Banks 14..21 (4 x 2 KB R1 slots): Title Screen animated R1 (DRAGON logo + stars + Palace trim)
    dragon_tiles, _ = compile_dragon_logo()
    for phase in range(4):
        base = (14 + phase * 2) * 1024
        chr_rom[base : base + 2048] = _build_title_anim_bank(phase, barba_art, dragon_tiles, z2_bytes)

    return bytes(chr_rom)


def _decode_z2_overworld(z2_bytes: bytes, off: int) -> list[list[int]]:
    """Decode a 75x64 RLE Zelda II overworld map at file offset `off`."""
    pos = off
    rows: list[list[int]] = []
    for _ in range(75):
        row: list[int] = []
        while len(row) < 64:
            byte = z2_bytes[pos]
            pos += 1
            row.extend([byte & 0x0F] * ((byte >> 4) + 1))
        rows.append(row)
    return rows


def extract_z2_stage_maps(z2_bytes: bytes) -> bytes:
    """Build 4x140 Zelda II Progression Snake stage maps.

    Cell values: 0 = stage floor (walkable), 1 = road/bridge (walkable),
                 2 = stage wall/obstacle (barrier), 3 = lava (barrier),
                 4 = water (barrier), 5 = forest (walkable),
                 6 = secondary wall/barrier (Palace stone block).
    """
    # Legend: '.' = floor (0), 'f' = forest (5, walkable), '^' = mountain/wall (2), '*' = lava (3), '~' = water (4), '#' = wall2 (6)
    # Continuous 4-connected road/bridge lines (1) are drawn end-to-end below.
    boards = [
        # Stage 0: Hyrule Field (Walkable forest groves + Mountain peaks + Western/Eastern river + Overworld road)
        [
            "..fff.....^^^^",
            "..ff.......^^^",
            "............^^",
            ".....ff.......",
            "~~...ff.......",
            "~~~..........~",
            "~~.....ff...~~",
            ".......ff.....",
            "..............",
            "^^^.......^^^^",
        ],
        # Stage 1: Death Mountain (Jagged mountain passes + volcanic Lava + gravel trail)
        [
            "^^^......**..^",
            "^^.......**..^",
            "^.............",
            "....^^........",
            "....^^........",
            "...........**.",
            "^^.........**.",
            "^^......^^....",
            "^^......^^....",
            "***........^^^",
        ],
        # Stage 2: Palace Halls (Palace stone corner bastions + ornate brick pillars)
        [
            "##..........##",
            "#............#",
            "...^^....^^...",
            "...^^....^^...",
            "..............",
            "..............",
            "...^^....^^...",
            "...^^....^^...",
            "#............#",
            "##..........##",
        ],
        # Stage 3: Great Palace (Teal Orb bastions + Gold brick pillars + Lava moats + Teal brick causeway)
        [
            "##...****...##",
            "#............#",
            "..**......**..",
            "..............",
            "...^......^...",
            "..............",
            "...^......^...",
            "..**......**..",
            "#............#",
            "##...****...##",
        ],
    ]
    road_waypoints = [
        [(3, 0), (6, 4), (8, 9)],
        [(4, 0), (8, 4), (6, 9)],
        [],
        [(3, 0), (6, 4), (9, 9)],
    ]
    char_map = {'.': 0, '=': 0, '^': 2, '*': 3, '~': 4, 'f': 5, '#': 6}
    walkable_vals = (0, 1, 5)

    def _draw_road_line(grid: list[list[int]], waypoints: list[tuple[int, int]]) -> None:
        from collections import deque

        for start, goal in zip(waypoints, waypoints[1:]):
            q = deque([start])
            prev: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
            while q:
                cx, cy = q.popleft()
                if (cx, cy) == goal:
                    break
                for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1)):
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < 14 and 0 <= ny < 10 and grid[ny][nx] in walkable_vals and (nx, ny) not in prev:
                        prev[(nx, ny)] = (cx, cy)
                        q.append((nx, ny))
            if goal not in prev:
                raise AssertionError(f"Unreachable road waypoint {goal} from {start}")
            cur: tuple[int, int] | None = goal
            while cur is not None:
                grid[cur[1]][cur[0]] = 1
                cur = prev[cur]

    out = bytearray()
    for rows, waypoints in zip(boards, road_waypoints):
        assert len(rows) == 10 and all(len(r) == 14 for r in rows)
        grid = [[char_map[ch] for ch in r] for r in rows]

        # Ensure snake spawn runway (3..7, 5) and (7, 3..4) are walkable (preserve path if 1)
        for x in range(3, 8):
            if grid[5][x] in (2, 3, 4, 6):
                grid[5][x] = 0
        for y in (3, 4):
            if grid[y][7] in (2, 3, 4, 6):
                grid[y][7] = 0

        # Flood-fill from (5, 5) to ensure 100% of walkable cells are reachable
        walk = {(x, y) for y in range(10) for x in range(14) if grid[y][x] in walkable_vals}
        seen = {(5, 5)}
        q = [(5, 5)]
        while q:
            cx, cy = q.pop()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = cx + dx, cy + dy
                if (nx, ny) in walk and (nx, ny) not in seen:
                    seen.add((nx, ny))
                    q.append((nx, ny))
        for x, y in walk - seen:
            grid[y][x] = 2

        _draw_road_line(grid, waypoints)

        for y in range(10):
            for x in range(14):
                if grid[y][x] in walkable_vals:
                    deg = sum(
                        1
                        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                        if 0 <= x + dx < 14 and 0 <= y + dy < 10 and grid[y + dy][x + dx] in walkable_vals
                    )
                    if deg < 2:
                        raise AssertionError(f"One-way dead-end at ({x}, {y}) in snake stage map")

        for r in range(10):
            out.extend(grid[r])

    assert len(out) == 4 * 140
    return bytes(out)
