"""Extract & define Cloud Poof and Movement Dust candidates for the local dev dashboard.

Builds `web/local_particles_data.js` (never published to GitHub Pages) with:
  - Authentic 64-color NES 2C02 RGB palette, scene backgrounds, and sprite palettes
  - Current ROM 8x16 particle tile ($7A/$7B) extracted from `build/barba.nes`
  - Cloud Poof Primary & Fade 8x16 sprite libraries (8 primary, 6 fade)
  - Movement Dust Primary & Fade 8x16 sprite libraries (8 primary, 6 fade)
  - Animation & NES-frame speed/physics presets matching `src/particles.inc`
"""
from __future__ import annotations

import base64
import json
import struct
import sys
import zlib
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from double_fire_dashboard import _ascii_to_8x16, _extract_rom_8x16  # noqa: E402
from ow_tiles_dashboard import NES_PALETTE  # noqa: E402
import ppu_scene  # noqa: E402

ROOT = _TOOLS_DIR.parent

PARTICLE_BACKGROUNDS: dict[str, dict[str, Any]] = {
    "overworld_grass": {
        "label": "Weak Encounter (Real Capture)",
        "bg_color": 0x21,
        "has_clouds": True,
    },
    "town_sky": {
        "label": "Rauru Town (Real Capture)",
        "bg_color": 0x22,
        "has_clouds": True,
    },
    "palace_outdoor": {
        "label": "Palace Entrance (Real Capture)",
        "bg_color": 0x22,
        "has_clouds": True,
    },
    "palace_brick": {
        "label": "Palace Interior (ROM Tiles)",
        "bg_color": 0x0F,
        "has_clouds": False,
    },
}

PARTICLE_PALETTES: dict[str, dict[str, Any]] = {
    "pal3_cloud_white": {
        "label": "Pal 3: Cloud White / Grey",
        "colors": [0x0F, 0x0F, 0x10, 0x30],
    },
    "pal3_sky_puff": {
        "label": "Pal 3: Sky-Tinted Puff",
        "colors": [0x0F, 0x22, 0x20, 0x30],
    },
    "pal1_dust_warm": {
        "label": "Pal 1: Warm Dust / Tan",
        "colors": [0x0F, 0x16, 0x27, 0x37],
    },
    "pal1_dust_ash": {
        "label": "Pal 1: Ash & Smoke",
        "colors": [0x0F, 0x00, 0x10, 0x30],
    },
    "pal2_mist_blue": {
        "label": "Pal 2: Cool Mist",
        "colors": [0x0F, 0x11, 0x21, 0x30],
    },
    "pal0_ember_dust": {
        "label": "Pal 0: Ember Spark Dust",
        "colors": [0x0F, 0x16, 0x27, 0x30],
    },
}


def _load_rom_particle_tiles() -> tuple[list[int], str]:
    """Read current $7A/$7B particle tile from build/barba.nes (bank 0)."""
    candidate = ROOT / "build" / "barba.nes"
    if candidate.exists():
        rom = candidate.read_bytes()
        tile_7b = _extract_rom_8x16(rom, 0, 0x7A)
        return tile_7b, candidate.name

    fallback_7b = _ascii_to_8x16([
        "........", "........", "........", "........",
        "........", "........", "........", "........",
        "........", "........", "........", "........",
        "...22...", ".......2", ".222.3..", "3...2...",
    ])
    return fallback_7b, "fallback"


