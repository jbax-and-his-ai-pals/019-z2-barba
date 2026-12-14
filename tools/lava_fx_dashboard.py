"""Extract palace lava/swamp tiles, Barba sprite, and smoke/steam/splash candidates for web/local.html.

Builds `web/local_lava_fx_data.js` (never published to GitHub Pages) with:
  - Authentic 64-color NES 2C02 RGB palette
  - Palace 6 (CHR 0x19), Great Palace (CHR 0x0D), and Overworld Swamp scene tiles
    ($64/$65 brick, $68/$69 interior bg, $98 lava surface, $99 lava body)
  - Barba sprite tiles + current ROM $50/$51 flame and $7A/$7B dust tiles from build/barba.nes
  - Multi-frame 8x16 smoke/steam sprite sets, entry splash sprites, and curated presets
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from double_fire_dashboard import _ascii_to_8x16, _extract_rom_8x16  # noqa: E402
from nes import decode_tile  # noqa: E402
from ow_tiles_dashboard import NES_PALETTE  # noqa: E402
import ppu_scene  # noqa: E402

ROOT = _TOOLS_DIR.parent

PALETTES: dict[str, dict[str, Any]] = {
    "ash_steam": {
        "label": "Ash / White Steam (Grey -> White)",
        "colors": [0x0F, 0x00, 0x10, 0x30],
    },
    "warm_steam": {
        "label": "Lava-Lit Steam (Warm Tan -> White)",
        "colors": [0x0F, 0x07, 0x27, 0x30],
    },
    "cool_mist": {
        "label": "Cool Vapor (Silver -> Bright White)",
        "colors": [0x0F, 0x10, 0x20, 0x30],
    },
    "ember_smoke": {
        "label": "Ember Smoke (Red-Orange / Gold / White)",
        "colors": [0x0F, 0x16, 0x27, 0x30],
    },
    "lava_glow": {
        "label": "Molten Droplet (Crimson / Lava / Gold)",
        "colors": [0x0F, 0x06, 0x16, 0x27],
    },
}

SCENE_SPECS: dict[str, dict[str, Any]] = {
    "p6_ledge": {
        "label": "Palace 6 Lava Ledge",
        "kind": "lava",
        "chr_bank": 0x19,
        "sky_color": 0x0F,
        "brick_pal": [0x0F, 0x0F, 0x05, 0x25],
        "bg_pal": [0x0F, 0x05, 0x05, 0x0F],
        "liquid_pal": [0x0F, 0x05, 0x16, 0x27],
        "ledge_cols": 10,
        "liquid_y": 136,
        "barba_ledge_x": 108,
        "barba_ledge_y": 72,
        "barba_liquid_x": 192,
    },
    "p6_pit": {
        "label": "Palace 6 Full Lava",
        "kind": "lava",
        "chr_bank": 0x19,
        "sky_color": 0x0F,
        "brick_pal": [0x0F, 0x0F, 0x05, 0x25],
        "bg_pal": [0x0F, 0x05, 0x05, 0x0F],
        "liquid_pal": [0x0F, 0x05, 0x16, 0x27],
        "ledge_cols": 1,
        "liquid_y": 136,
        "barba_ledge_x": 40,
        "barba_ledge_y": 72,
        "barba_liquid_x": 118,
    },
    "gp_lava": {
        "label": "Great Palace Lava",
        "kind": "lava",
        "chr_bank": 0x0D,
        "sky_color": 0x0F,
        "brick_pal": [0x0F, 0x07, 0x27, 0x37],
        "bg_pal": [0x0F, 0x07, 0x07, 0x0F],
        "liquid_pal": [0x0F, 0x06, 0x16, 0x27],
        "ledge_cols": 9,
        "liquid_y": 136,
        "barba_ledge_x": 96,
        "barba_ledge_y": 72,
        "barba_liquid_x": 184,
    },
    "swamp": {
        "label": "Overworld Swamp",
        "kind": "swamp",
        "chr_bank": 0x19,
        "sky_color": 0x21,
        "brick_pal": [0x21, 0x09, 0x1A, 0x2A],
        "bg_pal": [0x21, 0x21, 0x21, 0x21],
        "liquid_pal": [0x21, 0x0B, 0x1B, 0x2A],
        "ledge_cols": 0,
        "liquid_y": 136,
        "barba_ledge_x": 116,
        "barba_ledge_y": 76,
        "barba_liquid_x": 116,
    },
}


def _decode_rom_tile(rom: bytes, chr_off: int, bank: int, tile_idx: int) -> list[int]:
    off = chr_off + bank * 4096 + tile_idx * 16
    return [px for row in decode_tile(rom[off : off + 16]) for px in row]


def _extract_barba_standing() -> dict[str, Any]:
    """Extract 16x32 Barba standing sprite from build/barba.nes (bank 4)."""
    barba_path = ROOT / "build" / "barba.nes"
    if not barba_path.exists():
        return {
            "w": 16,
            "h": 32,
            "pal": [0x0F, 0x16, 0x27, 0x30],
            "tiles": [[0] * 64 for _ in range(8)],
        }
    rom = barba_path.read_bytes()
    prg_size = rom[4] * 16384 + ((rom[9] & 0x0F) << 8) * 16384
    chr_off = 16 + prg_size
    tile_ids = [0x04, 0x05, 0x02, 0x03, 0x00, 0x01, 0x06, 0x07]
    tiles = [_decode_rom_tile(rom, chr_off, 0x04, tid) for tid in tile_ids]
    return {
        "w": 16,
        "h": 32,
        "pal": [0x0F, 0x16, 0x27, 0x30],
        "tiles": tiles,
    }


def _extract_rom_fx_tiles() -> dict[str, list[int]]:
    """Extract current ROM $50/$51 flame and $7A/$7B dust 8x16 sprites."""
    barba_path = ROOT / "build" / "barba.nes"
    fallback_51 = _ascii_to_8x16([
        "........", "...1....", "..131...", "..131...",
        ".13321..", ".13321..", ".13221..", "..121...",
        "..121...", "...1....", "........", "........",
        "........", "........", "........", "........",
    ])
    fallback_7b = _ascii_to_8x16([
        "........", "........", "........", "........",
        "........", "........", "........", "........",
        "........", "........", "........", "........",
        "...22...", ".......2", ".222.3..", "3...2...",
    ])
    if not barba_path.exists():
        return {"flame51": fallback_51, "dust7b": fallback_7b}
    rom = barba_path.read_bytes()
    return {
        "flame51": _extract_rom_8x16(rom, 4, 0x50),
        "dust7b": _extract_rom_8x16(rom, 0, 0x7A),
    }


def _build_steam_sprites(rom_7b: list[int]) -> list[dict[str, Any]]:
    """Curated 8x16 multi-frame smoke/steam sprite sets (spawn -> rise -> dissipate)."""
    return [
        {
            "id": "wisp_curl",
            "name": "Curling Steam Wisp",
            "note": "Delicate S-curve vapor ribbon that stretches and thins as it rises.",
            "frames": [
                _ascii_to_8x16([
                    "........", "........", "........", "........",
                    "........", "........", "...3....", "..32....",
                    "..233...", "...22...", "..22....", "..1.....",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "........", "....3...",
                    "...32...", "..23....", "..22....", "...22...",
                    "....21..", "...1....", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "...2....", "....2...",
                    "..2.....", "...1....", "....1...", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
        {
            "id": "soft_puff",
            "name": "Soft Steam Puff",
            "note": "Rounded 8x8 vapor puffball that expands and breaks into specks.",
            "frames": [
                _ascii_to_8x16([
                    "........", "........", "........", "........",
                    "........", "...33...", "..3332..", "..2322..",
                    "...22...", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "........", "..333...",
                    ".33233..", ".22232..", "..222...", "...11...",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "..2..2..", "........",
                    ".2....2.", "...1....", "........", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
        {
            "id": "heat_haze",
            "name": "Minimal Heat Haze",
            "note": "Ultra-light 2-4px rising vapor motes; subtle against palace bricks.",
            "frames": [
                _ascii_to_8x16([
                    "........", "........", "........", "........",
                    "........", "........", "........", "...3....",
                    "..2.2...", "...1....", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "........", "........",
                    "....2...", "..3.....", "...2....", "....1...",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "...2....", "........",
                    ".....1..", "..1.....", "........", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
        {
            "id": "billow_plume",
            "name": "Billowing Smoke Plume",
            "note": "Fuller chimney-style puff with shaded underside and bright cap.",
            "frames": [
                _ascii_to_8x16([
                    "........", "........", "........", "........",
                    "..333...", ".33332..", ".23222..", ".12221..",
                    "..111...", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "..333...", ".33233..",
                    "2222322.", ".22222..", "..1221..", "...11...",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "..2.2...", ".....2..", ".2..1...",
                    "...1..1.", "........", "........", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
        {
            "id": "bubble_pop",
            "name": "Surface Bubble -> Wisp",
            "note": "Small molten blister at the surface that pops into a faint wisp.",
            "frames": [
                _ascii_to_8x16([
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                    "...22...", "..2332..", "..2222..", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "........", "........",
                    "........", "..2..2..", "...33...", ".2....2.",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "........", "...2....",
                    "..2.1...", "....1...", "........", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
        {
            "id": "rom_7b",
            "name": "Current ROM Dust ($7A/$7B)",
            "note": "Existing crumbly-bridge / dust fleck tile from build/barba.nes.",
            "frames": [rom_7b, rom_7b, rom_7b],
        },
    ]


def _build_splash_sprites() -> dict[str, list[list[int]]]:
    """8x16 frames for lava entry splash / hiss effects."""
    return {
        "droplet": [
            _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "...3....", "..322...", "..221...",
                "...1....", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
            _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "........", "...2....", "..21....",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        ],
        "hiss": [
            _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "........", "..3333..", ".332233.",
                "22211222", ".11..11.", "........", "........",
                "........", "........", "........", "........",
            ]),
            _ascii_to_8x16([
                "........", "........", "........", "........",
                "..3..3..", ".232232.", "2..22..2", ".1....1.",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        ],
    }


PRESETS: list[dict[str, Any]] = [
    {
        "id": "gentle_wisp",
        "label": "Gentle Lava Steam Wisps",
        "desc": "Curling ash/white steam wisps over lava columns only + soft entry steam burst.",
        "ambientStyle": "wisp_curl",
        "ambientPal": "ash_steam",
        "spawnZone": "lava_only",
        "cadence": 28,
        "riseSpeed": 0.35,
        "sway": "gentle",
        "lifetime": 38,
        "maxActive": 3,
        "flickerFade": True,
        "splashStyle": "steam_burst",
        "splashCount": 4,
        "splashPal": "ash_steam",
        "wadeSteam": "off",
    },
    {
        "id": "near_barba_steam",
        "label": "Around-Barba Lava Steam",
        "desc": "Soft puffs biased around Barba when on lava, plus a clean entry steam burst.",
        "ambientStyle": "soft_puff",
        "ambientPal": "warm_steam",
        "spawnZone": "near_barba",
        "cadence": 24,
        "riseSpeed": 0.4,
        "sway": "gentle",
        "lifetime": 34,
        "maxActive": 3,
        "flickerFade": True,
        "splashStyle": "steam_burst",
        "splashCount": 4,
        "splashPal": "warm_steam",
        "wadeSteam": "moving",
    },
    {
        "id": "splash_and_steam",
        "label": "Molten Splash + Entry Steam",
        "desc": "Minimal heat haze on lava + arcing molten droplets and hiss when Barba drops in.",
        "ambientStyle": "heat_haze",
        "ambientPal": "warm_steam",
        "spawnZone": "lava_only",
        "cadence": 32,
        "riseSpeed": 0.3,
        "sway": "curl",
        "lifetime": 40,
        "maxActive": 3,
        "flickerFade": True,
        "splashStyle": "lava_droplets",
        "splashCount": 5,
        "splashPal": "lava_glow",
        "wadeSteam": "off",
    },
    {
        "id": "billow_hiss",
        "label": "Billowing Plume + Hiss",
        "desc": "Thicker chimney-style steam puffs over lava and a wide waterline hiss on entry.",
        "ambientStyle": "billow_plume",
        "ambientPal": "ash_steam",
        "spawnZone": "lava_only",
        "cadence": 34,
        "riseSpeed": 0.35,
        "sway": "gentle",
        "lifetime": 42,
        "maxActive": 2,
        "flickerFade": True,
        "splashStyle": "hiss_plume",
        "splashCount": 4,
        "splashPal": "cool_mist",
        "wadeSteam": "off",
    },
    {
        "id": "bubble_steam",
        "label": "Lava Blisters -> Wisp",
        "desc": "Surface bubbles that pop into tiny vapor wisps strictly over lava columns.",
        "ambientStyle": "bubble_pop",
        "ambientPal": "ember_smoke",
        "spawnZone": "lava_only",
        "cadence": 26,
        "riseSpeed": 0.25,
        "sway": "off",
        "lifetime": 34,
        "maxActive": 3,
        "flickerFade": True,
        "splashStyle": "lava_droplets",
        "splashCount": 4,
        "splashPal": "lava_glow",
        "wadeSteam": "off",
    },
    {
        "id": "minimal_haze",
        "label": "Ultra-Subtle Vapor",
        "desc": "Sparse cool-mist wisps with low density; zero visual clutter during combat.",
        "ambientStyle": "heat_haze",
        "ambientPal": "cool_mist",
        "spawnZone": "lava_only",
        "cadence": 40,
        "riseSpeed": 0.28,
        "sway": "gentle",
        "lifetime": 36,
        "maxActive": 2,
        "flickerFade": True,
        "splashStyle": "hiss_plume",
        "splashCount": 3,
        "splashPal": "cool_mist",
        "wadeSteam": "off",
    },
    {
        "id": "entry_only",
        "label": "Entry Splash Only (No Ambient)",
        "desc": "Zero ambient particles; only a crisp steam burst when Barba splashes into lava.",
        "ambientStyle": "wisp_curl",
        "ambientPal": "ash_steam",
        "spawnZone": "off",
        "cadence": 30,
        "riseSpeed": 0.35,
        "sway": "off",
        "lifetime": 32,
        "maxActive": 2,
        "flickerFade": True,
        "splashStyle": "steam_burst",
        "splashCount": 5,
        "splashPal": "ash_steam",
        "wadeSteam": "off",
    },
]


def _extract_scene_tiles(z2_rom: bytes | None, spec: dict[str, Any]) -> dict[str, list[int]]:
    """Extract 8x8 BG tiles for a scene (brick, interior bg, lava surface/body)."""
    if z2_rom is None:
        solid = [2] * 64
        surf = [0 if r < 2 else (1 if (r + c) % 2 == 0 else 2) for r in range(8) for c in range(8)]
        return {
            "brick_l": solid,
            "brick_r": solid,
            "bg_l": [0] * 64,
            "bg_r": [0] * 64,
            "liquid_top": surf,
            "liquid_body": solid,
        }
    prg_size = z2_rom[4] * 16384
    chr_off = 16 + prg_size
    bank = spec["chr_bank"]
    return {
        "brick_l": _decode_rom_tile(z2_rom, chr_off, bank, 0x64),
        "brick_r": _decode_rom_tile(z2_rom, chr_off, bank, 0x65),
        "bg_l": _decode_rom_tile(z2_rom, chr_off, bank, 0x68),
        "bg_r": _decode_rom_tile(z2_rom, chr_off, bank, 0x69),
        "liquid_top": _decode_rom_tile(z2_rom, chr_off, bank, 0x98),
        "liquid_body": _decode_rom_tile(z2_rom, chr_off, bank, 0x99),
    }


def build_lava_fx_payload() -> dict[str, Any]:
    key_map = [
        ("p6_ledge", "lava_p6_ledge"),
        ("p6_pit", "lava_p6_pit"),
        ("gp_lava", "lava_gp"),
    ]
    if (ppu_scene.CACHE_DIR / "lava_swamp.json").exists():
        key_map.append(("swamp", "lava_swamp"))
    raw_scenes = ppu_scene.load_or_capture_scenes([sid for _, sid in key_map])
    scenes: dict[str, Any] = {}
    for ui_key, sid in key_map:
        sc_copy = dict(raw_scenes[sid])
        sc_copy.pop("ref", None)
        scenes[ui_key] = sc_copy
    rom_tiles = _extract_rom_fx_tiles()
    return {
        "nes_palette": NES_PALETTE,
        "scenes": scenes,
        "palettes": PALETTES,
        "rom_tiles": rom_tiles,
        "steam_sprites": _build_steam_sprites(rom_tiles["dust7b"]),
        "splash_sprites": _build_splash_sprites(),
        "presets": PRESETS,
    }


def write_lava_fx_data_js(out_dir: Path | None = None) -> Path:
    """Write `web/local_lava_fx_data.js` for the local Lava & Steam Lab."""
    target_dir = out_dir or (ROOT / "web")
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "local_lava_fx_data.js"
    payload = build_lava_fx_payload()
    out_path.write_text(
        "// Auto-generated by tools/lava_fx_dashboard.py — local-only, do not publish.\n"
        f"window.LAVA_FX_DATA = {json.dumps(payload, separators=(',', ':'))};\n",
        encoding="utf-8",
    )
    return out_path


if __name__ == "__main__":
    p = write_lava_fx_data_js()
    print(f"Wrote {p}")
