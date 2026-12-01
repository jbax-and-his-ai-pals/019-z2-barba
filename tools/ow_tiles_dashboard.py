"""Extract overworld environment tile animations for the local dev dashboard.

Builds `web/local_ow_tiles_data.js` (never published to GitHub Pages) with:
  - All animated overworld environment tile types from the ROM:
      * Water ($6E) — Settled (R0 CHR bankswitch + OAM sun-glint crest)
      * Swamp ($6F) — Settled (R0 CHR bankswitch + OAM marsh bubble)
      * Desert ($6C) — Settled (OAM sand sparkle)
      * Mountain / Lava ($64-$67) — Settled ambience (OAM rising ember)
      * Graveyard ($70/$71) — Settled ambience (OAM cross wisp)
      * Forest ($68-$6B) — Iterating (CHR 31 R1 $A4-$AF + candidate possibilities)
      * Grass ($6D) — Iterating (CHR 31 R1 $9E-$A3 + candidate possibilities)
  - Live 8x8 2bpp pixel grids extracted from `build/barba.nes` (or synthesized
    deterministically from `roms/z2.nes` when `build/barba.nes` is absent).
"""
from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from nes import CHR_OFFSET, decode_tile, encode_tile, load_source  # noqa: E402

ROOT = _TOOLS_DIR.parent

# Standard 64-color NES 2C02 RGB palette (matches tools/duck_dashboard.py).
NES_PALETTE: list[list[int]] = [
    [84, 84, 84], [0, 30, 116], [8, 16, 144], [48, 0, 136],
    [68, 0, 100], [92, 0, 48], [84, 4, 0], [60, 24, 0],
    [32, 42, 0], [8, 58, 0], [0, 64, 0], [0, 60, 0],
    [0, 50, 60], [0, 0, 0], [0, 0, 0], [0, 0, 0],
    [152, 150, 152], [8, 76, 196], [48, 50, 236], [92, 30, 228],
    [136, 20, 176], [160, 20, 100], [152, 34, 32], [120, 60, 0],
    [84, 90, 0], [40, 114, 0], [8, 124, 0], [0, 118, 40],
    [0, 102, 120], [0, 0, 0], [0, 0, 0], [0, 0, 0],
    [236, 238, 236], [76, 154, 236], [120, 124, 236], [176, 98, 236],
    [228, 84, 236], [236, 88, 180], [236, 106, 100], [212, 136, 32],
    [160, 170, 0], [116, 196, 0], [76, 208, 32], [56, 204, 108],
    [56, 180, 204], [60, 60, 60], [0, 0, 0], [0, 0, 0],
    [236, 238, 236], [168, 204, 236], [188, 188, 236], [212, 178, 236],
    [236, 174, 236], [236, 174, 212], [236, 180, 176], [228, 196, 144],
    [204, 210, 120], [180, 222, 120], [168, 226, 144], [152, 226, 180],
    [160, 214, 228], [160, 162, 160], [0, 0, 0], [0, 0, 0],
]

# Authentic Zelda II Overworld BG & Sprite palettes (index 0..3) from prg7.asm $C458.
OVERWORLD_PALETTES: dict[str, dict[str, Any]] = {
    "west_foliage": {"label": "Overworld Foliage (BG0)", "colors": [0x0F, 0x30, 0x29, 0x19]},
    "east_foliage": {"label": "East Hyrule Foliage (BG0)", "colors": [0x0F, 0x30, 0x29, 0x19]},
    "water_desert": {"label": "Water & Desert (BG3)", "colors": [0x0F, 0x30, 0x36, 0x21]},
    "mountain_grave": {"label": "Mountain & Graveyard (BG1)", "colors": [0x0F, 0x30, 0x28, 0x17]},
    "road": {"label": "Road (BG2)", "colors": [0x0F, 0x30, 0x28, 0x00]},
    "saria_swamp": {"label": "Swamp / Foul Water (BG0)", "colors": [0x0F, 0x30, 0x29, 0x19]},
    "spr0": {"label": "Overworld Sprite Pal 0 (Glint/Ember/Bubble)", "colors": [0x0F, 0x16, 0x27, 0x30]},
    "spr2": {"label": "Overworld Sprite Pal 2 (Water Crest)", "colors": [0x0F, 0x30, 0x16, 0x0F]},
}


def _ror8(byte: int, shift: int) -> int:
    s = shift % 8
    return ((byte >> s) | (byte << (8 - s))) & 0xFF


def _shift_tile_rows(tile_bytes: bytes, row_shifts: dict[int, int], *, wrap: bool) -> bytes:
    buf = bytearray(tile_bytes)
    for row, shift in row_shifts.items():
        for plane in (0, 8):
            val = buf[plane + row]
            if wrap:
                buf[plane + row] = _ror8(val, shift)
            else:
                buf[plane + row] = ((val >> shift) if shift > 0 else (val << -shift)) & 0xFF
    return bytes(buf)


def _tile_to_flat(tile_bytes: bytes) -> list[int]:
    grid = decode_tile(tile_bytes)
    return [px for row in grid for px in row]


def _flat_to_rows(flat: list[int]) -> list[list[int]]:
    return [flat[r * 8:(r + 1) * 8] for r in range(8)]


def _rows_to_flat(rows: list[list[int]]) -> list[int]:
    return [px for row in rows for px in row]


def _parse_chr_offsets_from_ines(rom: bytes) -> tuple[int, int]:
    """Return (prg_size, chr_offset) from an iNES / NES 2.0 header."""
    if len(rom) < 16 or rom[:4] != b"NES\x1a":
        raise ValueError("Not a valid iNES/NES 2.0 ROM")
    prg_lsb = rom[4]
    prg_msb = rom[9] & 0x0F
    prg_banks = prg_lsb | (prg_msb << 8)
    prg_size = prg_banks * 16384
    return prg_size, 16 + prg_size


