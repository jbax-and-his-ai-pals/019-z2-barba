"""Merge native Mesen CDL runs; rank unchanged vanilla drawing/AI coverage gaps.

COVERAGE=1 python tools/run_suite.py
COVERAGE=1 python tools/pack_tour.py
python tools/coverage_report.py [--runs build/coverage] [--rom build/barba.nes]
No ROM code or disassembly is copied into the report: labels/addresses only.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
from pathlib import Path
from chr_census import split_rom, _remap

ROOT = Path(__file__).resolve().parents[1]
BANK_AREAS = {0: 'Overworld/player', 1: 'West Hyrule/Death Mountain encounters',
              2: 'East Hyrule/Maze Island encounters', 3: 'Towns',
              4: 'Palaces 1-6', 5: 'Great Palace', 6: 'Title/ending', 7: 'Shared/fixed'}
# Index gives named spans, not a complete control-flow graph. Data-only spans are excluded.
ROW = re.compile(r'\| \x60\$([0-9A-Fa-f]{4})\x60 \| \x60([^\x60]+)\x60 \| (\d+)-(\d+) \|')
INS = re.compile(r'^\s*([A-Z]{3})\s*(.*?)\s*;\s*0x([0-9a-fA-F]+)\s+\$([0-9A-Fa-f]{4})\s+((?:[0-9A-F]{2}(?:\s+|$))+)')
LABEL = re.compile(r'^([A-Za-z_][\w]*):')
WORD = re.compile(r'^\.word\s+(\w+)\s*;\s*0x[0-9a-fA-F]+\s+\$[0-9A-Fa-f]{4}\s+(?:[0-9A-F]{2}\s*)+;(.*)$')


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collector_globals(rom: Path, name: str) -> str:
    prg, _ = split_rom(rom.read_bytes())
    metadata = {'schema': 1, 'rom_sha256': sha(rom), 'prg_size': len(prg),
                'vanilla_sha256': sha(ROOT / 'roms/z2.nes'), 'scenario': name}
    (ROOT / 'build/coverage' / (name + '.meta.json')).write_text(json.dumps(metadata, indent=2))
    return ('COVERAGE_NAME = ' + json.dumps(name) + '\n'
            + 'COVERAGE_PRG_SIZE = ' + str(len(prg)) + '\n')


def physical_offset(vanilla_offset: int, prg_size: int) -> int:
    remap = _remap(prg_size)
    if remap and 7 * 16384 <= vanilla_offset < 8 * 16384:
        return remap[0] + vanilla_offset - remap[1]
    return vanilla_offset


def instruction_status(offset: int, size: int, current: bytes, vanilla: bytes, cdl: bytes) -> tuple[bool, bool]:
    """Only unchanged whole instructions count. CDL marks opcode AND operand bytes."""
    positions = {offset, physical_offset(offset, len(current))}
    unchanged = [p for p in positions if 0 <= offset and offset + size <= len(vanilla)
                 and current[p:p+size] == vanilla[offset:offset+size]]
    return bool(unchanged), any(p < len(cdl) and bool(cdl[p] & 1) for p in unchanged)


def catalog(index: str, sources: dict[int, str]) -> tuple[list[dict], list[dict]]:
    routines, enemies = [], []
    bank = None
    for line in index.splitlines():
        m = re.match(r'## Bank (\d+)', line)
        if m:
            bank = int(m[1])
        row = ROW.search(line)
        if not row or bank not in sources:
            continue
        addr, label, lo, hi = row.groups()
        lines = sources[bank].splitlines()[int(lo)-1:int(hi)]
        instructions, risks = [], set()
        for src in lines:
            ins = INS.match(src)
            if not ins:
                continue
            op, operand, fileoff, _, raw = ins.groups()
            instructions.append((int(fileoff, 16)-16, len(raw.split())))
            if op in ('STA', 'STX', 'STY', 'INC', 'DEC'):
                # Decode absolute store operands so aliases like L0302 count too.
                encoded = raw.split()
                if len(encoded) == 3:
                    target = int(encoded[1], 16) | (int(encoded[2], 16) << 8)
                    if 0x200 <= target <= 0x2ff:
                        risks.add('OAM shadow')
                    if target == 0x2007:
                        risks.add('PPU data')
                    if 0x300 <= target <= 0x3ff:
                        risks.add('nametable buffer')
                if 'PPU' in operand or 'Ppu' in operand:
                    risks.add('PPU symbol (review)')
        if not instructions:
            continue
        if re.search('Enemy.*Routine|Routine.*Enemy', label, re.I):
            risks.add('enemy AI/draw')
        routines.append({'bank': bank, 'address': int(addr, 16), 'label': label,
                         'source': f'prg{bank}.asm:{lo}-{hi}', 'area': BANK_AREAS[bank],
                         'instructions': instructions, 'risk': sorted(risks)})
    # Enemy pointer tables are the ID universe. Do not guess IDs from routine names.
    for bank, source in sorted(sources.items()):
        table = None
        enemy_id = 0
        for lineno, line in enumerate(source.splitlines(), 1):
            label = LABEL.match(line)
            if label:
                table = label[1] if re.search(r'Pointer.*Enemy.*Routines', label[1], re.I) else None
                enemy_id = 0
            word = WORD.match(line)
            if table and word:
                target, description = word.groups()
                pointer = re.search(r'\$[0-9A-Fa-f]{4}\s+([0-9A-F]{2})\s+([0-9A-F]{2})', line)
                address = (int(pointer[1], 16) | (int(pointer[2], 16) << 8)) if pointer else 0
                target_bank = 7 if address >= 0xC000 else bank
                target_offset = target_bank * 16384 + address % 16384
                enemies.append({'target_offset': target_offset, 'bank': bank, 'id': enemy_id, 'table': table,
                                'routine': target, 'description': description.strip(),
                                'area': BANK_AREAS[bank], 'source': f'prg{bank}.asm:{lineno}'})
                enemy_id += 1
    instruction_sizes = {}
    for source in sources.values():
        for line in source.splitlines():
            ins = INS.match(line)
            if ins:
                instruction_sizes[int(ins[3], 16)-16] = len(ins[5].split())
    for enemy in enemies:
        enemy['instruction_size'] = instruction_sizes.get(enemy['target_offset'], 0)
    dispatch_offsets = {e['target_offset'] for e in enemies}
    for routine in routines:
        if any(offset in dispatch_offsets for offset, size in routine['instructions']):
            routine['risk'] = sorted(set(routine['risk']) | {'enemy AI/draw'})
    return routines, enemies


def load_runs(directory: Path, rom: Path, vanilla: Path) -> tuple[bytes, list[str], set[str]]:
    merged = bytearray(len(split_rom(rom.read_bytes())[0]))
    runs, seen = [], set()
    for meta_path in sorted(directory.glob('*.meta.json')):
        meta = json.loads(meta_path.read_text())
        if meta['rom_sha256'] != sha(rom) or meta['vanilla_sha256'] != sha(vanilla):
            raise ValueError(f'{meta_path.name}: different ROM fingerprint; use separate run directories')
        base = meta_path.name.removesuffix('.meta.json')
        data = (directory / (base + '.cdl')).read_bytes()
        if len(data) != len(merged):
            raise ValueError(f'{base}: truncated CDL ({len(data)} bytes)')
        lines = (directory / (base + '-coverage.txt')).read_text().splitlines()
        if ('INFO complete=1' not in lines or 'RESULT PASS coverage' not in lines
                or any(s.startswith('FAIL') for s in lines)):
            raise ValueError(f'{base}: failed/incomplete coverage collection')
        for i, flag in enumerate(data):
            merged[i] |= flag
        seen.update(s[6:] for s in lines if s.startswith('ENEMY '))
        runs.append(base)
    return bytes(merged), runs, seen


def enemy_seen(bank: int, key: str) -> bool:
    m = re.fullmatch(r'w(\d+):o(\d+):a(\d+):r([0-9A-Fa-f]+):id([0-9A-Fa-f]+)', key)
    if not m:
        return False
    world, region = int(m[1]), int(m[2])
    return ((bank == 1 and world == 0 and region in (0, 1))
            or (bank == 2 and world == 0 and region == 2)
            or (bank == 3 and world in (1, 2))
            or (bank == 4 and world in (3, 4)) or (bank == 5 and world == 5))


def analyze(routines: list[dict], enemies: list[dict], current: bytes, vanilla: bytes,
            cdl: bytes, seen: set[str]) -> dict:
    rows = []
    for routine in routines:
        states = [instruction_status(o, n, current, vanilla, cdl) for o, n in routine['instructions']]
        total = sum(same for same, hit in states)
        if not total:
            continue
        row = {k: v for k, v in routine.items() if k != 'instructions'}
        row.update(vanilla_instructions=total, reached_instructions=sum(hit for same, hit in states))
        row['reached'] = row['reached_instructions'] > 0
        row['fully_reached'] = row['reached_instructions'] == total
        rows.append(row)
    rows.sort(key=lambda r: (r['reached'], 0 if any(k != 'enemy AI/draw' for k in r['risk'])
                            else (1 if r['risk'] else 2), r['bank'], r['address']))
    missing = []
    # Distinct palace/world contexts must never borrow each other's seen IDs.
    areas = [(1, 0, 0, None, 'West Hyrule'), (1, 0, 1, None, 'Death Mountain'),
             (2, 0, 2, None, 'East Hyrule/Maze Island'),
             (3, 1, 0, None, 'West Hyrule towns'), (3, 2, 2, None, 'East Hyrule towns')]
    areas += [(4, world, region, palace, f'Palace {palace}') for palace, world, region in
              [(1, 3, 0), (2, 3, 0), (3, 4, 0), (4, 4, 1), (5, 3, 2), (6, 4, 2)]]
    areas += [(5, 5, 2, 7, 'Great Palace')]
    for bank, world, region, palace, area in areas:
        entries = [e for e in enemies if e['bank'] == bank]
        if bank == 4:
            suffixes = ('0', '1') if world == 3 else ('2', '3')
            entries = [e for e in entries if e['table'].endswith(suffixes)]
        for ident in sorted({e['id'] for e in entries}):
            selected = [e for e in entries if e['id'] == ident]
            contexts = sorted(k for k in seen if k.startswith(f'w{world}:o{region}:')
                              and (palace is None or f':p{palace}:' in k)
                              and int(k.split(':id')[1], 16) == ident)
            missing.append({'bank': bank, 'world': world, 'region': region, 'palace': palace,
                            'id': ident, 'area': area, 'seen': bool(contexts), 'contexts': contexts,
                            'descriptions': sorted({e['description'] for e in selected if e['description']}),
                            'routines': sorted({e['routine'] for e in selected}),
                            'routine_coverage': [{'label': e['routine'], 'table': e['table'],
                                'offset': e['target_offset'], 'source': e['source'],
                                'vanilla': bool(e['instruction_size']) and instruction_status(e['target_offset'], e['instruction_size'], current, vanilla, cdl)[0],
                                'reached': bool(e['instruction_size']) and instruction_status(e['target_offset'], e['instruction_size'], current, vanilla, cdl)[1]}
                                for e in selected]})
    drawing = [r for r in rows if any(k != 'enemy AI/draw' for k in r['risk'])]
    return {'routines': rows, 'enemies': missing, 'totals': {
        'vanilla_routines_reached': sum(r['reached'] for r in rows), 'vanilla_routines_total': len(rows),
        'drawing_routines_reached': sum(r['reached'] for r in drawing), 'drawing_routines_total': len(drawing),
        'enemy_ids_seen': sum(e['seen'] for e in missing), 'enemy_ids_total': len(missing)}}


def checkpoint_proposal(row: dict, recipes: dict) -> str:
    """Existing recipes are concrete locations, not claims an unknown path lives there."""
    candidates = []
    generic = {'bank', 'table', 'pointer', 'routine', 'routines', 'enemy', 'related', 'unknown', 'with', 'from', 'view'}
    words = {w.lower() for w in row['label'].split('_') if len(w) > 3 and w.lower() not in generic}
    for setname, scenes in recipes.get('sets', {}).items():
        if not isinstance(scenes, list):
            continue
        for scene in scenes:
            world = scene.get('world')
            compatible = {0: (0, 1, 2, 3, 4, 5), 1: (0,), 2: (0,), 3: (1, 2), 4: (3, 4), 5: (5,), 6: (), 7: (0, 1, 2, 3, 4, 5)}
            if world not in compatible[row['bank']]:
                continue
            score = sum(w in (scene.get('id', '') + ' ' + scene.get('name', '')).lower() for w in words)
            if score and 'room' in scene:
                candidates.append((score, setname, scene))
    if candidates:
        _, setname, scene = max(candidates, key=lambda x: x[0])
        return (f"Candidate: set {setname}, {scene.get('id')}, world {scene.get('world')}, "
                f"area/palace {scene.get('number', scene.get('area', '?'))}, room {scene['room']}, "
                f"page {scene.get('page', 0)}. Load checkpoint; walk both directions and attack/jump for 7 s. "
                'Candidate only: verify this label executes before claiming the gap closed.')
    fallback = {0: 'Core F1 North Castle (world 0, room 0); walk out to West Hyrule, move east/west then north/south and re-enter',
                1: 'Movement F5 West Hyrule bridge (world 0); walk both directions and let projectiles spawn',
                2: 'Endgame F9 East Hyrule grass encounter; walk and jump both directions',
                3: 'Core F8 Rauru street; enter and leave houses and speak to residents',
                4: 'Bosses F1 Palace 1 Horsehead (world 3, room $0D, page 0); walk right into fight',
                5: 'Core F10 Great Palace room $35; proceed right toward Thunderbird',
                6: 'Boot title; wait through the attract/intro sequence',
                7: 'Core F1 North Castle; walk out and re-enter'}
    return (f"Candidate checkpoint: {fallback[row['bank']]}. {row['area']}; exact room ownership is not documented for this span. "
            f"Break on bank {row['bank']} $" + format(row['address'], '04X') +
            '; use its enemy dispatch description below to identify a room, then record world/area/room/page. '
            'Blocked: cannot responsibly invent a concrete room from a label.')


def render(result: dict, recipes: dict) -> str:
    lines = ['# Vanilla drawing coverage', '', 'ROM: ' + result.get('rom_path', '(unspecified)') +
             ' (SHA-256 ' + result.get('rom_sha256', '(unspecified)') + ')', '',
             '## Totals', '', json.dumps(result['totals'], sort_keys=True), '',
             'Runs: ' + (', '.join(result['runs']) or 'NONE — no runtime evidence; all gaps provisional.'), '',
             'Reached means at least one unchanged instruction executed, NOT full path/branch coverage. '
             'Data-only indexed spans and wholly patched routines are excluded. Fixed bank 7 is remapped '
             'to physical bank 15 for >=256 KiB builds. Native CDL code bit includes operands. '
             'Enemy IDs are per world/region/palace, not global species IDs; includes native objects and generators. '
             'IDs not observed means not observed active at frame end, not proof they never briefly spawned.', '',
             '## Top 10 unreached visible-risk paths / checkpoint proposals', '']
    gaps = [r for r in result['routines'] if not r['reached'] and r['risk']]
    for i, row in enumerate(gaps[:10], 1):
        lines.extend([f"{i}. **{row['label']}**, bank {row['bank']} $" + format(row['address'], '04X') +
                      f" ({', '.join(row['risk'])}; {row['source']}).", '   ' + checkpoint_proposal(row, recipes)])
    lines += ['', '## All named vanilla code spans (unreached visible risk first)', '',
              '| Bank:CPU | Label | Reached instructions / vanilla | Risk / area / source |', '|---|---|---|---|']
    for row in result['routines']:
        lines.append(f"| {row['bank']}:" + format(row['address'], '04X') +
                     f" | {row['label']} | {row['reached_instructions']}/{row['vanilla_instructions']} | "
                     f"{', '.join(row['risk'])}; {row['area']}; {row['source']} |")
    lines += ['', '## Enemy IDs never observed active (per world/region/palace)', '']
    for enemy in result['enemies']:
        if not enemy['seen']:
            lines.append(f"- {enemy['area']} ID $" + format(enemy['id'], '02X') + ': ' +
                         '; '.join(enemy['descriptions']) + ' — ' + ', '.join(enemy['routines']))
    lines += ['', '## Per-enemy dispatch target coverage (including unnamed targets)', '']
    for enemy in result['enemies']:
        for target in enemy['routine_coverage']:
            status = 'reached' if target['reached'] else ('unreached' if target['vanilla'] else 'patched/data/unresolved')
            lines.append(f"- {enemy['area']} ID $" + format(enemy['id'], '02X') +
                         f": {target['label']} — {status}; {target['source']}")
    lines += ['', '## PRG bytes per vanilla 16 KiB bank', '']
    for bank in result.get('banks', []):
        lines.append(f"- Bank {bank['vanilla_bank']}: {bank['executed_unchanged_bytes']} executed unchanged bytes / {bank['unchanged_bytes']} unchanged bytes")
    lines += ['', '## Observed enemy room contexts', ''] + sorted(result['seen_contexts'])
    return '\n'.join(lines) + '\n'


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--runs', type=Path, default=ROOT / 'build/coverage')
    ap.add_argument('--rom', type=Path, default=ROOT / 'build/barba.nes')
    ap.add_argument('--output', type=Path, default=ROOT / 'build/coverage')
    args = ap.parse_args()
    vanilla_path = ROOT / 'roms/z2.nes'
    sources = {bank: (ROOT / f'.tools/z2disassembly/src/prg{bank}.asm').read_text(errors='replace')
               for bank in range(8)}
    routines, enemies = catalog((ROOT / 'docs/z2-bank-index.md').read_text(encoding='utf-8'), sources)
    cdl, runs, seen = load_runs(args.runs, args.rom, vanilla_path)
    current = split_rom(args.rom.read_bytes())[0]
    vanilla = split_rom(vanilla_path.read_bytes())[0]
    result = analyze(routines, enemies, current, vanilla, cdl, seen)
    result['banks'] = []
    for bank in range(8):
        offsets = range(bank*16384, (bank+1)*16384)
        states = [instruction_status(offset, 1, current, vanilla, cdl) for offset in offsets]
        result['banks'].append({'vanilla_bank': bank, 'unchanged_bytes': sum(same for same, hit in states),
                                'executed_unchanged_bytes': sum(hit for same, hit in states)})
    result.update(schema=1, runs=runs, seen_contexts=sorted(seen), rom_sha256=sha(args.rom),
                  rom_path=args.rom.resolve().as_posix(),
                  method='native Mesen CDL; named indexed code spans; conservative whole-instruction equality')
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'coverage.json').write_text(json.dumps(result, indent=2) + '\n')
    recipes = json.loads((ROOT / 'tools/checkpoint_sets.json').read_text())
    (args.output / 'report.md').write_text(render(result, recipes), encoding='utf-8')
    print(json.dumps(result['totals']))
    return 0 if runs else 1


if __name__ == '__main__':
    raise SystemExit(main())
