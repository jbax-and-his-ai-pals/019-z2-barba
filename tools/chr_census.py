"""Vanilla sprite-tile census: CHR pairs the original game code draws must stay original.

tests/chr_census.lua runs beside every Z2 scenario (tools/emulator_test.py). It marks each
sprite whose tile byte was written by unchanged Zelda II code and lists every 8x16 CHR pair
those sprites fetched (CENSUS lines in build/<scenario>-chrcensus.txt). This tool merges the
lists into tools/vanilla_sprite_tiles.json, and tools/build.py refuses any build that changes
one of the recorded pairs (unless it is listed under "intentional" with a reason).

  python tools/chr_census.py                   # summarize build/suite-176 reports
  python tools/chr_census.py --dir build       # loose reports from single runs
  python tools/chr_census.py --update          # add newly seen pairs to the census file
  python tools/chr_census.py --check build/barba.nes   # build-time check on an existing ROM

Keys are '<1 KB CHR bank>:<first tile in that bank, hex>'. Banks below 128 are the original
CHR; higher banks are Barba clones, compared with the vanilla bank they best match.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / 'tools/vanilla_sprite_tiles.json'
VANILLA_ROM = ROOT / 'roms/z2.nes'
VANILLA_CHR_BANKS = 128  # 128 KB of original CHR in 1 KB banks
FIXED_BANK = 7


def split_rom(rom: bytes) -> tuple[bytes, bytes]:
    """PRG and CHR of an iNES / NES 2.0 image."""
    prg_16k = rom[4] | ((rom[9] & 0x0F) << 8 if (rom[7] & 0x0C) == 0x08 else 0)
    chr_8k = rom[5] | ((rom[9] & 0xF0) << 4 if (rom[7] & 0x0C) == 0x08 else 0)
    prg_end = 16 + prg_16k * 16384
    return rom[16:prg_end], rom[prg_end:prg_end + chr_8k * 8192]


def vanilla_chr() -> bytes | None:
    if not VANILLA_ROM.exists():
        return None
    return split_rom(VANILLA_ROM.read_bytes())[1]


def ext_sources(chr_data: bytes, vchr: bytes) -> dict[int, int]:
    """Barba clone bank -> the original 1 KB bank sharing the most tiles at the same positions."""
    where: dict[tuple[int, bytes], list[int]] = defaultdict(list)
    for bank in range(VANILLA_CHR_BANKS):
        for t in range(64):
            tile = vchr[bank * 1024 + t * 16:bank * 1024 + t * 16 + 16]
            if len(set(tile)) > 1:
                where[(t, tile)].append(bank)
    out = {}
    # Barba's own banks, plus original banks that are blank filler in the original ROM
    # (the DECOY R4 variants live in 1 KB banks 104-117, unused by the original game).
    blank = [bank for bank in range(VANILLA_CHR_BANKS)
             if len(set(vchr[bank * 1024:bank * 1024 + 1024])) == 1]
    for bank in blank + list(range(VANILLA_CHR_BANKS, len(chr_data) // 1024)):
        votes: dict[int, int] = defaultdict(int)
        for t in range(64):
            tile = chr_data[bank * 1024 + t * 16:bank * 1024 + t * 16 + 16]
            for src in where.get((t, tile), ()):
                votes[src] += 1
        if votes:
            src, n = max(votes.items(), key=lambda kv: (kv[1], -kv[0]))
            if n >= 16:
                out[bank] = src
    return out


def sources(chr_data: bytes, vchr: bytes, db: dict) -> dict[int, int]:
    """Source bank per Barba/blank bank: frozen in the census file when recorded (so later
    edits cannot shift a clone's best match), computed for banks it does not list yet.
    -1 marks a composite bank (no single source; pairs match the same position anywhere)."""
    out = ext_sources(chr_data, vchr)
    for bank, src in db.get('sources', {}).items():
        out[int(bank)] = src
    return {b: s for b, s in out.items() if s >= 0}


def freeze_sources(db: dict, rom_path: Path) -> None:
    vchr = vanilla_chr()
    _, chr_data = split_rom(rom_path.read_bytes())
    computed = ext_sources(chr_data, vchr)
    frozen = db.setdefault('sources', {})
    for key in db['tiles']:
        bank = _key_sort(key)[0]
        if str(bank) in frozen:
            continue
        if bank in computed:
            frozen[str(bank)] = computed[bank]
        elif bank >= VANILLA_CHR_BANKS:
            frozen[str(bank)] = -1
    db['sources'] = dict(sorted(frozen.items(), key=lambda kv: int(kv[0])))


def load_db() -> dict:
    if DB_PATH.exists():
        return json.loads(DB_PATH.read_text())
    return {'tiles': {}, 'intentional': {}, 'review': {}}


def save_db(db: dict) -> None:
    db['tiles'] = dict(sorted(db['tiles'].items(), key=lambda kv: _key_sort(kv[0])))
    for section in ('intentional', 'review'):
        db[section] = dict(sorted(db.get(section, {}).items(), key=lambda kv: _key_sort(kv[0])))
    DB_PATH.write_text(json.dumps(db, indent=1) + '\n')


def _key_sort(key: str) -> tuple[int, int]:
    bank, tile = key.split(':')
    return int(bank), int(tile, 16)


def _remap(prg_len: int) -> tuple[int, int] | None:
    """The fixed bank ($C000-$FFFF) runs from PRG $3C000 in both the combined Mapper 176 ROM
    and the standalone MMC3 ROM; compare it with original bank 7."""
    if prg_len >= 256 * 1024:
        return 15 * 16384, FIXED_BANK * 16384
    return None


def lua_globals(rom_path: Path, scenario: str) -> str:
    """Lua prelude for tests/chr_census.lua, or '' when the original ROM is absent."""
    vchr = vanilla_chr()
    if vchr is None:
        return ''
    prg, chr_data = split_rom(rom_path.read_bytes())
    db = load_db()
    src = sources(chr_data, vchr, db)
    lines = [
        'CENSUS_NAME = ' + json.dumps(scenario),
        'CENSUS_VANILLA = ' + json.dumps(VANILLA_ROM.as_posix()),
        'CENSUS_EXT_SRC = {' + ','.join(f'[{b}]={s}' for b, s in sorted(src.items())) + '}',
        'CENSUS_INTENTIONAL = {' + ','.join(
            [f'["{k}"]="intentional"' for k in db['intentional']]
            + [f'["{k}"]="review"' for k in db.get('review', {})]) + '}',
    ]
    report = rom_path.resolve().parent / 'build-report.json'
    labels = json.loads(report.read_text()).get('labels', {}) if report.exists() else {}
    copy = labels.get('CopyOamShadow6')
    if copy is not None and 0x8000 <= copy < 0xC000:  # bank 6, $8000-$BFFF
        lines.append(f'CENSUS_COPY = {{addr={copy},off={6 * 16384 + copy - 0x8000}}}')
    remap = _remap(len(prg))
    if remap:
        lines.append(f'CENSUS_PRG_REMAP = {{from={remap[0]},to={remap[1]},size=16384}}')
    return '\n'.join(lines) + '\n'


def check_rom(rom: bytes, db: dict | None = None) -> list[str]:
    """Recorded vanilla-drawn pairs that differ from the original CHR (build-time guard)."""
    vchr = vanilla_chr()
    if vchr is None:
        return []
    db = db or load_db()
    _, chr_data = split_rom(rom)
    src = sources(chr_data, vchr, db)
    errors = []
    frozen = {**db['intentional'], **db.get('review', {})}
    for key, entry in frozen.items():
        bank, tile = _key_sort(key)
        off = bank * 1024 + tile * 16
        if off + 32 > len(chr_data):  # combined-ROM-only bank (Arcade/portal CHR)
            continue
        if hashlib.sha256(chr_data[off:off + 32]).hexdigest() != entry['sha256']:
            errors.append(f'{key}: accepted Barba art ({entry["why"]}) changed; '
                          f'check it, then re-accept with tools/chr_census.py --accept {key}')
    for key, where in db['tiles'].items():
        if key in frozen:
            continue
        bank, tile = _key_sort(key)
        off = bank * 1024 + tile * 16
        if off + 32 > len(chr_data):
            continue
        source = src.get(bank, bank if bank < VANILLA_CHR_BANKS else None)
        if source is None:
            pair = chr_data[off:off + 32]
            if not any(vchr[vb * 1024 + tile * 16:vb * 1024 + tile * 16 + 32] == pair
                       for vb in range(VANILLA_CHR_BANKS)):
                errors.append(f'{key} (seen {where}): composite bank, pair matches no original art')
            continue
        if chr_data[off:off + 32] != vchr[source * 1024 + tile * 16:source * 1024 + tile * 16 + 32]:
            errors.append(f'{key} (seen {where}): original game draws this pair; '
                          f'it differs from original bank {source}')
    return errors


def patch_names(rom_path: Path, bank: int, tile: int) -> list[str]:
    """Build patches (build-report.json) that wrote an original-CHR pair."""
    report = rom_path.resolve().parent / 'build-report.json'
    if bank >= VANILLA_CHR_BANKS or not report.exists():
        return []
    lo = 16 + 131072 + bank * 1024 + tile * 16
    return sorted({p['name'] for p in json.loads(report.read_text())['patches']
                   if p['offset'] < lo + 32 and p['offset'] + p['length'] > lo})


def accept(keys: list[str], rom_path: Path, why: str, section: str = 'intentional') -> int:
    _, chr_data = split_rom(rom_path.read_bytes())
    db = load_db()
    for key in keys:
        bank, tile = _key_sort(key)
        key = f'{bank}:{tile:02X}'
        patches = '; '.join(patch_names(rom_path, bank, tile))
        reason = why + (f' [patch: {patches}]' if patches else '')
        off = bank * 1024 + tile * 16
        for other in ('intentional', 'review'):
            db.setdefault(other, {}).pop(key, None)
        db[section][key] = {'why': reason, 'sha256': hashlib.sha256(chr_data[off:off + 32]).hexdigest()}
        print(f'{key}: {section} ({reason})')
    save_db(db)
    return 0


def read_reports(folder: Path) -> tuple[list[Path], dict[str, str], list[str], int]:
    reports = sorted(folder.glob('*-chrcensus.txt'))
    seen: dict[str, str] = {}
    fails: list[str] = []
    sprites = 0
    for path in reports:
        scenario = path.name[:-len('-chrcensus.txt')]
        for line in path.read_text(errors='replace').splitlines():
            if line.startswith('CENSUS '):
                key, _, where = line[7:].partition('=')
                seen.setdefault(key, f'{scenario} {where}')
            elif line.startswith('FAIL'):
                fails.append(f'{scenario}: {line}')
            elif m := re.match(r'INFO frames=\d+ vanilla_sprites=(\d+)', line):
                sprites += int(m.group(1))
    return reports, seen, fails, sprites


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dir', type=Path, default=ROOT / 'build/suite-176')
    ap.add_argument('--update', action='store_true', help='record newly seen pairs in the census file')
    ap.add_argument('--check', type=Path, help='check a built ROM against the census file')
    ap.add_argument('--accept', nargs='+', metavar='KEY',
                    help='mark pairs as intentional Barba art (freezes their current bytes)')
    ap.add_argument('--why', help='reason for --accept (required: say what the art is and why it may differ)')
    ap.add_argument('--review', action='store_true',
                    help='with --accept: park the pairs for a producer decision instead (reported, not failing)')
    ap.add_argument('--rom', type=Path, default=ROOT / 'build/barba.nes')
    args = ap.parse_args()
    if args.accept:
        if not args.why:
            ap.error('--accept needs --why')
        return accept(args.accept, args.rom, args.why, 'review' if args.review else 'intentional')
    if args.check:
        errors = check_rom(args.check.read_bytes())
        for e in errors:
            print('FAIL', e)
        print(f'{len(load_db()["tiles"])} recorded pairs, {len(errors)} changed')
        return 1 if errors else 0
    reports, seen, fails, sprites = read_reports(args.dir)
    if not reports:
        print(f'No *-chrcensus.txt in {args.dir}; run tools/run_suite.py first.')
        return 1
    db = load_db()
    new = {k: v for k, v in seen.items() if k not in db['tiles']}
    banks = defaultdict(int)
    for key in seen:
        banks[int(key.split(':')[0])] += 1
    print(f'{len(reports)} scenarios, {sprites} vanilla sprite draws, {len(seen)} CHR pairs '
          f'in {len(banks)} banks, {len(new)} not yet in the census, {len(fails)} FAIL lines')
    for line in fails[:30]:
        print('  ' + line)
    if args.update:
        db['tiles'].update(new)
        freeze_sources(db, args.rom)
        save_db(db)
        print(f'Recorded {len(new)} pairs in {DB_PATH.relative_to(ROOT)}')
    return 1 if fails else 0


if __name__ == '__main__':
    raise SystemExit(main())
