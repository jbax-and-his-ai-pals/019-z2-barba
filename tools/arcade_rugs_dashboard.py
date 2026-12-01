"""Arcade Booth Lab data builder for the local-only dashboard (`web/local.html`).

Builds `web/local_arcade_rugs_data.js` (never published to GitHub Pages) with:
- The real 1x NES Arcade booth backdrop (`web/local_arcade_booth_bg.png`)
  captured from Barba's Arcade (`THERE'S BARBA!` sign, real door, salmon
  bricks, striped floor, and Barba).
- Live Town BG CHR Bank 7 baseline tiles (`$A5`/`$A6` rug, `$CA-$CC` marquee
  frame, and current door).
- All 3 Town BG palettes (`Pal 2`, `Pal 0`, `Pal 1`) and all 10 Arcade games
  with their exact `SignPal`, `DoorPal`, and `RugPal` assignments.
- Curated replacement candidates for Rugs (48x16), Doors (16x48), and Marquee
  Frames (corner/h_rail/v_bar 8x8 tiles) so each game can pick an individual
  (Marquee x Door x Rug) combination.
"""
from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

CHR_OFFSET = 16 + 128 * 1024
DEFAULT_OUT_DIR = ROOT / "web"

TOWN_PALETTES: list[dict[str, Any]] = [
    {
        "id": "pal2",
        "idx": 2,
        "label": "Pal 2 (Sky Blue / Red-Brown)",
        "colors": ["#000000", "#B53120", "#FFFEFF", "#64B0FF"],
    },
    {
        "id": "pal0",
        "idx": 0,
        "label": "Pal 0 (Blue / Red-Brown)",
        "colors": ["#000000", "#155FD9", "#FFFEFF", "#B53120"],
    },
    {
        "id": "pal1",
        "idx": 1,
        "label": "Pal 1 (Green / Brown)",
        "colors": ["#000000", "#00A800", "#FFFEFF", "#AC7C00"],
    },
]

BRICK_PALETTE: list[str] = ["#000000", "#B53120", "#FF866D", "#FFFEFF"]

# Exact palette indices from src/waldo_portal.inc:
# SignPalByGameId: .byte 2, 2, 0, 2, 2, 1, 0, 1, 1, 2
# DoorPalByGameId: .byte 2, 2, 0, 0, 2, 1, 0, 0, 1, 2
# RugPalByGameId:  .byte 2, 2, 0, 2, 2, 1, 0, 1, 1, 2
ARCADE_GAMES: list[dict[str, Any]] = [
    {"id": 1, "name": "There's Barba!", "sign_pal": "pal2", "door_pal": "pal2", "rug_pal": "pal2", "sign_lines": ["THERE'S ", " BARBA! "]},
    {"id": 2, "name": "Friday the 13th", "sign_pal": "pal2", "door_pal": "pal2", "rug_pal": "pal2", "sign_lines": ["FRIDAY  ", " 13TH   "]},
    {"id": 3, "name": "Barba's Beef", "sign_pal": "pal0", "door_pal": "pal0", "rug_pal": "pal0", "sign_lines": ["BARBA'S ", "  BEEF  "]},
    {"id": 4, "name": "Barba Kong", "sign_pal": "pal2", "door_pal": "pal0", "rug_pal": "pal2", "sign_lines": [" BARBA  ", "  KONG  "]},
    {"id": 5, "name": "Super Barba", "sign_pal": "pal2", "door_pal": "pal2", "rug_pal": "pal2", "sign_lines": [" SUPER  ", " BARBA  "]},
    {"id": 6, "name": "Monster Hunt", "sign_pal": "pal1", "door_pal": "pal1", "rug_pal": "pal1", "sign_lines": ["BARBA'S ", "  HUNT  "]},
    {"id": 7, "name": "Barba Man 2", "sign_pal": "pal0", "door_pal": "pal0", "rug_pal": "pal0", "sign_lines": [" BARBA  ", " MAN 2  "]},
    {"id": 8, "name": "Wheel of Barba", "sign_pal": "pal1", "door_pal": "pal0", "rug_pal": "pal1", "sign_lines": ["WHEEL OF", " BARBA  "]},
    {"id": 9, "name": "Legend of Barba", "sign_pal": "pal1", "door_pal": "pal1", "rug_pal": "pal1", "sign_lines": ["LEGEND  ", " BARBA  "]},
    {"id": 10, "name": "Barba Punch-Out!!", "sign_pal": "pal2", "door_pal": "pal2", "rug_pal": "pal2", "sign_lines": [" PUNCH  ", " OUT!!  "]},
]


