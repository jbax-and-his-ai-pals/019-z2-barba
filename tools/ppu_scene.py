"""Reusable Authentic NES PPU Scene Capture & 2C02 Reference Verification Engine.

Captures real gameplay frames from headless Mesen (`build/barba.nes`) including:
  - 2KB nametables + per-frame nametable patches
  - Deduplicated 1KB CHR banks (`chr_pool`) + per-frame 8-slot `chr_map`
  - 32-byte PPU palette RAM
  - Per-frame scroll / MMC3 parallax split state (`scroll_x`, `sky_scroll_x`, `ow_parallax_line`)
  - Tagged OAM sprites (`role`: 0=actor, 1=rom_ptcl, 10..13=cloud 0..3)
  - Extracted gameplay trigger events (`cloud_destab`, `cloud_pop`, `dust_skid`, `dust_stomp`)
  - Reference `emu.getScreenBuffer()` slice for automated 2C02 pixel-accuracy verification

Cached per-scene in `build/ppu-scenes/<scene_id>.json` keyed by `rom_sha256`.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

import emulator_test  # noqa: E402
from ow_tiles_dashboard import NES_PALETTE  # noqa: E402

ROOT = _TOOLS_DIR.parent
CACHE_DIR = ROOT / "build" / "ppu-scenes"
DEFAULT_ROM = ROOT / "build" / "barba.nes"

SCENE_SPECS: dict[str, dict[str, Any]] = {
    "palace_outdoor": {
        "label": "Palace Entrance (P1)",
        "kind": "palace_outdoor",
        "world": 3,
        "region": 0,
        "num": 1,
        "room": 0,
        "page": 0,
        "clips": ["poof", "dust"],
    },
    "town_sky": {
        "label": "Rauru Town",
        "kind": "town",
        "world": 1,
        "region": 0,
        "num": 1,
        "room": 0,
        "page": 0,
        "clips": ["poof", "dust"],
    },
    "overworld_grass": {
        "label": "Overworld Grass",
        "kind": "ow_grass",
        "world": 0,
        "region": 0,
        "terrain": 5,
        "clips": ["poof", "dust"],
    },
    "palace_brick": {
        "label": "Palace Interior (P6)",
        "kind": "palace_interior",
        "world": 4,
        "region": 2,
        "num": 6,
        "room": 5,
        "page": 0,
        "clips": ["dust"],
    },
    "fw_p5_wall": {
        "label": "Palace 5 Rm 56 — Green False Wall",
        "kind": "false_wall",
        "world": 3,
        "region": 2,
        "num": 5,
        "room": 56,
        "page": 2,
        "x": 592,
        "y": 176,
        "clips": ["idle"],
    },
    "fw_p6_floor": {
        "label": "Palace 6 Rm 43 — Crimson False Floor",
        "kind": "false_wall",
        "world": 4,
        "region": 2,
        "num": 6,
        "room": 43,
        "page": 2,
        "x": 592,
        "y": 176,
        "clips": ["idle"],
    },
    "fw_gp_wall": {
        "label": "Great Palace Rm 16 — Gold False Wall",
        "kind": "false_wall",
        "world": 5,
        "region": 2,
        "num": 7,
        "room": 16,
        "page": 2,
        "x": 624,
        "y": 176,
        "clips": ["idle"],
    },
    "fw_gp_floor": {
        "label": "Great Palace Rm 1 — Gold False Floor",
        "kind": "false_wall",
        "world": 5,
        "region": 2,
        "num": 7,
        "room": 1,
        "page": 1,
        "x": 432,
        "y": 128,
        "clips": ["idle"],
    },
    "fw_gp_ceiling": {
        "label": "Great Palace Rm 11 — Gold False Ceiling",
        "kind": "false_wall",
        "world": 5,
        "region": 2,
        "num": 7,
        "room": 11,
        "page": 1,
        "x": 288,
        "y": 176,
        "clips": ["idle"],
    },
    "lava_p6_ledge": {
        "label": "Palace 6 Lava Ledge",
        "kind": "lava_palace",
        "world": 4,
        "region": 2,
        "num": 6,
        "room": 51,
        "page": 0,
        "clips": ["ledge", "drop", "liquid"],
    },
    "lava_p6_pit": {
        "label": "Palace 6 Full Lava",
        "kind": "lava_palace",
        "world": 4,
        "region": 2,
        "num": 6,
        "room": 58,
        "page": 0,
        "clips": ["ledge", "drop", "liquid"],
    },
    "lava_gp": {
        "label": "Great Palace Lava",
        "kind": "lava_palace",
        "world": 5,
        "region": 2,
        "num": 7,
        "room": 0x1C,
        "page": 0,
        "clips": ["ledge", "drop", "liquid"],
    },
    "lava_swamp": {
        "label": "Overworld Swamp",
        "kind": "lava_swamp",
        "world": 0,
        "region": 0,
        "terrain": 7,
        "room": 47,
        "clips": ["drop", "liquid"],
    },
    "wind_west_grass": {
        "label": "West Hyrule Grass",
        "kind": "ow_grass",
        "world": 0,
        "region": 0,
        "terrain": 5,
        "room": 0,
        "clips": ["wind_idle"],
    },
    "wind_east_grass": {
        "label": "East Hyrule Grass",
        "kind": "ow_grass",
        "world": 0,
        "region": 2,
        "terrain": 5,
        "room": 0,
        "clips": ["wind_idle"],
    },
    "wind_p1_outdoor": {
        "label": "Palace 1 Entrance",
        "kind": "palace_outdoor",
        "world": 3,
        "region": 0,
        "num": 1,
        "room": 0,
        "page": 0,
        "clips": ["wind_idle"],
    },
    "smoke_darunia_west": {
        "label": "Darunia West Cottage (Rm $0F)",
        "kind": "town_smoke",
        "world": 2,
        "region": 2,
        "num": 5,
        "room": 15,
        "page": 3,
        "x": 912,
        "clips": ["smoke_idle"],
    },
    "smoke_darunia_secret": {
        "label": "Darunia Secret Chimney (Rm $10)",
        "kind": "town_smoke",
        "world": 2,
        "region": 2,
        "num": 5,
        "room": 16,
        "page": 3,
        "x": 864,
        "clips": ["smoke_idle"],
    },
    "smoke_darunia_east": {
        "label": "Darunia Multi-Chimney (Rm $11)",
        "kind": "town_smoke",
        "world": 2,
        "region": 2,
        "num": 5,
        "room": 17,
        "page": 1,
        "x": 356,
        "clips": ["smoke_idle"],
    },
}

# Exact cloud tables from src/particles.inc (@cp_spr_y, @cp_spr_x, @cp_enc_x)
_SPR_CLOUD_Y = (56, 39, 89, 72)
_SPR_CLOUD_X = (24, 128, 224, 336)
_ENC_CLOUD_X = (0x20, 0xB0, 0x130, 0x1A0)


def _decode_1kb_chr(chr_bytes: bytes) -> list[list[int]]:
    """Decode 1024 bytes (64 tiles of 8x8 2bpp) into 64-element 0..3 lists."""
    tiles: list[list[int]] = []
    for t in range(64):
        off = t * 16
        px = [0] * 64
        for y in range(8):
            p0 = chr_bytes[off + y]
            p1 = chr_bytes[off + 8 + y]
            row_off = y * 8
            for x in range(8):
                bit = 7 - x
                px[row_off + x] = ((p0 >> bit) & 1) | (((p1 >> bit) & 1) << 1)
        tiles.append(px)
    return tiles


def shift_tile_pair_16(tile_l: list[int], tile_r: list[int], row_shifts: list[int]) -> tuple[list[int], list[int]]:
    """Circularly shift a 16x8 tile pair per scanline (positive = right), matching build.py _ripple_r1."""
    out_l = [0] * 64
    out_r = [0] * 64
    for y in range(8):
        s = row_shifts[y] if y < len(row_shifts) else 0
        row_off = y * 8
        for x in range(16):
            src_x = (x - s) % 16
            val = tile_l[row_off + src_x] if src_x < 8 else tile_r[row_off + src_x - 8]
            if x < 8:
                out_l[row_off + x] = val
            else:
                out_r[row_off + x - 8] = val
    return out_l, out_r


def render_ppu_frame(
    scene: dict[str, Any],
    frame_idx: int = 0,
    clip_name: str | None = None,
    *,
    crop_y: int = 32,
    crop_h: int = 192,
) -> list[int]:
    """Reference NES 2C02 compositor returning 256*crop_h NES palette indices (0..63)."""
    if clip_name is None:
        clip_name = next(iter(scene["clips"]))
    clip = scene["clips"][clip_name]
    fr = clip["frames"][frame_idx]

    nt = bytearray(base64.b64decode(clip["nametables"]))
    for i in range(frame_idx + 1):
        for off, val in clip["frames"][i].get("nt_patches", []):
            if 0 <= off < 2048:
                nt[off] = val

    chr_banks = [_decode_1kb_chr(base64.b64decode(b64)) for b64 in scene["chr_pool"]]
    chr_map = fr["chr_map"]
    pal = scene["palette"]

    w = 256
    out = [pal[0] & 0x3F] * (w * crop_h)
    bg_opaque = bytearray(w * crop_h)

    scroll_x = fr["scroll_x"]
    sky_scroll_x = fr.get("sky_scroll_x", 0)
    ow_line = fr.get("ow_parallax_line", 0)

    # 1. Background nametables (horizontal mirroring: $2000=0..1023, $2400=1024..2047)
    for sy in range(crop_h):
        y = crop_y + sy
        sx_base = sky_scroll_x if (ow_line > 32 and y < ow_line) else scroll_x
        ty = (y >> 3) & 31
        py = y & 7
        attr_row = (ty >> 2) * 8
        row_out = sy * w
        for x in range(w):
            wx = (sx_base + x) & 0x1FF
            nt_idx = (wx >> 8) & 1
            tx = (wx >> 3) & 31
            px = wx & 7
            nt_base = nt_idx * 1024
            tile_id = nt[nt_base + ty * 32 + tx]
            attr_byte = nt[nt_base + 960 + attr_row + (tx >> 2)]
            shift = ((ty & 2) << 1) | (tx & 2)
            pal_idx = (attr_byte >> shift) & 3
            bank_slot = tile_id >> 6
            tile_in_bank = tile_id & 0x3F
            c = chr_banks[chr_map[bank_slot]][tile_in_bank][py * 8 + px]
            if c != 0:
                bg_opaque[row_out + x] = 1
                out[row_out + x] = pal[pal_idx * 4 + c] & 0x3F

    # 2. 8x16 OAM sprites in index order 0..N-1
    spr_drawn = bytearray(w * crop_h)
    for spr in fr["oam"]:
        oy, tile, attr, ox = spr[0], spr[1], spr[2], spr[3]
        scr_y = oy + 1
        if scr_y >= crop_y + crop_h or scr_y + 16 <= crop_y:
            continue
        pt_base = 4 if (tile & 1) else 0
        top_tile = tile & 0xFE
        hflip = (attr & 0x40) != 0
        vflip = (attr & 0x80) != 0
        behind_bg = (attr & 0x20) != 0
        pal_base = 16 + (attr & 3) * 4

        for py in range(16):
            y = scr_y + py
            if y < crop_y or y >= crop_y + crop_h:
                continue
            sy = y - crop_y
            src_py = (15 - py) if vflip else py
            t_id = top_tile + (1 if src_py >= 8 else 0)
            tile_px = chr_banks[chr_map[pt_base + (t_id >> 6)]][t_id & 0x3F]
            tile_row = (src_py & 7) * 8
            row_out = sy * w
            for px in range(8):
                x = ox + px
                if x < 0 or x >= w:
                    continue
                p_idx = row_out + x
                if spr_drawn[p_idx]:
                    continue
                src_px = (7 - px) if hflip else px
                c = tile_px[tile_row + src_px]
                if c == 0:
                    continue
                spr_drawn[p_idx] = 1
                if behind_bg and bg_opaque[p_idx]:
                    continue
                out[p_idx] = pal[pal_base + c] & 0x3F

    return out


def verify_scene_against_ref(scene: dict[str, Any]) -> tuple[float, int, int]:
    """Compare rendered PPU frame against Mesen's captured `ref_rgb` buffer."""
    ref = scene.get("ref")
    if not ref:
        return 0.0, 0, 0
    clip_name = ref["clip"]
    frame_idx = ref["frame"]
    rendered = render_ppu_frame(scene, frame_idx=frame_idx, clip_name=clip_name, crop_y=32, crop_h=192)
    ref_bytes = base64.b64decode(ref["rgb_b64"])
    # Build RGB -> NES palette index map using Mesen's own palette RGBs if present, else NES_PALETTE
    total = len(rendered)
    matches = 0
    seen_rgb: dict[int, tuple[int, int, int]] = {}
    for i, pal_idx in enumerate(rendered):
        rr, gg, bb = ref_bytes[i * 3], ref_bytes[i * 3 + 1], ref_bytes[i * 3 + 2]
        prev = seen_rgb.get(pal_idx)
        if prev is None:
            r0, g0, b0 = NES_PALETTE[pal_idx]
            if abs(r0 - rr) <= 40 and abs(g0 - gg) <= 40 and abs(b0 - bb) <= 40:
                seen_rgb[pal_idx] = (rr, gg, bb)
                matches += 1
        elif prev == (rr, gg, bb):
            matches += 1
    pct = (matches / total) * 100.0 if total else 0.0
    return pct, matches, total


