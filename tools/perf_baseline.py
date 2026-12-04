"""ROM-free busy-room distribution and regression grading (nearest-rank percentiles)."""
from __future__ import annotations
import csv
import json
import math
from pathlib import Path

FRAME_CYCLES = 29780


def percentile(values, fraction):
    if not values:
        raise ValueError('no steady side-view NMI samples')
    values = sorted(values)
    return values[max(0, math.ceil(len(values) * fraction) - 1)]


def summarize(path: Path, mode: str, slots: dict[str, int]) -> dict:
    grouped = {}
    with path.open() as f:
        for row in csv.DictReader(f):
            key = f"{row['state']}@F{slots[row['state']]}@{row['room']}@{mode}"
            grouped.setdefault(key, []).append(row)
    result = {}
    for key, rows in grouped.items():
        values = [int(r['nmi']) for r in rows if int(r['nmi']) > 0]
        peak = max(values) if values else 0
        result[key] = dict(samples=len(values), frames=len(rows),
                           p50=percentile(values, .50), p95=percentile(values, .95),
                           p99=percentile(values, .99), max=peak,
                           headroom_min=FRAME_CYCLES-peak,
                           headroom_p01=FRAME_CYCLES-percentile(values, .99),
                           lag=sum(int(r['lag']) for r in rows),
                           starvation_max=max(int(r.get('starvation', 0)) for r in rows),
                           load={k: max(int(r.get(k, 0)) for r in rows) for k in ('enemies', 'shots', 'meteor')})
    return result


def compare(current: dict, baseline: dict, expected: list[str], frames: int) -> list[str]:
    failures = []
    if baseline.get('frames') != frames:
        failures.append('protocol frames changed; deliberately update baseline with --why')
    for state in expected:
        if not any(k.startswith(state+'@') for k in current):
            failures.append(f'{state}: no steady side-view samples')
    for key, row in current.items():
        old = baseline.get('rooms', {}).get(key)
        if old is None:
            failures.append(f'{key}: missing baseline')
            continue
        if row['samples'] < max(30, old['samples'] * .9):
            failures.append(f'{key}: coverage fell {old["samples"]} -> {row["samples"]}')
        threshold = old.get('threshold', {})
        for metric in ('p99', 'max'):
            limit = max(threshold.get('cycles', 500), old[metric]*threshold.get('fraction', .05))
            if row[metric] - old[metric] > limit:
                failures.append(f'{key}: {metric} {old[metric]} -> {row[metric]} (+{row[metric]-old[metric]}, allowed {limit:.0f}) lag={row["lag"]}')
        if row['lag'] > old['lag']:
            failures.append(f'{key}: lag {old["lag"]} -> {row["lag"]}')
    return failures


def update(path: Path, current: dict, why: str, frames: int, digest: str):
    if not why.strip():
        raise ValueError('--update-baseline requires a non-empty --why')
    old = json.loads(path.read_text()) if path.exists() else {}
    if old and old.get('frames') != frames:
        raise ValueError('different sampling window: use a separate --baseline file')
    rooms = old.get('rooms', {})
    for key, row in current.items():
        rooms[key] = {**row, 'threshold': rooms.get(key, {}).get('threshold', {'cycles': 500, 'fraction': .05}),
                      'why': why, 'rom_sha256': digest}
    data = dict(old)
    data.update(schema=1, protocol='busy-autopilot-v1; 20-frame warmup; origin-room only; NMI entry-to-RTI; nearest-rank',
                frames=frames, rooms=rooms,
                known_deferred={
                    'perf_arcade_spells/p2-decoy-hat': 'Producer signed off one lag frame plus its paired late recovery; tools/perf_exceptions.json carries the bounded test allowance.',
                    'perf_barrel_chase/p2-3barrels-chase': 'Three-barrel chase lag deferred to producer design decision; existing maxLag=90 is unchanged.'})
    path.write_text(json.dumps(data, indent=2, sort_keys=True)+'\n')