def _build_font_tiles(chr_rom: bytes) -> dict[str, list[str]]:
    import assets

    def swap_12(rows: list[str]) -> list[str]:
        # TOWN_PALETTES stores Primary at index 1 and White at index 2, whereas
        # Zelda II's Town BG CHR font uses index 1 for White and index 2 for shadow.
        tbl = str.maketrans("12", "21")
        return [r.translate(tbl) for r in rows]

    tiles: dict[str, list[str]] = {}
    for i in range(10):
        tiles[str(i)] = swap_12(_decode_chr_8x8(chr_rom, 7, 0xD0 + i))
    for i in range(26):
        tiles[chr(ord("A") + i)] = swap_12(_decode_chr_8x8(chr_rom, 7, 0xDA + i))
    tiles[" "] = swap_12(_decode_chr_8x8(chr_rom, 7, 0xF4))
    tiles["."] = swap_12(_decode_chr_8x8(chr_rom, 7, 0xCF))
    tiles["/"] = swap_12(_decode_chr_8x8(chr_rom, 7, 0xCE))
    tiles["?"] = swap_12(_decode_chr_8x8(chr_rom, 7, 0x34))
    tiles["!"] = swap_12(_decode_chr_8x8(chr_rom, 7, 0x36))
    tiles[","] = swap_12(list(assets.TEXT_GLYPHS[0x33]))
    tiles["'"] = swap_12(list(assets.TEXT_GLYPHS[0x35]))
    return tiles


def _decode_chr_8x8(rom: bytes, bank: int, tile_id: int) -> list[str]:
    base = CHR_OFFSET + bank * 4096 + tile_id * 16
    if base + 16 > len(rom):
        return ["00000000"] * 8
    tile = rom[base : base + 16]
    rows: list[str] = []
    for r in range(8):
        p0, p1 = tile[r], tile[r + 8]
        rows.append(
            "".join(
                str(((p0 >> (7 - x)) & 1) | (((p1 >> (7 - x)) & 1) << 1))
                for x in range(8)
            )
        )
    return rows


def _make_grid_6x2(
    left_t: list[str],
    left_b: list[str],
    mid_t: list[str],
    mid_b: list[str],
    right_t: list[str],
    right_b: list[str],
) -> list[str]:
    rows: list[str] = []
    for r in range(8):
        rows.append(left_t[r] + mid_t[r] * 4 + right_t[r])
    for r in range(8):
        rows.append(left_b[r] + mid_b[r] * 4 + right_b[r])
    return rows


def _count_unique_tiles(grid: list[str], cols: int, tile_rows: int) -> int:
    tiles = set()
    for ty in range(tile_rows):
        for tx in range(cols):
            tiles.add(tuple(grid[ty * 8 + r][tx * 8 : (tx + 1) * 8] for r in range(8)))
    return len(tiles)


def _find_source_rom() -> tuple[Path, str]:
    for cand, label in (
        (ROOT / "build" / "barba.nes", "build/barba.nes"),
        (ROOT / "play" / "barba.nes", "play/barba.nes"),
        (ROOT / "roms" / "z2.nes", "roms/z2.nes"),
    ):
        if cand.is_file():
            return cand, label
    raise FileNotFoundError("No ROM found")


