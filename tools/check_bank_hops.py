"""Verify that every SwapPRG ($FFCC) trampoline in src/ targets the actual PRG bank of its label."""
from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / 'src'
DEFAULT_MAP_PATH = ROOT / 'build' / 'barba.map'

# Segment -> 16 KB PRG bank index (0..14)
SEGMENT_BANK: dict[str, int] = {
    'BANK0': 0, 'BANK0_OW': 0, 'BANK0_TAIL': 0, 'BANK0_SPELL': 0, 'BANK0_SPELL2': 0,
    'BANK0_SPELL3': 0, 'BANK0_SCROLL': 0, 'FIRE_SPELL': 0, 'FIRE_CHECK': 0, 'RAFT_TAIL': 0, 'ITEM_HOLD': 0,
    'BANK1': 1, 'BANK1_PAD2': 1, 'BANK1_TAIL': 1, 'BANK1_GEAR': 1, 'BANK1_GEAR2': 1,
    'BANK1_SOULS': 1, 'BANK1_SPELLS': 1,
    'BANK2_CAVE': 2, 'BANK2_SMOKE': 2,
    'TOWN': 3, 'BANK3_SIGN': 3, 'BANK3_PAD': 3, 'BANK3_DLG': 3,
    'PALACE_ROAR': 4, 'BANK4_GEAR': 4,
    'BANK5': 5, 'BANK5_RESET': 5, 'BANK5_TITLE_PAD': 5, 'BANK5_SPLAT': 5, 'ENDING_FIRE': 5,
    'BANK6': 6, 'BANK6_CLOUD': 6, 'BANK6_OAM': 6, 'BANK6_PAD': 6, 'BANK6_EXTRA': 6,
    'BANK6_HAZE': 6, 'SAMPLED_ROAR': 6, 'FALL_ROAR': 6, 'ITEM_ROAR': 6,
    'PALACE_SHAKE': 6, 'LAIR_HUD_SHAKE': 6, 'LAUGH_DELAY': 6, 'LAUGH_BANK': 6, 'WALDO_HAT_1': 6,
    'LAVA': 7, 'TERRAIN': 7, 'LAG_RET': 7, 'GATEWAY': 7, 'VANQ_IRQ': 7,
    'BANK7_LIVES': 7, 'BANK7_EXT': 7,
    'PORTAL_BANK': 8,
    'CARD_BANK': 9,
    'BANK10': 10,
    'BANK11': 11,
    'BANK12': 12,
    'BANK13': 13,
    'BANK14': 14,
}

_SEG_RANGE_RE = re.compile(r'^([A-Z0-9_]+)\s+([0-9A-F]{6})\s+([0-9A-F]{6})\s+([0-9A-F]{6})', re.M)
_EXP_RE = re.compile(r'^([A-Za-z_][A-Za-z0-9_]*)\s+([0-9A-F]{6})\s+[A-Z]+(?:\s|$)', re.M)
_HOP_RE = re.compile(
    r'lda\s+#>\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*-\s*1\s*\)\s*\n\s*'
    r'pha\s*\n\s*'
    r'lda\s+#<\(\s*\1\s*-\s*1\s*\)\s*\n\s*'
    r'pha\s*\n\s*'
    r'lda\s+#(\$[0-9A-Fa-f]+|\d+)\s*\n\s*'
    r'jmp\s+\$FFCC',
    re.I,
)


def parse_label_banks(map_text: str) -> dict[str, int]:
    """Return {label_name: prg_bank} from ld65 barba.map."""
    seg_ranges: list[tuple[int, int, int]] = []
    for m in _SEG_RANGE_RE.finditer(map_text):
        seg = m.group(1)
        if seg not in SEGMENT_BANK:
            continue
        start = int(m.group(2), 16)
        end = int(m.group(3), 16)
        size = int(m.group(4), 16)
        if size > 0:
            seg_ranges.append((start, end, SEGMENT_BANK[seg]))
    label_banks: dict[str, int] = {}
    in_exports = False
    for line in map_text.splitlines():
        if line.startswith('Exports list by'):
            in_exports = True
            continue
        if in_exports and line.startswith('Imports list'):
            break
        if not in_exports:
            continue
        for m in _EXP_RE.finditer(line):
            name, addr = m.group(1), int(m.group(2), 16)
            for s, e, bank in seg_ranges:
                if s <= addr <= e:
                    label_banks[name] = bank
                    break
    return label_banks


def check_hops(map_path: Path = DEFAULT_MAP_PATH, src_dir: Path = SRC_DIR) -> list[str]:
    if not map_path.exists():
        return [f'Missing linker map: {map_path}']
    label_banks = parse_label_banks(map_path.read_text(encoding='utf-8'))
    errors: list[str] = []
    for path in sorted(list(src_dir.glob('*.inc')) + list(src_dir.glob('*.asm'))):
        text = path.read_text(encoding='utf-8')
        for m in _HOP_RE.finditer(text):
            target = m.group(1)
            raw_bank = m.group(2)
            hop_bank = int(raw_bank[1:], 16) if raw_bank.startswith('$') else int(raw_bank, 10)
            actual = label_banks.get(target)
            if actual is None:
                continue  # optional segment omitted in this build variant
            if hop_bank != actual:
                line_no = text[:m.start()].count('\n') + 1
                errors.append(
                    f'{path.name}:{line_no}: {target} is in bank {actual}, but trampoline loads bank {hop_bank}'
                )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description='Verify SwapPRG ($FFCC) bank-hop targets against barba.map.')
    parser.add_argument('--map', type=Path, default=DEFAULT_MAP_PATH)
    args = parser.parse_args()
    errors = check_hops(args.map)
    if errors:
        for err in errors:
            print(f'ERROR: {err}')
        return 1
    print('Bank hops OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