def build_poof_libraries(rom_7b: list[int]) -> dict[str, list[dict[str, Any]]]:
    """Return Cloud Poof Primary and Fade 8x16 sprite candidate libraries."""
    poof_main = [
        {
            "id": "rom_7b",
            "name": "Current ROM ($7A/$7B)",
            "note": "Live 8x16 crumbly-bridge fleck tile from build/barba.nes.",
            "pixels": rom_7b,
        },
        {
            "id": "soft_puffball",
            "name": "Soft Puffball",
            "note": "Rounded 8x8 cloud puffball with shaded grey core.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "..333...", ".33333..", "3323333.", "3222333.",
                "2222232.", ".22222..", "..222...", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "billow_cloudlet",
            "name": "Billow Cloudlet",
            "note": "Fluffy 8x10 scalloped mini-cloud with bright top highlight.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "...33...",
                ".33333..", "3333333.", "33233333", "22223322",
                ".222222.", "..2222..", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "comic_poof",
            "name": "Comic Outlined Poof",
            "note": "Crisp stylized 8x9 cloud burst with dark outline.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "..111...",
                ".13331..", "1333331.", "1323321.", "1222221.",
                ".11221..", "..111...", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "hollow_ring",
            "name": "Hollow Smoke Ring",
            "note": "Expanding 8x8 smoke ring / halo puff.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "..3333..", ".32..23.", "32....23", "3......3",
                "32....23", ".32..23.", "..3333..", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "double_puff",
            "name": "Twin Staggered Puffs",
            "note": "Two staggered mini-puffs filling the 8x16 slot.",
            "pixels": _ascii_to_8x16([
                "........", "........", ".333....", "33333...",
                "32233...", ".222....", "........", "........",
                "....33..", "...3333.", "...3223.", "....22..",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "starburst_pop",
            "name": "Starburst Pop",
            "note": "Popping 4-point starburst with cotton wisps.",
            "pixels": _ascii_to_8x16([
                "........", "........", "...3....", "...3....",
                ".3.3.3..", "..333...", "3333333.", "..333...",
                ".2.3.2..", "...2....", "...2....", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "wispy_curls",
            "name": "Wispy Vapour Curls",
            "note": "Airy diagonal vapour curls.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "....33..",
                "...33.3.", "..32....", ".32..33.", ".2..32..",
                "....2...", "..22....", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
    ]

    poof_fade = [
        {
            "id": "same_as_main",
            "name": "(Reuse Primary)",
            "note": "Single-tile mode: reuse Primary sprite.",
            "pixels": rom_7b,
        },
        {
            "id": "dissolve_dots",
            "name": "Dissolve Dots",
            "note": "Scattered soft 1-2px dissolving vapour specks.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "..3.....",
                "......2.", "........", ".2...3..", "........",
                "...3....", "......2.", ".2......", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "thin_ring",
            "name": "Broken Expanding Ring",
            "note": "Thin broken ring wisps for dissipation.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "..33....",
                ".2...3..", "........", "3......2", "........",
                "2......3", "........", "..2..3..", "...22...",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "mini_puff",
            "name": "Shrunk 4x4 Puff",
            "note": "Compact 4x4 fading cotton puff.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "...33...", "..3332..", "..222...",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "rising_wisps",
            "name": "Rising Vapour Wisps",
            "note": "Thin curling vertical vapour trails.",
            "pixels": _ascii_to_8x16([
                "........", "........", "...3....", "..3.....",
                "..2...3.", "...2..2.", ".....2..", "........",
                "..3.....", "...2....", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "rom_7b_fade",
            "name": "Current ROM ($7A/$7B)",
            "note": "Use current ROM $7A/$7B crumbs as fade frame.",
            "pixels": rom_7b,
        },
    ]

    return {"main": poof_main, "fade": poof_fade}


def build_dust_libraries(rom_7b: list[int]) -> dict[str, list[dict[str, Any]]]:
    """Return Movement Dust Primary and Fade 8x16 sprite candidate libraries."""
    dust_main = [
        {
            "id": "rom_7b",
            "name": "Current ROM ($7A/$7B)",
            "note": "Live 8x16 crumbly-bridge dust tile from build/barba.nes.",
            "pixels": rom_7b,
        },
        {
            "id": "kick_plume",
            "name": "Low Kick Plume",
            "note": "Low-hugging 8x7 curled dust plume anchored at bottom.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "...33...", "..3332..", ".332221.",
                "3322211.", ".22111..", "........", "........",
            ]),
        },
        {
            "id": "rolling_curl",
            "name": "Rolling Dust Curl",
            "note": "Classic NES swirling dust ball (8x8 at bottom).",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "..333...", ".33233..", "3321233.", "3211222.",
                ".22222..", "..222...", "........", "........",
            ]),
        },
        {
            "id": "pebble_puff",
            "name": "Puff + Dirt Pebbles",
            "note": "Small dust puff with 2 kicked-up dirt pebbles.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                ".1......", "........", "...332..", "..33221.",
                "..22211.", "1...1...", "........", "........",
            ]),
        },
        {
            "id": "skid_streak",
            "name": "Directional Skid Wedge",
            "note": "Motion-streak dust wedge (H-flips cleanly left/right).",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "....333.", "..33322.", "3322211.",
                ".22111..", "........", "........", "........",
            ]),
        },
        {
            "id": "fluffy_billow",
            "name": "Fluffy Ground Cloudlet",
            "note": "Soft 8x9 ground cloudlet with bright highlight.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "........", "........", "...33...",
                ".33333..", "3333332.", "3222222.", ".22222..",
                "..222...", "........", "........", "........",
            ]),
        },
        {
            "id": "chunky_crumbs",
            "name": "Chunky Dirt Clods",
            "note": "Heavier stomped-stone / dirt clods.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "..21....", "..11....", ".....32.", ".22..21.",
                ".21.....", "....11..", "........", "........",
            ]),
        },
        {
            "id": "airy_wisp",
            "name": "Airy 6x5 Wisp",
            "note": "Light, subtle 6x5 dust puff.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "...33...", "..3223..", "..222...",
                "........", "........", "........", "........",
            ]),
        },
    ]

    dust_fade = [
        {
            "id": "same_as_main",
            "name": "(Reuse Primary)",
            "note": "Single-tile mode: reuse Primary sprite.",
            "pixels": rom_7b,
        },
        {
            "id": "small_curl",
            "name": "Small 5x5 Curl",
            "note": "Tighter 5x5 dissipating dust curl.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "...32...", "..3221..",
                "..211...", "........", "........", "........",
            ]),
        },
        {
            "id": "dust_specks",
            "name": "Drifting Specks",
            "note": "Fine drifting dirt/dust specks.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "..2.....", ".....3..", ".1......", "....2...",
                "..2...1.", "........", "........", "........",
            ]),
        },
        {
            "id": "rising_haze",
            "name": "Faint Horizontal Haze",
            "note": "Broken horizontal dust wisps.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "..32.2..", "........", ".22..1..",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "tiny_puff",
            "name": "Tiny 4x4 Puff",
            "note": "Minimal 4x4 fading puff.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "...33...", "...22...",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "rom_7b_fade",
            "name": "Current ROM ($7A/$7B)",
            "note": "Use current ROM $7A/$7B crumbs as fade frame.",
            "pixels": rom_7b,
        },
    ]

    return {"main": dust_main, "fade": dust_fade}