def _build_door_candidates() -> list[dict[str, Any]]:
    # Current vanilla arched Town door (16x48)
    current_door = [
        "0000001110000000",
        "1100110001100110",
        "1001000000010010",
        "0010011111000000",
        "0001111111110000",
        "0111111111101000",
        "0000000000000000",
        "0000000000000000",
    ] + [
        "1011101110111011",
    ] * 17 + [
        "1001101110111011",
        "1001101110111011",
    ] + [
        "1011101110111011",
    ] * 13 + [
        "0000000000000000",
        "0001111111111100",
        "0001111111111100",
        "0001111111111100",
        "0000000000000000",
        "0011111111111110",
        "0011111111111110",
        "0011111111111110",
    ]

    # Door A: Neon-Trimmed Arcade Portal (dark glass, neon frame, twin portholes)
    neon_portal = (
        [
            "0000000000000000",
            "0333333333333330",
            "0322222222222230",
            "0320000000000230",
            "0320111111110230",
            "0320133333310230",
            "0320111111110230",
            "0320000000000230",
        ]
        + ["0320111001110230"] * 4
        + ["0320132002310230"] * 2
        + ["0320133003310230"] * 4
        + ["0320111001110230"] * 6
        + ["0320221001220230"] * 2
        + ["0320111001110230"] * 12
        + [
            "0320000000000230",
            "0321111111111230",
            "0322222222222230",
            "0333333333333330",
            "0000000000000000",
            "0000000000000000",
            "0022222222222200",
            "0033333333333300",
            "0000000000000000",
            "0000000000000000",
        ]
    )

    # Door B: Double Arcade Doors (brass/accent trim + transom window + handles)
    saloon_double = (
        [
            "0000000000000000",
            "0111111111111110",
            "0133333333333310",
            "0130220220220310",
            "0130230230230310",
            "0130000000000310",
            "0111111111111110",
            "0000000000000000",
        ]
        + ["0113111001113110"] * 2
        + ["0113221001223110"] * 10
        + ["0113111001113110"] * 2
        + ["0111112002111110"] * 3
        + ["0113111001113110"] * 13
        + [
            "0111111001111110",
            "0000000000000000",
            "0033333333333300",
            "0022222222222200",
            "0000000000000000",
            "0111111111111110",
            "0111111111111110",
            "0000000000000000",
            "0000000000000000",
            "0000000000000000",
        ]
    )

    # Door C: Velvet Curtain Entryway (draped theater/arcade booth curtains)
    velvet_curtain = (
        [
            "0000000000000000",
            "0222222222222220",
            "0333333333333330",
            "0131131111311310",
            "0131131111311310",
            "0131131111311310",
            "0131131001311310",
            "0131131001311310",
        ]
        + ["0131130000311310"] * 8
        + ["0131300000031310"] * 6
        + ["0132200000022310"] * 2
        + ["0131100000011310"] * 10
        + ["0131110000111310"] * 8
        + [
            "0131111001111310",
            "0000000000000000",
            "0022222222222200",
            "0033333333333300",
            "0000000000000000",
            "0000000000000000",
        ]
    )

    # Door D: Dragon-Arch Vault Door (Zelda II palace-style arch + studded door)
    dragon_vault = (
        [
            "0000033333300000",
            "0003322222233000",
            "0032211111122300",
            "0321113223111230",
            "0321132002311230",
            "0311113223111130",
            "0311111111111130",
            "0311111111111130",
        ]
        + ["0312111111112130"] * 2
        + ["0311111111111130"] * 12
        + ["0312111331112130"] * 2
        + ["0311111111111130"] * 14
        + ["0312111111112130"] * 2
        + [
            "0311111111111130",
            "0000000000000000",
            "0222222222222220",
            "0333333333333330",
            "0000000000000000",
            "0111111111111110",
            "0111111111111110",
            "0000000000000000",
        ]
    )

    # Door E: Roll-Up Arcade Gate (ribbed shutter + warning-stripe header + lock plate)
    shutter_gate = (
        [
            "0000000000000000",
            "0222222222222220",
            "0233113311331120",
            "0231133113311320",
            "0222222222222220",
            "0311111111111130",
            "0300000000000030",
            "0311111111111130",
        ]
        + ["0300000000000030", "0311111111111130", "0333333333333330"] * 7
        + [
            "0300000000000030",
            "0311112222111130",
            "0333332002333330",
            "0300002222000030",
            "0311111111111130",
        ]
        + ["0333333333333330", "0300000000000030", "0311111111111130"] * 3
        + [
            "0333333333333330",
            "0222222222222220",
            "0000000000000000",
            "0011111111111100",
            "0033333333333300",
            "0000000000000000",
        ]
    )

    # Door F: Classic Keystone Arch (stone/brick arch + dark wood + brass ring)
    brick_archway = (
        [
            "0000002222000000",
            "0000332112330000",
            "0033112222113300",
            "0311000000001130",
            "0310011001100130",
            "3100110000110013",
            "3100100000010013",
            "3100100000010013",
        ]
        + ["3100100000010013"] * 12
        + [
            "3100100000010013",
            "3100100000220013",
            "3100100002332013",
            "3100100000220013",
        ]
        + ["3100100000010013"] * 16
        + [
            "3100111111110013",
            "0000000000000000",
            "0222222222222220",
            "0111111111111110",
            "0000000000000000",
            "0333333333333330",
            "0333333333333330",
            "0000000000000000",
        ]
    )

    doors = [
        {
            "id": "current_door",
            "label": "Current ROM Door",
            "badge": "Current Baseline",
            "description": "Vanilla Town BG arched wood door. Only uses colors 0 and 1 of its palette.",
            "is_baseline": True,
            "grid": current_door,
        },
        {
            "id": "neon_portal",
            "label": "Door A: Neon Arcade Portal",
            "badge": "4-Color",
            "description": "Dark-glass double arcade doors with glowing neon border frame, twin portholes, and push-bars.",
            "is_baseline": False,
            "grid": neon_portal,
        },
        {
            "id": "saloon_double",
            "label": "Door B: Double Arcade Doors",
            "badge": "4-Color",
            "description": "Paneled double doors with transom window, accent trim, and twin brass handles.",
            "is_baseline": False,
            "grid": saloon_double,
        },
        {
            "id": "velvet_curtain",
            "label": "Door C: Velvet Curtain Entry",
            "badge": "4-Color",
            "description": "Draped arcade/cinema booth curtains with gold-accent tie-backs and dark interior.",
            "is_baseline": False,
            "grid": velvet_curtain,
        },
        {
            "id": "dragon_vault",
            "label": "Door D: Dragon-Arch Vault",
            "badge": "4-Color",
            "description": "Palace-inspired stepped arch with a dragon-eye crest and studded threshold.",
            "is_baseline": False,
            "grid": dragon_vault,
        },
        {
            "id": "shutter_gate",
            "label": "Door E: Roll-Up Arcade Gate",
            "badge": "4-Color",
            "description": "Ribbed steel security shutter with warning-stripe header and center lock plate.",
            "is_baseline": False,
            "grid": shutter_gate,
        },
        {
            "id": "brick_archway",
            "label": "Door F: Classic Keystone Arch",
            "badge": "4-Color",
            "description": "Rounded stone archway with highlighted keystone, dark recessed wood, and ring handle.",
            "is_baseline": False,
            "grid": brick_archway,
        },
    ]
    for d in doors:
        d["unique_tiles"] = _count_unique_tiles(d["grid"], 2, 6)
    return doors


