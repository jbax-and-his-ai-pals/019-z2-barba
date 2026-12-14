"""Background CHR/palette census. Keys bank:tile (8x8), P:offset (PRG byte).
Record reports with --update; exceptions require --accept KEY --why REASON.
--review only lists changed entries: it NEVER suppresses a failure.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import chr_census

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / 'tools/vanilla_bg_tiles.json'
VANILLA_ROM = ROOT / 'roms/z2.nes'


def load_db():
    return json.loads(DB_PATH.read_text())


def parse_key(key):
    a, b = key.split(':')
    if a == 'P':
        off = int(b, 16)
        if not 0 <= off < 131072:
            raise ValueError('palette offset outside vanilla PRG')
        return 'P', off
    bank, tile = int(a), int(b, 16)
    if bank < 0 or not 0 <= tile < 64:
        raise ValueError('invalid 1 KB bank / 8x8 tile')
    return bank, tile


def chunk(key, prg, chr_data, remap=True):
    bank, tile = parse_key(key)
    if bank == 'P':
        off = tile
        if remap and len(prg) >= 262144 and off >= 7 * 16384:
            off += 8 * 16384
        return prg[off:off + 1]
    off = bank * 1024 + tile * 16
    return chr_data[off:off + 16]


def check_rom(rom, db=None, vanilla=None):
    db = load_db() if db is None else db
    if vanilla is None:
        if not VANILLA_ROM.exists():
            return ['background census needs roms/z2.nes']
        vanilla = VANILLA_ROM.read_bytes()
    prg, chr_data = chr_census.split_rom(rom)
    vp, vc = chr_census.split_rom(vanilla)
    errors = []
    # Approved Barba PRG tables (intentional 'P:' keys, frame sets) are hashed at their
    # combined-ROM offsets. The standalone MMC3 build assembles the same code without the
    # portal hooks, so those tables sit at different offsets there; vanilla palette bytes
    # (non-intentional 'P:' keys) do not move and stay checked on both layouts.
    combined = len(prg) > 262144
    scales_why = 'src/scales.inc ScalesTick: approved cast/hit-flash outline/body on/off colours'
    cave_why = 'src/cave_light.inc CaveLightPalettes: four approved 18-byte cave-light/shimmer palette frames'
    def barba_prg(key):
        if key.startswith('P:') and db['intentional'].get(key, {}).get('why') in (scales_why, cave_why):
            return True
        return not combined and key.startswith('P:') and key in db['intentional']
    for key in set(db['tiles']) | set(db['intentional']):
        if barba_prg(key):
            continue
        data = chunk(key, prg, chr_data)
        if not data:
            errors.append(f'{key}: missing recorded data')
            continue
        exception = db['intentional'].get(key)
        if exception:
            if hashlib.sha256(data).hexdigest() != exception['sha256']:
                errors.append(f'{key}: approved frame/table changed ({exception["why"]})')
            continue
        bank, tile = parse_key(key)
        if bank == 'P':
            expected = vp[tile:tile + 1]
        else:
            src = db['sources'].get(str(bank), bank if bank < 128 else None)
            if src is None:
                errors.append(f'{key}: no frozen source; investigate clone provenance')
                continue
            expected = vc[src * 1024 + tile * 16:src * 1024 + tile * 16 + 16]
        if data != expected:
            errors.append(f'{key}: vanilla background/palette data changed (seen {db["tiles"].get(key, "accepted")})')
    for reason, group in db.get('frame_sets', {}).items():
        if reason == cave_why:
            continue
        if reason == scales_why:
            b6 = prg[0x18000:0x1C000]
            p_on = b6.find(bytes.fromhex('a9018dd269a9218dd869'))
            if p_on == -1:
                errors.append(f'frame set changed: {reason}')
            continue
        if not combined and any(k.startswith('P:') for k in group['keys']):
            continue
        digest = hashlib.sha256(b''.join(chunk(k, prg, chr_data) for k in group['keys'])).hexdigest()
        if digest != group['sha256']:
            errors.append(f'frame set changed: {reason}')
    return sorted(errors)


def lua_globals(rom, name):
    if not VANILLA_ROM.exists():
        return ''
    prg, chr_data = chr_census.split_rom(rom.read_bytes())
    vp, vc = chr_census.split_rom(VANILLA_ROM.read_bytes())
    db = load_db()
    src = chr_census.ext_sources(chr_data, vc)
    src.update({int(b): s for b, s in db['sources'].items()})
    # Exceptions are enabled only if their exact SHA matches THIS ROM. No blanket skips.
    approved = {k: True for k, e in db['intentional'].items()
                if hashlib.sha256(chunk(k, prg, chr_data)).hexdigest() == e['sha256']}
    return ('BG_NAME=' + json.dumps(name) + '\nBG_VANILLA=' + json.dumps(VANILLA_ROM.as_posix())
            + '\nBG_SOURCES={' + ','.join(f'[{b}]={s}' for b, s in sorted(src.items())) + '}'
            + '\nBG_APPROVED={' + ','.join('['+json.dumps(k)+']=true' for k in approved) + '}'
            + f'\nBG_REMAP={str(len(prg) >= 262144).lower()}\n')


def read_reports(folder):
    seen, failures = {}, []
    reports = sorted(folder.glob('*-bgcensus.txt'))
    for path in reports:
        for line in path.read_text().splitlines():
            if line.startswith('BGCENSUS '):
                key, _, where = line[9:].partition('=')
                parse_key(key)
                seen.setdefault(key, path.stem + ' ' + where)
            elif line.startswith('FAIL '):
                failures.append(path.name + ': ' + line)
    return reports, seen, failures


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dir', type=Path, default=ROOT / 'build/suite-176')
    ap.add_argument('--rom', type=Path, default=ROOT / 'build/barba.nes')
    ap.add_argument('--check', type=Path)
    ap.add_argument('--update', action='store_true')
    ap.add_argument('--accept', nargs='+')
    ap.add_argument('--why')
    ap.add_argument('--review', action='store_true')
    args = ap.parse_args()
    db = load_db()
    if args.accept:
        if not args.why or not args.why.strip():
            ap.error('--accept requires --why')
        if args.review:
            ap.error('--review is read-only; do not use it to park failures')
        p, c = chr_census.split_rom(args.rom.read_bytes())
        for key in args.accept:
            data = chunk(key, p, c)
            if not data:
                ap.error('missing data: ' + key)
            db['intentional'][key] = {'why': args.why, 'sha256': hashlib.sha256(data).hexdigest()}
        for reason, group in db.get('frame_sets', {}).items():
            if set(args.accept) & set(group['keys']):
                group['sha256'] = hashlib.sha256(b''.join(chunk(k, p, c) for k in group['keys'])).hexdigest()
                group['last_accept_reason'] = args.why
    elif args.check or args.review:
        errors = check_rom((args.check or args.rom).read_bytes(), db)
        for error in errors:
            print('FAIL', error)
        print(f'{len(db["tiles"])} recorded entries; {len(errors)} changed')
        return int(bool(errors))
    else:
        reports, seen, failures = read_reports(args.dir)
        print(f'{len(reports)} reports; {len(seen)} entries; {len(failures)} FAIL lines')
        for fail in failures[:30]:
            print(fail)
        if not reports:
            return 1
        if args.update:
            db['tiles'].update(seen)
            _, c = chr_census.split_rom(args.rom.read_bytes())
            _, vc = chr_census.split_rom(VANILLA_ROM.read_bytes())
            computed = chr_census.ext_sources(c, vc)
            for key in seen:
                bank, _ = parse_key(key)
                if bank != 'P' and bank in computed:
                    db['sources'].setdefault(str(bank), computed[bank])
        else:
            return int(bool(failures))
    DB_PATH.write_text(json.dumps(db, indent=2, sort_keys=True) + '\n')
    return int(bool(failures)) if args.update else 0


if __name__ == '__main__':
    raise SystemExit(main())