def _build_lua_script(scene_ids: list[str], out_dir: Path) -> str:
    """Generate a single-run headless Mesen Lua script capturing all requested scenes."""
    order_lua = "{" + ",".join(json.dumps(s) for s in scene_ids) + "}"
    out_dir_str = json.dumps(out_dir.as_posix())

    # Note: no literal newlines inside '...' in Lua!
    return f"""
dofile(TEST_DIR..'/newgame.lua')
local mem = emu.memType.nesMemory
local ppu = emu.memType.nesPpuMemory
local palRam = emu.memType.nesPaletteRam
local oamRam = emu.memType.nesSpriteRam
local function r(a) return emu.read(a, mem) end
local function w(a, v) emu.write(a, v, mem) end

local OUT_DIR = {out_dir_str}
local ORDER = {order_lua}

-- Minimal JSON stringifier for flat tables/arrays
local function jsonStr(s)
    return '"'..tostring(s):gsub('\\\\', '\\\\\\\\'):gsub('"', '\\\\"')..'"'
end

local B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
local function b64encode(data)
    local out = {{}}
    local len = #data
    for i = 1, len, 3 do
        local a = data:byte(i)
        local b = (i + 1 <= len) and data:byte(i + 1) or 0
        local c = (i + 2 <= len) and data:byte(i + 2) or 0
        local n = (a << 16) | (b << 8) | c
        out[#out + 1] = B64:sub(((n >> 18) & 63) + 1, ((n >> 18) & 63) + 1)
        out[#out + 1] = B64:sub(((n >> 12) & 63) + 1, ((n >> 12) & 63) + 1)
        out[#out + 1] = (i + 1 <= len) and B64:sub(((n >> 6) & 63) + 1, ((n >> 6) & 63) + 1) or '='
        out[#out + 1] = (i + 2 <= len) and B64:sub((n & 63) + 1, (n & 63) + 1) or '='
    end
    return table.concat(out)
end

local function clearActors()
    for s = 0, 5 do
        if r(0xB6 + s) == 1 and r(0xA1 + s) ~= 0x02 then w(0xB6 + s, 0) end
    end
end

local function upgraded()
    w(0x700, 9)
    w(0x777, 4); w(0x778, 8); w(0x779, 8)
    w(0x783, 8); w(0x784, 8); w(0x773, 255); w(0x774, 255)
    for a = 0x77B, 0x782 do w(a, 1) end
    for a = 0x785, 0x78C do w(a, 1) end
    w(0x793, 9); w(0x796, 0x14)
    w(0x76F, 0); w(0x749, 7); w(0x74A, 0)
    w(0x770, 0xFF); w(0x771, 0xFF)
end

local function enterPalace(world, region, num, room, page)
    upgraded()
    local code = ({{[1]=0,[2]=1,[3]=2,[4]=0,[5]=0,[6]=1,[7]=2}})[num] or 0
    w(0xB5, 1); w(0x707, world); w(0x706, region)
    w(0x70A, region == 2 and 2 or 0); w(0x769, world == 3 and 3 or 4)
    w(0x561, room); w(0x568, num - 1); w(0x56B, num); w(0x56C, num == 6 and 1 or 0)
    w(0x748, 0x34 + code)
    w(0x701, 0); w(0x75C, page or 0); w(0x704, 0)
    w(0x736, 0); w(0x73D, 0); w(0x726, 1)
end

local function enterTown(world, region, num, room, page)
    upgraded()
    w(0xB5, 1); w(0x707, world); w(0x706, region); w(0x70A, 0); w(0x769, 3)
    w(0x56B, 0); w(0x561, room or 0); w(0x568, 0); w(0x56C, 0)
    w(0x701, 0); w(0x75C, page or 0); w(0x704, 0)
    w(0x736, 0); w(0x73D, 0); w(0x726, 1); w(0x748, 0x2C)
end

local function enterTownSmoke(world, region, num, room, page)
    upgraded()
    w(0xB5, 1); w(0x707, world); w(0x706, region); w(0x70A, region == 2 and 2 or 0); w(0x769, 3)
    w(0x56B, num); w(0x561, room); w(0x568, 0); w(0x56C, 0)
    w(0x701, 0); w(0x75C, page); w(0x704, 0)
    w(0x73, 33); w(0x74, 3)
    w(0x736, 0); w(0x73D, 0); w(0x726, 1)
    w(0x748, num == 6 and 0x31 or (0x2C + (num % 4) * 2))
end

local function enterGrass(terrain, region, room)
    w(0x707, 0); w(0x706, region or 0); w(0x769, (region == 2) and 2 or 1)
    w(0x561, room or 0); w(0x568, 0); w(0x56B, 0); w(0x56C, 0)
    w(0x701, 0); w(0x75C, 0); w(0x704, 0)
    w(0x748, 0xFF); w(0x563, terrain or 5); w(0x736, 0); w(0x73D, 0); w(0x726, 1)
    w(0x774, 255); w(0x784, 8)
end

local function enterSwamp()
    w(0x707, 0); w(0x706, 0); w(0x70A, 0); w(0x769, 1)
    w(0x561, 47); w(0x568, 0); w(0x56B, 0); w(0x56C, 0)
    w(0x701, 0); w(0x75C, 0); w(0x704, 0)
    w(0x73, 25); w(0x74, 15)
    w(0x748, 0xFF); w(0x563, 7); w(0x736, 0); w(0x73D, 0); w(0x726, 1)
    w(0x796, 0x14)
end

-- Simple lookup table built from ORDER
local SCENE_PARAMS = {{
    palace_outdoor = {{kind='palace_outdoor', world=3, region=0, num=1, room=0, page=0, clips={{'poof','dust'}}}},
    town_sky       = {{kind='town', world=1, region=0, num=1, room=0, page=0, clips={{'poof','dust'}}}},
    overworld_grass= {{kind='ow_grass', world=0, region=0, terrain=5, clips={{'poof','dust'}}}},
    palace_brick   = {{kind='palace_interior', world=4, region=2, num=6, room=5, page=0, clips={{'dust'}}}},
    fw_p5_wall     = {{kind='false_wall', world=3, region=2, num=5, room=56, page=2, x=592, y=176, clips={{'idle'}}}},
    fw_p6_floor    = {{kind='false_wall', world=4, region=2, num=6, room=43, page=2, x=592, y=176, clips={{'idle'}}}},
    fw_gp_wall     = {{kind='false_wall', world=5, region=2, num=7, room=16, page=2, x=624, y=176, clips={{'idle'}}}},
    fw_gp_floor    = {{kind='false_wall', world=5, region=2, num=7, room=1,  page=1, x=432, y=128, clips={{'idle'}}}},
    fw_gp_ceiling  = {{kind='false_wall', world=5, region=2, num=7, room=11, page=1, x=288, y=176, clips={{'idle'}}}},
    lava_p6_ledge  = {{kind='lava_palace', world=4, region=2, num=6, room=51, page=0, clips={{'ledge','drop','liquid'}}}},
    lava_p6_pit    = {{kind='lava_palace', world=4, region=2, num=6, room=58, page=0, clips={{'ledge','drop','liquid'}}}},
    lava_gp        = {{kind='lava_palace', world=5, region=2, num=7, room=28, page=0, clips={{'ledge','drop','liquid'}}}},
    lava_swamp     = {{kind='lava_swamp', world=0, region=0, terrain=7, clips={{'drop','liquid'}}}},
    wind_west_grass= {{kind='ow_grass', world=0, region=0, terrain=5, room=0, clips={{'wind_idle'}}}},
    wind_east_grass= {{kind='ow_grass', world=0, region=2, terrain=5, room=0, clips={{'wind_idle'}}}},
    wind_p1_outdoor= {{kind='palace_outdoor', world=3, region=0, num=1, room=0, page=0, clips={{'wind_idle'}}}},
    smoke_darunia_west= {{kind='town_smoke', world=2, region=2, num=5, room=15, page=3, x=912, clips={{'smoke_idle'}}}},
    smoke_darunia_secret= {{kind='town_smoke', world=2, region=2, num=5, room=16, page=3, x=864, clips={{'smoke_idle'}}}},
    smoke_darunia_east= {{kind='town_smoke', world=2, region=2, num=5, room=17, page=1, x=356, clips={{'smoke_idle'}}}},
}}

local function setupScene(sid)
    local sp = SCENE_PARAMS[sid]
    if sp.kind == 'palace_outdoor' or sp.kind == 'palace_interior' or sp.kind == 'false_wall' or sp.kind == 'lava_palace' then
        enterPalace(sp.world, sp.region, sp.num, sp.room, sp.page)
    elseif sp.kind == 'town' then
        enterTown(sp.world, sp.region, sp.num, sp.room, sp.page)
    elseif sp.kind == 'town_smoke' then
        enterTownSmoke(sp.world, sp.region, sp.num, sp.room, sp.page)
    elseif sp.kind == 'ow_grass' then
        enterGrass(sp.terrain, sp.region, sp.room)
    elseif sp.kind == 'lava_swamp' then
        enterSwamp()
    end
end

local frame = 0
local base = nil
local sceneIdx = 1
local clipIdx = 1
local state = 'boot' -- boot, wait_room, record, done
local age = 0
local recFrame = 0

local chrPool = {{}}
local chrMapLookup = {{}}
local function getChrId(bytes)
    local id = chrMapLookup[bytes]
    if not id then
        id = #chrPool
        chrPool[id + 1] = b64encode(bytes)
        chrMapLookup[bytes] = id
    end
    return id
end

local scenePalette = nil
local refCapture = nil
local sceneChimneys = nil
local clipsOut = {{}}
local curClip = nil
local prevNt = nil

local function readNt2048()
    local t = {{}}
    for i = 0, 2047 do t[i + 1] = string.char(emu.read(0x2000 + i, ppu)) end
    return table.concat(t)
end

local function readChr1KB(slot)
    local baseAddr = slot * 1024
    local t = {{}}
    for i = 0, 1023 do t[i + 1] = string.char(emu.read(baseAddr + i, ppu)) end
    return table.concat(t)
end

local function captureRefBuffer(clipName, fIdx)
    local px = emu.getScreenBuffer()
    local t = {{}}
    for y = 32, 223 do
        local rowBase = y * 256 + 1
        for x = 0, 255 do
            local c = px[rowBase + x]
            t[#t + 1] = string.char((c >> 16) & 0xFF, (c >> 8) & 0xFF, c & 0xFF)
        end
    end
    refCapture = {{clip = clipName, frame = fIdx, rgb_b64 = b64encode(table.concat(t))}}
end

local function writeSceneJson(sid)
    local parts = {{}}
    parts[#parts + 1] = '{{"id":'..jsonStr(sid)
    parts[#parts + 1] = ',"palette":['..table.concat(scenePalette, ',')..']'
    local poolStrs = {{}}
    for i = 1, #chrPool do poolStrs[i] = jsonStr(chrPool[i]) end
    parts[#parts + 1] = ',"chr_pool":['..table.concat(poolStrs, ',')..']'
    if refCapture then
        parts[#parts + 1] = ',"ref":{{"clip":'..jsonStr(refCapture.clip)..',"frame":'..refCapture.frame..',"rgb_b64":'..jsonStr(refCapture.rgb_b64)..'}}'
    end
    if sceneChimneys then
        local chStrs = {{}}
        for _, ch in ipairs(sceneChimneys) do
            chStrs[#chStrs + 1] = string.format('{{"x":%d,"y":%d}}', ch.x, ch.y)
        end
        parts[#parts + 1] = ',"chimneys":['..table.concat(chStrs, ',')..']'
    end
    parts[#parts + 1] = ',"clips":{{'
    local cList = {{}}
    for cname, cdata in pairs(clipsOut) do
        local fStrs = {{}}
        for _, fr in ipairs(cdata.frames) do
            local pStrs = {{}}
            for _, p in ipairs(fr.nt_patches) do pStrs[#pStrs + 1] = '['..p[1]..','..p[2]..']' end
            local oStrs = {{}}
            for _, o in ipairs(fr.oam) do oStrs[#oStrs + 1] = '['..o[1]..','..o[2]..','..o[3]..','..o[4]..']' end
            local ptStrs = {{}}
            for _, pt in ipairs(fr.ptcl) do ptStrs[#ptStrs + 1] = '['..pt[1]..','..pt[2]..','..pt[3]..','..pt[4]..','..pt[5]..','..pt[6]..']' end
            fStrs[#fStrs + 1] = string.format(
                '{{"scroll_x":%d,"sky_scroll_x":%d,"ow_parallax_line":%d,"cam_x":%d,"drift_x":%d,"drift_nt":%d,"fx_cloud_poof":%d,"fx_false_near":%d,"barba_x":%d,"barba_y":%d,"barba_dir":%d,"barba_air":%d,"chr_map":[%s],"nt_patches":[%s],"oam":[%s],"ptcl":[%s]}}',
                fr.scroll_x, fr.sky_scroll_x, fr.ow_parallax_line, fr.cam_x, fr.drift_x, fr.drift_nt,
                fr.fx_cloud_poof, fr.fx_false_near, fr.barba_x, fr.barba_y, fr.barba_dir, fr.barba_air,
                table.concat(fr.chr_map, ','), table.concat(pStrs, ','), table.concat(oStrs, ','), table.concat(ptStrs, ',')
            )
        end
        cList[#cList + 1] = jsonStr(cname)..':{{"nametables":'..jsonStr(cdata.nametables)..',"frames":['..table.concat(fStrs, ',')..']}}'
    end
    parts[#parts + 1] = table.concat(cList, ',')..'}}}}'
    local f = assert(io.open(OUT_DIR..'/'..sid..'.json', 'w'))
    f:write(table.concat(parts))
    f:close()
end

local ntShadow = nil
local prevCamX = nil
local prevPoof = nil
local prevLavaBank = nil
local pendingStart = false

local function startNextClip()
    local sid = ORDER[sceneIdx]
    if not sid then
        state = 'done'
        stopScenario(0)
        return
    end
    local sp = SCENE_PARAMS[sid]
    local cname = sp.clips[clipIdx]
    if not cname then
        writeSceneJson(sid)
        sceneIdx = sceneIdx + 1
        clipIdx = 1
        chrPool = {{}}; chrMapLookup = {{}}; scenePalette = nil; refCapture = nil; sceneChimneys = nil; clipsOut = {{}}
        startNextClip()
        return
    end
    assert(emu.loadSavestate(base))
    setupScene(sid)
    state = 'wait_room'
    age = 0
    recFrame = 0
end

local function getClipInput(sid, cname, rf)
    if cname == 'idle' or cname == 'ledge' or cname == 'liquid' or cname == 'wind_idle' or cname == 'smoke_idle' then return {{}} end
    if cname == 'drop' then
        return (rf >= 8 and rf < 56) and {{right = true}} or {{}}
    end
    if cname == 'poof' then
        if rf < 16 then return {{right = true}}
        elseif rf >= 16 and rf < 44 then return {{a = true, up = true, b = (rf >= 20 and rf < 24) or (rf >= 30 and rf < 34)}}
        else return {{}} end
    elseif cname == 'dust' then
        if rf < 32 then return {{right = true}}
        elseif rf < 68 then return {{left = true}}
        elseif rf < 86 then return {{right = true, a = true}}
        else return {{}} end
    end
    return {{}}
end

local function clipLength(sid, cname)
    if cname == 'idle' or cname == 'ledge' or cname == 'liquid' then return 64 end
    if cname == 'wind_idle' or cname == 'smoke_idle' then return 128 end
    if cname == 'drop' then return 110 end
    if cname == 'poof' then return 96 end
    return 130
end

emu.addEventCallback(function()
    if state == 'boot' then
        emu.setInput(newGameInput(frame), 0)
    elseif state == 'record' then
        local sid = ORDER[sceneIdx]
        local cname = SCENE_PARAMS[sid].clips[clipIdx]
        emu.setInput(getClipInput(sid, cname, recFrame), 0)
    else
        emu.setInput({{}}, 0)
    end
end, emu.eventType.inputPolled)

emu.addMemoryCallback(function()
    if state == 'boot' and frame >= 1050 then
        base = emu.createSavestate()
        startNextClip()
    elseif pendingStart then
        pendingStart = false
        startNextClip()
    end
end, emu.callbackType.exec, 0xC07B)

emu.addEventCallback(function()
    frame = frame + 1
    if state == 'wait_room' then
        age = age + 1
        assert(age < 300, 'wait_room timeout: '..tostring(ORDER[sceneIdx])..' r736='..r(0x736))
        local sid = ORDER[sceneIdx]
        local sp = SCENE_PARAMS[sid]
        local cname = sp.clips[clipIdx]
        if cname == 'wind_idle' or cname == 'smoke_idle' then clearActors() end
        if age == 80 then
            if sp.kind == 'false_wall' then
                w(0x3B, math.floor(sp.x / 256)); w(0x4D, sp.x % 256); w(0x29, sp.y)
                w(0x57D, 0); w(0x479, 0)
            elseif sp.kind == 'palace_interior' then
                w(0x3B, 0); w(0x4D, 48); w(0x57D, 0); w(0x479, 0)
            elseif sp.kind == 'palace_outdoor' then
                w(0x3B, 0); w(0x4D, 160); w(0x57D, 0); w(0x479, 0)
            elseif sp.kind == 'town' then
                w(0x3B, 0); w(0x4D, 160); w(0x57D, 0); w(0x479, 0)
            elseif sp.kind == 'town_smoke' then
                w(0x3B, math.floor(sp.x / 256)); w(0x4D, sp.x % 256); w(0x57D, 0); w(0x479, 0)
            elseif sp.kind == 'ow_grass' then
                w(0x57D, 0); w(0x479, 0)
            elseif sp.kind == 'lava_palace' then
                if cname == 'liquid' then
                    w(0x3B, 0); w(0x4D, 176); w(0x57D, 0); w(0x479, 0)
                else
                    w(0x3B, 0); w(0x4D, 112); w(0x57D, 0); w(0x479, 0)
                end
            elseif sp.kind == 'lava_swamp' then
                if cname == 'liquid' then
                    w(0x3B, 0); w(0x4D, 140); w(0x57D, 0); w(0x479, 0)
                else
                    w(0x3B, 0); w(0x4D, 64); w(0x57D, 0); w(0x479, 0)
                end
            end
            clearActors()
        elseif age >= (sp.kind == 'town_smoke' and 140 or 110) and r(0x736) == 0x0B then
            clearActors()
            if sp.kind == 'false_wall' or cname == 'wind_idle' or cname == 'smoke_idle' then w(0x12, 0) end
            state = 'record'
            recFrame = 0
            curClip = {{frames = {{}}}}
            ntShadow = nil
            prevCamX = nil
            prevPoof = nil
            prevLavaBank = nil
        end
    elseif state == 'record' then
        local sid = ORDER[sceneIdx]
        local sp = SCENE_PARAMS[sid]
        local cname = sp.clips[clipIdx]
        if cname == 'wind_idle' or cname == 'smoke_idle' then clearActors() end
        if not sceneChimneys and sp.kind == 'town_smoke' then
            sceneChimneys = {{}}
            local cnt = math.min(r(0x6342), 4)
            for i = 0, cnt - 1 do
                sceneChimneys[#sceneChimneys + 1] = {{
                    x = r(0x6347 + i) * 256 + r(0x6343 + i),
                    y = r(0x634B + i),
                }}
            end
        end

        if not scenePalette then
            scenePalette = {{}}
            for i = 0, 31 do scenePalette[i + 1] = emu.read(i, palRam) & 0x3F end
        end

        local camX = r(0x072A) * 256 + r(0x072C)
        local curPoof = r(0x694C)
        local curLavaBank = r(0x64EF)
        local patches = {{}}
        if recFrame == 0 then
            local ntNow = readNt2048()
            curClip.nametables = b64encode(ntNow)
            ntShadow = {{}}
            for i = 1, 2048 do ntShadow[i] = ntNow:byte(i) end
        elseif camX ~= prevCamX or (sp.kind == 'ow_grass' and cname == 'poof' and curPoof ~= prevPoof) then
            for i = 0, 2047 do
                local v = emu.read(0x2000 + i, ppu)
                if v ~= ntShadow[i + 1] then
                    patches[#patches + 1] = {{i, v}}
                    ntShadow[i + 1] = v
                end
            end
        end
        prevCamX = camX
        prevPoof = curPoof

        local chrMap
        if recFrame == 0 or (recFrame % 4) == 0 or curLavaBank ~= prevLavaBank then
            chrMap = {{}}
            for slot = 0, 7 do chrMap[slot + 1] = getChrId(readChr1KB(slot)) end
            curClip.lastChrMap = chrMap
        else
            chrMap = curClip.lastChrMap
        end
        prevLavaBank = curLavaBank

        local owLine = r(0x64EE)
        local scrollX, skyScrollX = 0, 0
        if owLine > 32 then
            skyScrollX = (r(0x64E0) & 1) * 256 + r(0x64DC)
            scrollX = (r(0x64E1) & 1) * 256 + r(0x64DD)
        else
            scrollX = (r(0x0746) & 1) * 256 + r(0xFD)
        end

        local oam = {{}}
        for i = 0, 63 do
            local b = i * 4
            local oy = emu.read(b, oamRam)
            if oy < 0xEF then
                oam[#oam + 1] = {{oy, emu.read(b + 1, oamRam), emu.read(b + 2, oamRam), emu.read(b + 3, oamRam)}}
            end
        end

        local ptcl = {{}}
        for i = 0, 7 do
            local k = r(0x68A0 + i)
            if k ~= 0 then
                ptcl[#ptcl + 1] = {{k, r(0x68A8 + i), r(0x68B8 + i) * 256 + r(0x68B0 + i), r(0x68C0 + i), r(0x68D8 + i), r(0x68C8 + i)}}
            end
        end

        curClip.frames[#curClip.frames + 1] = {{
            scroll_x = scrollX,
            sky_scroll_x = skyScrollX,
            ow_parallax_line = owLine,
            cam_x = r(0x072A) * 256 + r(0x072C),
            drift_x = r(0x64FC),
            drift_nt = r(0x64FD),
            fx_cloud_poof = r(0x694C),
            fx_false_near = r(0x694B),
            barba_x = r(0x3B) * 256 + r(0x4D),
            barba_y = r(0x29),
            barba_dir = r(0x9F),
            barba_air = r(0x0479),
            chr_map = chrMap,
            nt_patches = patches,
            oam = oam,
            ptcl = ptcl,
        }}

        if not refCapture and recFrame == 12 then
            captureRefBuffer(cname, recFrame)
        end

        recFrame = recFrame + 1
        if recFrame >= clipLength(sid, cname) then
            clipsOut[cname] = curClip
            clipIdx = clipIdx + 1
            state = 'transition'
            pendingStart = true
        end
    end
end, emu.eventType.endFrame)
"""


