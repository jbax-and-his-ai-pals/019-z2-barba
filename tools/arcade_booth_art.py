"""Compile the 10 Barba's Arcade booth designs and palettes for the ROM build.

Generates:
- `src/arcade_booths_gen.inc` (included in PORTAL_BANK by `src/waldo_portal.inc`)
  with per-game marquee/door/rug tile tables and the Barba's Arcade `$3F01-$3F0B`
  palette bytes.
- Two 2 KB extended CHR banks (`128/129` for R0, `130/131` for R1) cloned from
  the patched Town BG bank 7 (`$1C000-$1DFFF`) with unused outdoor slots filled
  by the custom marquee, door, and rug 8x8 tiles.
"""
from __future__ import annotations

from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import arcade_rugs_dashboard as ard
import assets

# Exact user-approved 10-booth configuration (Pal 0/1/2/3 + per-game designs)
# NES 2C02 bytes for $3F01-$3F0F (Color 0 is universal black $0F):
#   Pal 0: $30 (White), $07 (#3C1800), $37 (#E4C490)
#   Pal 1: $30 (White), $0A (#004000), $38 (#CCD278)
#   Pal 2: $30 (White), $16 (#982220), $02 (#081090)
#   Pal 3: $08 (#202A00), $27 (#D48820), $30 (White) — Wall & Floor
ARCADE_PALETTE_BYTES: list[int] = [
    0x30, 0x07, 0x37, 0x0F,  # $3F01-$3F04 (Pal 0 + $3F04 mirror)
    0x30, 0x0A, 0x38, 0x0F,  # $3F05-$3F08 (Pal 1 + $3F08 mirror)
    0x30, 0x16, 0x02, 0x0F,  # $3F09-$3F0C (Pal 2 + $3F0C mirror)
    0x08, 0x27, 0x30,        # $3F0D-$3F0F (Pal 3: Wall & Floor)
]

ROOM_WALL_ID = "arcade_grid"
ROOM_SIDE_WALL_ID = "proj_45_2col"
ROOM_FLOOR_ID = "wood_planks"

SIGN_PAL_BY_GAME: list[int] = [2, 1, 2, 1, 2, 1, 2, 1, 2, 1, 1]
DOOR_PAL_BY_GAME: list[int] = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
RUG_PAL_BY_GAME: list[int] = [1, 2, 1, 2, 1, 2, 1, 2, 1, 2, 2]

BOOTH_DESIGNS: list[dict[str, str]] = [
    {"marquee": "bulb_chase", "door": "saloon_double", "rug": "fringed_runner"},      # 1: There's Barba!
    {"marquee": "dragon_trim", "door": "brick_archway", "rug": "zigzag_neon"},        # 2: Friday the 13th
    {"marquee": "riveted_steel", "door": "velvet_curtain", "rug": "dragon_crest"},    # 3: Barba's Beef
    {"marquee": "arcade_chevron", "door": "shutter_gate", "rug": "woven_threshold"},  # 4: Barba Kong
    {"marquee": "current_marquee", "door": "neon_portal", "rug": "zigzag_neon"},      # 5: Super Barba
    {"marquee": "current_marquee", "door": "dragon_vault", "rug": "fringed_runner"},  # 6: Monster Hunt
    {"marquee": "current_marquee", "door": "saloon_double", "rug": "retro_checkered"},# 7: Barba Man 2
    {"marquee": "current_marquee", "door": "brick_archway", "rug": "woven_threshold"},# 8: Wheel of Barba
    {"marquee": "current_marquee", "door": "velvet_curtain", "rug": "woven_threshold"},# 9: Legend of Barba
    {"marquee": "current_marquee", "door": "dragon_vault", "rug": "star_medallion"},  # 10: Barba Punch-Out!!
    {"marquee": "dragon_trim", "door": "neon_portal", "rug": "dragon_crest"},         # 11: Barba Snake
]

