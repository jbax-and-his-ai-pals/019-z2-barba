"""Run a checked-in Lua scenario with portable Mesen 2; no GUI or global settings."""
from __future__ import annotations
import argparse
import json
import os
import shutil
import sys
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
SCENARIO_TIMEOUTS = {
    'subgame_rewards_e2e': 180,
}


def glyph_lua() -> str:
    """Shout/combo glyph pairs by town CHR bank, for the watchdog's town census."""
    from assets import SHOUT_PAIR_SHA256
    pairs = {bank: sorted(p for b, p in SHOUT_PAIR_SHA256 if b == bank) for bank in (6, 7)}
    return ''.join(f'CHRWATCH_GLYPHS{bank} = {{' + ','.join(map(str, ps)) + '}\n'
                   for bank, ps in pairs.items())


def hud_chr_lua() -> str:
    """Original HUD meter tiles ($6E-$71 of CHR bank 6) from the user's own ROM, if present."""
    source = ROOT / 'roms/z2.nes'
    if not source.exists():
        return ''
    from assets import HUD_SPRITE_PAIRS
    data = source.read_bytes()
    base = 16 + 128 * 1024 + 6 * 4096
    chunk = data[base + min(HUD_SPRITE_PAIRS) * 16:base + (max(HUD_SPRITE_PAIRS) + 2) * 16]
    return 'CHRWATCH_HUD_CHR = {' + ','.join(map(str, chunk)) + '}\n'


CHR_WATCHDOG_SKIP = ('subgame', 'portal', 'waldo', 'chr_watchdog', 'chr_census')


def chr_watchdog_enabled(scenario: Path, labels: dict) -> bool:
    """Run tests/chr_watchdog.lua beside Z2 scenarios (not subgame ROMs). CHRWATCH=0 disables it."""
    if os.environ.get('CHRWATCH', '1') == '0' or not labels:
        return False
    if scenario.resolve().parent != ROOT / 'tests':
        return False
    return not any(part in scenario.stem for part in CHR_WATCHDOG_SKIP)


def perf_exception_lua(exceptions: list[dict]) -> str:
    """Serialize narrow intentional visibility rules; no game data or ROM needed."""
    rules = []
    for entry in exceptions:
        if not entry.get('reason', '').strip():
            raise ValueError('performance exceptions require a written reason')
        rule = 'true'
        if 'visible_timer' in entry or 'min_hp' in entry:
            timer = entry.get('visible_timer', {'min': 0, 'max': 255})
            if not 0 <= timer['min'] <= timer['max'] <= 255:
                raise ValueError('invalid visible timer interval')
            rule = '{timerMin=%d,timerMax=%d,region=%d,minHp=%d}' % (
                timer['min'], timer['max'], entry.get('region', -1), entry.get('min_hp', 0))
        rules += ['['+json.dumps(f'{world}:{entry["code"]}')+']='+rule
                  for world in entry['worlds']]
    return 'PERF_EXCEPTIONS = {' + ','.join(rules) + '}\n'