def _load_overworld_chr_data() -> dict[str, Any]:
    """Load base CHR 30/31, extended R0 banks 230/232/234/236, and R1 variants."""
    barba_path = ROOT / "build" / "barba.nes"
    z2_path = ROOT / "roms" / "z2.nes"

    if barba_path.exists():
        rom = barba_path.read_bytes()
        _, chr_off = _parse_chr_offsets_from_ines(rom)
        ow_r0 = rom[chr_off + 31 * 4096:chr_off + 31 * 4096 + 2048]
        ow_r1 = rom[chr_off + 31 * 4096 + 2048:chr_off + 32 * 4096]
        # Extended CHR starts at 256 KB into CHR (bank 128 * 1KB = 131072).
        ext_banks: dict[int, bytes] = {124: ow_r0}
        for b in (230, 232, 234, 236):
            off = chr_off + b * 1024
            ext_banks[b] = rom[off:off + 2048]
        source_label = "build/barba.nes"
        return {
            "source": source_label,
            "ow_r0": ow_r0,
            "ow_r1": ow_r1,
            "ext_r0": ext_banks,
        }

    if not z2_path.exists():
        raise FileNotFoundError("Neither build/barba.nes nor roms/z2.nes found")

    src = load_source(z2_path)
    # In vanilla z2.nes, overworld tiles live in CHR bank 16+17.
    ow_r0 = src[CHR_OFFSET + 16 * 4096:CHR_OFFSET + 16 * 4096 + 2048]
    ow_r1 = bytearray(src[CHR_OFFSET + 17 * 4096:CHR_OFFSET + 17 * 4096 + 2048])

    # Synthesize the exact build.py extended water/swamp R0 banks.
    ext_banks = {124: ow_r0}
    for slot, (top_shift, bot_shift) in enumerate(((1, -1), (2, -2), (-1, 1), (-2, 2))):
        variant = bytearray(ow_r0)
        for tid in (0x6E, 0x6F):
            t_off = tid * 16
            for row in range(8):
                shift = top_shift if row < 4 else bot_shift
                variant[t_off + row] = _ror8(variant[t_off + row], shift)
                variant[t_off + 8 + row] = _ror8(variant[t_off + 8 + row], shift)
        ext_banks[230 + slot * 2] = bytes(variant)

    # Synthesize the exact build.py CHR 31 R1 grass & forest variants ($9E..$AF).
    grass_variants = (
        {0: 1, 1: 1},
        {0: -1, 1: -1},
        {5: 1, 6: 1},
        {5: -1, 6: -1},
        {0: 1, 1: 1, 2: 1, 5: 1, 6: 1},
        {0: 1, 1: 1, 5: -1, 6: -1},
    )
    for idx, rs in enumerate(grass_variants):
        tid = 0x9E + idx
        t_src = ow_r0[0x6D * 16:0x6E * 16]
        ow_r1[(tid - 0x80) * 16:(tid - 0x7F) * 16] = _shift_tile_rows(t_src, rs, wrap=True)

    forest_tl_variants = (
        {0: 1, 1: 1},
        {1: -1, 2: -1},
        {4: -1, 6: -1},
        {4: 1, 6: 1},
        {0: 1, 1: 1, 4: 1},
        {2: -1, 3: -1, 6: -1},
    )
    for idx, rs in enumerate(forest_tl_variants):
        tid = 0xA4 + idx
        t_src = ow_r0[0x68 * 16:0x69 * 16]
        ow_r1[(tid - 0x80) * 16:(tid - 0x7F) * 16] = _shift_tile_rows(t_src, rs, wrap=False)

    return {
        "source": "roms/z2.nes (recipe)",
        "ow_r0": ow_r0,
        "ow_r1": bytes(ow_r1),
        "ext_r0": ext_banks,
    }


def _parse_foliage_sequences(path: Path) -> list[list[int]]:
    """Parse FolSeqTiles 10x4 table from src/ow_foliage.inc."""
    text = path.read_text(encoding="utf-8")
    m = re.search(r"FolSeqTiles:\s*\n((?:\s*\.byte\s+[^\n]+\n)+)", text)
    if not m:
        return []
    seqs: list[list[int]] = []
    for line in m.group(1).splitlines():
        vals = [int(x, 16) for x in re.findall(r"\$([0-9A-Fa-f]{2})", line.split(";")[0])]
        if vals:
            seqs.append(vals)
    return seqs


def _encode_8x16_chars(rows: list[str]) -> list[int]:
    """Encode top 8x8 of a build.py _chr_8x16 particle glyph into 64 palette indices."""
    cmap = {".": 0, "o": 1, "+": 2, "#": 3}
    out: list[int] = []
    for r in range(8):
        for ch in rows[r]:
            out.append(cmap[ch])
    return out


