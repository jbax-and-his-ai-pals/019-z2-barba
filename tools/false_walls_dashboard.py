"""Extract palace BG tiles, Barba sprite, and false-wall wave presets for the local dev dashboard.

Builds `web/local_false_walls_data.js` (never published to GitHub Pages) with:
  - Authentic 64-color NES 2C02 RGB palette
  - Palace 5 (CHR 0x17), Palace 6 (CHR 0x19), and Great Palace (CHR 0x0D) BG tiles
    ($64/$65 brick, $68/$69 interior bg, $8E-$91/$A5-$A6 column, $BA-$BD breakable)
  - Barba standing sprite + $78/$79 sparkle tiles from build/barba.nes (with fallback)
  - Curated false-wall wave / IRQ / sparkle presets for live iteration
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
import ppu_scene  # noqa: E402

ROOT = _TOOLS_DIR.parent

PALACES: dict[str, dict[str, Any]] = {
    "p5": {
        "label": "Palace 5 (Green)",
        "chr_bank": 0x17,
        "brick_pal": [0x0F, 0x0F, 0x0A, 0x2A],
        "accent_pal": [0x0F, 0x0A, 0x16, 0x30],
        "bg_pal": [0x0F, 0x32, 0x22, 0x02],
    },
    "p6": {
        "label": "Palace 6 (Crimson)",
        "chr_bank": 0x19,
        "brick_pal": [0x0F, 0x0F, 0x05, 0x25],
        "accent_pal": [0x0F, 0x05, 0x16, 0x30],
        "bg_pal": [0x0F, 0x30, 0x10, 0x00],
    },
    "gp": {
        "label": "Great Palace (Gold)",
        "chr_bank": 0x0D,
        "brick_pal": [0x0F, 0x07, 0x27, 0x37],
        "accent_pal": [0x0F, 0x07, 0x16, 0x30],
        "bg_pal": [0x0F, 0x3C, 0x1C, 0x0C],
    },
}

PRESETS: list[dict[str, Any]] = [
    {
        "id": "rom_current",
        "label": "ROM Current (ChkPalaceR1_6)",
        "desc": "1 px 2-row traveling ripple (3 steps: rows 0-1, 2-3, 4-5), 16f/step (48f active) + 208f pause = 256f cycle.",
        "effect": "band_1px",
        "stepFrames": 16,
        "pauseFrames": 208,
        "burstCount": 1,
        "amp": 1,
        "dir": "down",
    },
    {
        "id": "whisper_1row",
        "label": "Ultra-Subtle 1-Row Whisper",
        "desc": "Single-scanline 1 px whisper gliding down, 14f/step, 180f pause.",
        "effect": "band_1row",
        "stepFrames": 14,
        "pauseFrames": 180,
        "burstCount": 1,
        "amp": 1,
        "dir": "down",
    },
    {
        "id": "slow_mirage",
        "label": "Slow Mirage (±1px Sine)",
        "desc": "Gentle ±1 px sine wave across brick rows, 16f/step, 210f pause.",
        "effect": "sine_pm1",
        "stepFrames": 16,
        "pauseFrames": 210,
        "burstCount": 1,
        "amp": 1,
        "dir": "down",
    },
    {
        "id": "heat_haze",
        "label": "Alternating-Line Heat Haze",
        "desc": "Even/odd scanlines shimmer in counter-phase, 2 ripples, 180f pause.",
        "effect": "alt_haze",
        "stepFrames": 12,
        "pauseFrames": 180,
        "burstCount": 2,
        "amp": 1,
        "dir": "down",
    },
    {
        "id": "whole_breathe",
        "label": "Whole-Brick 1px Sway",
        "desc": "Entire false brick shifts 1 px and back, 18f/step, 210f pause.",
        "effect": "whole_sway",
        "stepFrames": 18,
        "pauseFrames": 210,
        "burstCount": 1,
        "amp": 1,
        "dir": "bounce",
    },
    {
        "id": "mortar_glint",
        "label": "Subtle Mortar Edge Pulse",
        "desc": "Only the mortar seam rows (0, 3, 4, 7) shift 1 px, 10f/step, 200f pause.",
        "effect": "mortar_pulse",
        "stepFrames": 10,
        "pauseFrames": 200,
        "burstCount": 1,
        "amp": 1,
        "dir": "down",
    },
    {
        "id": "irq_full_compare",
        "label": "Full-Scanline $2005 IRQ Wave",
        "desc": "Compare: hardware $2005 scroll IRQ waves the entire horizontal scanline.",
        "effect": "irq_full_line",
        "stepFrames": 10,
        "pauseFrames": 180,
        "burstCount": 1,
        "amp": 1,
        "dir": "down",
    },
    {
        "id": "irq_band_compare",
        "label": "Narrow-Band $2005 IRQ",
        "desc": "Compare: 2-row $2005 scroll IRQ band still shifts solid bricks on those lines.",
        "effect": "irq_band_full",
        "stepFrames": 12,
        "pauseFrames": 180,
        "burstCount": 1,
        "amp": 1,
        "dir": "down",
    },
]

_FALLBACK_SPARKLE_79 = [
    0,0,0,0,0,0,0,0,
    0,0,0,0,0,0,0,0,
    0,0,0,0,0,0,0,0,
    0,0,0,0,0,0,2,0,
    0,1,0,0,0,2,3,2,
    0,0,0,0,0,0,2,0,
    0,0,0,0,0,0,0,0,
    0,0,0,0,0,0,0,0,
]


def _decode_rom_tile(rom: bytes, chr_off: int, bank: int, tile_idx: int) -> list[int]:
    off = chr_off + bank * 4096 + tile_idx * 16
    return [px for row in decode_tile(rom[off : off + 16]) for px in row]


def _extract_sparkle_79() -> list[int]:
    """Extract $79 sparkle 8x8 tile from build/barba.nes bank 4 if available."""
    barba_path = ROOT / "build" / "barba.nes"
    if not barba_path.exists():
        return _FALLBACK_SPARKLE_79
    rom = barba_path.read_bytes()
    prg_size = rom[4] * 16384 + ((rom[9] & 0x0F) << 8) * 16384
    chr_off = 16 + prg_size
    return _decode_rom_tile(rom, chr_off, 0x04, 0x79)


def build_false_walls_payload() -> dict[str, Any]:
    want = ["fw_p5_wall", "fw_p6_floor", "fw_gp_wall", "fw_gp_floor", "fw_gp_ceiling"]
    raw_scenes = ppu_scene.load_or_capture_scenes(want)
    scenes_out: dict[str, Any] = {}
    for sid, sc in raw_scenes.items():
        sc_copy = dict(sc)
        sc_copy.pop("ref", None)
        scenes_out[sid] = sc_copy

    return {
        "nes_palette": NES_PALETTE,
        "scenes": scenes_out,
        "sparkle79": _extract_sparkle_79(),
        "sparkle_pal": [0x0F, 0x02, 0x21, 0x30],
        "presets": PRESETS,
    }


def write_false_walls_data_js(out_dir: Path | None = None) -> Path:
    """Write `web/local_false_walls_data.js` for the local-only dashboard."""
    target_dir = out_dir or (ROOT / "web")
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "local_false_walls_data.js"
    payload = build_false_walls_payload()
    out_path.write_text(
        "window.FALSE_WALLS_DATA = " + json.dumps(payload, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )
    return out_path


if __name__ == "__main__":
    p = write_false_walls_data_js()
    print(f"Wrote {p}")
