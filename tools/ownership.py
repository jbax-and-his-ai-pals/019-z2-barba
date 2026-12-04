"""Ownership policy compiler and observation census (never auto-grants permission)."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / 'tools/ownership_map.json'


def load_map(path: Path = MAP) -> dict:
    data = json.loads(path.read_text())
    for section in ('barba_owned', 'shared', 'vanilla_allowed', 'vanilla_writers', 'ignored_writers',
                    'excluded_prg', 'excluded_wram'):
        for item in data[section]:
            if not item.get('why', '').strip():
                raise ValueError(f'{section}: every allocation/exception needs a reason')
    for ranges in data['oam'].values():
        for item in ranges:
            if not item.get('why', '').strip():
                raise ValueError('OAM grant needs a reason')
    for section in ('barba_owned', 'shared', 'vanilla_allowed'):
        for item in data[section]:
            lo, hi = int(item['start'], 16), int(item['end'], 16)
            if not (0 <= lo <= hi < 0x800 or 0x6000 <= lo <= hi <= 0x7FFF):
                raise ValueError(f'{section}: invalid watched range {item}')
    return data


def lua(value) -> str:
    if isinstance(value, dict):
        return '{' + ','.join('[' + lua(k) + ']=' + lua(v) for k, v in value.items()) + '}'
    if isinstance(value, list):
        return '{' + ','.join(map(lua, value)) + '}'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    return json.dumps(value)


def ranges(items: list[dict]) -> dict[int, bool]:
    return {addr: True for item in items
            for addr in range(int(item['start'], 16), int(item['end'], 16) + 1)}


def compile_map(data: dict, labels: dict) -> dict:
    oam, delegates = {}, []
    for context, grants in data['oam'].items():
        oam[context] = {}
        for item in grants:
            slots = [int(s, 16) for s in item['slots']] if 'slots' in item else range(
                int(item['start'], 16), int(item['end'], 16) + 1, 4)
            for slot in slots:
                addr = int(item['page'], 16) + slot
                if 'writer_label' in item:
                    delegates.append(dict(context=context, addr=addr, bank=item['bank'],
                                          lo=labels[item['writer_label']], hi=labels[item['writer_end_label']]))
                else:
                    oam[context][addr] = True
    ignored = []
    for item in data['ignored_writers'] + data['vanilla_writers']:
        if any(key in item and item[key] not in labels for key in ('label', 'end_label')):
            continue  # writer not assembled in this ROM (e.g. no portal bank in the MMC3 build)
        lo = labels[item['label']] if 'label' in item else int(item['start'], 16)
        hi = labels[item['end_label']] if 'end_label' in item else int(item['end'], 16)
        ignored.append(dict(lo=lo, hi=hi, bank=item['bank'], kind=item.get('kind', 'ram'),
                            vanilla_only=item in data['vanilla_writers'],
                            start=int(item.get('address_start', '0'), 16),
                            end=int(item.get('address_end', '7FFF'), 16)))
    return dict(owned=ranges(data['barba_owned']), shared=ranges(data['shared']),
                allowed=ranges(data['vanilla_allowed']), oam=oam, ignored=ignored, delegates=delegates,
                guest_bank=data['excluded_prg'][0]['start_bank'],
                excluded_wram={item['bank']: True for item in data['excluded_wram']})


def lua_globals(rom: Path, scenario: str) -> str:
    from chr_census import VANILLA_ROM, split_rom, _remap
    if not VANILLA_ROM.exists():
        raise ValueError('ownership watchdog needs roms/z2.nes for writer classification')
    report = rom.resolve().parent / 'build-report.json'
    labels = json.loads(report.read_text())['labels']
    config = compile_map(load_map(), labels)
    remap = _remap(len(split_rom(rom.read_bytes())[0]))
    return ('OWN_NAME=' + json.dumps(scenario) + '\nOWN_VANILLA=' + json.dumps(VANILLA_ROM.as_posix())
            + '\nOWN_MAP=' + lua(config) + '\nOWN_REMAP=' + lua(list(remap) if remap else []) + '\n')


def observations(folder: Path) -> list[str]:
    return sorted({line for path in folder.glob('*-own.txt')
                   for line in path.read_text().splitlines() if line.startswith('INFO OAM ')})


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dir', type=Path, default=ROOT / 'build/suite-176')
    ap.add_argument('--update', action='store_true', help='refresh observed slots only, not grants')
    args = ap.parse_args()
    seen = observations(args.dir)
    print('\n'.join(seen))
    if args.update:
        data = load_map()
        data['observed'] = seen
        MAP.write_text(json.dumps(data, indent=2) + '\n')