# Unused Town BG tile IDs in Barba's Arcade (Rauru $1C), preserving:
# - $00-$27 (town villager 8x16 sprites)
# - $33-$36 (punctuation: comma, ?, apostrophe, !)
# - $40-$41, $47-$4B, $54, $56-$5B, $5E, $97 (ceiling/brick/floor/vanilla door)
# - all 18 bank-7 shout/combo 8x16 sprite pairs ($7E-$81, $84-$8D, $92-$95, $9C-$A3, $A8-$AB, $BA-$BF)
# - $A4, $A7, $AC, $C0-$C2 (TOWN_FIRE_TILE_SHA256 flame & char)
# - $C6-$FF (HUD borders, $CA-$CC current marquee, $D0-$F5 font/blank, $F6-$FF HUD)
FREE_SLOTS_R0: list[int] = (
    list(range(0x28, 0x33))
    + list(range(0x37, 0x40))
    + list(range(0x42, 0x47))
    + list(range(0x4C, 0x54))
    + [0x55]
    + list(range(0x5F, 0x7E))
)
FREE_SLOTS_R1: list[int] = (
    [0x82, 0x83, 0x8E, 0x8F, 0x90, 0x91, 0x96, 0x98, 0x99, 0x9A, 0x9B, 0xA5, 0xA6]
    + list(range(0xAD, 0xBA))
    + [0xC3, 0xC4, 0xC5]
)
FREE_SLOTS_MAIN: list[int] = FREE_SLOTS_R0 + FREE_SLOTS_R1

_RESERVED_TILES: set[int] = (
    set(range(0x00, 0x28))
    | {0x33, 0x34, 0x35, 0x36}
    | {0x40, 0x41, 0x47, 0x48, 0x49, 0x4A, 0x4B, 0x54, 0x56, 0x57, 0x58, 0x59, 0x5A, 0x5B, 0x5C, 0x5D, 0x5E, 0x97}
    | {p + o for p in (0x7E, 0x80, 0x84, 0x86, 0x88, 0x8A, 0x8C, 0x92, 0x94, 0x9C, 0x9E, 0xA0, 0xA2, 0xA8, 0xAA, 0xBA, 0xBC, 0xBE) for o in (0, 1)}
    | set(assets.TOWN_FIRE_TILE_SHA256.keys())
    | set(range(0xC6, 0x100))
)
assert not (set(FREE_SLOTS_MAIN) & _RESERVED_TILES), f"Arcade FREE_SLOTS_MAIN overlaps reserved tiles: {set(FREE_SLOTS_MAIN) & _RESERVED_TILES}"


def _swap_12(rows: list[str]) -> list[str]:
    """Swap palette indices 1 <-> 2 so lab (1=Primary, 2=White) matches NES Town BG (1=White, 2=Primary)."""
    tbl = str.maketrans("12", "21")
    return [r.translate(tbl) for r in rows]


def _swap_23(rows: list[str]) -> list[str]:
    """Swap design colors 2 and 3 on alternating bulb rows for the marquee chase frame.

    Rows without both bulb colors (such as the solid blue `"33333333"` trim line
    next to the ticker text) stay static so they do not blink white.
    """
    return [
        "".join({"2": "3", "3": "2"}.get(c, c) for c in r)
        if ("2" in r and "3" in r)
        else r
        for r in rows
    ]


def _flip_x(rows: list[str]) -> list[str]:
    return [r[::-1] for r in rows]


def _flip_y(rows: list[str]) -> list[str]:
    return rows[::-1]


def _flip_xy(rows: list[str]) -> list[str]:
    return [r[::-1] for r in rows[::-1]]


def _extract_grid_tile(grid: list[str], tx: int, ty: int) -> list[str]:
    return [grid[ty * 8 + r][tx * 8 : (tx + 1) * 8] for r in range(8)]