def _build_marquee_candidates(chr_rom: bytes) -> list[dict[str, Any]]:
    ca = _decode_chr_8x8(chr_rom, 7, 0xCA)
    cb = _decode_chr_8x8(chr_rom, 7, 0xCB)
    cc = _decode_chr_8x8(chr_rom, 7, 0xCC)

    return [
        {
            "id": "current_marquee",
            "label": "Current ROM Marquee ($CA-$CC)",
            "badge": "3 Tiles",
            "description": "Original square corner blocks, flat 4px rails, and thin vertical bars.",
            "is_baseline": True,
            "corner": ca,
            "h_rail": cb,
            "v_bar": cc,
        },
        {
            "id": "bulb_chase",
            "label": "Marquee A: Bulb-Lit Marquee",
            "badge": "3 Tiles",
            "description": "Classic 80s theater/arcade marquee lined with alternating glowing bulbs.",
            "is_baseline": False,
            "corner": [
                "00000000",
                "01111110",
                "01223310",
                "01223310",
                "01332210",
                "01332210",
                "01111110",
                "00000000",
            ],
            "h_rail": [
                "00000000",
                "11111111",
                "12211331",
                "12211331",
                "11111111",
                "33333333",
                "00000000",
                "00000000",
            ],
            "v_bar": [
                "01111300",
                "01221300",
                "01221300",
                "01111300",
                "01331300",
                "01331300",
                "01111300",
                "01221300",
            ],
        },
        {
            "id": "beveled_neon",
            "label": "Marquee B: Beveled Neon Tube",
            "badge": "3 Tiles",
            "description": "Sleek double-line neon tube frame with chamfered 45-degree corner caps.",
            "is_baseline": False,
            "corner": [
                "00000000",
                "00033333",
                "00322222",
                "03233333",
                "03230000",
                "03230000",
                "03230000",
                "03230000",
            ],
            "h_rail": [
                "00000000",
                "33333333",
                "22222222",
                "33333333",
                "00000000",
                "00000000",
                "00000000",
                "00000000",
            ],
            "v_bar": [
                "03230000",
                "03230000",
                "03230000",
                "03230000",
                "03230000",
                "03230000",
                "03230000",
                "03230000",
            ],
        },
        {
            "id": "riveted_steel",
            "label": "Marquee C: Riveted Cabinet Bezel",
            "badge": "3 Tiles",
            "description": "Industrial arcade cabinet bezel with white corner rivets and notched rails.",
            "is_baseline": False,
            "corner": [
                "00000000",
                "03333330",
                "03211130",
                "03111130",
                "03111230",
                "03111130",
                "03333330",
                "00000000",
            ],
            "h_rail": [
                "00000000",
                "33333333",
                "11211121",
                "11111111",
                "33333333",
                "00000000",
                "00000000",
                "00000000",
            ],
            "v_bar": [
                "03113000",
                "03213000",
                "03113000",
                "03113000",
                "03113000",
                "03213000",
                "03113000",
                "03113000",
            ],
        },
        {
            "id": "dragon_trim",
            "label": "Marquee D: Ornate Palace Trim",
            "badge": "3 Tiles",
            "description": "Stepped corner medallions and scalloped palace rails matching Zelda II stonework.",
            "is_baseline": False,
            "corner": [
                "00000000",
                "02233220",
                "02311320",
                "03122130",
                "03122130",
                "02311320",
                "02233220",
                "00000000",
            ],
            "h_rail": [
                "00000000",
                "03300330",
                "32233223",
                "11111111",
                "33333333",
                "00000000",
                "00000000",
                "00000000",
            ],
            "v_bar": [
                "03130000",
                "02130000",
                "02130000",
                "03130000",
                "03130000",
                "02130000",
                "02130000",
                "03130000",
            ],
        },
        {
            "id": "arcade_chevron",
            "label": "Marquee E: Chevron Race Stripe",
            "badge": "3 Tiles",
            "description": "High-energy diagonal chevron stripes with diamond-stud corners.",
            "is_baseline": False,
            "corner": [
                "00000000",
                "02222220",
                "02311320",
                "02122120",
                "02122120",
                "02311320",
                "02222220",
                "00000000",
            ],
            "h_rail": [
                "00000000",
                "22222222",
                "13113113",
                "31131131",
                "22222222",
                "00000000",
                "00000000",
                "00000000",
            ],
            "v_bar": [
                "02132000",
                "02312000",
                "02112000",
                "02132000",
                "02312000",
                "02112000",
                "02132000",
                "02312000",
            ],
        },
        {
            "id": "pixel_starlight",
            "label": "Marquee F: Starlight Crest Frame",
            "badge": "3 Tiles",
            "description": "Twinkling pixel-star rails with crowned corner gems.",
            "is_baseline": False,
            "corner": [
                "00000000",
                "03322330",
                "03211230",
                "02122120",
                "02122120",
                "03211230",
                "03322330",
                "00000000",
            ],
            "h_rail": [
                "00000000",
                "33333333",
                "00200030",
                "02120000",
                "00200300",
                "22222222",
                "00000000",
                "00000000",
            ],
            "v_bar": [
                "03002000",
                "03021200",
                "03002000",
                "03000000",
                "03300000",
                "03003000",
                "03000000",
                "03020000",
            ],
        },
    ]


