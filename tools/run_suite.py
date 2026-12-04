"""Run every top-level Mesen scenario in tests/, one at a time, and grade the reports.

Usage:
  python tools/run_suite.py                         # combined build/barba.nes
  python tools/run_suite.py --rom build/z2-mmc3/barba.nes --label mmc3 --skip-packs
  python tools/run_suite.py --only boot,combat      # a subset

A scenario passes when Mesen exits 0, its -error.txt is empty, and every report it
wrote this run (build/*.txt newer than its start) has a RESULT line and no FAIL line.
Scenarios that read build/test-pack/<digest>/ need the packs for that ROM; pass
--skip-packs for a ROM without packs (for example the standalone MMC3 build).
Each report is copied to build/suite-<label>/ so a second pass doesn't overwrite it.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import emulator_test  # noqa: E402
from watchers import WATCHERS  # noqa: E402

HELPERS = ({'newgame', 'checkpoint_features', 'boss_fight', 'pack_tour', 'frame_diff', 'coverage',
            'busy_inject', 'perf_stress'} | {Path(w.lua).stem for w in WATCHERS})
NOT_REPORTS = ('-error.txt', '-mesen.log')


def uses_pack(path: Path) -> bool:
    return 'test-pack' in path.read_text(encoding='utf-8', errors='replace')


def report_files(since: float) -> list[Path]:
    out = []
    for p in list((ROOT / 'build').glob('*.txt')) + list((ROOT / 'build/coverage').glob('*-coverage.txt')):
        if p.name.endswith(NOT_REPORTS):
            continue
        if p.stat().st_mtime >= since:
            out.append(p)
    return out


def grade(name: str, code: int, since: float) -> tuple[str, str]:
    err = ROOT / 'build' / f'{name}-error.txt'
    if err.exists() and err.read_text(errors='replace').strip():
        return 'FAIL', 'error: ' + err.read_text(errors='replace').strip().splitlines()[0][:160]
    reports = report_files(since)
    if not reports:
        return 'FAIL', f'no report written (Mesen exit {code}; Lua syntax error?)'
    fails, has_result = [], False
    manifest = ROOT / 'build' / f'{name}-watchers.json'
    if manifest.exists() and manifest.stat().st_mtime >= since:
        suffixes = json.loads(manifest.read_text())
        registered = {w.suffix for w in WATCHERS}
        for suffix in suffixes:
            path = ROOT / 'build' / f'{name}-{suffix}.txt'
            if suffix not in registered or path not in reports:
                fails.append(f'missing fresh watcher report: {path.name}')
            elif sum(line.startswith('RESULT ') for line in path.read_text().splitlines()) != 1:
                fails.append(f'{path.name}: expected exactly one RESULT line')
    for r in reports:
        for line in r.read_text(errors='replace').splitlines():
            if line.startswith('FAIL') or ' FAIL' in line[:12]:
                fails.append(f'{r.name}: {line[:160]}')
            if 'RESULT' in line:
                has_result = True
                if 'FAIL' in line:
                    fails.append(f'{r.name}: {line[:160]}')
    if fails:
        return 'FAIL', '; '.join(dict.fromkeys(fails))[:600]
    if code != 0:
        return 'FAIL', f'Mesen exit {code}'
    if not has_result:
        return 'WARN', 'no RESULT line in ' + ', '.join(r.name for r in reports)
    return 'PASS', ', '.join(r.name for r in reports)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--rom', type=Path, default=ROOT / 'build/barba.nes')
    ap.add_argument('--label', default='176')
    ap.add_argument('--skip-packs', action='store_true')
    ap.add_argument('--only', default='')
    ap.add_argument('--timeout', type=int, default=None,
                    help='explicit per-scenario seconds (for instrumented/contended runs)')
    ap.add_argument('--framediff-base', type=Path, help='optional informational post-suite comparison')
    ap.add_argument('--framediff-sets', default='all', help='checkpoint sets for optional frame diff')
    args = ap.parse_args()

    scenarios = sorted(p for p in (ROOT / 'tests').glob('*.lua') if p.stem not in HELPERS)
    if args.only:
        wanted = {s.strip() for s in args.only.split(',') if s.strip()}
        scenarios = [p for p in scenarios if p.stem in wanted]
    keep = ROOT / 'build' / f'suite-{args.label}'
    keep.mkdir(parents=True, exist_ok=True)
    results = []
    t0 = time.time()
    for i, path in enumerate(scenarios, 1):
        if args.skip_packs and (uses_pack(path) or path.stem == 'busy_rooms'):
            results.append({'name': path.stem, 'status': 'SKIP', 'detail': 'needs test pack'})
            print(f'[{i}/{len(scenarios)}] {path.stem}: SKIP (needs test pack)', flush=True)
            continue
        since = time.time()  # no grace window: it would pick up the previous scenario's report
        start = time.time()
        try:
            if path.stem == 'busy_rooms':
                code = subprocess.run([sys.executable, str(ROOT/'tools/busy_rooms.py'),
                                       '--sets', 'busy,movement', '--perf', '--rom', str(args.rom)], cwd=ROOT).returncode
            else:
                code = emulator_test.run(path, args.rom, timeout=args.timeout)
                limit = args.timeout or emulator_test.SCENARIO_TIMEOUTS.get(path.stem, 30)
                if code != 0 and time.time() - start >= limit:
                    print(f'{path.stem}: retrying once after timeout (shared CPU)', flush=True)
                    code = emulator_test.run(path, args.rom, timeout=args.timeout)
        except Exception as exc:  # timeout or launcher failure
            code = -1
            (ROOT / 'build' / f'{path.stem}-error.txt').write_text(f'runner: {exc!r}')
        status, detail = grade(path.stem, code, since)
        for r in report_files(since):
            shutil.copy2(r, keep / r.name)
        secs = round(time.time() - start, 1)
        results.append({'name': path.stem, 'status': status, 'detail': detail, 'seconds': secs})
        print(f'[{i}/{len(scenarios)}] {path.stem}: {status} ({secs}s) {detail if status != "PASS" else ""}', flush=True)
    summary = {
        'rom': str(args.rom), 'label': args.label, 'minutes': round((time.time() - t0) / 60, 1),
        'counts': {s: sum(r['status'] == s for r in results) for s in ('PASS', 'FAIL', 'WARN', 'SKIP')},
        'results': results,
    }
    (keep / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary['counts']), flush=True)
    if args.framediff_base:
        code = subprocess.call([sys.executable, str(ROOT/'tools/frame_diff.py'),
                                '--base', str(args.framediff_base), '--head', str(args.rom),
                                '--sets', args.framediff_sets])
        if code:
            print(f'WARN informational frame diff unavailable (exit {code}); suite grade unchanged', flush=True)
    return 1 if summary['counts']['FAIL'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
