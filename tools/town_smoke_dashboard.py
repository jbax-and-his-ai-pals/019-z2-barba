"""Extract & define Chimney Smoke candidates for the local Chimney Smoke Lab dashboard.

Builds `web/local_smoke_data.js` (never published to GitHub Pages) with:
  - Authentic 64-color NES 2C02 RGB palette and captured PPU Darunia town scenes:
      `smoke_darunia_west`, `smoke_darunia_secret`, `smoke_darunia_east`
  - Live 3-stage 8x16 chimney smoke sprites ($92/$93, $B2/$B3, $B4/$B5) from
    extended 1 KB CHR bank 229 of `build/barba.nes`
  - Curated 3-stage 8x16 sprite sets (soft cloudlets, white wisps, ribbons, rings, etc.)
  - Rise speeds, wind drift profiles, and curated Chimney Smoke Presets
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from double_fire_dashboard import _ascii_to_8x16  # noqa: E402
from nes import decode_tile  # noqa: E402
from ow_tiles_dashboard import NES_PALETTE  # noqa: E402
import ppu_scene  # noqa: E402

ROOT = _TOOLS_DIR.parent

SMOKE_SCENE_META: dict[str, dict[str, Any]] = {
    "smoke_darunia_west": {
        "label": "Darunia West Cottage (Rm $0F)",
        "wind_dir": 1,
    },
    "smoke_darunia_secret": {
        "label": "Darunia Secret Chimney (Rm $10)",
        "wind_dir": 1,
    },
    "smoke_darunia_east": {
        "label": "Darunia Multi-Chimney (Rm $11)",
        "wind_dir": 1,
    },
}

# Fallback matching tools/build.py smoke_puffs ('.#*O' -> 0, 1, 2, 3)
_FALLBACK_ROM_PUFFS: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (
        ("........", "........", "........", "........", "...OO...", "..OOOO..", "..#OO#..", "...##..."),
        ("..####..", ".######.", "..####..", "........", "........", "........", "........", "........"),
    ),
    (
        ("........", "...OO...", "..OOOO..", ".OOOO#..", "..#OO#..", "..###...", "...##...", "........"),
        ("..###...", ".###OO..", "..####..", "...##...", "........", "........", "........", "........"),
    ),
    (
        ("...O....", "..OO#...", "...##...", "..#.....", "...#....", "........", "........", "........"),
        ("........", "..##....", "...#....", "........", "........", "........", "........", "........"),
    ),
)

_CHAR_MAP = {".": "0", "#": "1", "*": "2", "O": "3"}


def _encode_build_puffs_to_8x16(top_rows: tuple[str, ...], bot_rows: tuple[str, ...]) -> list[int]:
    mapped = ["".join(_CHAR_MAP.get(ch, ".") for ch in row) for row in (*top_rows, *bot_rows)]
    return _ascii_to_8x16(mapped)


def _load_rom_smoke_stages() -> tuple[list[list[int]], str]:
    """Extract live 3-stage 8x16 smoke sprites ($92/$B2/$B4) from extended 1 KB CHR bank 229."""
    barba_path = ROOT / "build" / "barba.nes"
    if barba_path.exists():
        rom = barba_path.read_bytes()
        prg_banks = rom[4] | ((rom[9] & 0x0F) << 8)
        prg_size = prg_banks * 16384
        bank229_off = 16 + prg_size + 229 * 1024
        if bank229_off + 1024 <= len(rom):
            stages: list[list[int]] = []
            for pair_id in (0x92, 0xB2, 0xB4):
                rel = (pair_id - 0x80) * 16
                top = [px for row in decode_tile(rom[bank229_off + rel : bank229_off + rel + 16]) for px in row]
                bot = [px for row in decode_tile(rom[bank229_off + rel + 16 : bank229_off + rel + 32]) for px in row]
                stages.append(top + bot)
            return stages, "build/barba.nes (CHR 229: $92/$B2/$B4)"

    return [_encode_build_puffs_to_8x16(t, b) for t, b in _FALLBACK_ROM_PUFFS], "fallback (tools/build.py)"


def build_smoke_sets(rom_stages: list[list[int]]) -> list[dict[str, Any]]:
    """Curated 3-stage 8x16 chimney smoke sprite sets."""
    return [
        {
            "id": "rom_current",
            "name": "Current ROM ($92/$B2/$B4)",
            "note": "Live ROM puffs (color 1 brick-red + color 3 white on town Pal 1).",
            "stages": rom_stages,
        },
        {
            "id": "cloud_soft",
            "name": "Soft Cloudlet (White + Tan)",
            "note": "Uses only color 3 (white) and color 2 (warm tan/gold) matching sky clouds; zero brick-red.",
            "stages": [
                _ascii_to_8x16([
                    "........", "........", "........", "........",
                    "........", "...33...", "..3332..", "..2322..",
                    "...22...", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "........", "..333...",
                    ".33332..", ".33222..", "..222...", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "..3..2..", "........",
                    ".2....2.", "...2....", "........", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
        {
            "id": "airy_white",
            "name": "Pure White Wisps",
            "note": "Single-color crisp white (color 3 only) rising curls that break into fine flecks.",
            "stages": [
                _ascii_to_8x16([
                    "........", "........", "........", "........",
                    "........", "...33...", "..333...", "...33...",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "........", "..33....",
                    "...33...", "..3..3..", "...3....", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "..3.....", "....3...",
                    ".3......", "...3....", "........", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
        {
            "id": "curling_ribbon",
            "name": "Curling S-Wisp",
            "note": "Slender S-curve vapor ribbon (color 3 highlight + color 2 soft shade).",
            "stages": [
                _ascii_to_8x16([
                    "........", "........", "........", "........",
                    "...3....", "..32....", "..233...", "...22...",
                    "..22....", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "....3...", "...32...",
                    "..23....", "..22....", "...22...", "....2...",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "...3....", "....2...", "..2.....",
                    "...2....", "........", "........", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
        {
            "id": "cozy_rings",
            "name": "Cozy Smoke Rings",
            "note": "Rounded puffball -> airy smoke ring -> scattered wisps (color 3 + color 2).",
            "stages": [
                _ascii_to_8x16([
                    "........", "........", "........", "........",
                    "..333...", ".33233..", ".22222..", "..222...",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "..333...", ".32.23..",
                    ".2...2..", ".22.22..", "..222...", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "..2.3...", ".....2..", ".2......",
                    "...2..2.", "........", "........", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
        {
            "id": "sooty_hearth",
            "name": "Sooty Hearth Plume",
            "note": "3-tone shaded smoke (1 dark core + 2 midtone + 3 cap); great on Pal 3 or ember Pal 1.",
            "stages": [
                _ascii_to_8x16([
                    "........", "........", "........", "..333...",
                    ".33322..", ".22112..", "..111...", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "..333...", ".32232..",
                    "221221..", ".1111...", "..11....", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "..2.2...", "....1...", ".2...1..",
                    "...1....", "........", "........", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
        {
            "id": "subtle_motes",
            "name": "Subtle Hearth Wisps",
            "note": "Delicate 4-6px minimal curling wisps for ultra-clean towns.",
            "stages": [
                _ascii_to_8x16([
                    "........", "........", "........", "........",
                    "........", "...33...", "..23....", "...2....",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "........", "....3...",
                    "..3.2...", "...2....", "........", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _ascii_to_8x16([
                    "........", "........", "...2....", "........",
                    "..2.....", "........", "........", "........",
                    "........", "........", "........", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
    ]


RISE_SPEEDS: list[dict[str, Any]] = [
    {"id": "1_4", "label": "1/4 px/f (15 px/s · Slow)", "num": 1, "den": 4},
    {"id": "1_3", "label": "1/3 px/f (20 px/s · Gentle)", "num": 1, "den": 3},
    {"id": "1_2", "label": "1/2 px/f (30 px/s · ROM Current)", "num": 1, "den": 2},
    {"id": "2_3", "label": "2/3 px/f (40 px/s · Brisk)", "num": 2, "den": 3},
    {"id": "1_1", "label": "1 px/f (60 px/s · Fast)", "num": 1, "den": 1},
]

DRIFT_PROFILES: list[dict[str, Any]] = [
    {
        "id": "rom_right",
        "label": "ROM Sway (0..+4 px right)",
        "steps": [0, 1, 1, 2, 2, 3, 3, 4],
        "fixedRight": True,
    },
    {
        "id": "wind_gentle",
        "label": "Gentle Wind Drift (0..7 px)",
        "steps": [0, 1, 2, 3, 4, 5, 6, 7],
        "fixedRight": False,
    },
    {
        "id": "wind_curve",
        "label": "Chimney Plume Bend (0..12 px)",
        "steps": [0, 0, 1, 2, 4, 6, 9, 12],
        "fixedRight": False,
    },
    {
        "id": "s_curl",
        "label": "Calm S-Curl (0,+1,+2,+1,0,-1,0,+1)",
        "steps": [0, 1, 2, 1, 0, -1, 0, 1],
        "fixedRight": False,
    },
    {
        "id": "wind_curl",
        "label": "Wind + Curl (0..8 px)",
        "steps": [0, 1, 3, 2, 3, 5, 7, 8],
        "fixedRight": False,
    },
    {
        "id": "straight",
        "label": "Straight Up (0 px)",
        "steps": [0, 0, 0, 0, 0, 0, 0, 0],
        "fixedRight": False,
    },
]

SMOKE_PRESETS: list[dict[str, Any]] = [
    {
        "id": "cloud_breeze",
        "name": "Soft Cloudlet Breeze",
        "note": "White + warm-tan cloudlet puffs rising gently and bending with the East/West wind.",
        "cfg": {
            "setId": "cloud_soft",
            "stageIds": ["cloud_soft", "cloud_soft", "cloud_soft"],
            "palSlot": 1,
            "puffsPerChimney": 2,
            "riseSpeedId": "1_3",
            "climbPx": 38,
            "driftId": "wind_curve",
            "stage1Pct": 32,
            "stage2Pct": 68,
            "spawnXOff": 0,
            "spawnYOff": -2,
            "fadeOutFlicker": 4,
            "fadeInFlicker": 2,
            "hflipMode": "alt_puff",
            "behindBg": True,
        },
    },
    {
        "id": "airy_gentle",
        "name": "Pure White Wisps",
        "note": "Crisp white-only curls with gentle wind drift and soft flicker-fade.",
        "cfg": {
            "setId": "airy_white",
            "stageIds": ["airy_white", "airy_white", "airy_white"],
            "palSlot": 1,
            "puffsPerChimney": 2,
            "riseSpeedId": "1_4",
            "climbPx": 34,
            "driftId": "wind_gentle",
            "stage1Pct": 30,
            "stage2Pct": 66,
            "spawnXOff": 0,
            "spawnYOff": -2,
            "fadeOutFlicker": 4,
            "fadeInFlicker": 2,
            "hflipMode": "alt_puff",
            "behindBg": True,
        },
    },
    {
        "id": "curling_cottage",
        "name": "Curling S-Ribbon",
        "note": "Slender curling vapor ribbon with 3 puffs per chimney.",
        "cfg": {
            "setId": "curling_ribbon",
            "stageIds": ["curling_ribbon", "curling_ribbon", "curling_ribbon"],
            "palSlot": 1,
            "puffsPerChimney": 3,
            "riseSpeedId": "1_3",
            "climbPx": 42,
            "driftId": "wind_curl",
            "stage1Pct": 33,
            "stage2Pct": 68,
            "spawnXOff": 0,
            "spawnYOff": 0,
            "fadeOutFlicker": 4,
            "fadeInFlicker": 0,
            "hflipMode": "stage1_flip",
            "behindBg": True,
        },
    },
    {
        "id": "cozy_rings",
        "name": "Cozy Smoke Rings",
        "note": "Rounded puffs opening into airy smoke rings over the chimney.",
        "cfg": {
            "setId": "cozy_rings",
            "stageIds": ["cozy_rings", "cozy_rings", "cozy_rings"],
            "palSlot": 1,
            "puffsPerChimney": 2,
            "riseSpeedId": "1_4",
            "climbPx": 36,
            "driftId": "s_curl",
            "stage1Pct": 28,
            "stage2Pct": 66,
            "spawnXOff": 0,
            "spawnYOff": -2,
            "fadeOutFlicker": 4,
            "fadeInFlicker": 2,
            "hflipMode": "off",
            "behindBg": True,
        },
    },
    {
        "id": "charcoal_hearth",
        "name": "Sooty Hearth (Pal 3)",
        "note": "3-tone shaded plume using hardware Pal 3 (black/blue-grey/pale peach) or Pal 1.",
        "cfg": {
            "setId": "sooty_hearth",
            "stageIds": ["sooty_hearth", "sooty_hearth", "sooty_hearth"],
            "palSlot": 3,
            "puffsPerChimney": 2,
            "riseSpeedId": "1_3",
            "climbPx": 36,
            "driftId": "wind_gentle",
            "stage1Pct": 32,
            "stage2Pct": 68,
            "spawnXOff": 0,
            "spawnYOff": -2,
            "fadeOutFlicker": 4,
            "fadeInFlicker": 0,
            "hflipMode": "alt_puff",
            "behindBg": True,
        },
    },
    {
        "id": "subtle_minimal",
        "name": "Subtle Minimal Wisps",
        "note": "Ultra-light 4-6px wisps that never compete with clouds or sprites.",
        "cfg": {
            "setId": "subtle_motes",
            "stageIds": ["subtle_motes", "subtle_motes", "subtle_motes"],
            "palSlot": 1,
            "puffsPerChimney": 2,
            "riseSpeedId": "1_4",
            "climbPx": 30,
            "driftId": "wind_gentle",
            "stage1Pct": 34,
            "stage2Pct": 70,
            "spawnXOff": 0,
            "spawnYOff": -2,
            "fadeOutFlicker": 4,
            "fadeInFlicker": 2,
            "hflipMode": "alt_puff",
            "behindBg": True,
        },
    },
    {
        "id": "rom_baseline",
        "name": "Current ROM Baseline",
        "note": "Exact src/town_smoke.inc behavior ($92/$B2/$B4, Pal 1, 1/2 px/f, 32px climb).",
        "cfg": {
            "setId": "rom_current",
            "stageIds": ["rom_current", "rom_current", "rom_current"],
            "palSlot": 1,
            "puffsPerChimney": 2,
            "riseSpeedId": "1_2",
            "climbPx": 32,
            "driftId": "rom_right",
            "stage1Pct": 31,
            "stage2Pct": 69,
            "spawnXOff": 0,
            "spawnYOff": 0,
            "fadeOutFlicker": 0,
            "fadeInFlicker": 0,
            "hflipMode": "off",
            "behindBg": True,
        },
    },
]


def _load_smoke_scenes() -> dict[str, Any]:
    """Load authentic PPU Darunia chimney scenes (stripping ref RGB buffers)."""
    want = list(SMOKE_SCENE_META.keys())
    raw_scenes = ppu_scene.load_or_capture_scenes(want)
    out: dict[str, Any] = {}
    for sid in want:
        sc = dict(raw_scenes[sid])
        sc.pop("ref", None)
        sc.update(SMOKE_SCENE_META[sid])
        out[sid] = sc
    return out


def build_town_smoke_payload() -> dict[str, Any]:
    """Assemble the full JSON payload for the Chimney Smoke Lab."""
    rom_stages, source_name = _load_rom_smoke_stages()
    return {
        "source": source_name,
        "nes_palette": NES_PALETTE,
        "scenes": _load_smoke_scenes(),
        "sets": build_smoke_sets(rom_stages),
        "rise_speeds": RISE_SPEEDS,
        "drift_profiles": DRIFT_PROFILES,
        "presets": SMOKE_PRESETS,
    }


def write_town_smoke_data_js(*, out_dir: Path | None = None) -> Path:
    """Write `web/local_smoke_data.js` for the local Chimney Smoke Lab."""
    target_dir = (ROOT / "web") if out_dir is None else out_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "local_smoke_data.js"
    payload = json.dumps(build_town_smoke_payload(), separators=(",", ":"))
    out_path.write_text(f"window.TOWN_SMOKE_DATA = {payload};\n", encoding="utf-8")
    return out_path


if __name__ == "__main__":
    p = write_town_smoke_data_js()
    print(f"Wrote {p}")