def _build_wall_candidates(chr_rom: bytes) -> list[dict[str, Any]]:
    # Current brick wall 16x8 pattern (2 tiles: brick A, brick B)
    b0 = _decode_chr_8x8(chr_rom, 7, 0x47)
    b1 = _decode_chr_8x8(chr_rom, 7, 0x48)
    current_brick = [b0[r] + b1[r] for r in range(8)]

    return [
        {
            "id": "current_brick",
            "label": "Current Brick Wall",
            "tile": current_brick,
        },
        {
            "id": "arcade_grid",
            "label": "Wall A: Dark Tile Grid",
            "tile": [
                "0000000000000000",
                "0111111001111110",
                "0100001001000010",
                "0100001001000010",
                "0100001001000010",
                "0100001001000010",
                "0111111001111110",
                "0000000000000000",
            ],
        },
        {
            "id": "wood_paneling",
            "label": "Wall B: Vertical Paneling",
            "tile": [
                "0121012101210121",
                "0121012101210121",
                "0121012101210121",
                "0121012101210121",
                "0121012101210121",
                "0121012101210121",
                "0121012101210121",
                "0121012101210121",
            ],
        },
        {
            "id": "palace_stone",
            "label": "Wall C: Palace Stone",
            "tile": [
                "0000000000000000",
                "0333333333333330",
                "0322222222222210",
                "0321111111111210",
                "0000000000000000",
                "3333333003333333",
                "2222221003222222",
                "1111121003211111",
            ],
        },
        {
            "id": "arcade_dots",
            "label": "Wall D: Retro Dot Matrix",
            "tile": [
                "0000000000000000",
                "0010000000002000",
                "0000000000000000",
                "0000000000000000",
                "0000000000000000",
                "0000200000100000",
                "0000000000000000",
                "0000000000000000",
            ],
        },
    ]