def _postprocess_scene(scene: dict[str, Any], rom_sha: str) -> dict[str, Any]:
    """Tag OAM sprites with roles and extract gameplay trigger events."""
    spec = SCENE_SPECS[scene["id"]]
    kind = spec["kind"]
    scene["rom_sha256"] = rom_sha
    scene["label"] = spec["label"]
    scene["kind"] = kind
    scene["nes_palette"] = NES_PALETTE

    cloud_tiles = {0x8D, 0x8F, 0x91} if kind in ("town", "town_smoke") else {0xC1, 0xC3, 0xC5}

    for cname, clip in scene["clips"].items():
        events: dict[str, Any] = {
            "cloud_destab": None,
            "cloud_pop": None,
            "dust_skid": [],
            "dust_stomp": [],
        }
        prev_poof = 0
        prev_dir = None
        prev_air = 0
        air_frames = 0

        for f_idx, fr in enumerate(clip["frames"]):
            cam_x = fr["cam_x"]
            ptcl_sigs = set()
            for p_kind, _tmr, px, py, ptile, _pvx in fr["ptcl"]:
                if (p_kind == 2 and ptile == 0x7B) or p_kind == 4 or p_kind == 7 or (p_kind == 6 and ptile == 0x51):
                    ptcl_sigs.add((py, (px - cam_x) & 0xFF, ptile | 1))

            tagged_oam = []
            for oy, otile, oattr, ox in fr["oam"]:
                role = 0
                if (oy, ox, otile) in ptcl_sigs:
                    role = 1
                elif kind == "town_smoke" and (oattr & 0x20) != 0 and otile in {0x93, 0xB3, 0xB5}:
                    role = 2
                elif (oattr & 0x20) != 0 and otile in cloud_tiles:
                    for ci, cy in enumerate(_SPR_CLOUD_Y):
                        if oy == cy:
                            role = 10 + ci
                            break
                tagged_oam.append([oy, otile, oattr, ox, role])
            fr["oam"] = tagged_oam

            poof = fr["fx_cloud_poof"]
            if poof != prev_poof:
                sky_scroll = ((cam_x >> 1) + (fr["drift_nt"] & 1) * 256 + fr["drift_x"]) % 512
                for ci in range(4):
                    if (poof & (1 << (4 + ci))) and not (prev_poof & (1 << (4 + ci))) and events["cloud_destab"] is None:
                        cx_table = _ENC_CLOUD_X if kind == "ow_grass" else _SPR_CLOUD_X
                        scr_x = (cx_table[ci] - sky_scroll) % 512
                        if scr_x >= 256:
                            scr_x -= 512
                        cy = (0x20 if (kind == "ow_grass" and ci in (0, 2)) else (0x30 if kind == "ow_grass" else _SPR_CLOUD_Y[ci]))
                        events["cloud_destab"] = {
                            "frame": f_idx,
                            "cloud_idx": ci,
                            "world_x": cam_x + scr_x,
                            "y": cy,
                            "is_bg": kind == "ow_grass",
                        }
                    if (poof & (1 << ci)) and not (prev_poof & (1 << ci)) and events["cloud_pop"] is None:
                        cx_table = _ENC_CLOUD_X if kind == "ow_grass" else _SPR_CLOUD_X
                        scr_x = (cx_table[ci] - sky_scroll) % 512
                        if scr_x >= 256:
                            scr_x -= 512
                        cy = (0x20 if (kind == "ow_grass" and ci in (0, 2)) else (0x30 if kind == "ow_grass" else _SPR_CLOUD_Y[ci]))
                        events["cloud_pop"] = {
                            "frame": f_idx,
                            "cloud_idx": ci,
                            "world_x": cam_x + scr_x,
                            "y": cy,
                            "is_bg": kind == "ow_grass",
                            "nt_patches": fr["nt_patches"] if kind == "ow_grass" else [],
                        }
            prev_poof = poof

            bdir = fr["barba_dir"]
            bair = fr["barba_air"]
            if prev_dir is not None and bdir != prev_dir and bair == 0:
                events["dust_skid"].append({
                    "frame": f_idx,
                    "world_x": fr["barba_x"],
                    "y": fr["barba_y"],
                    "kick_dir": -1 if bdir == 1 else 1,
                })
            prev_dir = bdir

            if bair != 0:
                air_frames += 1
            else:
                if prev_air != 0 and air_frames >= 6:
                    events["dust_stomp"].append({
                        "frame": f_idx,
                        "world_x": fr["barba_x"],
                        "y": fr["barba_y"],
                    })
                air_frames = 0
            prev_air = bair

            fr.pop("ptcl", None)

        events["liquid_entry_frame"] = None
        if cname == "drop":
            for f_idx, fr in enumerate(clip["frames"]):
                if fr["barba_y"] >= 166:
                    events["liquid_entry_frame"] = f_idx
                    break
        if kind in ("lava_palace", "lava_swamp") and clip["frames"]:
            nt = base64.b64decode(clip["nametables"])
            sx = clip["frames"][0]["scroll_x"]
            liq_xs = []
            for x in range(0, 256, 8):
                wx = (sx + x) & 0x1FF
                nt_idx = (wx >> 8) & 1
                tx = (wx >> 3) & 31
                tid = nt[nt_idx * 1024 + 21 * 32 + tx]
                if tid in (0x98, 0x99):
                    liq_xs.append(x)
            events["liquid_columns"] = [min(liq_xs), max(liq_xs) + 8] if liq_xs else [128, 256]

        clip["events"] = events
    return scene


