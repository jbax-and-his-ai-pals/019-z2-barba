"""Informational, deterministic build-to-build checkpoint screenshots (stdlib only)."""
from __future__ import annotations
import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import time
import zlib

ROOT = Path(__file__).resolve().parents[1]
CAPTURES = (30, 60, 120, 180, 240, 300, 360, 420)
PROTOCOL = 'frame-diff-v1-420-fixed-input'


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def png(path: Path, pixels: bytes, width=256, height=240):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    rows = b''.join(b'\x00' + pixels[y*width*3:(y+1)*width*3] for y in range(height))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


def pixel_diff(base: bytes, head: bytes, boxes=()):
    if len(base) != 256*240*3 or len(head) != len(base):
        raise ValueError('Incomplete RGB capture')
    if base == head:
        return 0, b''
    changed = 0
    out = bytearray(len(base))
    for p in range(256*240):
        x, y = p % 256, p // 256
        i = p*3
        masked = any(x0 <= x < x1 and y0 <= y < y1 for x0, y0, x1, y1 in boxes)
        different = not masked and base[i:i+3] != head[i:i+3]
        if different:
            changed += 1
            out[i:i+3] = b'\xff\x00\xff'
        else:
            g = sum(head[i:i+3]) // 6
            out[i:i+3] = bytes((g, g, g))
    return changed, bytes(out)


def player_box(state):
    # Trace fields: world, region, room, x, page, y, ow_y, ow_x, screen_x.
    x, y = state[8], state[5]
    return x-16, y-16, x+32, y+56


def read_trace(path: Path, count: int):
    lines = path.read_text().splitlines()
    if not lines or lines[-1] != 'RESULT PASS':
        raise ValueError(f'Incomplete trace: {path}')
    trace = {}
    for line in lines[:-1]:
        row = tuple(map(int, line.split()))
        key = row[:2]
        if len(row) != 11 or key in trace:
            raise ValueError(f'Malformed/duplicate trace: {path}')
        trace[key] = row[2:]
    expected = {(i, f) for i in range(1, count+1) for f in range(1, 421)}
    if trace.keys() != expected:
        raise ValueError(f'Missing or extra trace frames: {path}')
    return trace


def capture(rom: Path, states, folder: Path):
    import emulator_test
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    scenario = ROOT / 'build' / 'frame_diff_capture.lua'
    prefix = ('FRAME_DIR=' + json.dumps(folder.as_posix()) + '\nFRAME_STATES={'
              + ','.join(json.dumps(p.as_posix()) for p in states) + '}\nFRAME_CAPTURES={'
              + ','.join(f'[{f}]=true' for f in CAPTURES) + '}\n')
    scenario.write_text(prefix + (ROOT/'tests/frame_diff.lua').read_text())
    # Retry once for contention; never run two Mesen processes concurrently.
    for attempt in range(2):
        try:
            code = emulator_test.run(scenario, rom, timeout=60 + len(states)*12)
            if code == 0:
                return read_trace(folder/'trace.tsv', len(states))
        except (ValueError, OSError, TimeoutError, subprocess.TimeoutExpired) as error:
            if attempt:
                raise
            print(f'Retrying capture: {error}', flush=True)
    raise ValueError(f'Capture failed for {rom}; see build/frame_diff_capture-error.txt')


def pack_states(rom, sets):
    import create_test_pack
    result = {}
    for name in sets:
        manifest = create_test_pack.create(set_name=name, rom_path=rom)
        folder = Path(manifest['folder'])
        for state in manifest['states']:
            result[name+'/'+state['id']] = folder/state['file']
    return result


def compare(base_trace, head_trace, ids, out, mask_player, accepted):
    records, compared, changed, desynced, reviewed = [], 0, 0, 0, 0
    for i, checkpoint in enumerate(ids, 1):
        desync = next((f for f in range(1, 421)
                       if base_trace[i, f] != head_trace[i, f]), None)
        record = {'checkpoint': checkpoint, 'desync': desync, 'first_different_frame': None, 'frames': []}
        if desync is not None:
            desynced += 1
            record['desync_signature'] = sha(json.dumps([checkpoint, desync, base_trace[i, desync],
                                                         head_trace[i, desync]]).encode())
            record['desync_accepted'] = record['desync_signature'] in accepted
        for f in CAPTURES:
            if desync is not None and f >= desync:
                break
            stem = f'{i}-{f}'
            a = (out/'base'/f'{stem}.rgb').read_bytes()
            b = (out/'head'/f'{stem}.rgb').read_bytes()
            boxes = (player_box(base_trace[i, f]), player_box(head_trace[i, f])) if mask_player else ()
            count, highlight = pixel_diff(a, b, boxes)
            compared += 1
            if count:
                changed += 1
                record['first_different_frame'] = record['first_different_frame'] or f
                signature = sha(json.dumps([checkpoint, f, sha(a), sha(b)]).encode())
                is_accepted = signature in accepted
                reviewed += int(is_accepted)
                png(out/f'{stem}-diff.png', highlight)
                record['frames'].append({'frame': f, 'pixels': count, 'signature': signature,
                                         'accepted': is_accepted, 'stem': stem})
        records.append(record)
    return {'checkpoints': len(ids), 'frames_compared': compared, 'changed': changed,
            'desynced': desynced, 'reviewed': reviewed, 'unreviewed': changed-reviewed,
            'unreviewed_desyncs': sum(r['desync'] is not None and not r.get('desync_accepted') for r in records),
            'records': records}