def _build_side_wall_candidates(chr_rom: bytes) -> list[dict[str, Any]]:
    """Build projected square-grid left/right wall candidates for Barba's Arcade.

    Each entry provides the 8x8 tiles used by Rauru $1C's left and right walls:
    - t56: Left side wall ($56)
    - t57: Left top-right diagonal edge ($57, masked by vanilla diagonal)
    - t58, t59: Left door lintel above the black exit ($58, $59)
    - t5a: Right side wall ($5A, horizontal mirror of $56)
    - t5b: Right top-left diagonal edge ($5B, masked by vanilla diagonal)
    """
    orig_57 = _decode_chr_8x8(chr_rom, 7, 0x57)
    orig_5b = _decode_chr_8x8(chr_rom, 7, 0x5B)

    # Smooth 2:1 tapered doorway mask across (t58, t59) for r18 cols 0..1 and r19 cols 2..3
    # (mirrors the vanilla right-wall tapered exit door without brick-mortar stripes).
    door_mask_58 = [
        "".join("0" if y >= (x // 2) else "1" for x in range(8))
        for y in range(8)
    ]
    door_mask_59 = [
        "".join("0" if y >= ((x + 8) // 2) else "1" for x in range(8))
        for y in range(8)
    ]

    def flip_x(tile: list[str]) -> list[str]:
        return [r[::-1] for r in tile]

    def mask_diag(tile: list[str], orig_mask: list[str]) -> list[str]:
        return [
            "".join("0" if orig_mask[y][x] == "0" else tile[y][x] for x in range(8))
            for y in range(8)
        ]

    def make_entry(
        cid: str,
        label: str,
        note: str,
        left_tile: list[str],
        lintel_l: list[str] | None = None,
        lintel_r: list[str] | None = None,
    ) -> dict[str, Any]:
        right_tile = flip_x(left_tile)
        return {
            "id": cid,
            "label": label,
            "note": note,
            "t56": left_tile,
            "t57": mask_diag(left_tile, orig_57),
            "t58": lintel_l or mask_diag(left_tile, door_mask_58),
            "t59": lintel_r or mask_diag(left_tile, door_mask_59),
            "t5a": right_tile,
            "t5b": mask_diag(right_tile, orig_5b),
        }

    # 1. Current flat masked (arcade_grid stamped straight onto $56/$57/$5A/$5B)
    flat_grid = [
        "00000000",
        "01111110",
        "01000010",
        "01000010",
        "01000010",
        "01000010",
        "01111110",
        "00000000",
    ]

    # 2. 45-degree projected grid, 2 foreshortened columns per 8x8 tile (4px wide each)
    proj_45_2col = [
        "".join(
            "0"
            if (x % 4 == 0 or (y - x) % 8 in (0, 7))
            else ("1" if (x % 4 in (1, 3) or (y - x) % 8 in (1, 6)) else "0")
            for x in range(8)
        )
        for y in range(8)
    ]

    # 3. 45-degree projected grid, 1 full column per 8x8 tile (8px wide, sheared 45 deg)
    proj_45_1col = [
        "".join(
            "0"
            if (x in (0, 7) or (y - x) % 8 in (0, 7))
            else ("1" if (x in (1, 6) or (y - x) % 8 in (1, 6)) else "0")
            for x in range(8)
        )
        for y in range(8)
    ]

    # 4. 45-degree projected staggered grid (2 foreshortened cols, col 1 offset +4px)
    proj_45_stagger = [
        "".join(
            "0"
            if (
                x % 4 == 0
                or ((y - x + (4 if x >= 4 else 0)) % 8) in (0, 7)
            )
            else (
                "1"
                if (
                    x % 4 in (1, 3)
                    or ((y - x + (4 if x >= 4 else 0)) % 8) in (1, 6)
                )
                else "0"
            )
            for x in range(8)
        )
        for y in range(8)
    ]

    # 5. Foreshortened vertical grid (no shear, 2 narrow boxes per 8x8 tile)
    proj_vert_2col = [
        "00000000",
        "01110111",
        "01010101",
        "01010101",
        "01010101",
        "01010101",
        "01110111",
        "00000000",
    ]

    # 6. 45-degree projected 3D bevel (color 1 = olive shadow, color 2 = amber near-edge)
    proj_45_bevel = []
    for y in range(8):
        row = []
        for x in range(8):
            u = x % 4
            v = (y - x) % 8
            if u == 0 or v in (0, 7):
                row.append("0")
            elif u == 1 or v == 1:
                row.append("2")  # near-side subtle highlight
            elif u == 3 or v == 6:
                row.append("1")
            else:
                row.append("0")
        proj_45_bevel.append("".join(row))

    # 7. 45-degree projected double-bar frame (clean 2px vertical + 1px sheared horizontal)
    proj_45_double = [
        "".join(
            "0"
            if (x in (0, 7) or (y - x) % 8 in (0, 7))
            else ("1" if (x in (1, 2, 5, 6) or (y - x) % 8 in (1, 6)) else "0")
            for x in range(8)
        )
        for y in range(8)
    ]

    return [
        make_entry(
            "proj_45_2col",
            "A: 45° Foreshortened (4px × 2)",
            "Two 4px foreshortened square cells per tile, sheared 45° to match the ceiling slope.",
            proj_45_2col,
        ),
        make_entry(
            "proj_45_1col",
            "B: 45° Full-Width (8px × 1)",
            "Same 8x8 square as the back wall, sheared 45° along the receding wall plane.",
            proj_45_1col,
        ),
        make_entry(
            "proj_45_stagger",
            "C: 45° Staggered (4px × 2)",
            "Foreshortened 4px cells with alternating +4px vertical offset.",
            proj_45_stagger,
        ),
        make_entry(
            "proj_vert_2col",
            "D: Vertical Foreshortened (4px × 2)",
            "Pure horizontal compression (2 narrow hollow boxes per tile, no diagonal shear).",
            proj_vert_2col,
        ),
        make_entry(
            "proj_45_bevel",
            "E: 45° 3D Bevel (Olive + Amber)",
            "45° foreshortened grid with Pal 3 color 2 amber highlight on near edges.",
            proj_45_bevel,
        ),
        make_entry(
            "proj_45_double",
            "F: 45° Heavy Frame (8px × 1)",
            "Bold 2px vertical rails with 45° sheared top/bottom bars.",
            proj_45_double,
        ),
        make_entry(
            "current_masked",
            "Baseline: Current Flat Masked",
            "Current ROM behavior: flat 2D back-wall grid stamped onto $56/$57/$5A/$5B.",
            flat_grid,
        ),
    ]


def _build_floor_candidates(chr_rom: bytes) -> list[dict[str, Any]]:
    f0 = _decode_chr_8x8(chr_rom, 7, 0x54)
    current_floor = [f0[r] + f0[r] for r in range(8)]

    return [
        {
            "id": "current_floor",
            "label": "Current Striped Floor",
            "tile": current_floor,
        },
        {
            "id": "checker_floor",
            "label": "Floor A: Arcade Checkers",
            "tile": [
                "1111111100000000",
                "1111111100000000",
                "1111111100000000",
                "1111111100000000",
                "0000000011111111",
                "0000000011111111",
                "0000000011111111",
                "0000000011111111",
            ],
        },
        {
            "id": "arcade_carpet",
            "label": "Floor B: Neon Carpet",
            "tile": [
                "0000000000000000",
                "0020000000030000",
                "0000010000000000",
                "0000000002000010",
                "0000000000000000",
                "0300000000002000",
                "0000100000000000",
                "0000000300100000",
            ],
        },
        {
            "id": "wood_planks",
            "label": "Floor C: Wood Planks",
            "tile": [
                "0000000000000000",
                "1111111011111110",
                "2222222022222220",
                "1111111011111110",
                "0000000000000000",
                "1110111111101111",
                "2220222222202222",
                "1110111111101111",
            ],
        },
        {
            "id": "diamond_lobby",
            "label": "Floor D: Diamond Lobby",
            "tile": [
                "0001100000011000",
                "0012210000122100",
                "0123321001233210",
                "1230032112300321",
                "1230032112300321",
                "0123321001233210",
                "0012210000122100",
                "0001100000011000",
            ],
        },
    ]


def collect_arcade_rugs_data() -> dict[str, Any]:
    rom_path, rom_label = _find_source_rom()
    rom = rom_path.read_bytes()
    z2_path = ROOT / "roms" / "z2.nes"
    chr_rom = z2_path.read_bytes() if z2_path.is_file() else rom

    a5 = _decode_chr_8x8(chr_rom, 7, 0xA5)
    a6 = _decode_chr_8x8(chr_rom, 7, 0xA6)
    current_grid = _make_grid_6x2(a5, a6, a5, a6, a5, a6)

    cand_a = _make_grid_6x2(
        left_t=["00000000", "20011111", "00113333", "20133111", "00131121", "20131232", "00131121", "20131111"],
        left_b=["00131111", "20131121", "00131232", "20131121", "00133111", "20113333", "00011111", "00000000"],
        mid_t=["00000000", "11111111", "33333333", "11111111", "11211121", "12321232", "11211121", "11111111"],
        mid_b=["11111111", "11211121", "12321232", "11211121", "11111111", "33333333", "11111111", "00000000"],
        right_t=["00000000", "11111002", "33331100", "11133102", "12113100", "23213102", "12113100", "11113102"],
        right_b=["11113100", "12113102", "23213100", "12113102", "11133100", "33331102", "11111000", "00000000"],
    )
    cand_b = _make_grid_6x2(
        left_t=["00000000", "02222222", "02111133", "02111133", "02111133", "02111133", "02333311", "02333311"],
        left_b=["02333311", "02333311", "02111133", "02111133", "02111133", "02111133", "02222222", "00000000"],
        mid_t=["00000000", "22222222", "33111133", "33111133", "33111133", "33111133", "11333311", "11333311"],
        mid_b=["11333311", "11333311", "33111133", "33111133", "33111133", "33111133", "22222222", "00000000"],
        right_t=["00000000", "22222220", "33111120", "33111120", "33111120", "33111120", "11333320", "11333320"],
        right_b=["11333320", "11333320", "33111120", "33111120", "33111120", "33111120", "22222220", "00000000"],
    )
    cand_c = [
        "000000000000000000000000000000000000000000000000",
        "033333333333333333333333333333333333333333333330",
        "032211111111111111111111111111111111111111112230",
        "032111111111111111111122221111111111111111111230",
        "031113333333333333311223322113333333333333311130",
        "031113111111111111112232232211111111111111311130",
        "031111111111111111122322223221111111111111111130",
        "031111111111111111223223322322111111111111111130",
        "031111111111111111223223322322111111111111111130",
        "031111111111111111122322223221111111111111111130",
        "031113111111111111112232232211111111111111311130",
        "031113333333333333311223322113333333333333311130",
        "032111111111111111111122221111111111111111111230",
        "032211111111111111111111111111111111111111112230",
        "033333333333333333333333333333333333333333333330",
        "000000000000000000000000000000000000000000000000",
    ]
    cand_d = _make_grid_6x2(
        left_t=["00000000", "02222222", "02003000", "02030300", "02301030", "02010103", "02100010", "02000000"],
        left_b=["02000000", "02100010", "02010103", "02301030", "02030300", "02003000", "02222222", "00000000"],
        mid_t=["00000000", "22222222", "00030000", "00303000", "03010300", "30101030", "01000101", "10000010"],
        mid_b=["10000010", "01000101", "30101030", "03010300", "00303000", "00030000", "22222222", "00000000"],
        right_t=["00000000", "22222220", "00030020", "00303020", "03010320", "30101020", "01000120", "00000020"],
        right_b=["00000020", "01000120", "30101020", "03010320", "00303020", "00030020", "22222220", "00000000"],
    )
    cand_e = _make_grid_6x2(
        left_t=["00000000", "01111111", "01211111", "01131313", "01113131", "01131313", "01113131", "01131313"],
        left_b=["01113131", "01131313", "01113131", "01131313", "01113131", "01211111", "01111111", "00000000"],
        mid_t=["00000000", "11111111", "11111111", "13131313", "31313131", "13131313", "31313131", "13131313"],
        mid_b=["31313131", "13131313", "31313131", "13131313", "31313131", "11111111", "11111111", "00000000"],
        right_t=["00000000", "11111110", "11111210", "13131110", "31313110", "13131110", "31313110", "13131110"],
        right_b=["31313110", "13131110", "31313110", "13131110", "31313110", "11111210", "11111110", "00000000"],
    )
    cand_f = [
        "000000000000000000000000000000000000000000000000",
        "200111111111111111111111111111111111111111111002",
        "001133333333333333333333333333333333333333331100",
        "201322311111111111111122221111111111111113223102",
        "001323111111111111111322223111111111111111323100",
        "201331111111111111113221122311111111111111133102",
        "001311111111111111122213312221111111111111113100",
        "201311111111111111111132231111111111111111113102",
        "001311111111111111111132231111111111111111113100",
        "201311111111111111122213312221111111111111113102",
        "001331111111111111113221122311111111111111133100",
        "201323111111111111111322223111111111111111323102",
        "001322311111111111111122221111111111111113223100",
        "201133333333333333333333333333333333333333331102",
        "000111111111111111111111111111111111111111111000",
        "000000000000000000000000000000000000000000000000",
    ]

    rugs = [
        {
            "id": "current_rom",
            "label": "Current ROM ($A5 / $A6)",
            "badge": "Current Baseline",
            "description": "Reuses vanilla Town BG vertical-stripe tiles ($A5 top, $A6 bottom). Has no border/fringe, and odd-aligned booths skip the rightmost 2-column attribute byte.",
            "is_baseline": True,
            "default_attr_bug": True,
            "grid": current_grid,
        },
        {
            "id": "fringed_runner",
            "label": "Rug A: Fringed Arcade Runner",
            "badge": "6 Tiles",
            "description": "Classic tasseled welcome rug with woven border and repeating diamond pips.",
            "is_baseline": False,
            "default_attr_bug": False,
            "grid": cand_a,
        },
        {
            "id": "retro_checkered",
            "label": "Rug B: Retro Checkered Mat",
            "badge": "6 Tiles",
            "description": "Bold 4x4 px checkerboard inside a crisp white/black beveled frame.",
            "is_baseline": False,
            "default_attr_bug": False,
            "grid": cand_b,
        },
        {
            "id": "dragon_crest",
            "label": "Rug C: Dragon-Crest Palace Mat",
            "badge": "10 Tiles",
            "description": "Ornate cornered runner with a centered Barba/Triforce-inspired diamond crest.",
            "is_baseline": False,
            "default_attr_bug": False,
            "grid": cand_c,
        },
        {
            "id": "zigzag_neon",
            "label": "Rug D: Arcade Zigzag Runner",
            "badge": "6 Tiles",
            "description": "Classic 80s arcade carpet with crisp diagonal zigzag chevrons inside a dark-piped white border.",
            "is_baseline": False,
            "default_attr_bug": False,
            "grid": cand_d,
        },
        {
            "id": "woven_threshold",
            "label": "Rug E: Woven Threshold Mat",
            "badge": "6 Tiles",
            "description": "Subtle 2x1 px basketweave doormat with corner studs.",
            "is_baseline": False,
            "default_attr_bug": False,
            "grid": cand_e,
        },
        {
            "id": "star_medallion",
            "label": "Rug F: Star-Burst Welcome Mat",
            "badge": "10 Tiles",
            "description": "Tasseled welcome runner with corner stars and a centered 8-point starburst medallion.",
            "is_baseline": False,
            "default_attr_bug": False,
            "grid": cand_f,
        },
    ]
    for r in rugs:
        r["unique_tiles"] = _count_unique_tiles(r["grid"], 6, 2)

    bg_path = ROOT / "web" / "local_arcade_booth_bg.png"
    bg_data_uri = ""
    if bg_path.is_file():
        bg_data_uri = "data:image/png;base64," + base64.b64encode(bg_path.read_bytes()).decode("ascii")

    return {
        "source_rom": rom_label,
        "palettes": TOWN_PALETTES,
        "brick_palette": BRICK_PALETTE,
        "arcade_pal3": ["#000000", "#202A00", "#D48820", "#FFFEFF"],
        "games": ARCADE_GAMES,
        "booth_bg": {
            "data_uri": bg_data_uri,
            "w": 144,
            "h": 112,
            "sign_x": 8,
            "sign_y": 8,
            "door_x": 40,
            "door_y": 40,
            "rug_x": 24,
            "rug_y": 88,
        },
        "candidates": rugs,
        "doors": _build_door_candidates(),
        "marquees": _build_marquee_candidates(chr_rom),
        "walls": _build_wall_candidates(chr_rom),
        "side_walls": _build_side_wall_candidates(chr_rom),
        "floors": _build_floor_candidates(chr_rom),
        "font_tiles": _build_font_tiles(chr_rom),
    }


def write_arcade_rugs_data_js(out_dir: Path | None = None) -> Path:
    target_dir = out_dir or DEFAULT_OUT_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    out_path = target_dir / "local_arcade_rugs_data.js"
    payload = collect_arcade_rugs_data()
    out_path.write_text(
        "window.ARCADE_RUGS_DATA = " + json.dumps(payload, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )
    return out_path


if __name__ == "__main__":
    out = write_arcade_rugs_data_js()
    print(f"Wrote {out}")
