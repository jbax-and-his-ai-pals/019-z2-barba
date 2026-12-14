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
    'boss_rush': 120,
}


# Compatibility exports for existing callers; definitions live in the registry.
from watchers import glyph_lua, hud_chr_lua, chr_watchdog_enabled, CHR_WATCHDOG_SKIP, perf_exception_lua


def coverage_enabled(scenario: Path) -> bool:
    """Only Zelda II scenarios; independent of CHRWATCH. Default off."""
    return (os.environ.get('COVERAGE') == '1'
            and scenario.resolve().parent == ROOT / 'tests'
            and not any(p in scenario.stem for p in ('subgame', 'portal', 'waldo', 'coverage')))



def run(scenario: Path, rom: Path, timeout: int | None = None, mesen_exe: Path | None = None) -> int:
    if timeout is None:
        timeout = SCENARIO_TIMEOUTS.get(scenario.stem, 30)
    env_mesen = os.environ.get('MESEN_EXE')
    default_mesen = ROOT / '.tools/mesen/Mesen.exe'
    source_emulator = mesen_exe or (Path(env_mesen) if env_mesen else default_mesen)
    if not source_emulator.exists():
        raise SystemExit(f'Portable Mesen is missing at {source_emulator}. See docs/BUILD.md.')
    output = ROOT / 'build'
    output.mkdir(exist_ok=True)
    # .tools may be a read-only shared junction in an isolated worktree.
    # Mesen writes settings and ancillary files beside its executable.
    is_custom = source_emulator.resolve() != default_mesen.resolve()
    emulator_dir = output / ('mesen-custom' if is_custom else 'mesen')
    emulator_dir.mkdir(exist_ok=True)
    for source in source_emulator.parent.iterdir():
        if source.name == 'settings.json':
            continue
        dest = emulator_dir / source.name
        if source.is_dir():
            shutil.copytree(source, dest, dirs_exist_ok=True)
        elif source.is_file():
            if (not dest.exists()
                    or dest.stat().st_size != source.stat().st_size
                    or int(dest.stat().st_mtime) != int(source.stat().st_mtime)):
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
        import watchers
        watch, suffixes = watchers.prepare(scenario, labels, rom, output)
        (output / (scenario.stem + '-watchers.json')).write_text(json.dumps(suffixes))
        if coverage_enabled(scenario):
            from coverage_report import collector_globals
            coverage_dir = output / 'coverage'
            coverage_dir.mkdir(exist_ok=True)
            # Native Mesen CDL auto-loads by ROM basename. Never inherit another run.
            for old in (emulator_dir / 'Debugger').glob('*.cdl'):
                old.unlink()
            for suffix in ('.cdl', '-coverage.txt', '.meta.json'):
                (coverage_dir / (scenario.stem + suffix)).unlink(missing_ok=True)
            watch += collector_globals(rom, scenario.stem)
            watch += "dofile(TEST_DIR..'/coverage.lua')\n"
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
    parser.add_argument('--mesen', type=Path, default=None, help='Path to custom Mesen.exe')
    args = parser.parse_args()
    raise SystemExit(run(args.scenario, args.rom, timeout=args.timeout, mesen_exe=args.mesen))
