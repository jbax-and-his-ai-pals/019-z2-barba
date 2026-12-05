"""Registry of passive Mesen checks. Add a Lua helper and one Watcher entry."""
from __future__ import annotations
from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[1]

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



def chr_globals(rom: Path, name: str) -> str:
    from assets import R3_EXTENDED_BANKS
    allowed = [bank * 4 + 1 for bank in range(0, 26, 2)] + list(R3_EXTENDED_BANKS)
    return ('CHRWATCH_NAME = ' + json.dumps(name) + '\n'
            'CHRWATCH_R3_ALLOWED = {' + ','.join(map(str, allowed)) + '}\n'
            + hud_chr_lua() + glyph_lua())


def census_globals(rom: Path, name: str) -> str:
    import chr_census
    result = chr_census.lua_globals(rom, name)
    if result and os.environ.get('CENSUS_DEBUG'):
        result += 'CENSUS_DEBUG = true\n'
    return result


def skip_z2(scenario: Path, labels: dict, rom: Path) -> bool:
    # Historical skips, including CHRWATCH=0 disabling BOTH CHR checks.
    return not chr_watchdog_enabled(scenario, labels)


@dataclass(frozen=True)
class Watcher:
    name: str
    lua: str
    suffix: str
    disable_env: str
    skip: Callable[[Path, dict, Path], bool]
    globals: Callable[[Path, str], str]
    opt_in: bool = False

    def prelude(self, scenario: Path, labels: dict, rom: Path) -> str:
        if os.environ.get(self.disable_env, '0' if self.opt_in else '1') == '0' or self.skip(scenario, labels, rom):
            return ''
        return self.globals(rom, scenario.stem)


def own_globals(rom: Path, name: str) -> str:
    import ownership
    return ownership.lua_globals(rom, name)


def skip_own(scenario: Path, labels: dict, rom: Path) -> bool:
    return (not labels or scenario.resolve().parent != ROOT / 'tests'
            or any(part in scenario.stem for part in (*CHR_WATCHDOG_SKIP, 'own_watchdog')))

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
        elif 'region' in entry:
            # Region-only rule: never drawn in that region. An empty visible window (1..0) excludes every frame.
            rule = '{timerMin=1,timerMax=0,region=%d,minHp=0}' % entry['region']
        rules += ['['+json.dumps(f'{world}:{entry["code"]}')+']='+rule
                  for world in entry['worlds']]
    return 'PERF_EXCEPTIONS = {' + ','.join(rules) + '}\n'


def perf_globals(rom: Path, name: str) -> str:
    exceptions = json.loads((ROOT / 'tools/perf_exceptions.json').read_text())['intentional']
    return 'PERF_NAME = ' + json.dumps(name) + '\n' + perf_exception_lua(exceptions)


def skip_perf(scenario: Path, labels: dict, rom: Path) -> bool:
    return not labels or any(part in scenario.stem for part in ('subgame', 'portal', 'waldo', 'perf_watchdog'))


def skip_subgame(scenario: Path, labels: dict, rom: Path) -> bool:
    return scenario.resolve().parent != ROOT / 'tests' / 'subgames'


def subgame_tile_globals(rom: Path, name: str) -> str:
    return 'SUBTILE_NAME = ' + json.dumps(name) + '\n'


def bg_globals(rom: Path, name: str) -> str:
    import bg_census
    return bg_census.lua_globals(rom, name)


def ppu_globals(rom: Path, name: str) -> str:
    import ppu_policy
    return ppu_policy.lua_globals(rom, name)


def skip_ppu(scenario: Path, labels: dict, rom: Path) -> bool:
    generated_busy = (scenario.resolve() == ROOT / "build/busy_rooms_gen.lua" and bool(labels))
    return (not generated_busy and
            (scenario.resolve().parent not in (ROOT / "tests", ROOT / "tests/subgames")
             or scenario.stem == "ppu_watch"))


WATCHERS = (
    Watcher('chr_watchdog', 'chr_watchdog.lua', 'chrwatch', 'CHRWATCH', skip_z2, chr_globals),
    Watcher('chr_census', 'chr_census.lua', 'chrcensus', 'CHRWATCH', skip_z2, census_globals),
    Watcher('own_watchdog', 'own_watchdog.lua', 'own', 'OWNWATCH', skip_own, own_globals, opt_in=True),
    Watcher('perf_watchdog', 'perf_watchdog.lua', 'perfwatch', 'PERF_WATCH', skip_perf, perf_globals),
    Watcher("ppu_watch", "ppu_watch.lua", "ppu", "PPUWATCH", skip_ppu, ppu_globals, opt_in=True),
    Watcher('subgame_tile_watchdog', 'subgame_tile_watchdog.lua', 'subtile', 'SUBGAME_TILEWATCH',
            skip_subgame, subgame_tile_globals),
    Watcher('bg_census', 'bg_census.lua', 'bgcensus', 'BGCENSUS', skip_own, bg_globals, opt_in=True),
)


def prepare(scenario: Path, labels: dict, rom: Path, output: Path) -> tuple[str, list[str]]:
    script, suffixes = '', []
    for watcher in WATCHERS:
        # Also remove stale reports when disabled, so old FAILs cannot masquerade as a run.
        (output / f'{scenario.stem}-{watcher.suffix}.txt').unlink(missing_ok=True)
        prelude = watcher.prelude(scenario, labels, rom)
        if prelude:
            script += prelude + f"dofile(TEST_DIR..'/{watcher.lua}')\n"
            suffixes.append(watcher.suffix)
    return script, suffixes