def compile_arcade_booth_art(
    town_bg_chr: bytes,
) -> tuple[bytes, bytes, bytes, dict[str, Any]]:
    """Pack marquees+doors into 2KB R0 (128/129) + 2KB R1 (130/131), and rugs into 2KB R0 (186/187).

    Returns (r0_2kb, r1_2kb, rug_r0_2kb, tables_dict).
    """
    if len(town_bg_chr) != 4096:
        raise ValueError(f"Expected 4096-byte Town BG CHR bank 7, got {len(town_bg_chr)}")

    chr_buf = bytearray(town_bg_chr)
    data = ard.collect_arcade_rugs_data()
    marquees = {m["id"]: m for m in data["marquees"]}
    doors = {d["id"]: d["grid"] for d in data["doors"]}
    rugs = {r["id"]: r["grid"] for r in data["candidates"]}
    walls = {w["id"]: w["tile"] for w in data["walls"]}
    side_walls = {sw["id"]: sw for sw in data["side_walls"]}
    floors = {f["id"]: f["tile"] for f in data["floors"]}

    # Replace Barba's Arcade brick wall ($54) and floor ($5E) in R0 (128/129)
    # using Pal 3's exact 0..3 index order (no 1<->2 swap), plus projected
    # left/right wall tiles ($56-$5B) from the Side Wall Lab and $40-$41 masked
    # from the vanilla Town BG shapes.
    wall_8x8 = [r[:8] for r in walls[ROOM_WALL_ID]]
    floor_8x8 = [r[:8] for r in floors[ROOM_FLOOR_ID]]
    chr_buf[0x54 * 16 : 0x55 * 16] = assets.encode_tile(wall_8x8)
    chr_buf[0x5E * 16 : 0x5F * 16] = assets.encode_tile(floor_8x8)

    sw = side_walls[ROOM_SIDE_WALL_ID]
    for tid, key in (
        (0x56, "t56"),
        (0x57, "t57"),
        (0x58, "t58"),
        (0x59, "t59"),
        (0x5A, "t5a"),
        (0x5B, "t5b"),
    ):
        chr_buf[tid * 16 : (tid + 1) * 16] = assets.encode_tile(sw[key])

    chr_buf[0x5C * 16 : 0x5D * 16] = assets.encode_tile(_flip_x(sw["t59"]))
    chr_buf[0x5D * 16 : 0x5E * 16] = assets.encode_tile(_flip_x(sw["t58"]))

    for wall_tid in (0x40, 0x41):
        orig_rows = ard._decode_chr_8x8(
            b"\x00" * ard.CHR_OFFSET + bytes(7 * 4096) + town_bg_chr,
            7,
            wall_tid,
        )
        masked = [
            "".join(
                "0" if orig_rows[y][x] == "0" else wall_8x8[y][x]
                for x in range(8)
            )
            for y in range(8)
        ]
        chr_buf[wall_tid * 16 : (wall_tid + 1) * 16] = assets.encode_tile(masked)

    # Snapshot R0 base (with room walls/floor/side-walls/$40-$41) for the rug bank (186/187)
    # before allocating marquees and doors.
    rug_r0_buf = bytearray(chr_buf[:2048])

    tile_to_slot: dict[bytes, int] = {}
    free_iter = iter(FREE_SLOTS_MAIN)

    def alloc_tile(rows: list[str]) -> int:
        encoded = assets.encode_tile(_swap_12(rows))
        if encoded in tile_to_slot:
            return tile_to_slot[encoded]
        try:
            slot = next(free_iter)
        except StopIteration as exc:
            raise RuntimeError("Out of free Arcade CHR slots in 128..131") from exc
        tile_to_slot[encoded] = slot
        chr_buf[slot * 16 : (slot + 1) * 16] = encoded
        return slot

    rug_tile_to_slot: dict[bytes, int] = {}
    rug_free_iter = iter(FREE_SLOTS_R0)

    def alloc_rug_tile(rows: list[str]) -> int:
        encoded = assets.encode_tile(_swap_12(rows))
        if encoded in rug_tile_to_slot:
            return rug_tile_to_slot[encoded]
        try:
            slot = next(rug_free_iter)
        except StopIteration as exc:
            raise RuntimeError("Out of free Arcade Rug CHR slots in 186..187") from exc
        rug_tile_to_slot[encoded] = slot
        rug_r0_buf[slot * 16 : (slot + 1) * 16] = encoded
        return slot

    marquee_rows: list[list[int]] = []
    door_rows: list[list[int]] = []
    rug_rows: list[list[int]] = []

    for spec in BOOTH_DESIGNS:
        mid = spec["marquee"]
        if mid == "current_marquee":
            marquee_rows.append([0xCA, 0xCA, 0xCA, 0xCA, 0xCB, 0xCB, 0xCC, 0xCC])
        else:
            m = marquees[mid]
            marquee_rows.append([
                alloc_tile(m["corner"]),
                alloc_tile(_flip_x(m["corner"])),
                alloc_tile(_flip_y(m["corner"])),
                alloc_tile(_flip_xy(m["corner"])),
                alloc_tile(m["h_rail"]),
                alloc_tile(_flip_y(m["h_rail"])),
                alloc_tile(m["v_bar"]),
                alloc_tile(_flip_x(m["v_bar"])),
            ])

        dgrid = doors[spec["door"]]
        d_cols: list[int] = []
        for tx in range(2):
            for ty in range(6):
                d_cols.append(alloc_tile(_extract_grid_tile(dgrid, tx, ty)))
        door_rows.append(d_cols)

        rgrid = rugs[spec["rug"]]
        r_cols: list[int] = []
        for tx in range(6):
            for ty in range(2):
                r_cols.append(alloc_rug_tile(_extract_grid_tile(rgrid, tx, ty)))
        rug_rows.append(r_cols)

    # Status-bar marquee rails (game 1's design): phase 0 = HTop/HBot, phase 1 = bulb colors swapped.
    hud_mid = BOOTH_DESIGNS[0]["marquee"]
    top, bot = marquee_rows[0][4], marquee_rows[0][5]
    if hud_mid == "current_marquee":
        hud_rails = [[top, top], [bot, bot]]
    else:
        rail = _swap_23(marquees[hud_mid]["h_rail"])
        hud_rails = [[top, alloc_tile(rail)], [bot, alloc_tile(_flip_y(rail))]]

    return bytes(chr_buf[:2048]), bytes(chr_buf[2048:]), bytes(rug_r0_buf), {
        "hud_rails": hud_rails,
        "marquees": marquee_rows,
        "doors": door_rows,
        "rugs": rug_rows,
        "used_slots": len(tile_to_slot),
        "used_rug_slots": len(rug_tile_to_slot),
    }


