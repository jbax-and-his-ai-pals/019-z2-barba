"""Play every test-pack checkpoint of the current build with the vanilla sprite census on.

Generates any missing checkpoint sets first (tools/create_test_pack.py), lists every .mss
under build/test-pack/<build digest>/, then runs tests/pack_tour.lua on build/barba.nes
(the pack ROMs are byte-identical to it). Results: build/pack_tour-chrcensus.txt, which
tools/chr_census.py --dir build reads like any scenario report.

  python tools/pack_tour.py                   # all sets
  python tools/pack_tour.py --sets core,busy  # some sets
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import emulator_test  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--rom', type=Path, default=ROOT / 'build/barba.nes')
    ap.add_argument('--sets', default='', help='comma-separated checkpoint sets (default: every generated set)')
    ap.add_argument('--timeout', type=int, help='explicit seconds for instrumented/contended tours')
    ap.add_argument('--generate', action='store_true', help='generate every checkpoint set first')
    args = ap.parse_args()
    report = json.loads((args.rom.resolve().parent / 'build-report.json').read_text())
    digest = report['output_sha256'][:12]
    if args.generate:
        subprocess.run([sys.executable, str(ROOT / 'tools/create_test_pack.py')], check=False)
    pack = ROOT / 'build/test-pack' / digest
    if not pack.exists():
        print(f'No test packs for this build in {pack}; run tools/create_test_pack.py first.')
        return 1
    sets = [s for s in args.sets.split(',') if s] or sorted(p.name for p in pack.iterdir() if p.is_dir())
    states = [p for s in sets for p in sorted((pack / s).glob('*.mss'))]
    (ROOT / 'build/pack-tour-list.txt').write_text('\n'.join(p.as_posix() for p in states) + '\n')
    print(f'{len(states)} checkpoints in {len(sets)} sets')
    code = emulator_test.run(ROOT / 'tests/pack_tour.lua', args.rom, timeout=args.timeout if args.timeout is not None else 60 + 3 * len(states))
    for name in ('pack_tour.txt', 'pack_tour-chrcensus.txt'):
        path = ROOT / 'build' / name
        if path.exists():
            lines = path.read_text(errors='replace').splitlines()
            print('\n'.join(l for l in lines if not l.startswith(('CENSUS', 'INFO build/', 'INFO C:'))))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
