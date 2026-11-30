"""Extract & define rolling barrel sprite candidates for the local dev dashboard.

Builds `web/local_barrel_data.js` (never published to GitHub Pages) with:
  - Authentic 64-color NES 2C02 RGB palette & side-view sprite/BG palettes
  - Current ROM 8x16 barrel baseline ($7E), wobble ($80), and debris ($88)
    extracted from `build/barba.nes` (falling back to `roms/z2.nes`/built-in)
  - Baseline and Wobble 8x16 left-half libraries (mirrored 16x16 via H-flip)
  - Animation modes & bounce table for live rolling + wall-shatter preview
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from double_fire_dashboard import SIDE_VIEW_BACKGROUNDS, _ascii_to_8x16, _extract_rom_8x16  # noqa: E402
from ow_tiles_dashboard import NES_PALETTE  # noqa: E402

ROOT = _TOOLS_DIR.parent

BARREL_PALETTES: dict[str, dict[str, Any]] = {
    "pal1_barrel": {
        "label": "Pal 1: Palace Barrel (Red / Orange / White)",
        "colors": [0x0F, 0x16, 0x27, 0x30],
    },
    "pal1_ember": {
        "label": "Pal 1 Alt: Deep Wood (Dark Red / Red / Orange)",
        "colors": [0x0F, 0x06, 0x16, 0x27],
    },
    "pal3_solar": {
        "label": "Pal 3: Solar Oak (Red / Gold / Cream)",
        "colors": [0x0F, 0x16, 0x28, 0x37],
    },
    "pal2_blue": {
        "label": "Pal 2: Iron Keg (Navy / Cyan / White)",
        "colors": [0x0F, 0x02, 0x21, 0x30],
    },
}


def _load_rom_barrel_parts() -> tuple[list[int], list[int], list[int], str]:
    """Read current $7E baseline, $80 wobble, and $88 debris from build/barba.nes."""
    candidate = ROOT / "build" / "barba.nes"
    if candidate.exists():
        rom = candidate.read_bytes()
        base = _extract_rom_8x16(rom, 0, 0x7E)
        wobble = _extract_rom_8x16(rom, 0, 0x80)
        debris = _extract_rom_8x16(rom, 0, 0x88)
        return base, wobble, debris, candidate.name

    base = _ascii_to_8x16([
        "00000111", "00011222", "00122332", "01231111",
        "01212222", "12312331", "12212211", "12212133",
        "12212111", "12212212", "12212222", "01212222",
        "01221111", "00122222", "00011222", "00000111",
    ])
    wobble = _ascii_to_8x16([
        "00000111", "00011111", "00111132", "01111111",
        "01112222", "12312331", "12212211", "12212133",
        "12212111", "12212212", "12212222", "01212222",
        "01221111", "00122222", "00011222", "00000111",
    ])
    debris = _ascii_to_8x16([
        "00001011", "00000230", "00020300", "01223030",
        "00020000", "11233000", "02000000", "00230300",
        "22300000", "02003000", "00130000", "01223300",
        "00010003", "00102300", "00000123", "00001001",
    ])
    return base, wobble, debris, "fallback"


def build_barrel_library(rom_base: list[int], rom_wobble: list[int]) -> dict[str, list[dict[str, Any]]]:
    """Return Baseline and Wobble 8x16 left-half tile libraries."""
    baselines = [
        {
            "id": "rom_baseline",
            "name": "Current ROM Baseline ($7E)",
            "note": "Live 16x16 mirrored side-view barrel from build/barba.nes.",
            "pixels": rom_base,
        },
        {
            "id": "bold_hoop",
            "name": "Bold Iron-Hoop Barrel",
            "note": "Stronger inner hoop contrast and cleaner stave highlights.",
            "pixels": _ascii_to_8x16([
                "00000111", "00011222", "00122332", "01211111",
                "01212222", "12312332", "12212211", "12212133",
                "12212111", "12212212", "12212222", "01212222",
                "01211111", "00122222", "00011222", "00000111",
            ]),
        },
        {
            "id": "dk_keg",
            "name": "DK-Style Stave Keg",
            "note": "Classic Donkey Kong-inspired wooden barrel with chunky rim.",
            "pixels": _ascii_to_8x16([
                "00000111", "00011221", "00122332", "01211111",
                "01212222", "12212332", "12312221", "12312133",
                "12212111", "12212221", "12212222", "01212222",
                "01211111", "00122222", "00011221", "00000111",
            ]),
        },
        {
            "id": "spiked_wheel",
            "name": "Ribbed Wheel Barrel",
            "note": "Heavy outer tread ribs for pronounced spin readability.",
            "pixels": _ascii_to_8x16([
                "00001111", "00012222", "00123311", "01211122",
                "11212232", "12312331", "01212211", "11212133",
                "12212111", "01212212", "11212222", "01211122",
                "00122211", "00012222", "00011222", "00001111",
            ]),
        },
    ]

    wobbles = [
        {
            "id": "rom_wobble",
            "name": "Current ROM Wobble ($80)",
            "note": "Live thicker-red wobble frame from build/barba.nes.",
            "pixels": rom_wobble,
        },
        {
            "id": "subtle_rim",
            "name": "Subtle 2px Rim Wobble",
            "note": "Gentle thicker red band in top 3 rows without swallowing highlights.",
            "pixels": _ascii_to_8x16([
                "00000111", "00011111", "00112332", "01131111",
                "01212222", "12312331", "12212211", "12212133",
                "12212111", "12212212", "12212222", "01212222",
                "01221111", "00122222", "00011222", "00000111",
            ]),
        },
        {
            "id": "heavy_crest",
            "name": "Heavy Top Crest",
            "note": "Bold red top crescent (rows 0-4) for unmistakable wobble pulse.",
            "pixels": _ascii_to_8x16([
                "00000111", "00011111", "00111112", "01111111",
                "01112222", "12312331", "12212211", "12212133",
                "12212111", "12212212", "12212222", "01212222",
                "01221111", "00122222", "00011222", "00000111",
            ]),
        },
        {
            "id": "oval_lurch",
            "name": "1px Oval Lurch (Top Bulb)",
            "note": "Extends 1px outward on rows 1-2 shoulders for an off-round lurch.",
            "pixels": _ascii_to_8x16([
                "00000111", "00111111", "01122332", "01131111",
                "01212222", "12312331", "12212211", "12212133",
                "12212111", "12212212", "12212222", "01212222",
                "01221111", "00122222", "00011222", "00000111",
            ]),
        },
        {
            "id": "same_as_base",
            "name": "(Use Baseline Only)",
            "note": "Disable wobble tile swap to compare pure 4-phase V-flip spin.",
            "pixels": rom_base,
        },
    ]

    return {"baseline": baselines, "wobble": wobbles}


def build_barrel_payload() -> dict[str, Any]:
    """Assemble the full JSON payload for the Barrel Design Lab."""
    rom_base, rom_wobble, rom_debris, source_name = _load_rom_barrel_parts()
    return {
        "source": source_name,
        "nes_palette": NES_PALETTE,
        "backgrounds": SIDE_VIEW_BACKGROUNDS,
        "palettes": BARREL_PALETTES,
        "bounce_table": [0, 1, 2, 3, 4, 4, 4, 4, 4, 4, 3, 2, 1, 0, 0, 0],
        "bounce_styles": {
            "rom_4px": {"label": "ROM 4px Parabolic", "table": [0, 1, 2, 3, 4, 4, 4, 4, 4, 4, 3, 2, 1, 0, 0, 0]},
            "cobble_random": {"label": "Cobble Jitter (Random)", "table": [0, 2, 4, 3, 1, 0, 3, 5, 4, 2, 0, 1, 3, 2, 0, 1]},
            "high_hop_6px": {"label": "High Hop (6px)", "table": [0, 2, 4, 5, 6, 6, 6, 5, 4, 2, 0, 0, 1, 2, 1, 0]},
            "skip_skitter": {"label": "Skip & Skitter", "table": [0, 2, 3, 2, 0, 0, 4, 5, 4, 1, 0, 2, 3, 1, 0, 0]},
            "flat_0px": {"label": "Flat Roll (0px)", "table": [0] * 16},
        },
        "burst_y_table": [0, 3, 5, 6, 7, 7, 6, 5, 3, 1, -2, -5, -8, -11],
        "debris_pixels": rom_debris,
        "parts": build_barrel_library(rom_base, rom_wobble),
    }


def write_barrel_data_js(*, out_dir: Path | None = None) -> Path:
    """Write `web/local_barrel_data.js` for the local Barrel Design Lab."""
    target_dir = (ROOT / "web") if out_dir is None else out_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "local_barrel_data.js"
    payload = json.dumps(build_barrel_payload(), separators=(",", ":"))
    out_path.write_text(f"window.BARREL_DATA = {payload};\n", encoding="utf-8")
    return out_path


if __name__ == "__main__":
    p = write_barrel_data_js()
    print(f"Wrote {p}")