POOF_PRESETS: dict[str, dict[str, Any]] = {
    "rom_current": {
        "label": "ROM Current",
        "count": 4,
        "spread": 14,
        "outSpeed": 0.0,
        "vyDrift": 0.0,
        "life": 14,
        "destabDelay": 4,
        "animMode": "steady",
        "cadence": 4,
        "flicker": 4,
    },
    "radial_burst": {
        "label": "Radial Burst",
        "count": 4,
        "spread": 10,
        "outSpeed": 0.5,
        "vyDrift": 0.0,
        "life": 20,
        "destabDelay": 4,
        "animMode": "swap_2f",
        "cadence": 10,
        "flicker": 4,
    },
    "rising_billow": {
        "label": "Rising Billow",
        "count": 5,
        "spread": 12,
        "outSpeed": 0.25,
        "vyDrift": -0.25,
        "life": 26,
        "destabDelay": 3,
        "animMode": "swap_hflip",
        "cadence": 4,
        "flicker": 5,
    },
    "snappy_pop": {
        "label": "Snappy Pop",
        "count": 4,
        "spread": 8,
        "outSpeed": 1.0,
        "vyDrift": -0.25,
        "life": 16,
        "destabDelay": 2,
        "animMode": "swap_2f",
        "cadence": 6,
        "flicker": 3,
    },
    "lingering_mist": {
        "label": "Lingering Mist",
        "count": 6,
        "spread": 16,
        "outSpeed": 0.25,
        "vyDrift": -0.25,
        "life": 34,
        "destabDelay": 4,
        "animMode": "hv_rotate",
        "cadence": 6,
        "flicker": 6,
    },
}

DUST_PRESETS: dict[str, dict[str, Any]] = {
    "rom_current": {
        "label": "ROM Current",
        "vxInit": 2.0,
        "decelTmr": 14,
        "riseEvery": 4,
        "life": 30,
        "spread": 4,
        "animMode": "steady",
        "cadence": 4,
        "flicker": 4,
    },
    "snappy_skid": {
        "label": "Snappy Skid",
        "vxInit": 2.0,
        "decelTmr": 16,
        "riseEvery": 6,
        "life": 20,
        "spread": 3,
        "animMode": "swap_2f",
        "cadence": 10,
        "flicker": 4,
    },
    "billowy_stomp": {
        "label": "Billowy Stomp",
        "vxInit": 2.0,
        "decelTmr": 16,
        "riseEvery": 3,
        "life": 28,
        "spread": 6,
        "animMode": "swap_vflip",
        "cadence": 4,
        "flicker": 4,
    },
    "ground_hug": {
        "label": "Low Ground Hug",
        "vxInit": 2.0,
        "decelTmr": 12,
        "riseEvery": 8,
        "life": 22,
        "spread": 4,
        "animMode": "steady",
        "cadence": 4,
        "flicker": 4,
    },
    "tumbling_debris": {
        "label": "Tumbling Crumbs",
        "vxInit": 2.0,
        "decelTmr": 10,
        "riseEvery": 5,
        "life": 24,
        "spread": 5,
        "animMode": "vflip",
        "cadence": 2,
        "flicker": 4,
    },
}