def _build_grass_possibilities(base_flat: list[int], rom_variants: dict[str, list[int]]) -> list[dict[str, Any]]:
    """Build current ROM + candidate iteration possibilities for Grass ($6D)."""
    base_rows = _flat_to_rows(base_flat)

    def _shift_rows_no_wrap(row_shifts: dict[int, int]) -> list[int]:
        rows = [list(r) for r in base_rows]
        for r_idx, sh in row_shifts.items():
            src = base_rows[r_idx]
            dst = [2] * 8  # fill vacated edge with grass base color 2 ($2A)
            for x in range(8):
                nx = x + sh
                if 0 <= nx < 8:
                    dst[nx] = src[x]
            rows[r_idx] = dst
        return _rows_to_flat(rows)

    def _recolor_pixels(edits: dict[tuple[int, int], int]) -> list[int]:
        rows = [list(r) for r in base_rows]
        for (r_idx, x_idx), val in edits.items():
            rows[r_idx][x_idx] = val
        return _rows_to_flat(rows)

    # Possibility 1: Non-wrapping tuft lean (keeps edge blades from wrapping across tile seams)
    nowrap_r = _shift_rows_no_wrap({0: 1, 1: 1})
    nowrap_l = _shift_rows_no_wrap({0: -1, 1: -1})
    nowrap_low_r = _shift_rows_no_wrap({5: 1, 6: 1})

    # Possibility 2: Directional wind gust (coherent wave across meadow)
    gust_1 = _shift_rows_no_wrap({0: 1, 1: 1, 2: 1})
    gust_2 = _shift_rows_no_wrap({0: 1, 1: 1, 2: 1, 5: 1, 6: 1})

    # Possibility 3: Blade shade shimmer / wildflower glint (zero silhouette jitter)
    shimmer_a = _recolor_pixels({(0, 0): 2, (1, 0): 3, (2, 2): 1, (5, 3): 2})
    shimmer_b = _recolor_pixels({(0, 4): 2, (1, 4): 2, (2, 6): 2, (6, 1): 1})
    shimmer_c = _recolor_pixels({(2, 2): 0, (5, 5): 0})  # tiny tan/sun fleck

    # Possibility 4: Minimal 2-frame upper tip nod
    tip_nod = _recolor_pixels({(0, 0): 2, (0, 1): 3, (0, 4): 2, (0, 5): 3})

    return [
        {
            "id": "grass_rom_current",
            "name": "Current ROM (Nametable Swap $9E-$A3)",
            "status": "current",
            "mechanism": "CHR 31 R1 nametable tile-swap (5 async slots, 52-67f/step, wrap=True)",
            "pros": "Already wired in ow_foliage.inc; async meadow breeze",
            "notes": "Uses _ror8 wrap=True, which can wrap edge blades across tile seams.",
            "mode": "async_meadow",
            "frames_per_step": 60,
            "tiles": {
                "base": base_flat,
                **rom_variants,
            },
            "sequences": [
                ["$9E", "$9F", "$9E", "base"],
                ["$A0", "$A1", "base"],
                ["$A2", "$9E", "$A3", "base"],
                ["$9F", "base"],
            ],
        },
        {
            "id": "grass_nowrap_lean",
            "name": "Option A: Non-Wrap Tuft Lean",
            "status": "candidate",
            "mechanism": "CHR 31 R1 nametable swap with wrap=False (fills vacated edge with base green)",
            "pros": "Eliminates 8px tile-boundary wrap artifacts while keeping breeze feel",
            "notes": "Drop-in replacement in tools/build.py (wrap=False + edge fill).",
            "mode": "async_meadow",
            "frames_per_step": 18,
            "tiles": {
                "base": base_flat,
                "lean_r": nowrap_r,
                "lean_l": nowrap_l,
                "low_r": nowrap_low_r,
            },
            "sequences": [
                ["lean_r", "base", "lean_l", "base"],
                ["low_r", "base"],
                ["lean_r", "low_r", "base"],
            ],
        },
        {
            "id": "grass_wind_gust",
            "name": "Option B: Directional Wind Gust Sweep",
            "status": "candidate",
            "mechanism": "Coherent left-to-right phase wave across meadow columns",
            "pros": "Reads clearly as wind sweeping across Hyrule fields",
            "notes": "Can run via R0 bankswitch or column-phased nametable swap.",
            "mode": "wave_meadow",
            "frames_per_step": 10,
            "tiles": {
                "base": base_flat,
                "gust_1": gust_1,
                "gust_2": gust_2,
            },
            "sequences": [
                ["base", "gust_1", "gust_2", "gust_1", "base", "base", "base", "base"],
            ],
        },
        {
            "id": "grass_shade_shimmer",
            "name": "Option C: Blade Shade Shimmer / Sun Fleck",
            "status": "candidate",
            "mechanism": "Subtle pixel shade pulse without shifting blade geometry",
            "pros": "Zero horizontal jitter or seam breaks; calm ambient life",
            "notes": "Very gentle; good if row-shifting feels too busy.",
            "mode": "async_meadow",
            "frames_per_step": 22,
            "tiles": {
                "base": base_flat,
                "shim_a": shimmer_a,
                "shim_b": shimmer_b,
                "shim_c": shimmer_c,
            },
            "sequences": [
                ["shim_a", "base"],
                ["shim_b", "base"],
                ["shim_c", "base"],
            ],
        },
        {
            "id": "grass_tip_nod",
            "name": "Option D: Minimal Upper-Tip Nod",
            "status": "candidate",
            "mechanism": "Only row 0 tips bend 1px right, keeping lower tufts anchored",
            "pros": "Subtle, clean, never noisy even on large green plains",
            "notes": "Least visually distracting nametable-swap option.",
            "mode": "async_meadow",
            "frames_per_step": 20,
            "tiles": {
                "base": base_flat,
                "tip_nod": tip_nod,
            },
            "sequences": [
                ["tip_nod", "base"],
            ],
        },
        {
            "id": "grass_pollen_oam",
            "name": "Option E: Grass Pollen / Firefly Mote (OAM)",
            "status": "candidate",
            "mechanism": "Sparse OAM particle via ow_sparkle.inc (no BG tile changes at all)",
            "pros": "100% consistent with Desert/Swamp/Mountain/Graveyard particle system",
            "notes": "Zero nametable writes; shares the 3 OAM slots in ow_sparkle.inc.",
            "mode": "oam_meadow",
            "frames_per_step": 8,
            "tiles": {
                "base": base_flat,
            },
            "oam_frames": [
                [0, 0, 0, 0, 0, 0, 0, 0,
                 0, 3, 0, 0, 0, 0, 0, 0] + [0] * 48,
                [0, 0, 0, 0, 0, 0, 0, 0,
                 0, 2, 3, 0, 0, 0, 0, 0] + [0] * 48,
            ],
            "sequences": [["base"]],
        },
        {
            "id": "grass_tuft_thicken",
            "name": "Option F: Sparse Tuft Thicken / Slim (1px <-> 2px)",
            "status": "candidate",
            "mechanism": "Single 1px grass tuft widens to 2px and slims back to 1px across sparse slots",
            "pros": "Smallest possible organic pulse; zero edge-wrap or horizontal jitter",
            "notes": "Each variant widens just one 1x2 blade to 2x2 and returns to base.",
            "mode": "sparse_meadow",
            "frames_per_step": 18,
            "tiles": {
                "base": base_flat,
                "thicken_a": _recolor_pixels({(0, 5): 3, (1, 5): 3}),
                "thicken_b": _recolor_pixels({(2, 3): 3, (3, 3): 3}),
                "thicken_c": _recolor_pixels({(2, 7): 3, (3, 7): 3}),
                "thicken_d": _recolor_pixels({(5, 2): 3, (6, 2): 3}),
            },
            "sequences": [
                ["thicken_a", "base"],
                ["thicken_b", "base"],
                ["thicken_c", "base"],
                ["thicken_d", "base"],
            ],
        },
        {
            "id": "grass_tuft_sway",
            "name": "Option G: Sparse Tuft Sway (L <-> Center <-> R)",
            "status": "candidate",
            "mechanism": "Single grass blade tip sways 1px left, center, 1px right, center",
            "pros": "Clean individual-blade breeze without shifting the whole tile or wrapping seams",
            "notes": "Each slot sways one interior blade tip +/-1px around its center.",
            "mode": "sparse_meadow",
            "frames_per_step": 15,
            "tiles": {
                "base": base_flat,
                "sway_l1": _recolor_pixels({(2, 2): 2, (2, 1): 3}),
                "sway_r1": _recolor_pixels({(2, 2): 2, (2, 3): 3}),
                "sway_l2": _recolor_pixels({(2, 6): 2, (2, 5): 3}),
                "sway_r2": _recolor_pixels({(2, 6): 2, (2, 7): 3}),
                "sway_l3": _recolor_pixels({(0, 4): 2, (0, 3): 3}),
                "sway_r3": _recolor_pixels({(0, 4): 2, (0, 5): 3}),
            },
            "sequences": [
                ["sway_l1", "base", "sway_r1", "base"],
                ["sway_l2", "base", "sway_r2", "base"],
                ["sway_l3", "base", "sway_r3", "base"],
            ],
        },
    ]