def write_arcade_booths_inc(tables: dict[str, Any], out_path: Path | None = None) -> Path:
    target = out_path or (ROOT / "src" / "arcade_booths_gen.inc")
    lines: list[str] = [
        "; Auto-generated by tools/arcade_booth_art.py — do not edit by hand.",
        "",
        "ArcadePalBytes:",
        "    .byte " + ", ".join(f"${b:02X}" for b in ARCADE_PALETTE_BYTES),
        "",
        "ArcadeMarqueeTbl: ; 10 games x 8 bytes: TL, TR, BL, BR, HTop, HBot, VLeft, VRight",
    ]
    for idx, row in enumerate(tables["marquees"]):
        lines.append(f"    .byte {', '.join(f'${b:02X}' for b in row)} ; game {idx + 1}")
    lines.append("")
    lines.append("ArcadeHudRailTop: ; status-bar marquee top rail, bulb phases 0/1")
    lines.append(f"    .byte {', '.join(f'${b:02X}' for b in tables['hud_rails'][0])}")
    lines.append("ArcadeHudRailBot: ; status-bar marquee bottom rail, bulb phases 0/1")
    lines.append(f"    .byte {', '.join(f'${b:02X}' for b in tables['hud_rails'][1])}")
    lines.append("")
    lines.append("ArcadeDoorTbl: ; 10 games x 12 bytes: col0 (rows 0..5), col1 (rows 0..5)")
    for idx, row in enumerate(tables["doors"]):
        lines.append(f"    .byte {', '.join(f'${b:02X}' for b in row)} ; game {idx + 1}")
    lines.append("")
    lines.append("ArcadeRugTbl: ; 10 games x 12 bytes: cols 0..5 (top, bot)")
    for idx, row in enumerate(tables["rugs"]):
        lines.append(f"    .byte {', '.join(f'${b:02X}' for b in row)} ; game {idx + 1}")
    lines.append("")
    target.write_text("\n".join(lines), encoding="utf-8")
    return target