def capture_scenes(scene_ids: list[str], rom_path: Path = DEFAULT_ROM, force: bool = False) -> dict[str, dict[str, Any]]:
    """Load cached scenes if valid for `rom_path`, otherwise capture missing/stale ones via Mesen."""
    if not rom_path.exists():
        raise FileNotFoundError(f"ROM not found: {rom_path}")
    rom_sha = hashlib.sha256(rom_path.read_bytes()).hexdigest()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    loaded: dict[str, dict[str, Any]] = {}
    missing: list[str] = []
    for sid in scene_ids:
        p = CACHE_DIR / f"{sid}.json"
        if not force and p.exists():
            try:
                obj = json.loads(p.read_text(encoding="utf-8"))
                if obj.get("rom_sha256") == rom_sha:
                    loaded[sid] = obj
                    continue
            except Exception:
                pass
        missing.append(sid)

    if missing:
        lua_path = ROOT / "build" / "ppu-scene-capture.lua"
        lua_path.write_text(_build_lua_script(missing, CACHE_DIR), encoding="utf-8")
        rc = emulator_test.run(lua_path, rom_path, timeout=180)
        if rc != 0:
            raise RuntimeError(f"Mesen PPU scene capture failed with exit code {rc}")
        for sid in missing:
            p = CACHE_DIR / f"{sid}.json"
            obj = json.loads(p.read_text(encoding="utf-8"))
            obj = _postprocess_scene(obj, rom_sha)
            p.write_text(json.dumps(obj, separators=(",", ":")), encoding="utf-8")
            loaded[sid] = obj

    return loaded