def _build_forest_possibilities(
    tl_flat: list[int],
    bl_flat: list[int],
    tr_flat: list[int],
    br_flat: list[int],
    rom_tl: dict[str, list[int]],
    rom_tr: dict[str, list[int]],
) -> list[dict[str, Any]]:
    """Build current ROM + candidate iteration possibilities for Forest ($68-$6B)."""
    tl_rows = _flat_to_rows(tl_flat)
    tr_rows = _flat_to_rows(tr_flat)

    def _shift_rows_zero(src_rows: list[list[int]], row_shifts: dict[int, int]) -> list[int]:
        rows = [list(r) for r in src_rows]
        for r_idx, sh in row_shifts.items():
            src = src_rows[r_idx]
            dst = [0] * 8
            for x in range(8):
                nx = x + sh
                if 0 <= nx < 8:
                    dst[nx] = src[x]
            rows[r_idx] = dst
        return _rows_to_flat(rows)

    def _recolor_rows(src_rows: list[list[int]], edits: dict[tuple[int, int], int]) -> list[int]:
        rows = [list(r) for r in src_rows]
        for (r_idx, x_idx), val in edits.items():
            rows[r_idx][x_idx] = val
        return _rows_to_flat(rows)

    def _shift_rows_seam(
        src_tl: list[list[int]],
        src_tr: list[list[int]],
        row_shifts: dict[int, int],
        fill: int = 0,
    ) -> tuple[list[int], list[int]]:
        """Shift full 16px (TL+TR) crown rows together so TL col 7 flows across the seam."""
        tl_out = [list(r) for r in src_tl]
        tr_out = [list(r) for r in src_tr]
        for r_idx, sh in row_shifts.items():
            wide = list(src_tl[r_idx]) + list(src_tr[r_idx])
            dst = [fill] * 16
            for x in range(16):
                nx = x + sh
                if 0 <= nx < 16:
                    dst[nx] = wide[x]
            tl_out[r_idx] = dst[:8]
            tr_out[r_idx] = dst[8:]
        return _rows_to_flat(tl_out), _rows_to_flat(tr_out)

    def _shift_rows_seam_edge_kept(
        src_tl: list[list[int]],
        src_tr: list[list[int]],
        row_shifts: dict[int, int],
        fill: int = 2,
    ) -> tuple[list[int], list[int]]:
        """Shift 16px (TL+TR) rows while keeping outer left/right silhouette columns anchored."""
        tl_f, tr_f = _shift_rows_seam(src_tl, src_tr, row_shifts, fill=fill)
        tl_r = _flat_to_rows(tl_f)
        tr_r = _flat_to_rows(tr_f)
        for r_idx in row_shifts:
            tl_r[r_idx][0] = src_tl[r_idx][0]
            tr_r[r_idx][7] = src_tr[r_idx][7]
        return _rows_to_flat(tl_r), _rows_to_flat(tr_r)

    # Baseline (Option B): Top-crown 1px gentle breeze (top 2 rows only)
    tl_top = _shift_rows_zero(tl_rows, {0: 1, 1: 1})
    tr_top = _shift_rows_zero(tr_rows, {0: 1, 1: 1})

    # B1: Full-Crown Wave (top 2 lead -> rows 0..5 follow)
    tl_b1_lead, tr_b1_lead = _shift_rows_seam(tl_rows, tr_rows, {0: 1, 1: 1}, fill=0)
    tl_b1_wave, tr_b1_wave = _shift_rows_seam(tl_rows, tr_rows, {0: 1, 1: 1, 2: 1, 3: 1, 4: 1, 5: 1}, fill=0)

    # B2: Tapered Canopy Lean (rows 0..1 +1px seam + rows 2..5 interior rustle)
    tl_b2 = _recolor_rows(
        _flat_to_rows(tl_b1_lead),
        {(2, 2): 2, (2, 4): 2, (3, 4): 2, (3, 5): 3, (4, 3): 2, (4, 4): 2, (5, 3): 2, (5, 5): 2},
    )
    tr_b2 = _recolor_rows(
        _flat_to_rows(tr_b1_lead),
        {(2, 4): 2, (2, 6): 3, (3, 5): 2, (4, 2): 2, (4, 4): 2, (5, 3): 2, (5, 4): 2},
    )

    # B3: Full 8-Row Crown Sway (rows 0..3 +1px seam + rows 4..7 interior ripple)
    tl_b3_top, tr_b3_top = _shift_rows_seam(tl_rows, tr_rows, {0: 1, 1: 1, 2: 1, 3: 1}, fill=0)
    tl_b3 = _recolor_rows(
        _flat_to_rows(tl_b3_top),
        {(4, 3): 2, (4, 5): 2, (5, 4): 2, (6, 4): 2, (6, 5): 2, (7, 3): 2, (7, 4): 2},
    )
    tr_b3 = _recolor_rows(
        _flat_to_rows(tr_b3_top),
        {(4, 2): 2, (4, 4): 2, (5, 3): 2, (6, 3): 2, (6, 4): 2, (7, 4): 2, (7, 5): 2},
    )

    # B4: Deep Pendulum (-1 <-> 0 <-> +1 across rows 0..4)
    tl_b4_l, tr_b4_l = _shift_rows_seam(tl_rows, tr_rows, {0: -1, 1: -1, 2: -1, 3: -1, 4: -1}, fill=0)
    tl_b4_r, tr_b4_r = _shift_rows_seam(tl_rows, tr_rows, {0: 1, 1: 1, 2: 1, 3: 1, 4: 1}, fill=0)

    # B5: Rolling Gust Cascade (0..2 -> 2..5 -> 4..7)
    tl_b5_1, tr_b5_1 = _shift_rows_seam(tl_rows, tr_rows, {0: 1, 1: 1, 2: 1}, fill=0)
    tl_b5_2, tr_b5_2 = _shift_rows_seam(tl_rows, tr_rows, {2: 1, 3: 1, 4: 1, 5: 1}, fill=0)
    tl_b5_3, tr_b5_3 = _shift_rows_seam_edge_kept(tl_rows, tr_rows, {4: 1, 5: 1, 6: 1, 7: 1}, fill=2)

    # B6: Top-2 Breeze + Deep Dappled Canopy (rows 0..1 +1px + rows 2..7 2-step sun/shadow)
    tl_b6_a = _recolor_rows(
        _flat_to_rows(tl_b1_lead),
        {(2, 2): 2, (3, 4): 2, (4, 3): 2, (5, 4): 2, (6, 5): 2, (7, 3): 2},
    )
    tl_b6_b = _recolor_rows(
        _flat_to_rows(tl_b1_lead),
        {(2, 3): 2, (3, 5): 2, (4, 4): 2, (5, 5): 2, (6, 4): 2, (7, 4): 2},
    )
    tr_b6_a = _recolor_rows(
        _flat_to_rows(tr_b1_lead),
        {(2, 4): 2, (3, 5): 2, (4, 2): 2, (5, 3): 2, (6, 4): 2, (7, 5): 2},
    )
    tr_b6_b = _recolor_rows(
        _flat_to_rows(tr_b1_lead),
        {(2, 5): 2, (3, 6): 2, (4, 4): 2, (5, 4): 2, (6, 3): 2, (7, 4): 2},
    )

    # B7: Whole-Crown Gentle Lean (all 8 rows 0..7 +1px seam, outer edges anchored)
    tl_b7, tr_b7 = _shift_rows_seam_edge_kept(
        tl_rows, tr_rows, {0: 1, 1: 1, 2: 1, 3: 1, 4: 1, 5: 1, 6: 1, 7: 1}, fill=2
    )

    return [
        {
            "id": "forest_rom_current",
            "name": "Current ROM (Nametable Swap $A4-$AF)",
            "status": "current",
            "mechanism": "CHR 31 R1 nametable swap ($68->$A4..$A9, $6A->$AA..$AF, 6 async slots, 26-33f)",
            "pros": "Already wired in ow_foliage.inc; independent per-tree timing",
            "notes": "Only animates top-left ($68) and top-right ($6A); bottom ($69/$6B) stay static.",
            "mode": "async_forest",
            "frames_per_step": 30,
            "base": {"tl": tl_flat, "bl": bl_flat, "tr": tr_flat, "br": br_flat},
            "tl_variants": rom_tl,
            "tr_variants": rom_tr,
            "tl_sequences": [["$A4", "$A5", "base"], ["$A6", "$A7", "$A4", "base"], ["$A8", "$A9", "base"]],
            "tr_sequences": [["$AA", "$AB", "base"], ["$AC", "$AD", "$AA", "base"], ["$AE", "$AF", "base"]],
        },
        {
            "id": "forest_crown_breeze",
            "name": "Baseline (Opt B): Gentle Top-Crown Breeze",
            "status": "baseline",
            "mechanism": "Shifts only top 2 rows of crown 1px right, keeping trunk & sides still",
            "pros": "Clear wind motion without breaking tree-to-tree alignment",
            "notes": "Selected baseline for new forest candidates.",
            "mode": "async_forest",
            "frames_per_step": 22,
            "base": {"tl": tl_flat, "bl": bl_flat, "tr": tr_flat, "br": br_flat},
            "tl_variants": {"tl_top": tl_top},
            "tr_variants": {"tr_top": tr_top},
            "tl_sequences": [["tl_top", "base"]],
            "tr_sequences": [["tr_top", "base"]],
        },
        {
            "id": "forest_b_full_wave",
            "name": "Option B1: Full-Crown Wave (Rows 0..5)",
            "status": "candidate",
            "mechanism": "Top 2 rows lead +1px right, then rows 0..5 lean together across the 16px seam",
            "pros": "Extends Option B's breeze into the mid-canopy without losing the top-down wind feel",
            "notes": "2 variants per top tile; rows 6-7 & trunks stay anchored.",
            "mode": "async_forest",
            "frames_per_step": 18,
            "base": {"tl": tl_flat, "bl": bl_flat, "tr": tr_flat, "br": br_flat},
            "tl_variants": {"lead": tl_b1_lead, "wave": tl_b1_wave},
            "tr_variants": {"lead": tr_b1_lead, "wave": tr_b1_wave},
            "tl_sequences": [["lead", "wave", "base"]],
            "tr_sequences": [["lead", "wave", "base"]],
        },
        {
            "id": "forest_b_tapered_lean",
            "name": "Option B2: Tapered Canopy Lean (Rows 0..5)",
            "status": "candidate",
            "mechanism": "Rows 0..1 shift +1px seam-linked while rows 2..5 rustle interior leaves (2<->3)",
            "pros": "Top 6 rows all participate without shifting the mid-crown outer silhouette",
            "notes": "Single variant per top tile; same CHR budget as Option B.",
            "mode": "async_forest",
            "frames_per_step": 20,
            "base": {"tl": tl_flat, "bl": bl_flat, "tr": tr_flat, "br": br_flat},
            "tl_variants": {"tl_b2": tl_b2},
            "tr_variants": {"tr_b2": tr_b2},
            "tl_sequences": [["tl_b2", "base"]],
            "tr_sequences": [["tr_b2", "base"]],
        },
        {
            "id": "forest_b_eight_row_sway",
            "name": "Option B3: Full 8-Row Crown Sway",
            "status": "candidate",
            "mechanism": "Rows 0..3 shift +1px seam-linked while rows 4..7 ripple interior foliage",
            "pros": "Every row of TL & TR moves in one cohesive gust while lower edges stay clean",
            "notes": "Single variant per top tile; strong canopy presence.",
            "mode": "async_forest",
            "frames_per_step": 20,
            "base": {"tl": tl_flat, "bl": bl_flat, "tr": tr_flat, "br": br_flat},
            "tl_variants": {"tl_b3": tl_b3},
            "tr_variants": {"tr_b3": tr_b3},
            "tl_sequences": [["tl_b3", "base"]],
            "tr_sequences": [["tl_b3", "base"]],
        },
        {
            "id": "forest_b_deep_pendulum",
            "name": "Option B4: Deep Pendulum (Rows 0..4)",
            "status": "candidate",
            "mechanism": "Top 5 crown rows sway -1px left, center, +1px right across the 16px seam",
            "pros": "Full upper-canopy pendulum motion instead of a thin 2-row cap",
            "notes": "Uses 2 variants per top tile (4 CHR slots total).",
            "mode": "async_forest",
            "frames_per_step": 20,
            "base": {"tl": tl_flat, "bl": bl_flat, "tr": tr_flat, "br": br_flat},
            "tl_variants": {"left": tl_b4_l, "right": tl_b4_r},
            "tr_variants": {"left": tr_b4_l, "right": tr_b4_r},
            "tl_sequences": [["left", "base", "right", "base"]],
            "tr_sequences": [["left", "base", "right", "base"]],
        },
        {
            "id": "forest_b_rolling_cascade",
            "name": "Option B5: Rolling Gust Cascade (0..7)",
            "status": "candidate",
            "mechanism": "Wind wave travels down the crown: rows 0..2 -> rows 2..5 -> rows 4..7 -> base",
            "pros": "Organic top-to-bottom canopy ripple involving all 8 rows sequentially",
            "notes": "Uses 3 variants per top tile (6 CHR slots, fits existing $A4-$AF budget!).",
            "mode": "async_forest",
            "frames_per_step": 14,
            "base": {"tl": tl_flat, "bl": bl_flat, "tr": tr_flat, "br": br_flat},
            "tl_variants": {"g1": tl_b5_1, "g2": tl_b5_2, "g3": tl_b5_3},
            "tr_variants": {"g1": tr_b5_1, "g2": tr_b5_2, "g3": tr_b5_3},
            "tl_sequences": [["g1", "g2", "g3", "base"]],
            "tr_sequences": [["g1", "g2", "g3", "base"]],
        },
        {
            "id": "forest_b_deep_dappled",
            "name": "Option B6: Top-2 Breeze + Deep Dappled Canopy",
            "status": "candidate",
            "mechanism": "Rows 0..1 lean +1px while rows 2..7 cycle two dappled-light leaf patterns",
            "pros": "Full 8-row atmospheric shimmer anchored by Option B's top-2 sway",
            "notes": "2 variants per top tile; zero mid/lower edge clipping.",
            "mode": "async_forest",
            "frames_per_step": 20,
            "base": {"tl": tl_flat, "bl": bl_flat, "tr": tr_flat, "br": br_flat},
            "tl_variants": {"s1": tl_b6_a, "s2": tl_b6_b},
            "tr_variants": {"s1": tr_b6_a, "s2": tr_b6_b},
            "tl_sequences": [["s1", "s2", "base"]],
            "tr_sequences": [["s1", "s2", "base"]],
        },
        {
            "id": "forest_b_whole_crown_lean",
            "name": "Option B7: Whole-Crown Lean (Rows 0..7, Edge-Kept)",
            "status": "candidate",
            "mechanism": "All 8 rows of TL+TR shift +1px across the seam while outer left/right edges stay anchored",
            "pros": "Maximum canopy involvement with rock-solid outer tree silhouettes",
            "notes": "Single variant per top tile; same CHR budget as Option B.",
            "mode": "async_forest",
            "frames_per_step": 22,
            "base": {"tl": tl_flat, "bl": bl_flat, "tr": tr_flat, "br": br_flat},
            "tl_variants": {"tl_b7": tl_b7},
            "tr_variants": {"tr_b7": tr_b7},
            "tl_sequences": [["tl_b7", "base"]],
            "tr_sequences": [["tr_b7", "base"]],
        },
    ]


