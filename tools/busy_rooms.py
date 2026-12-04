"""Busy-room lag / status-bar probe over generated test-pack checkpoints.

python tools/busy_rooms.py                       # default busy set, 500 frames each
python tools/busy_rooms.py --sets palaces,movement,world --frames 800
python tools/busy_rooms.py --states busy/p2-crowded-floor,palaces/p5-before-boss

Needs a test pack for the current build (python tools/create_test_pack.py --set <name>);
an older pack can be used with --pack <sha12> (RAM layout permitting). Writes
build/busy-rooms.txt; RESULT PASS when no side-view frame starts with a shifted
status bar.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import shutil
import time
import perf_baseline
from pathlib import Path
from emulator_test import run

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ['busy/p2-crowded-floor', 'palaces/p5-before-boss', 'world/old-kasuto',
           'world/new-kasuto', 'world/rauru', 'palaces/p1-before-boss']

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--sets', help='comma-separated checkpoint sets (all their states)')
    parser.add_argument('--states', help='comma-separated set/state ids')
    parser.add_argument('--frames', type=int, default=500)
    parser.add_argument('--pack', help='test-pack folder name (default: current build hash)')
    parser.add_argument('--rom', type=Path, default=ROOT/'build/barba.nes')
    parser.add_argument('--perf', action='store_true', help='compare steady NMI baseline')
    parser.add_argument('--worst-case', action='store_true', help='room-local RAM load injector')
    parser.add_argument('--baseline', type=Path, default=ROOT/'tools/perf_baseline.json')
    parser.add_argument('--update-baseline', action='store_true')
    parser.add_argument('--why', default='')
    parser.add_argument('--tag', default='busy-perf')
    parser.add_argument('--repeat', type=int, default=1, help='verify deterministic metrics across runs')
    args = parser.parse_args()
    if args.frames < 150 or args.repeat < 1:
        parser.error('need --frames >=150 and --repeat >=1')
    if args.update_baseline and not args.why.strip():
        parser.error('--update-baseline requires --why')
    if args.worst_case and not (args.perf or args.update_baseline):
        parser.error('--worst-case requires --perf')
    if args.update_baseline and os.environ.get('PERF_WATCH', '1') == '0':
        parser.error('cannot record baseline with PERF_WATCH=0')
    pack = ROOT/'build/test-pack'/(args.pack or hashlib.sha256(args.rom.read_bytes()).hexdigest()[:12])
    if args.states:
        states = args.states.split(',')
    elif args.sets:
        states = [f'{s}/{p.stem}' for s in args.sets.split(',') for p in sorted((pack/s).glob('*.mss'))]
    else:
        states = DEFAULT
    if not states:
        parser.error('no checkpoints selected; generate the requested sets first')
    missing = [s for s in states if not (pack/(s+'.mss')).exists()]
    if missing:
        raise SystemExit(f'Missing checkpoints in {pack}: {missing}. Run tools/create_test_pack.py for those sets.')
    prefix = (f'BUSY_PACK = {json.dumps(pack.as_posix())}\nBUSY_FRAMES = {args.frames}\n'
              f'BUSY_STATES = {{{",".join(json.dumps(s) for s in states)}}}\n')
    scenario = ROOT/'build/busy_rooms_gen.lua'
    if args.perf or args.update_baseline:
        prefix += 'BUSY_PERF=true\n'
    if args.worst_case:
        if any(s.split('/')[0] not in ('busy', 'movement') for s in states):
            parser.error('injector supports busy/movement sets only')
        prefix += "dofile(TEST_DIR..'/busy_inject.lua')\n"
    scenario.write_text(prefix + (ROOT/'tests/busy_rooms.lua').read_text())
    recipes = json.loads((ROOT/'tools/checkpoint_sets.json').read_text())['sets']
    slots = {f'{s}/{scene["id"]}': i for s, scenes in recipes.items()
             for i, scene in enumerate(scenes, 1)}
    for group in {s.split('/')[0] for s in states}:
        manifest = pack/group/'manifest.json'
        if manifest.exists():
            for scene in json.loads(manifest.read_text()).get('states', []):
                slots[f'{group}/{scene["id"]}'] = scene['slot']
    failures, previous = [], None
    mode = 'worst' if args.worst_case else 'normal'
    output = ROOT/'build'
    start = time.perf_counter()
    current = {}
    for attempt in range(args.repeat):
        for name in ('busy-perf.csv', 'busy-rooms.txt'):
            (output/name).unlink(missing_ok=True)
        code = run(scenario, args.rom, timeout=60 + len(states)*args.frames//25)
        report = (output/'busy-rooms.txt').read_text() if (output/'busy-rooms.txt').exists() else ''
        if code or 'RESULT PASS' not in report:
            failures.append(f'emulator/HUD probe failed: exit {code}')
        print(report)
        watch = output/'busy_rooms_gen-perfwatch.txt'
        if os.environ.get('PERF_WATCH', '1') != '0':
            if not watch.exists() or 'RESULT PASS' not in watch.read_text():
                failures.append('starvation watcher failed or missing')
        if not (output/'busy-perf.csv').exists():
            failures.append('missing fresh cycle samples');break
        current = perf_baseline.summarize(output/'busy-perf.csv', mode, slots)
        for state in states:
            if not any(k.startswith(state+'@') for k in current):
                failures.append(f'{state}: no steady side-view samples')
        if previous is not None and current != previous:
            failures.append('non-deterministic metrics; inspect repeated JSONs before choosing thresholds')
        previous = current
        (output/f'{args.tag}-{attempt+1}.json').write_text(json.dumps(current, indent=2)+'\n')
        if watch.exists():
            shutil.copy2(watch, output/f'{args.tag}-{attempt+1}-perfwatch.txt')
    if (args.perf or args.update_baseline) and os.environ.get('PERF_WATCH', '1') != '0':
        recordable = current and all(any(k.startswith(s+'@') for k in current) for s in states)
        recordable = recordable and not any('non-deterministic' in f for f in failures)
        error = output/'busy_rooms_gen-error.txt'
        recordable = recordable and error.exists() and not error.read_text().strip()
        if args.update_baseline and recordable:
            perf_baseline.update(args.baseline, current, args.why, args.frames,
                                 hashlib.sha256(args.rom.read_bytes()).hexdigest())
            if failures:
                data = json.loads(args.baseline.read_text())
                data.setdefault('unresolved_findings', {})[mode] = list(dict.fromkeys(failures))
                args.baseline.write_text(json.dumps(data, indent=2, sort_keys=True)+'\n')
        elif not args.update_baseline:
            base = json.loads(args.baseline.read_text()) if args.baseline.exists() else {}
            failures += perf_baseline.compare(current, base, states, args.frames)
    lines = ['INFO '+key+' '+json.dumps(row, sort_keys=True) for key, row in current.items()]
    lines += [f'INFO wall_seconds={time.perf_counter()-start:.3f} repeats={args.repeat} mode={mode}']
    lines += ['FAIL '+failure for failure in failures]
    lines += ['RESULT '+('FAIL' if failures else 'PASS')]
    (output/f'{args.tag}.txt').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))
    return 1 if failures else 0

if __name__ == '__main__':
    raise SystemExit(main())