def _decode_png_rect(path: Path, x0: int, y0: int, w_out: int, h_out: int) -> list[list[tuple[int, int, int]]] | None:
    """Decode a rectangular RGB slice from a PNG file (supports ct=2,3,6)."""
    if not path.exists():
        return None
    b = path.read_bytes()
    pos = 8
    idat = bytearray()
    plte: list[tuple[int, int, int]] | None = None
    ct = 6
    w = 0
    while pos < len(b):
        ln, kind = struct.unpack(">I4s", b[pos : pos + 8])
        data = b[pos + 8 : pos + 8 + ln]
        pos += 12 + ln
        if kind == b"IHDR":
            w, _, _, ct = struct.unpack(">IIBB", data[:10])
        elif kind == b"PLTE":
            plte = [(data[i], data[i + 1], data[i + 2]) for i in range(0, len(data), 3)]
        elif kind == b"IDAT":
            idat.extend(data)
    raw = zlib.decompress(bytes(idat))
    bpp = 1 if ct == 3 else (4 if ct == 6 else 3)
    stride = w * bpp
    prev = bytearray(stride)
    out: list[list[tuple[int, int, int]]] = []
    for y in range(y0 + h_out):
        off = y * (stride + 1)
        filt = raw[off]
        row = bytearray(raw[off + 1 : off + 1 + stride])
        for i in range(stride):
            a = row[i - bpp] if i >= bpp else 0
            bb = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if filt == 1:
                row[i] = (row[i] + a) & 255
            elif filt == 2:
                row[i] = (row[i] + bb) & 255
            elif filt == 3:
                row[i] = (row[i] + ((a + bb) >> 1)) & 255
            elif filt == 4:
                pa, pb, pc = abs(bb - c), abs(a - c), abs(a + bb - 2 * c)
                row[i] = (row[i] + (a if pa <= pb and pa <= pc else (bb if pb <= pc else c))) & 255
        prev = row
        if y >= y0:
            if ct == 3 and plte is not None:
                out.append([plte[row[x0 + x]] for x in range(w_out)])
            else:
                out.append([(row[(x0 + x) * bpp], row[(x0 + x) * bpp + 1], row[(x0 + x) * bpp + 2]) for x in range(w_out)])
    return out