def collect_ow_tiles_data() -> dict[str, Any]:
    """Collect all animated overworld tile types, sprites, and iteration candidates."""
    chr_data = _load_overworld_chr_data()
    ow_r0 = chr_data["ow_r0"]
    ow_r1 = chr_data["ow_r1"]
    ext_r0 = chr_data["ext_r0"]

    def r0_tile(tid: int, bank: int = 124) -> list[int]:
        buf = ext_r0[bank]
        return _tile_to_flat(buf[tid * 16:(tid + 1) * 16])

    def r1_tile(tid: int) -> list[int]:
        off = (tid - 0x80) * 16
        return _tile_to_flat(ow_r1[off:off + 16])

    water_banks = [124, 230, 232, 230, 124, 234, 236, 234]
    water_frames = [r0_tile(0x6E, b) for b in water_banks]
    swamp_frames = [r0_tile(0x6F, b) for b in water_banks]

    desert_base = r0_tile(0x6C)
    road_tile = r1_tile(0xFE)
    grass_base = r0_tile(0x6D)
    forest_tl = r0_tile(0x68)
    forest_bl = r0_tile(0x69)
    forest_tr = r0_tile(0x6A)
    forest_br = r0_tile(0x6B)
    mtn_tiles = [r0_tile(t) for t in (0x64, 0x65, 0x66, 0x67)]
    grave_tiles = [r0_tile(0x70), r0_tile(0x71), [0] * 64, [0] * 64]

    # OAM particle sprites from tools/build.py ($D0-$E3)
    particles = {
        "desert_glint": {
            "pal": "spr0",
            "duration": 28,
            "frames": [
                _encode_8x16_chars([
                    "........", ".#......", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _encode_8x16_chars([
                    ".#......", "###.....", ".#......", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
        "water_crest": {
            "pal": "spr2",
            "duration": 24,
            "frames": [
                _encode_8x16_chars([
                    "........", ".o......", ".#......", "........",
                    "........", "........", "........", "........",
                ]),
                _encode_8x16_chars([
                    "........", "ooo.....", ".##.....", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
        "swamp_bubble": {
            "pal": "spr0",
            "duration": 44,
            "frames": [
                _encode_8x16_chars([
                    "........", ".+......", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _encode_8x16_chars([
                    ".#+.....", ".++.....", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _encode_8x16_chars([
                    ".#......", "###.....", ".#......", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
        "mtn_ember": {
            "pal": "spr0",
            "duration": 40,
            "frames": [
                _encode_8x16_chars([
                    "........", ".#......", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _encode_8x16_chars([
                    "........", ".+......", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _encode_8x16_chars([
                    "........", ".o......", "........", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
        "grave_wisp": {
            "pal": "spr0",
            "duration": 48,
            "frames": [
                _encode_8x16_chars([
                    "........", ".+......", "........", "........",
                    "........", "........", "........", "........",
                ]),
                _encode_8x16_chars([
                    "..#.....", ".+......", "........", "........",
                    "........", "........", "........", "........",
                ]),
            ],
        },
    }

    grass_rom_variants = {f"${tid:02X}": r1_tile(tid) for tid in range(0x9E, 0xA4)}
    forest_tl_rom_variants = {f"${tid:02X}": r1_tile(tid) for tid in range(0xA4, 0xAA)}
    forest_tr_rom_variants = {f"${tid:02X}": r1_tile(tid) for tid in range(0xAA, 0xB0)}

    fol_seqs = _parse_foliage_sequences(ROOT / "src" / "ow_foliage.inc")

    environments = [
        {
            "id": "water",
            "name": "Water",
            "tile_ids": "$6E (Terrain $0C/$0D)",
            "status": "settled",
            "pal": "water_desert",
            "mechanism": "R0 CHR Bankswitch (124, 230, 232, 230, 124, 234, 236, 234) + OAM Sun-Glint ($D5/$D7)",
            "timing": "16 frames/step (R0 ripple) · 24f OAM glint",
            "notes": "8-step counter-phase +/-2px ripple; settled.",
            "kind": "water",
            "frames": water_frames,
            "bank_labels": [str(b) for b in water_banks],
            "particle": "water_crest",
        },
        {
            "id": "swamp",
            "name": "Swamp / Foul Water",
            "tile_ids": "$6F (Terrain $07 & Saria $0A)",
            "status": "settled",
            "pal": "saria_swamp",
            "mechanism": "R0 CHR Bankswitch (same 8-step ripple) + OAM Marsh Bubble ($D9/$DB/$D3)",
            "timing": "16 frames/step (R0 ripple) · 44f rising bubble",
            "notes": "Bubbles rise 1px every 8 frames and pop; settled.",
            "kind": "swamp",
            "frames": swamp_frames,
            "bank_labels": [str(b) for b in water_banks],
            "particle": "swamp_bubble",
        },
        {
            "id": "desert",
            "name": "Desert",
            "tile_ids": "$6C (Terrain $04)",
            "status": "settled",
            "pal": "water_desert",
            "mechanism": "OAM Sand Sparkle ($D1 1px white / $D3 3x3 twinkle) across 8 metatile offsets",
            "timing": "28 frames/sparkle · 3 shared OAM slots",
            "notes": "Sparse, slow, per-tile glint anchored to scroll ($FD/$FC); settled.",
            "kind": "desert",
            "frames": [desert_base],
            "particle": "desert_glint",
        },
        {
            "id": "mountain",
            "name": "Mountain / Rock / Lava",
            "tile_ids": "$64-$67 (Terrain $0A/$0B/$0E)",
            "status": "settled",
            "pal": "mountain_grave",
            "mechanism": "OAM Rising Ember ($D1/$DD/$DF) rising 1px every 4 frames",
            "timing": "40 frames/ember · 3 shared OAM slots",
            "notes": "Shared ambience particle system in ow_sparkle.inc.",
            "kind": "mountain",
            "frames": mtn_tiles,
            "particle": "mtn_ember",
        },
        {
            "id": "graveyard",
            "name": "Graveyard",
            "tile_ids": "$70/$71 (Terrain $08)",
            "status": "settled",
            "pal": "mountain_grave",
            "mechanism": "OAM Cross Wisp ($E1/$E3) rising + swaying every 16 frames",
            "timing": "48 frames/wisp · -112..-81f cooldown",
            "notes": "Shared ambience particle system in ow_sparkle.inc.",
            "kind": "graveyard",
            "frames": grave_tiles,
            "particle": "grave_wisp",
        },
        {
            "id": "forest",
            "name": "Forest",
            "tile_ids": "$68 TL, $69 BL, $6A TR, $6B BR (Terrain $06)",
            "status": "settled",
            "pal": "west_foliage",
            "mechanism": "CHR 31 R1 Nametable Swap ($A4-$AF) across 6 async slots (5..10)",
            "timing": "26..33 frames/step (~2 fps) · 3 TL + 3 TR patterns",
            "notes": "Top canopy tiles ($68/$6A) sway across 6 async slots; bottom trunks stay anchored; settled.",
            "kind": "forest",
            "frames": [forest_tl, forest_bl, forest_tr, forest_br],
            "variants_tl": forest_tl_rom_variants,
            "variants_tr": forest_tr_rom_variants,
            "fol_sequences": fol_seqs[4:10] if len(fol_seqs) >= 10 else [],
        },
        {
            "id": "grass",
            "name": "Grass",
            "tile_ids": "$6D (Terrain $05)",
            "status": "settled",
            "pal": "west_foliage",
            "mechanism": "CHR 31 R1 Nametable Swap ($9E-$A3) across 5 async slots (0..4)",
            "timing": "52..67 frames/step (~1 fps) · 4 patterns",
            "notes": "Async meadow breeze across 6 slots with subtle pollen specks; settled.",
            "kind": "grass",
            "frames": [grass_base],
            "variants": grass_rom_variants,
            "fol_sequences": fol_seqs[0:4] if len(fol_seqs) >= 4 else [],
        },
    ]

    return {
        "version": 1,
        "source": chr_data["source"],
        "nes_palette": NES_PALETTE,
        "palettes": OVERWORLD_PALETTES,
        "road_tile": road_tile,
        "particles": particles,
        "environments": environments,
        "grass_possibilities": _build_grass_possibilities(grass_base, grass_rom_variants),
        "forest_possibilities": _build_forest_possibilities(
            forest_tl, forest_bl, forest_tr, forest_br,
            forest_tl_rom_variants, forest_tr_rom_variants,
        ),
    }


def write_ow_tiles_data_js(out_dir: Path | None = None) -> Path:
    """Write `web/local_ow_tiles_data.js` for the local-only dashboard."""
    target_dir = (ROOT / "web") if out_dir is None else out_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "local_ow_tiles_data.js"
    payload = collect_ow_tiles_data()
    out_path.write_text(f"window.OW_TILES_DATA = {json.dumps(payload)};\n", encoding="utf-8")
    return out_path


if __name__ == "__main__":
    out = write_ow_tiles_data_js()
    print(f"Wrote {out}")
