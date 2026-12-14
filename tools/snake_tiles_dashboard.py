"""Extract Barba Snake 16x16 tiles and source hack Barba art for the local dev dashboard.

Builds `web/local_snake_tiles_data.js` (gitignored, never published to GitHub
Pages) with:
  - Authentic 64-color NES 2C02 RGB palette & Snake palettes ($0F/$16/$27/$30)
  - High-res literal Barba source tiles (CHR Bank 25 boss head 32x16, neck 16x16,
    encounter turned torso/tip/elbow)
  - Full 16x16 head presets (`frames16`, raw `frames24` snout crop, raw CHR 32x16 left crop) plus active build 16x16 metatiles
  - ROM-free empty fallback when `roms/z2.nes` is not present (for CI tests)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from nes import load_source  # noqa: E402
from ow_tiles_dashboard import NES_PALETTE  # noqa: E402
import assets  # noqa: E402
import boss_art  # noqa: E402
import snake_art  # noqa: E402

ROOT = _TOOLS_DIR.parent

SNAKE_PALETTES: dict[str, dict[str, Any]] = {
    'p6_barba': {
        'label': 'Palace 6 Barba ($0F/$16/$27/$30)',
        'colors': [0x0F, 0x16, 0x27, 0x30],
    },
    'amber_alt': {
        'label': 'Warm Gold ($0F/$16/$28/$30)',
        'colors': [0x0F, 0x16, 0x28, 0x30],
    },
    'crimson_fire': {
        'label': 'Crimson Infernal ($0F/$06/$16/$27)',
        'colors': [0x0F, 0x06, 0x16, 0x27],
    },
    'dark_barba': {
        'label': 'Shadow Barba ($0F/$02/$12/$30)',
        'colors': [0x0F, 0x02, 0x12, 0x30],
    },
}


def _grids_equal_blank(w: int, h: int) -> list[str]:
    return ['0' * w for _ in range(h)]


def build_snake_tiles_data(root: Path = ROOT) -> dict[str, Any]:
    z2_path = root / 'roms' / 'z2.nes'
    sources: dict[str, list[str]] = {}
    head_presets: dict[str, dict[str, list[str]]] = {}
    tiles: dict[str, list[str]] = {}

    if z2_path.is_file():
        rom = load_source(z2_path)
        literal = snake_art.extract_literal_barba_16x16(rom)
        frames16 = boss_art.make_frames(rom, 16)
        frames24 = boss_art.make_frames(rom, 24)
        neck_pairs = assets.sprite_pairs(frames24['idle'][16:32])
        enc_graphics = {0x06: neck_pairs[1], 0x08: neck_pairs[2]}
        trail_rows = assets.encounter_trail_rows(enc_graphics)
        p_a0 = boss_art.source_pair(rom, 0xA0)
        p_a2 = boss_art.source_pair(rom, 0xA2)
        raw_closed = boss_art.source_head(rom, 'closed')
        raw_open = boss_art.source_head(rom, 'open')

        sources = {
            'head_closed_32x16': raw_closed,
            'head_open_32x16': raw_open,
            'head_closed_16x16': frames16['idle'][:16],
            'head_open_16x16': frames16['attack'][:16],
            'torso_v_16x16': [p_a0[y] + p_a2[y] for y in range(16)],
            'torso_h_16x16': [r[:16] for r in trail_rows],
            'elbow_ur_16x16': assets.encounter_connector_rows(enc_graphics),
            'tail_r_16x16': [r[16:32] for r in trail_rows],
        }
        head_presets = {
            'lit_16': {
                'label': 'Literal 16x16 Scaled (Active Default)',
                'head_closed_l': literal['head_closed_l'],
                'head_open_l': literal['head_open_l'],
            },
            'lit_24crop': {
                'label': '24px Boss Snout Crop (Raw 16x16)',
                'head_closed_l': [r[:16] for r in frames24['idle'][:16]],
                'head_open_l': [r[:16] for r in frames24['attack'][:16]],
            },
            'lit_32crop': {
                'label': 'Raw CHR 32x16 Snout Crop (Unresized)',
                'head_closed_l': [r[:16] for r in raw_closed[:16]],
                'head_open_l': [r[:16] for r in raw_open[:16]],
            },
        }
        tiles = {
            'head_closed_l': literal['head_closed_l'],
            'head_open_l': literal['head_open_l'],
            'torso_v': literal['torso_v'],
            'torso_h': literal['torso_h'],
            'corner_ur': literal['corner_ur'],
            'tail_r': literal['tail_r'],
        }
    else:
        sources = {
            'head_closed_32x16': _grids_equal_blank(32, 16),
            'head_open_32x16': _grids_equal_blank(32, 16),
            'head_closed_16x16': _grids_equal_blank(16, 16),
            'head_open_16x16': _grids_equal_blank(16, 16),
            'torso_v_16x16': _grids_equal_blank(16, 16),
            'torso_h_16x16': _grids_equal_blank(16, 16),
            'elbow_ur_16x16': _grids_equal_blank(16, 16),
            'tail_r_16x16': _grids_equal_blank(16, 16),
        }
        blank16 = _grids_equal_blank(16, 16)
        head_presets = {
            'lit_16': {
                'label': 'Literal 16x16 (ROM missing)',
                'head_closed_l': blank16,
                'head_open_l': blank16,
            },
        }
        tiles = {
            'head_closed_l': blank16,
            'head_open_l': blank16,
            'torso_v': blank16,
            'torso_h': blank16,
            'corner_ur': blank16,
            'tail_r': blank16,
        }

    return {
        'nes_palette': NES_PALETTE,
        'palettes': SNAKE_PALETTES,
        'sources': sources,
        'head_presets': head_presets,
        'tiles': tiles,
    }


def write_snake_tiles_data_js(out_dir: Path | None = None) -> Path:
    dest = (ROOT / 'web' if out_dir is None else out_dir) / 'local_snake_tiles_data.js'
    dest.parent.mkdir(parents=True, exist_ok=True)
    payload = build_snake_tiles_data()
    dest.write_text(
        f'window.SNAKE_TILES_DATA = {json.dumps(payload, separators=(",", ":"))};\n',
        encoding='utf-8',
    )
    return dest


if __name__ == '__main__':
    print(write_snake_tiles_data_js())