def run(scenario: Path, rom: Path, timeout: int | None = None) -> int:
    if timeout is None:
        timeout = SCENARIO_TIMEOUTS.get(scenario.stem, 30)
    source_emulator = ROOT / '.tools/mesen/Mesen.exe'
    if not source_emulator.exists():
        raise SystemExit('Portable Mesen is missing. See docs/BUILD.md.')
    output = ROOT / 'build'
    output.mkdir(exist_ok=True)
    # .tools may be a read-only shared junction in an isolated worktree.
    # Mesen writes settings and ancillary files beside its executable.
    emulator_dir = output / 'mesen'
    emulator_dir.mkdir(exist_ok=True)
    for source in source_emulator.parent.iterdir():
        if source.is_file() and source.name != 'settings.json':
            dest = emulator_dir / source.name
            if not dest.exists() or dest.stat().st_size != source.stat().st_size:
                shutil.copy2(source, dest)
    emulator = emulator_dir / 'Mesen.exe'
    settings = emulator_dir / 'settings.json'
    saves = Path(tempfile.mkdtemp(prefix='test-saves-', dir=output))
    try:
        settings.write_text(json.dumps({
            'Debug': {'ScriptWindow': {'AllowIoOsAccess': True}},
            'Nes': {'AutoConfigureInput': False, 'Port1': {'Type': 'NesController'}},
            'Preferences': {'OverrideSaveDataFolder': True, 'SaveDataFolder': str(saves)}
        }))
        runner = output / (scenario.stem + '-run.lua')
        prefix = 'OUTPUT_DIR = ' + json.dumps(output.as_posix()) + '\n'
        prefix += 'TEST_DIR = ' + json.dumps((ROOT/'tests').as_posix()) + '\n'
        # Build outputs that sit next to the ROM (e.g. sample-roar-params.inc in build/z2-mmc3/).
        prefix += 'ROM_DIR = ' + json.dumps(rom.resolve().parent.as_posix()) + '\n'
        error_path = output/(scenario.stem+'-error.txt')
        error_path.write_text('')
        prefix += 'ERROR_PATH = ' + json.dumps(error_path.as_posix()) + '\n'
        labels_file = rom.resolve().parent/'build-report.json'
        labels = json.loads(labels_file.read_text())['labels'] if labels_file.exists() else {}
        prefix += 'LABELS = {' + ','.join(f'{name}={value}' for name, value in labels.items()) + '}\n'
        if scenario.stem == 'perf_arcade_spells':
            allowances = json.loads((ROOT/'tools/perf_exceptions.json').read_text())['lag_allowances']
            prefix += 'PERF_LAG_ALLOWANCES = {' + ','.join(
                '['+json.dumps(key)+']={lag=%d,late=%d,reason=%s}' % (
                    value['lag'], value['late'], json.dumps(value['reason']))
                for key, value in allowances.items()) + '}\n'
        guard = '''
local function failScenario(message)
    local file=assert(io.open(ERROR_PATH,'w'))
    file:write(tostring(message));file:close()
    local stop=emu.exit or emu.stop;stop(2)
end
local function guarded(fn)
    return function(...)
        local ok,result=xpcall(fn,debug.traceback,...)
        if not ok then failScenario(result) else return result end
    end
end
local addEvent=emu.addEventCallback
emu.addEventCallback=function(fn,...) return addEvent(guarded(fn),...) end
local addMemory=emu.addMemoryCallback
emu.addMemoryCallback=function(fn,...) return addMemory(guarded(fn),...) end
local function runScenario()
'''
        watch = ''
        if chr_watchdog_enabled(scenario, labels):
            from assets import R3_EXTENDED_BANKS
            allowed = [bank * 4 + 1 for bank in range(0, 26, 2)] + list(R3_EXTENDED_BANKS)
            watch = ('CHRWATCH_NAME = ' + json.dumps(scenario.stem) + '\n'
                     'CHRWATCH_R3_ALLOWED = {' + ','.join(map(str, allowed)) + '}\n'
                     + hud_chr_lua() +
                     glyph_lua() +
                     "dofile(TEST_DIR..'/chr_watchdog.lua')\n")
            (output / (scenario.stem + '-chrwatch.txt')).unlink(missing_ok=True)
            import chr_census
            census = chr_census.lua_globals(rom, scenario.stem)
            if census and os.environ.get('CENSUS_DEBUG'):
                census += 'CENSUS_DEBUG = true\n'
            if census:
                watch += census + "dofile(TEST_DIR..'/chr_census.lua')\n"
            (output / (scenario.stem + '-chrcensus.txt')).unlink(missing_ok=True)
        if os.environ.get('PERF_WATCH', '1') != '0' and labels and not any(
                part in scenario.stem for part in ('subgame', 'portal', 'waldo')):
            exceptions = json.loads((ROOT/'tools/perf_exceptions.json').read_text())['intentional']
            watch += ('PERF_NAME = ' + json.dumps(scenario.stem) + '\n'
                      + perf_exception_lua(exceptions)
                      + "dofile(TEST_DIR..'/perf_watchdog.lua')\n")
            (output / (scenario.stem + '-perfwatch.txt')).unlink(missing_ok=True)
        runner.write_text(prefix + guard + watch + scenario.read_text() + '\nend\nguarded(runScenario)()\n')
        result = subprocess.run([str(emulator), '--testRunner', str(runner), str(rom.resolve()),
                                 f'--timeout={timeout}'], capture_output=True, timeout=timeout+10)
        (output / (scenario.stem + '-mesen.log')).write_bytes(result.stdout + result.stderr)
        print(f'{scenario.name}: Mesen exit {result.returncode}')
        if error_path.read_text():
            print(error_path.read_text())
            return result.returncode or 2
        return result.returncode
    finally:
        shutil.rmtree(saves, ignore_errors=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scenario', type=Path)
    parser.add_argument('--rom', type=Path, default=ROOT / 'build/barba.nes')
    parser.add_argument('--timeout', type=int, default=None)
    args = parser.parse_args()
    raise SystemExit(run(args.scenario, args.rom, timeout=args.timeout))
