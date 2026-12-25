"""Generate on-the-fly Mesen save states at every active portal door in build/portal-manifest.json."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from emulator_test import run
from subgame_pack import ROOT, install_pack_profile

ROM_PATH = ROOT / 'build/barba.nes'
MANIFEST_PATH = ROOT / 'build/portal-manifest.json'
PACK_DIR = ROOT / 'build/portal-doors-pack'
PROFILE_DIR = ROOT / 'build/mesen-scenarios/portal-doors'


def _lua_slots(slots: list[dict]) -> str:
    entries = []
    for s in slots:
        d = s['door']
        x_mid = (d['x_lo'] + d['x_hi']) // 2
        world = s['hyrule']['world'] if d['id'] == s['hyrule']['id'] else (2 if d['town_id'] >= 4 else 1)
        region = 2 if world == 2 else 0
        entries.append(
            f"  {{ slot = {s['slot']}, id = {json.dumps(s['id'])}, "
            f"world = {world}, region = {region}, "
            f"town = {d['town_id']}, room = {d['room']}, page = {d['page']}, x = {x_mid} }}"
        )
    return 'PORTAL_SLOTS = {\n' + ',\n'.join(entries) + '\n}\n'


def create(force: bool = False) -> dict:
    if not ROM_PATH.is_file() or not MANIFEST_PATH.is_file():
        raise SystemExit('Missing build/barba.nes or build/portal-manifest.json. Run python tools/build.py first.')

    portal_manifest = json.loads(MANIFEST_PATH.read_text(encoding='utf-8'))
    slots = portal_manifest['slots']
    print(f'      [PASS] Found {ROM_PATH.name} and {MANIFEST_PATH.name} ({len(slots)} doors)', flush=True)
    digest = hashlib.sha256(ROM_PATH.read_bytes()).hexdigest()
    pack_manifest_path = PACK_DIR / 'manifest.json'

    print(f'[2/4] Generating & verifying portal door states ({len(slots)} checkpoints)...', flush=True)
    if pack_manifest_path.exists() and not force:
        existing = json.loads(pack_manifest_path.read_text(encoding='utf-8'))
        if existing.get('rom_sha256') == digest and all(
            (PACK_DIR / f"portal-{s['id']}.mss").exists() for s in slots
        ):
            print(f'      [CACHED] {len(slots)}/{len(slots)} states up to date ({PACK_DIR})', flush=True)
            return existing

    print('      - Preparing portal door generator script...', flush=True)
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    scenario = ROOT / 'build/generate-portal-door-states.lua'
    prefix = (
        f'PACK_DIR = {json.dumps(PACK_DIR.as_posix())}\n'
        f'TEST_DIR = {json.dumps((ROOT / "tests").as_posix())}\n'
        + _lua_slots(slots)
    )
    scenario.write_text(
        prefix + (ROOT / 'tools/scenarios/portal_door_scenarios.lua').read_text(encoding='utf-8'),
        encoding='utf-8',
    )
    print('      - Running state generation in headless Mesen (timeout 120s)...', flush=True)
    if run(scenario, ROM_PATH, 120):
        raise SystemExit('Portal door state generation failed; see build/generate-portal-door-states-error.txt')

    print(f'      - Verifying {len(slots)} MSS state headers...', flush=True)
    states = []
    for fkey, s in enumerate(slots, 1):
        mss = PACK_DIR / f"portal-{s['id']}.mss"
        if not mss.is_file() or not mss.read_bytes().startswith(b'MSS'):
            raise SystemExit(f'Missing or invalid state: {mss}')
        d = s['door']
        states.append({
            'slot': fkey,
            'id': f"portal-{s['id']}",
            'name': f"{d['town_name']} -> {s['name']}",
            'instructions': f"Standing at {d['town_name']} portal door (room ${d['room']:02X}, page {d['page']}). Press Up to enter {s['name']}.",
            'file': mss.name,
        })

    manifest = {'rom_sha256': digest, 'folder': str(PACK_DIR), 'rom': str(ROM_PATH), 'states': states}
    pack_manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f'      [PASS] Generated {len(states)}/{len(states)} states ({PACK_DIR})', flush=True)
    return manifest


def prepare(force: bool = False) -> tuple[Path, dict]:
    print('[1/4] Checking ROM & portal manifest...', flush=True)
    manifest = create(force=force)
    print('[3/4] Installing isolated Mesen test profile...', flush=True)
    player = install_pack_profile(PROFILE_DIR, ROM_PATH, manifest)
    print(f"      [PASS] Profile ready (F1-F{len(manifest['states'])} mapped, {player})", flush=True)
    return player, manifest


def main() -> None:
    import subprocess
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    print('=== Zelda II Portal Doors Pack ===', flush=True)
    try:
        player, manifest = prepare(force=args.force)
        print('[4/4] Launching Mesen...', flush=True)
        if args.prepare_only:
            print(f'      [SKIP] --prepare-only set; profile ready at {PROFILE_DIR}', flush=True)
        else:
            subprocess.Popen([str(player), str(ROM_PATH)], cwd=str(PROFILE_DIR))
            print(f'      [PASS] Opened {ROM_PATH.name} in Mesen', flush=True)
        print('RESULT: PASS', flush=True)
        print('Checkpoints (portal-doors):', flush=True)
        for s in manifest['states']:
            print(f"  F{s['slot']}: {s['name']} -> {s['instructions']}", flush=True)
    except SystemExit as exc:
        print(f'      [FAIL] {exc}', flush=True)
        print('RESULT: FAIL', flush=True)
        raise SystemExit(1) from exc
    except Exception as exc:
        print(f'      [FAIL] {exc}', flush=True)
        print('RESULT: FAIL', flush=True)
        raise


if __name__ == '__main__':
    main()
