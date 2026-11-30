"""Extract & define double-fireball sprite candidates for the local dev dashboard.

Builds `web/local_double_fire_data.js` (never published to GitHub Pages) with:
  - Authentic 64-color NES 2C02 RGB palette & side-view sprite/BG palettes
  - Current ROM 8x16 fireball ($84/$85) & DOUBLE halo ($86/$87) extracted from
    `build/barba.nes` (falling back to `roms/z2.nes`)
  - Reusable Part A (Front/Core) and Part B (Back/Aura/Trail) 8x16 2bpp libraries
  - Curated 2-part candidates + parameters for live comparison & custom mixing
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from nes import decode_tile  # noqa: E402
from ow_tiles_dashboard import NES_PALETTE  # noqa: E402

ROOT = _TOOLS_DIR.parent

SIDE_VIEW_BACKGROUNDS: dict[str, dict[str, Any]] = {
    "palace_brick": {
        "label": "Palace Brick (Screenshot Match)",
        "bg_color": 0x0F,
        "brick_dark": 0x06,
        "brick_mid": 0x16,
        "brick_hi": 0x36,
    },
    "dark_cave": {
        "label": "Dark Cave (Unlit)",
        "bg_color": 0x0F,
        "brick_dark": 0x01,
        "brick_mid": 0x12,
        "brick_hi": 0x21,
    },
    "overworld_grass": {
        "label": "Overworld Encounter",
        "bg_color": 0x21,
        "brick_dark": 0x09,
        "brick_mid": 0x1A,
        "brick_hi": 0x2A,
    },
    "solid_black": {
        "label": "Solid Black ($0F)",
        "bg_color": 0x0F,
        "brick_dark": 0x0F,
        "brick_mid": 0x0F,
        "brick_hi": 0x0F,
    },
}

SPRITE_PALETTES: dict[str, dict[str, Any]] = {
    "pal0_fire": {
        "label": "Pal 0: Barba Fire (Red / Orange / White)",
        "colors": [0x0F, 0x16, 0x27, 0x30],
    },
    "pal1_ember": {
        "label": "Pal 1: Deep Ember (Dark Red / Red / Orange)",
        "colors": [0x0F, 0x06, 0x16, 0x27],
    },
    "pal2_blue": {
        "label": "Pal 2: Blue Flame (Navy / Cyan / White)",
        "colors": [0x0F, 0x02, 0x21, 0x30],
    },
    "pal3_solar": {
        "label": "Pal 3: Solar Gold (Red / Gold / Cream)",
        "colors": [0x0F, 0x16, 0x28, 0x37],
    },
    "pal4_arcane": {
        "label": "Pal 4: Arcane Violet (Purple / Magenta / White)",
        "colors": [0x0F, 0x04, 0x24, 0x30],
    },
}


def _ascii_to_8x16(rows: list[str]) -> list[int]:
    """Convert 16 rows of 8-char '.123' strings into a 128-element flat array."""
    if len(rows) != 16 or any(len(r) != 8 for r in rows):
        raise ValueError("Expected 16 rows of 8 chars")
    ch_map = {".": 0, "0": 0, "1": 1, "2": 2, "3": 3}
    return [ch_map[c] for r in rows for c in r]


def _extract_rom_8x16(rom_bytes: bytes, bank4kb: int, even_tile: int) -> list[int]:
    """Extract an 8x16 sprite (pair of consecutive 8x8 tiles) from iNES/NES2.0 CHR."""
    prg_banks = rom_bytes[4] | ((rom_bytes[9] & 0x0F) << 8)
    chr_off = 16 + prg_banks * 16384
    base = chr_off + bank4kb * 4096
    top = decode_tile(rom_bytes[base + even_tile * 16 : base + (even_tile + 1) * 16])
    bot = decode_tile(rom_bytes[base + (even_tile + 1) * 16 : base + (even_tile + 2) * 16])
    return [px for row in (top + bot) for px in row]


def _load_rom_fireball_parts() -> tuple[list[int], list[int], str]:
    """Read current $84/$85 fireball and $86/$87 halo from build/barba.nes or roms/z2.nes."""
    for candidate in (ROOT / "build" / "barba.nes", ROOT / "roms" / "z2.nes"):
        if candidate.exists():
            rom = candidate.read_bytes()
            fire = _extract_rom_8x16(rom, 0, 0x84)
            halo = _extract_rom_8x16(rom, 0, 0x86)
            return fire, halo, candidate.name
    # Fallback if neither ROM is present
    fire = _ascii_to_8x16([
        "........", "........", "........", "........",
        "........", ".111...1", "11211...", "1232111.",
        "12332111", "112211..", ".11121..", ".111111.",
        "...1....", "........", "........", "........",
    ])
    halo = _ascii_to_8x16([
        "........", ".1....1.", "..1.1...", ".1.22.1.",
        "1.2332.1", ".233332.", "12333321", "23333332",
        "23333332", "12333321", ".233332.", "1.2332.1",
        ".1.22.1.", "..1.1..1", ".1......", "........",
    ])
    return fire, halo, "fallback"


def build_parts_library(rom_fire: list[int], rom_halo: list[int]) -> dict[str, dict[str, list[dict[str, Any]]]]:
    """Return Part A (front/core) and Part B (back/aura) 8x16 sprite libraries."""
    part_a = [
        {
            "id": "rom_fireball",
            "name": "Current ROM Fireball ($85)",
            "note": "Vanilla Z2/Barba 8x16 fireball sprite.",
            "pixels": rom_fire,
        },
        {
            "id": "condensed_core",
            "name": "Condensed Hot Core",
            "note": "Tighter 6x6 bright core with a crisp 2px wake.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "...22...", ".12332..", "1233332.",
                "1233332.", ".12332..", "...22...", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "tear_comet",
            "name": "Teardrop Comet",
            "note": "Forward-weighted fireball nose with clean tapered tail.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "....11..", "..12221.", ".1233321", "12333332",
                "12333332", ".1233321", "..12221.", "....11..",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "twin_mini_orbs",
            "name": "Twin Mini-Orbs",
            "note": "Two distinct mini-fireballs stacked vertically in one 8x16.",
            "pixels": _ascii_to_8x16([
                "........", "........", "..122...", ".12332..",
                ".12321..", "..111...", "........", "........",
                "........", "..111...", ".12321..", ".12332..",
                "..122...", "........", "........", "........",
            ]),
        },
        {
            "id": "sharp_bolt",
            "name": "Plasma Lance Bolt",
            "note": "Sleek horizontal lance-tip projectile for high-speed feel.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "...11...", "1122321.", "23333332",
                "23333332", "1122321.", "...11...", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "hot_dot",
            "name": "White-Hot Inner Bead",
            "note": "Compact 4x4 white/orange bead meant to sit inside an outer blaze.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", "........", "...22...", "..2332..",
                "..2332..", "...22...", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
    ]

    part_b = [
        {
            "id": "rom_halo",
            "name": "Current ROM Halo ($87)",
            "note": "Dithered round glow behind the fireball in cave_light.inc.",
            "pixels": rom_halo,
        },
        {
            "id": "flame_tail",
            "name": "Swept Flame Tail",
            "note": "Directional trailing plume (pairs best with dx = -3 or -4).",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "..1...1.", ".121.1..", "122211..", "2322211.",
                "2322211.", "122211..", ".121.1..", "..1...1.",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "crescent_wave",
            "name": "Forward Shockwave Crescent",
            "note": "Curved energy arc leading the shot (pairs best with dx = +2).",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "...11...",
                "....21..", "....231.", ".....321", ".....332",
                ".....332", ".....321", "....231.", "....21..",
                "...11...", "........", "........", "........",
            ]),
        },
        {
            "id": "starburst",
            "name": "4-Point Starburst Flare",
            "note": "Crisp diamond/cross flare with zero muddy dither.",
            "pixels": _ascii_to_8x16([
                "........", "...1....", "...2....", "...3....",
                "..232...", ".13331..", "1233321.", ".13331..",
                "..232...", "...3....", "...2....", "...1....",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "hollow_ring",
            "name": "Hollow Flame Ring",
            "note": "Clean 1px outer ring that frames the core without obscuring it.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "..1221..",
                ".12..21.", "12....21", "2......2", "2......2",
                "2......2", "12....21", ".12..21.", "..1221..",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "ghost_echo",
            "name": "Ghost Afterimage Echo",
            "note": "Dimmed 2-tone echo of the fireball (pairs best with dx = -4).",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "........",
                "........", ".111...1", "11211...", "1222111.",
                "12222111", "112211..", ".11121..", ".111111.",
                "...1....", "........", "........", "........",
            ]),
        },
        {
            "id": "twin_orbit_orbs",
            "name": "Orbiting Twin Ember Orbs",
            "note": "Upper and lower 3x3 ember satellites that flank the main shot.",
            "pixels": _ascii_to_8x16([
                "........", "..121...", "..232...", "..121...",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "..121...", "..232...", "..121...", "........",
            ]),
        },
        {
            "id": "spiral_sparks",
            "name": "Rotating Corner Sparks",
            "note": "4 crisp corner sparks; H/V-flip rotation creates a swirling aura.",
            "pixels": _ascii_to_8x16([
                "........", "........", ".2......", "232...1.",
                ".2......", "........", "........", "........",
                "........", "........", "........", "......2.",
                ".1...232", "......2.", "........", "........",
            ]),
        },
        {
            "id": "outer_blaze",
            "name": "Jagged Outer Blaze",
            "note": "Bold jagged flame envelope for contrast-palette inner cores.",
            "pixels": _ascii_to_8x16([
                "........", "........", "...1....", ".1.21...",
                "..2221..", ".123221.", "12333221", "12333321",
                "12333321", "12333221", ".123221.", "..2221..",
                ".1.21...", "...1....", "........", "........",
            ]),
        },
        {
            "id": "blank",
            "name": "(None / Single Layer)",
            "note": "Empty back layer to inspect Part A by itself.",
            "pixels": _ascii_to_8x16(["........"] * 16),
        },
    ]

    return {"partA": part_a, "partB": part_b}


def build_candidates() -> list[dict[str, Any]]:
    """Curated 2-part candidates for side-by-side comparison."""
    return [
        {
            "id": "current_rom",
            "name": "Current ROM ($85 + $87)",
            "status": "current",
            "summary": "Live cave_light.inc implementation: $85 fireball over $87 dithered halo, 1px orbit, 2f H/V rotate, Pal 0/1 shimmer.",
            "partA": "rom_fireball",
            "partB": "rom_halo",
            "dx": 0,
            "dy": 0,
            "layerOrder": "a_front",
            "palA": "pal0_fire",
            "palB": "pal0_fire",
            "animMode": "rom_current",
        },
        {
            "id": "cand_comet_tail",
            "name": "1. Comet + Swept Flame Tail",
            "status": "candidate",
            "summary": "Teardrop comet core with a directional trailing flame plume (dx=-3) and subtle 1px vertical flicker.",
            "partA": "tear_comet",
            "partB": "flame_tail",
            "dx": -3,
            "dy": 0,
            "layerOrder": "a_front",
            "palA": "pal0_fire",
            "palB": "pal1_ember",
            "animMode": "tail_flicker",
        },
        {
            "id": "cand_shockwave",
            "name": "2. Core + Forward Shockwave",
            "status": "candidate",
            "summary": "Condensed hot core pushing a pulsing forward plasma crescent (dx=+2) that alternates Pal 0/3.",
            "partA": "condensed_core",
            "partB": "crescent_wave",
            "dx": 2,
            "dy": 0,
            "layerOrder": "a_front",
            "palA": "pal0_fire",
            "palB": "pal3_solar",
            "animMode": "pal_shimmer",
        },
        {
            "id": "cand_starburst",
            "name": "3. Condensed Core + Starburst",
            "status": "candidate",
            "summary": "Clean 4-point starburst flare behind a condensed core; rotates cleanly without muddy dither.",
            "partA": "condensed_core",
            "partB": "starburst",
            "dx": 0,
            "dy": 0,
            "layerOrder": "a_front",
            "palA": "pal0_fire",
            "palB": "pal3_solar",
            "animMode": "hv_rotate_4f",
        },
        {
            "id": "cand_twin_helix",
            "name": "4. Twin Orbs + Orbiting Satellites",
            "status": "candidate",
            "summary": "Literally reads as DOUBLE: twin mini-orbs in front with two ember satellites weaving +-2px.",
            "partA": "twin_mini_orbs",
            "partB": "twin_orbit_orbs",
            "dx": 0,
            "dy": 0,
            "layerOrder": "a_front",
            "palA": "pal0_fire",
            "palB": "pal1_ember",
            "animMode": "weave_y",
        },
        {
            "id": "cand_ghost_echo",
            "name": "5. Fireball + Ghost Echo Trail",
            "status": "candidate",
            "summary": "Classic fireball with a lagging 2-tone afterimage echo (dx=-4) that flickers every 2 frames.",
            "partA": "rom_fireball",
            "partB": "ghost_echo",
            "dx": -4,
            "dy": 0,
            "layerOrder": "a_front",
            "palA": "pal0_fire",
            "palB": "pal1_ember",
            "animMode": "flicker_2f",
        },
        {
            "id": "cand_hollow_ring",
            "name": "6. Core + Hollow Flame Ring",
            "status": "candidate",
            "summary": "Crisp 1px outer ring leaves dark breathing room around the core so it pops against red Palace bricks.",
            "partA": "condensed_core",
            "partB": "hollow_ring",
            "dx": 0,
            "dy": 0,
            "layerOrder": "a_front",
            "palA": "pal0_fire",
            "palB": "pal3_solar",
            "animMode": "orbit_1px",
        },
        {
            "id": "cand_blue_core",
            "name": "7. Blue-Hot Core + Red Outer Blaze",
            "status": "candidate",
            "summary": "High-contrast 2-palette split: Pal 2 blue/white inner bead inside a Pal 0 jagged red/orange outer blaze.",
            "partA": "hot_dot",
            "partB": "outer_blaze",
            "dx": 0,
            "dy": 0,
            "layerOrder": "a_front",
            "palA": "pal2_blue",
            "palB": "pal0_fire",
            "animMode": "hv_rotate_4f",
        },
        {
            "id": "cand_spiral_sparks",
            "name": "8. Lance Bolt + Swirling Sparks",
            "status": "candidate",
            "summary": "Sleek plasma lance surrounded by 4 rotating corner sparks; minimal OAM footprint and high readability.",
            "partA": "sharp_bolt",
            "partB": "spiral_sparks",
            "dx": 0,
            "dy": 0,
            "layerOrder": "a_front",
            "palA": "pal0_fire",
            "palB": "pal3_solar",
            "animMode": "hv_rotate_4f",
        },
    ]


def collect_double_fire_data() -> dict[str, Any]:
    rom_fire, rom_halo, source_name = _load_rom_fireball_parts()
    return {
        "source": source_name,
        "nes_palette": NES_PALETTE,
        "backgrounds": SIDE_VIEW_BACKGROUNDS,
        "palettes": SPRITE_PALETTES,
        "parts": build_parts_library(rom_fire, rom_halo),
        "candidates": build_candidates(),
    }


def write_double_fire_data_js(out_dir: Path | None = None) -> Path:
    """Write `web/local_double_fire_data.js` for the local-only dashboard."""
    target_dir = ROOT / "web" if out_dir is None else out_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "local_double_fire_data.js"
    payload = collect_double_fire_data()
    out_path.write_text(
        "window.DOUBLE_FIRE_DATA = " + json.dumps(payload, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )
    return out_path


if __name__ == "__main__":
    out = write_double_fire_data_js()
    print(f"Wrote {out}")