def _rgb_to_data_uri(rows: list[list[tuple[int, int, int]]]) -> str:
    """Encode an RGB pixel grid into a compact base64 PNG data URI."""
    h = len(rows)
    w = len(rows[0])

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)

    raw = b"".join(b"\0" + b"".join(bytes(px) for px in row) for row in rows)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def _build_game_backdrops() -> dict[str, dict[str, Any]]:
    """Build 208x172 real in-game backdrops (floor_y=164) with base64 PNG data URIs."""
    bgs = {k: dict(v, w=208, h=172, floor_y=164) for k, v in PARTICLE_BACKGROUNDS.items()}

    def clear_static_clouds(rows: list[list[tuple[int, int, int]]], max_y: int, sky_rgb: tuple[int, int, int]) -> None:
        for y in range(min(max_y, len(rows))):
            for x in range(len(rows[y])):
                r, g, b = rows[y][x]
                if r > 180 and g > 180 and b > 200:
                    rows[y][x] = sky_rgb

    # 1. Palace Entrance (Real Capture): x=44..252, y=36..208 (Barba is at x=1..37, so 100% clean)
    pal_out = _decode_png_rect(ROOT / "web" / "previews" / "cap_barba_palace_clouds.png", 44, 36, 208, 172)
    if pal_out is not None:
        clear_static_clouds(pal_out, 88, (146, 144, 255))
        bgs["palace_outdoor"]["backdrop_uri"] = _rgb_to_data_uri(pal_out)

    # 2. Rauru Town (Real Capture): x=0..208, y=36..208 from cap_barba_burned_sign.png, erasing Barba (x=82..140)
    town_rows = _decode_png_rect(ROOT / "web" / "previews" / "cap_barba_burned_sign.png", 0, 36, 208, 172)
    if town_rows is not None:
        for y in range(114, 164):
            fill_px = town_rows[y][142]
            for x in range(82, 141):
                town_rows[y][x] = fill_px
        clear_static_clouds(town_rows, 64, (146, 144, 255))
        bgs["town_sky"]["backdrop_uri"] = _rgb_to_data_uri(town_rows)

    # 3. Weak Encounter (Real Capture): x=0..208, y=32..204 from cap_barba_upstab.png (floor_y=153)
    ow_rows = _decode_png_rect(ROOT / "web" / "previews" / "cap_barba_upstab.png", 0, 32, 208, 172)
    if ow_rows is not None:
        for y in range(102, 156):
            fill_px = ow_rows[y][64]
            for x in range(115, 176):
                ow_rows[y][x] = fill_px
        clear_static_clouds(ow_rows, 42, (100, 176, 255))
        bgs["overworld_grass"]["floor_y"] = 153
        bgs["overworld_grass"]["backdrop_uri"] = _rgb_to_data_uri(ow_rows)

    # 4. Palace Interior (ROM Tiles): crisp 208x172 palace brick + floor
    pal_rows: list[list[tuple[int, int, int]]] = []
    c_bg = tuple(NES_PALETTE[0x0F])
    c_dark = tuple(NES_PALETTE[0x06])
    c_mid = tuple(NES_PALETTE[0x16])
    c_hi = tuple(NES_PALETTE[0x26])
    c_fl_dark = tuple(NES_PALETTE[0x0C])
    c_fl_hi = tuple(NES_PALETTE[0x2C])
    for y in range(172):
        row: list[tuple[int, int, int]] = []
        if y >= 164:
            for x in range(208):
                if y < 166:
                    row.append(c_fl_hi)
                elif (x % 16) == 0:
                    row.append(c_bg)
                else:
                    row.append(c_fl_dark)
        else:
            by = y % 8
            brow = y // 8
            for x in range(208):
                bx = (x + (8 if (brow & 1) else 0)) % 16
                if by == 7 or bx == 15:
                    row.append(c_bg)
                elif by == 0 or bx == 0:
                    row.append(c_hi if (bx < 3 and by == 0) else c_mid)
                else:
                    row.append(c_dark)
        pal_rows.append(row)
    bgs["palace_brick"]["backdrop_uri"] = _rgb_to_data_uri(pal_rows)

    return bgs


