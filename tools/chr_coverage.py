"""Summarize which CHR banks the emulator suite actually exercised while the HUD was up.

tests/chr_watchdog.lua writes build/<scenario>-chrwatch.txt for every Z2 scenario; run_suite
copies them to build/suite-<label>/. This lists, per sprite/BG slot, the banks seen in side
view, and flags R3 banks the build HUD-checks but no scenario ever showed (untested contexts).

  python tools/chr_coverage.py                 # latest build/suite-176
  python tools/chr_coverage.py --dir build     # loose reports from single runs
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from assets import R3_EXTENDED_BANKS  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dir', type=Path, default=ROOT / 'build/suite-176')
    args = ap.parse_args()
    reports = sorted(args.dir.glob('*-chrwatch.txt'))
    if not reports:
        print(f'No *-chrwatch.txt in {args.dir}; run tools/run_suite.py first.')
        return 1
    seen: dict[str, dict[int, set[str]]] = defaultdict(lambda: defaultdict(set))
    samples, fails = 0, []
    for path in reports:
        scenario = path.name[:-len('-chrwatch.txt')]
        for line in path.read_text(errors='replace').splitlines():
            if line.startswith('INFO sideview_chr'):
                for item in line.split()[2:]:
                    slot, bank = item.split(':')
                    seen[slot][int(bank)].add(scenario)
            elif m := re.match(r'INFO frames=\d+ hud_samples=(\d+)', line):
                samples += int(m.group(1))
            elif line.startswith('FAIL'):
                fails.append(f'{scenario}: {line}')
    print(f'{len(reports)} scenarios, {samples} HUD samples, {len(fails)} watchdog FAIL lines')
    for slot in sorted(seen):
        banks = ', '.join(f'{b}({len(s)})' for b, s in sorted(seen[slot].items()))
        print(f'  {slot}: {banks}')
    untested = [b for b in R3_EXTENDED_BANKS if b not in seen.get('R3', {})]
    print('R3 banks the build checks but no scenario showed:', untested or 'none')
    for line in fails[:20]:
        print('  ' + line)
    return 1 if fails else 0


if __name__ == '__main__':
    raise SystemExit(main())