def render(summary, out):
    parts = ['<!doctype html><meta charset="utf-8"><title>Build frame diff</title>',
             '<style>body{background:#161616;color:#eee;font:16px sans-serif}img{image-rendering:pixelated;width:256px}figure{margin:8px}</style>',
             '<h1>Build-to-build frame diff</h1><p>Informational: review only; never a suite failure.</p>',
             '<p>'+html.escape(json.dumps({k:v for k,v in summary.items() if k in
                   ('checkpoints','frames_compared','changed','desynced','reviewed','unreviewed')}))+'</p>']
    for record in summary['records']:
        frames = [f for f in record['frames'] if not f['accepted']]
        desync = record['desync'] is not None and not record.get('desync_accepted')
        if not frames and not desync:
            continue
        parts.append('<h2>'+html.escape(record['checkpoint'])+'</h2>')
        if desync:
            parts.append(f'<p>desync at frame {record["desync"]}; first differing captured frame: {record["first_different_frame"]}</p>')
        for frame in frames:
            stem = frame['stem']
            parts.append(f'<figure><figcaption>Frame {frame["frame"]}: {frame["pixels"]} pixels — base | head | highlight</figcaption>'
                         f'<img src="base/{stem}.png"><img src="head/{stem}.png"><img src="{stem}-diff.png"></figure>')
    (out/'index.html').write_text('\n'.join(parts), encoding='utf-8')


def accept(path, why='Explicit review with --accept'):
    if not why.strip():
        raise ValueError('Acceptance needs a nonempty review reason')
    summary = json.loads(path.read_text())
    target = path.parent/'accepted.json'
    data = json.loads(target.read_text()) if target.exists() else {}
    signatures = {f['signature'] for r in summary['records'] for f in r['frames']}
    signatures.update(r['desync_signature'] for r in summary['records'] if r['desync'] is not None)
    previous = data.get(summary['pair_key'], {}).get('signatures', [])
    data[summary['pair_key']] = {'why': why, 'signatures': sorted(set(previous) | signatures)}
    target.write_text(json.dumps(data, indent=2)+'\n')
    print(f'Recorded {len(signatures)} reviewed changes in {target}')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--base', type=Path)
    ap.add_argument('--head', type=Path, default=ROOT/'build/barba.nes')
    ap.add_argument('--sets', nargs='+', default=['all'], help='space- or comma-separated sets; default all')
    ap.add_argument('--out', type=Path, default=ROOT/'build/framediff')
    ap.add_argument('--mask-player', action='store_true')
    ap.add_argument('--accept', type=Path, help='explicitly record reviewed summary changes')
    ap.add_argument('--why', default='Explicit review with --accept', help='written acceptance reason')
    args = ap.parse_args()
    if args.accept:
        accept(args.accept, args.why)
        return 0
    if os.environ.get('FRAMEDIFF', '1') == '0':
        print('INFO FRAMEDIFF=0: skipped')
        return 0
    if not args.base:
        ap.error('--base is required unless --accept is used')
    import create_test_pack
    sets = [s for group in args.sets for s in group.split(',')]
    if sets == ['all']:
        sets = create_test_pack.SETS
    if not sets or len(set(sets)) != len(sets) or any(s not in create_test_pack.SETS for s in sets):
        ap.error('unknown, duplicate or empty checkpoint sets')
    out = args.out.resolve()
    if out == ROOT/'build' or not out.is_relative_to(ROOT/'build'):
        ap.error('--out must be a subdirectory of this worktree build/')
    start = time.perf_counter()
    base, head = args.base.resolve(), args.head.resolve()
    pair = {'base_sha256': sha(base.read_bytes()), 'head_sha256': sha(head.read_bytes()),
            'protocol': PROTOCOL, 'mask_player': args.mask_player,
            'recipes': {s:create_test_pack.recipe_hash(s) for s in sets},
            'capture_sha256': sha((ROOT/'tests/frame_diff.lua').read_bytes()),
            'tool_sha256': sha(Path(__file__).read_bytes())}
    key = sha(json.dumps(pair, sort_keys=True).encode())
    accepted_path = out/'accepted.json'
    accepted = (json.loads(accepted_path.read_text()).get(key, {}).get('signatures', [])
                if accepted_path.exists() else [])
    out.mkdir(parents=True, exist_ok=True)
    for name in ('summary.json', 'index.html', 'report.txt'):
        (out/name).unlink(missing_ok=True)
    a, b = pack_states(base, sets), pack_states(head, sets)
    if a.keys() != b.keys() or not a:
        raise ValueError('Checkpoint inventories differ or are empty')
    ids = list(a)
    print(f'INFO capturing {len(ids)} checkpoints twice', flush=True)
    ta = capture(base, [a[k] for k in ids], out/'base')
    tb = capture(head, [b[k] for k in ids], out/'head')
    summary = compare(ta, tb, ids, out, args.mask_player, accepted)
    summary.update(pair, pair_key=key, seconds=round(time.perf_counter()-start, 3))
    (out/'summary.json').write_text(json.dumps(summary, indent=2)+'\n')
    render(summary, out)
    lines = [f'INFO checkpoints={summary["checkpoints"]} frames={summary["frames_compared"]}']
    for record in summary['records']:
        for frame in record['frames']:
            verdict = 'INFO reviewed' if frame['accepted'] else 'FAIL pixel'
            lines.append(f'{verdict} checkpoint={record["checkpoint"]} frame={frame["frame"]} pixels={frame["pixels"]} png={frame["stem"]}-diff.png')
        if record['desync'] is not None:
            lines.append(f'INFO checkpoint={record["checkpoint"]} desync at frame {record["desync"]}')
    lines.append('RESULT REVIEW informational' if summary['unreviewed'] or summary['unreviewed_desyncs'] else 'RESULT PASS')
    (out/'report.txt').write_text('\n'.join(lines)+'\n')
    print('INFO '+json.dumps({k:v for k,v in summary.items() if k != 'records'}))
    print('RESULT PASS informational frame diff; review '+str(out/'index.html'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