def _extract_game_sprites() -> dict[str, Any]:
    """Extract real 56x48 Barba, 8x16 fireball, and 24x16 cloud from ROMs."""
    z2_path = ROOT / "roms" / "z2.nes"
    barba_rom = ROOT / "build" / "barba.nes"

    # 1. Fireball ($84/$85) & Cloud ($B3-$B8 from roms/z2.nes Bank 9 with color 1<->3 remap)
    fb_rom_path = barba_rom if barba_rom.exists() else z2_path
    fb_px = _extract_rom_8x16(fb_rom_path.read_bytes(), 0, 0x84) if fb_rom_path.exists() else [0] * 128

    if z2_path.exists():
        from nes import CHR_OFFSET, decode_tile

        z2_bytes = z2_path.read_bytes()
        cloud_off = CHR_OFFSET + 9 * 4096 + 0xB3 * 16
        c_tiles = []
        for t_idx in range(6):
            t = bytearray(z2_bytes[cloud_off + t_idx * 16 : cloud_off + (t_idx + 1) * 16])
            for row in range(8):
                t[8 + row] ^= t[row]
            c_tiles.append(decode_tile(bytes(t)))
        cloud_rows = []
        for y in range(8):
            cloud_rows.append("".join("".join(".123"[px] for px in c_tiles[col][y]) for col in (0, 2, 4)))
        for y in range(8):
            cloud_rows.append("".join("".join(".123"[px] for px in c_tiles[col][y]) for col in (1, 3, 5)))
    else:
        cloud_rows = ["." * 24 for _ in range(16)]

    # 2. Full 56x48 Barba (tail + coiled torso + upright 24x48 body/head)
    poses: dict[str, list[str]] = {}
    if z2_path.exists():
        import assets
        import boss_art
        from nes import decode_tile, load_source

        src = load_source(z2_path)
        barba_frames = boss_art.make_frames(src)
        _, graphics, _, _ = assets.compile_assets(ROOT, z2_path)

        def to_8x16_rows(data: bytes) -> list[str]:
            return ["".join(map(str, r)) for r in decode_tile(data[:16])] + ["".join(map(str, r)) for r in decode_tile(data[16:32])]

        def blit(grid: list[list[str]], rows: list[str], ox: int, oy: int, flip_x: bool = True) -> None:
            for iy, r in enumerate(rows):
                s = r[::-1] if flip_x else r
                for ix, ch in enumerate(s):
                    if ch != "0" and 0 <= oy + iy < 48 and 0 <= ox + ix < 56:
                        grid[oy + iy][ox + ix] = ch

        torso_near = to_8x16_rows(graphics[assets.ENCOUNTER_TRAIL_PAIRS[0]])
        torso_far = to_8x16_rows(graphics[assets.ENCOUNTER_TRAIL_PAIRS[1]])
        tip_near = to_8x16_rows(graphics[assets.ENCOUNTER_TRAIL_PAIRS[2]])
        tip_far = to_8x16_rows(graphics[assets.ENCOUNTER_TRAIL_PAIRS[3]])
        bend_center = to_8x16_rows(graphics[assets.ENCOUNTER_CONNECTOR_PAIRS[0]])
        bend_back = to_8x16_rows(graphics[assets.ENCOUNTER_CONNECTOR_PAIRS[1]])

        for pose_name in ("idle", "walk0", "walk1", "attack", "up"):
            grid = [["." for _ in range(56)] for _ in range(48)]
            tip_y = 31 if pose_name == "walk0" else 33
            blit(grid, tip_far, 0, tip_y, flip_x=True)
            blit(grid, tip_near, 8, tip_y, flip_x=True)
            blit(grid, torso_far, 16, 32, flip_x=True)
            blit(grid, torso_near, 24, 32, flip_x=True)
            clipped = [("0" * 24) if iy >= 32 else r for iy, r in enumerate(barba_frames[pose_name])]
            blit(grid, clipped, 32, 0, flip_x=True)
            blit(grid, bend_back, 32, 32, flip_x=True)
            blit(grid, bend_center, 40, 32, flip_x=True)
            poses[pose_name] = ["".join("." if c == "0" else c for c in row) for row in grid]
    else:
        for pose_name in ("idle", "walk0", "walk1", "attack", "up"):
            poses[pose_name] = ["." * 56 for _ in range(48)]

    return {
        "barba": {"w": 56, "h": 48, "pal": [0x0F, 0x16, 0x27, 0x37], "poses": poses},
        "fireball": {"w": 8, "h": 16, "pal": [0x0F, 0x16, 0x27, 0x30], "pixels": fb_px},
        "cloud": {"w": 24, "h": 16, "pal": [0x0F, 0x21, 0x31, 0x30], "rows": cloud_rows},
    }


def _load_particle_scenes() -> dict[str, Any]:
    """Load authentic PPU scenes for Poof & Dust Lab (stripping ref RGB buffers)."""
    want = [sid for sid in ("palace_outdoor", "town_sky", "overworld_grass", "palace_brick")
            if (ppu_scene.CACHE_DIR / f"{sid}.json").exists()]
    if not want:
        want = ["palace_outdoor", "town_sky", "palace_brick"]
    raw_scenes = ppu_scene.load_or_capture_scenes(want)
    out: dict[str, Any] = {}
    for sid, sc in raw_scenes.items():
        sc_copy = dict(sc)
        sc_copy.pop("ref", None)
        out[sid] = sc_copy
    return out


def build_particles_payload() -> dict[str, Any]:
    """Assemble the full JSON payload for the Poof & Dust Lab."""
    rom_7b, source_name = _load_rom_particle_tiles()
    return {
        "source": source_name,
        "nes_palette": NES_PALETTE,
        "scenes": _load_particle_scenes(),
        "palettes": PARTICLE_PALETTES,
        "poof_parts": build_poof_libraries(rom_7b),
        "dust_parts": build_dust_libraries(rom_7b),
        "poof_presets": POOF_PRESETS,
        "dust_presets": DUST_PRESETS,
    }


def write_particles_data_js(*, out_dir: Path | None = None) -> Path:
    """Write `web/local_particles_data.js` for the local Poof & Dust Lab."""
    target_dir = (ROOT / "web") if out_dir is None else out_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "local_particles_data.js"
    payload = json.dumps(build_particles_payload(), separators=(",", ":"))
    out_path.write_text(f"window.PARTICLES_DATA = {payload};\n", encoding="utf-8")
    return out_path


if __name__ == "__main__":
    p = write_particles_data_js()
    print(f"Wrote {p}")
