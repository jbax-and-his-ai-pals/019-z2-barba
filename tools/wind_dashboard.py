"""Extract & define Wind Mote candidates for the local Wind Lab dashboard.

Builds `web/local_wind_data.js` (never published to GitHub Pages) with:
  - Authentic 64-color NES 2C02 RGB palette and captured PPU scenes:
      `wind_west_grass`, `wind_east_grass`, `wind_p1_outdoor`
  - Live wind mote 8x16 sprite tile extracted from `build/barba.nes`
  - Primary & Fade 8x16 sprite candidate libraries
  - Exact NES fixed-point speed steps and curated Wind Presets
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
from ow_tiles_dashboard import NES_PALETTE  # noqa: E402
import ppu_scene  # noqa: E402

ROOT = _TOOLS_DIR.parent

WIND_SCENE_META: dict[str, dict[str, Any]] = {
    "wind_west_grass": {
        "label": "West Hyrule Grass",
        "wind_dir": -1,
        "cloud_mode": "bg",
    },
    "wind_east_grass": {
        "label": "East Hyrule Grass",
        "wind_dir": 1,
        "cloud_mode": "bg",
    },
    "wind_p1_outdoor": {
        "label": "Palace 1 Entrance",
        "wind_dir": -1,
        "cloud_mode": "sprite",
    },
}

WIND_SPEED_STEPS: list[dict[str, Any]] = [
    {"id": "1_16", "label": "1/16 px/f (3.8 px/s · 1x clouds)", "num": 1, "den": 16},
    {"id": "1_12", "label": "1/12 px/f (5.0 px/s · 1.3x clouds)", "num": 1, "den": 12},
    {"id": "1_8",  "label": "1/8 px/f (7.5 px/s · 2x clouds)", "num": 1, "den": 8},
    {"id": "1_6",  "label": "1/6 px/f (10.0 px/s · 2.7x clouds)", "num": 1, "den": 6},
    {"id": "1_4",  "label": "1/4 px/f (15.0 px/s · 4x clouds)", "num": 1, "den": 4},
    {"id": "1_3",  "label": "1/3 px/f (20.0 px/s · 5.3x clouds)", "num": 1, "den": 3},
    {"id": "1_2",  "label": "1/2 px/f (30.0 px/s · 8x clouds)", "num": 1, "den": 2},
    {"id": "1_1",  "label": "1 px/f (60.0 px/s · 16x clouds)", "num": 1, "den": 1},
    {"id": "3_2",  "label": "1.5 px/f (90.0 px/s · 24x clouds)", "num": 3, "den": 2},
    {"id": "2_1",  "label": "2 px/f (120.0 px/s · 32x clouds)", "num": 2, "den": 1},
]

WIND_PRESETS: list[dict[str, Any]] = [
    {
        "id": "producer_multi",
        "name": "Producer Multi-Pool",
        "note": "Producer pick: random pool (2x1 wisp, 4x2 curl, 3x1 bright), 1/4 px/f, 8f cadence, max 1, behind BG.",
        "cfg": {
            "mainId": "prev_2x1_wisp",
            "fadeId": "dot_1x1_soft",
            "swapMode": "last_quarter",
            "speedId": "1_4",
            "cadence": 8,
            "maxActive": 1,
            "lifeMin": 40,
            "lifeSpread": 28,
            "waveMode": "none",
            "fadeOutFlicker": 2,
            "fadeInFlicker": 8,
            "behindBg": True,
            "palSlot": 3,
            "yBand": "sky_mid",
            "poolMode": True,
            "poolIds": ["prev_2x1_wisp", "curl_4x2_wisp", "streak_3x1_bright"],
            "randomVFlip": False,
            "speedJitter": False,
            "noRepeat": True,
        },
    },
    {
        "id": "producer_single",
        "name": "Producer Single (2x1)",
        "note": "Producer settled single-sprite config (2x1 wisp -> 1x1 soft dot, 1/4 px/f, behind BG).",
        "cfg": {
            "mainId": "prev_2x1_wisp",
            "fadeId": "dot_1x1_soft",
            "swapMode": "last_quarter",
            "speedId": "1_4",
            "cadence": 8,
            "maxActive": 1,
            "lifeMin": 40,
            "lifeSpread": 28,
            "waveMode": "none",
            "fadeOutFlicker": 2,
            "fadeInFlicker": 8,
            "behindBg": True,
            "palSlot": 3,
            "yBand": "sky_mid",
            "poolMode": False,
            "poolIds": ["prev_2x1_wisp"],
            "randomVFlip": False,
            "speedJitter": False,
            "noRepeat": False,
        },
    },
    {
        "id": "prev_b1333",
        "name": "Prev ROM (b1333)",
        "note": "2x1 white+cyan wisp, 1 px/f (60 px/s), 32f cadence, max 4, life 28..43f.",
        "cfg": {
            "mainId": "prev_2x1_wisp",
            "fadeId": "same_as_main",
            "swapMode": "off",
            "speedId": "1_1",
            "cadence": 32,
            "maxActive": 4,
            "lifeMin": 28,
            "lifeSpread": 15,
            "waveMode": "none",
            "fadeOutFlicker": 4,
            "fadeInFlicker": 0,
            "behindBg": False,
            "palSlot": 3,
            "yBand": "sky_mid",
        },
    },
    {
        "id": "cur_b1344",
        "name": "Current ROM (b1344)",
        "note": "1x1 white mote, 1/8 px/f (7.5 px/s = 2x clouds), 128f cadence, max 3, life 80..111f.",
        "cfg": {
            "mainId": "cur_1x1_white",
            "fadeId": "same_as_main",
            "swapMode": "off",
            "speedId": "1_8",
            "cadence": 128,
            "maxActive": 3,
            "lifeMin": 80,
            "lifeSpread": 31,
            "waveMode": "none",
            "fadeOutFlicker": 4,
            "fadeInFlicker": 0,
            "behindBg": False,
            "palSlot": 3,
            "yBand": "sky_mid",
        },
    },
    {
        "id": "gentle_breeze",
        "name": "Gentle Breeze",
        "note": "2x1 wisp, 1/4 px/f (15 px/s = 4x clouds), 64f cadence, max 2, life 48..79f.",
        "cfg": {
            "mainId": "prev_2x1_wisp",
            "fadeId": "same_as_main",
            "swapMode": "off",
            "speedId": "1_4",
            "cadence": 64,
            "maxActive": 2,
            "lifeMin": 48,
            "lifeSpread": 31,
            "waveMode": "none",
            "fadeOutFlicker": 4,
            "fadeInFlicker": 0,
            "behindBg": False,
            "palSlot": 3,
            "yBand": "sky_mid",
        },
    },
    {
        "id": "soft_drift",
        "name": "Soft Drift",
        "note": "2x1 wisp, 1/6 px/f (10 px/s), 80f cadence, max 2, life 64..95f.",
        "cfg": {
            "mainId": "prev_2x1_wisp",
            "fadeId": "dot_1x1_soft",
            "swapMode": "last_quarter",
            "speedId": "1_6",
            "cadence": 80,
            "maxActive": 2,
            "lifeMin": 64,
            "lifeSpread": 31,
            "waveMode": "none",
            "fadeOutFlicker": 4,
            "fadeInFlicker": 0,
            "behindBg": False,
            "palSlot": 3,
            "yBand": "sky_mid",
        },
    },
    {
        "id": "taper_gust",
        "name": "Taper Gust",
        "note": "2x1 wisp tapering to 1x1 dot, 1/3 px/f (20 px/s), 48f cadence, max 2, life 40..63f.",
        "cfg": {
            "mainId": "prev_2x1_wisp",
            "fadeId": "dot_1x1_white",
            "swapMode": "last_half",
            "speedId": "1_3",
            "cadence": 48,
            "maxActive": 2,
            "lifeMin": 40,
            "lifeSpread": 23,
            "waveMode": "none",
            "fadeOutFlicker": 4,
            "fadeInFlicker": 0,
            "behindBg": False,
            "palSlot": 3,
            "yBand": "sky_mid",
        },
    },
    {
        "id": "crisp_streaks",
        "name": "Crisp Streaks",
        "note": "3x1 tapered streak, 1/2 px/f (30 px/s), 48f cadence, max 3, life 36..55f.",
        "cfg": {
            "mainId": "streak_3x1_taper",
            "fadeId": "wisp_2x1_soft",
            "swapMode": "last_quarter",
            "speedId": "1_2",
            "cadence": 48,
            "maxActive": 3,
            "lifeMin": 36,
            "lifeSpread": 19,
            "waveMode": "none",
            "fadeOutFlicker": 4,
            "fadeInFlicker": 0,
            "behindBg": False,
            "palSlot": 3,
            "yBand": "sky_mid",
        },
    },
    {
        "id": "pollen_bob",
        "name": "Pollen Bob",
        "note": "1x1 white mote with gentle vertical bob, 1/4 px/f, 64f cadence, max 3, life 60..95f.",
        "cfg": {
            "mainId": "cur_1x1_white",
            "fadeId": "dot_1x1_soft",
            "swapMode": "last_quarter",
            "speedId": "1_4",
            "cadence": 64,
            "maxActive": 3,
            "lifeMin": 60,
            "lifeSpread": 35,
            "waveMode": "gentle_bob",
            "fadeOutFlicker": 4,
            "fadeInFlicker": 4,
            "behindBg": False,
            "palSlot": 3,
            "yBand": "full",
        },
    },
]


def _load_rom_wind_tile() -> tuple[list[int], str]:
    """Read current wind mote 8x16 tile from build/barba.nes (CHR bank 2 $E4/$E5)."""
    candidate = ROOT / "build" / "barba.nes"
    if candidate.exists():
        rom = candidate.read_bytes()
        return _extract_rom_8x16(rom, 2, 0xE4), candidate.name
    fallback = _ascii_to_8x16([
        "........", "........", "........", "...3....",
        "........", "........", "........", "........",
        "........", "........", "........", "........",
        "........", "........", "........", "........",
    ])
    return fallback, "fallback"


def build_wind_libraries(rom_tile: list[int]) -> dict[str, list[dict[str, Any]]]:
    """Return Primary and Fade 8x16 sprite candidate libraries for Wind Lab."""
    main_lib = [
        {
            "id": "prev_2x1_wisp",
            "name": "Prev 2x1 Wisp (32)",
            "note": "Previous ROM (b1333) 2x1 white+tint wind wisp.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "...32...",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "cur_1x1_white",
            "name": "Current 1x1 White (3)",
            "note": "Current ROM (b1344) 1x1 pure white mote.",
            "pixels": rom_tile,
        },
        {
            "id": "dot_1x1_soft",
            "name": "Soft 1x1 Tint (2)",
            "note": "Subtle 1x1 color-2 mote (cyan/light-blue).",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "...2....",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "streak_3x1_taper",
            "name": "Taper 3x1 (322)",
            "note": "3x1 wind streak with bright leading pixel and 2px tail.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "..322...",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "streak_3x1_bright",
            "name": "Bright 3x1 (332)",
            "note": "3x1 wind streak with 2px white core and 1px tail.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "..332...",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "streak_4x1_gust",
            "name": "Gust 4x1 (3322)",
            "note": "4x1 horizontal breeze line.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "..3322..",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "streak_5x1_long",
            "name": "Long 5x1 (23322)",
            "note": "5x1 soft-tipped wind streak.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", ".23322..",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "diag_2x2_fleck",
            "name": "Diagonal 2x2 Fleck",
            "note": "Tiny 2x2 diagonal wind fleck.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "...32...",
                "....2...", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "curl_4x2_wisp",
            "name": "Curled 4x2 Wisp",
            "note": "4x2 airy wind curl.",
            "pixels": _ascii_to_8x16([
                "........", "........", "....23..", "..332...",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "pair_twin_specks",
            "name": "Twin Specks",
            "note": "Two staggered 1x1 motes in one 8x16 sprite.",
            "pixels": _ascii_to_8x16([
                "........", "........", "..3.....", "........",
                "........", ".....2..", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "curl_3x2_mini",
            "name": "Mini Curl 3x2",
            "note": "Compact 3x2 airy curl.",
            "pixels": _ascii_to_8x16([
                "........", "........", "...3....", "..22....",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "wisp_2x1_soft",
            "name": "Soft 2x1 Tint (22)",
            "note": "Subtle 2x1 color-2 wisp.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "...22...",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
    ]

    fade_lib = [
        {
            "id": "same_as_main",
            "name": "(Reuse Primary)",
            "note": "Single-tile mode: reuse Primary sprite.",
            "pixels": rom_tile,
        },
        {
            "id": "dot_1x1_white",
            "name": "Fade 1x1 White (3)",
            "note": "Shrinks to a single 1x1 white pixel.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "...3....",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "dot_1x1_soft",
            "name": "Fade 1x1 Tint (2)",
            "note": "Shrinks to a single 1x1 color-2 pixel.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "...2....",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "wisp_2x1_soft",
            "name": "Fade 2x1 Soft (22)",
            "note": "Dims to a 2x1 color-2 wisp.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "...22...",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
        {
            "id": "streak_3x1_dotted",
            "name": "Fade 3x1 Broken (2.2)",
            "note": "Breaks into two separated pixels.",
            "pixels": _ascii_to_8x16([
                "........", "........", "........", "..2.2...",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
                "........", "........", "........", "........",
            ]),
        },
    ]

    return {"main": main_lib, "fade": fade_lib}


def _load_wind_scenes() -> dict[str, Any]:
    """Load authentic PPU scenes for Wind Lab (stripping ref RGB buffers)."""
    want = list(WIND_SCENE_META.keys())
    raw_scenes = ppu_scene.load_or_capture_scenes(want)
    out: dict[str, Any] = {}
    for sid in want:
        sc = dict(raw_scenes[sid])
        sc.pop("ref", None)
        sc.update(WIND_SCENE_META[sid])
        out[sid] = sc
    return out


def build_wind_payload() -> dict[str, Any]:
    """Assemble the full JSON payload for the Wind Lab."""
    rom_tile, source_name = _load_rom_wind_tile()
    return {
        "source": source_name,
        "nes_palette": NES_PALETTE,
        "scenes": _load_wind_scenes(),
        "parts": build_wind_libraries(rom_tile),
        "speed_steps": WIND_SPEED_STEPS,
        "presets": WIND_PRESETS,
    }


def write_wind_data_js(*, out_dir: Path | None = None) -> Path:
    """Write `web/local_wind_data.js` for the local Wind Lab."""
    target_dir = (ROOT / "web") if out_dir is None else out_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "local_wind_data.js"
    payload = json.dumps(build_wind_payload(), separators=(",", ":"))
    out_path.write_text(f"window.WIND_LAB_DATA = {payload};\n", encoding="utf-8")
    return out_path


if __name__ == "__main__":
    p = write_wind_data_js()
    print(f"Wrote {p}")