def load_or_capture_scenes(scene_ids: list[str], rom_path: Path = DEFAULT_ROM, force: bool = False) -> dict[str, dict[str, Any]]:
    """Convenience wrapper for dashboard builders."""
    return capture_scenes(scene_ids, rom_path=rom_path, force=force)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="Capture all registered scenes")
    parser.add_argument("--scenes", nargs="+", help="Specific scene IDs to capture")
    parser.add_argument("--force", action="store_true", help="Force re-capture even if cached")
    parser.add_argument("--verify", action="store_true", help="Verify 2C02 renderer against Mesen screen buffer")
    parser.add_argument("--rom", type=Path, default=DEFAULT_ROM)
    args = parser.parse_args()

    ids = list(SCENE_SPECS.keys()) if args.all else (args.scenes or list(SCENE_SPECS.keys()))
    scenes = capture_scenes(ids, rom_path=args.rom, force=args.force)
    for sid in ids:
        sc = scenes[sid]
        if args.verify:
            pct, m, tot = verify_scene_against_ref(sc)
            ev_summary = []
            for cname, cdata in sc["clips"].items():
                ev = cdata.get("events", {})
                ev_summary.append(
                    f"{cname}(destab={ev.get('cloud_destab') is not None},"
                    f"pop={ev.get('cloud_pop') is not None},"
                    f"skid={len(ev.get('dust_skid', []))},"
                    f"stomp={len(ev.get('dust_stomp', []))})"
                )
            print(f"{sid:18s} 2C02 match: {pct:6.2f}% ({m}/{tot})  events: {' '.join(ev_summary)}")
            if pct < 99.5:
                return 1
        else:
            print(f"{sid:18s} cached ({len(sc['chr_pool'])} CHR banks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
