"""Enforce minimum free-space floors on major PRG segments."""
from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG_PATH = ROOT / 'src' / 'barba.cfg'
DEFAULT_MAP_PATH = ROOT / 'build' / 'barba.map'

HEADROOM_FLOORS: dict[str, int] = {
    'BANK0': 48,
    'BANK2_CAVE': 96,
    'BANK2_SMOKE': 1024,
    'BANK3_DLG': 128,
    'TOWN': 256,
    'BANK6': 512,
    'BANK10': 8192,
    'BANK11': 8192,
    'BANK12': 8192,
    'BANK13': 4096,
    'CARD_BANK': 8192,
    'BANK7_EXT': 32,
}


def parse_cfg_sizes(cfg_text: str) -> dict[str, int]:
    mem_sizes = {
        m.group(1): int(m.group(2), 16)
        for m in re.finditer(r'([A-Z0-9_]+):\s*start\s*=\s*\$[0-9A-Fa-f]+,\s*size\s*=\s*\$([0-9A-Fa-f]+)', cfg_text)
    }
    seg_to_mem = {
        m.group(1): m.group(2)
        for m in re.finditer(r'([A-Z0-9_]+):\s*load\s*=\s*([A-Z0-9_]+)', cfg_text)
    }
    return {
        seg: mem_sizes[mem]
        for seg, mem in seg_to_mem.items()
        if mem in mem_sizes
    }


def parse_map_used(map_text: str) -> dict[str, int]:
    return {
        m.group(1): int(m.group(2), 16)
        for m in re.finditer(r'^([A-Z0-9_]+)\s+[0-9A-F]{6}\s+[0-9A-F]{6}\s+([0-9A-F]{6})', map_text, re.M)
    }


def check_map(
    map_path: Path = DEFAULT_MAP_PATH,
    cfg_path: Path = CFG_PATH,
    floors: dict[str, int] = HEADROOM_FLOORS,
) -> list[str]:
    if not map_path.exists():
        return [f'Missing linker map: {map_path}']
    sizes = parse_cfg_sizes(cfg_path.read_text(encoding='utf-8'))
    used = parse_map_used(map_path.read_text(encoding='utf-8'))
    errors: list[str] = []
    for seg, min_free in floors.items():
        if seg not in sizes:
            errors.append(f'{seg}: not found in {cfg_path.name}')
            continue
        seg_used = used.get(seg, 0)
        free = sizes[seg] - seg_used
        if free < min_free:
            errors.append(f'{seg}: free={free} B < floor={min_free} B (used {seg_used}/{sizes[seg]})')
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description='Check PRG segment headroom floors.')
    parser.add_argument('--map', type=Path, default=DEFAULT_MAP_PATH)
    args = parser.parse_args()
    errors = check_map(args.map)
    if errors:
        for err in errors:
            print(f'ERROR: {err}')
        return 1
    print('Headroom floors OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
