# Barba Edition Project Map

Quick-start orientation for any new conversation, regardless of which part of the repository the task touches.

## 1. What This Repo Builds

1. **Zelda II: Barba Edition (Combined Flagship — `NES 2.0 Mapper 176` / FK23C):**
   - `build/barba.nes` (mirrored to `play/barba-b<N>.nes` + `.bps`): Zelda II starring Barba, plus **Barba's Arcade** in Rauru (`room $1C`) and Hyrule discovery spots linking to all 8 active crossover subgames.
2. **Zelda II Standalone Compat (`Mapper 4` / MMC3):**
   - `play/compat/nes/barba-z2-compat-b<N>.nes` + `.bps`: Standalone Zelda II hack for standard MMC3 flashcarts/emulators (no embedded subgames).
3. **Custom-Mapper Flavors (`Mapper 3840` MMC3x & `Mapper 3841` MMCX):**
   - `play/flavors/nes/barba-mmc3x-b<N>.nes` and `play/flavors/nes/barba-mmcx-b<N>.nes` (built by `tools/build_flavors.py`, launched via `play/flavors/cmd/` using `.tools/mesen-custom/Mesen.exe`).
4. **8 Active Crossover Subgames (Flagship `176` + Standalone MMC3 `compat`):**
   - Built into `play/nes/<game>-b<M>.nes` and `play/compat/nes/<game>-compat-b<M>.nes` (with `.bps` patches under `play/bps/` and `play/compat/bps/`).
4. **Web Patcher & Review Dashboards (`web/`):**
   - Static web BPS patcher, release notes, and preview/review dashboards (`web/index.html`).

---

## 2. Active Subgames (v2.0)

| ID | Title | Base ROM (`roms/`) | Hyrule Spot | Reward (Spell / Gear) | Packer & Art Tools | Scenarios & Mesen Tests |
| --- | --- | --- | --- | --- | --- | --- |
| `waldo` | *Where's Barba?* | `waldo.nes` | Rauru — Barba's Arcade (`R$1C`, open) | `DECOY` / Waldo Hat | `tools/build_waldo.py`, `tools/pack_waldo.py` | `tools/scenarios/waldo_scenarios.lua`, `waldo_z2_scenarios.lua`, `tests/subgames/waldo_*.lua` |
| `f13` | *Friday the 13th: Barba Edition* | `f13.nes` | Mido — Bagu's Cabin (`R$18`) | `AXE` / Hockey Mask | `tools/f13_build.py`, `tools/pack_f13.py`, `tools/f13_barba_code.py`, `tools/f13_coven.py` | `tools/scenarios/f13_scenarios.lua`, `tests/subgames/f13_*.lua` |
| `feud` | *Barba's Beef* (*Family Feud*) | `feud.nes` | Saria — Mini-Arcade (`R$1B`) | `DOUBLE` / — | `tools/pack_feud.py`, `tools/feud_art.py`, `tools/feud_cast.py`, `tools/feud_engine.py`, `tools/feud_hooks.py`, `tools/feud_mmc3.py`, `tools/feud_wram.py` | `tools/scenarios/feud_scenarios.lua`, `tests/subgames/feud_*.lua` |
| `dk` | *Barba Kong* (*Donkey Kong*) | `dk.nes` | Ruto — Mini-Arcade (`R$19`) | `BARREL` / Red Necktie | `tools/pack_dk.py` | `tools/scenarios/dk_scenarios.lua`, `tests/subgames/dk_*.lua` |
| `smb` | *Super Barba Bros.* | `smb.nes` | East Hyrule — Ocean Island (`EH $07`) | `STAR` / — | `tools/pack_smb.py`, `tools/smb_art.py`, `tools/smb_barba.py` | `tools/scenarios/smb_scenarios.lua`, `tests/subgames/smb_*.lua` |
| `duck` | *Villager Hunt* (*Duck Hunt*) | `duck.nes` | Mido — Mini-Arcade (`R$36`) | `LOCK` / — | `tools/pack_duck.py`, `tools/duck_art.py`, `tools/duck_code.py` | `tools/scenarios/duck_scenarios.lua`, `tests/subgames/duck_*.lua` |
| `wheel` | *Wheel of Barba* (*Wheel of Fortune*) | `wheel.nes` | Nabooru — Mini-Arcade (`R$3B`) | `LUCKY` / — | `tools/pack_wheel.py`, `tools/wheel_art.py`, `tools/wheel_puzzles.py`, `tools/wheel_title_audio.py` | `tools/scenarios/wheel_scenarios.lua`, `tests/subgames/wheel_*.lua` |
| `snake` | *Barba Snake* (Original 2D MMC3) | `z2.nes` (font only) | Darunia — Mini-Arcade (`R$3C`) | `Serpent Fang` (`$63BB`, +4 HP/kill) | `src/snake.asm`, `tools/pack_snake.py`, `tools/snake_art.py` | `tools/scenarios/snake_scenarios.lua`, `tests/subgames/snake_*.lua` |

**Shared subgame infrastructure:**
- `src/waldo_portal.inc`: Host portal runtime in Zelda II (`PORTAL_BANK` PRG Bank 8 + Bank 6/2 trampolines).
- `tools/portal_pool.py`: `SUBGAME_POOL`, `CANDIDATE_DOORS`, `HYRULE_SPOTS_BY_SUBGAME`, `build/portal-manifest.json`.
- `tools/portal_transitions.py`: Shared wavy enter/exit transitions & APU mute for combined builds.
- `tools/subgame_pack.py` & `tools/create_subgame_pack.py`: Subgame checkpoint generator (`create_feud_pack.py`, `create_f13_pack.py`, `create_f13_z2_pack.py`, `create_waldo_pack.py`, `create_waldo_z2_pack.py`, `create_portal_door_pack.py`).

### Archived Subgames (Post-2.0)

Moved to [`archive/subgames/`](../archive/subgames/) during Phase 5 (`Build #825`) (later unarchived `smb` and `f13` for active development):
- `zelda` (*The Legend of Barba*), `mm2` (*Barba Man 2*), `mtpo` (*Barba's Punch-Out!!*).
- Their packers, scenario scripts, Lua tests, and web previews live under `archive/subgames/tools/`, `archive/subgames/tests/`, and `archive/subgames/web/`.

---

## 3. Repository Layout

| Directory | Contents |
| --- | --- |
| `src/` | 6502 assembly (`barba.asm`, `barba.cfg`, and feature `*.inc` files for Zelda II). |
| `assets/` | Authored JSON sprites/palettes (`assets/*.json`) and local `roar.wav` (gitignored). |
| `tools/` | Build scripts (`build.py`, `build_mmc3.py`), 6502 assembler (`asm6502.py`), asset compilers (`assets.py`, `boss_art.py`, `game_over_art.py`, `game_over_audio.py`, `roar_sample.py`), test runners (`emulator_test.py`, `create_test_pack.py`, `perf_stress.py`, `busy_rooms.py`), launchers (`launch.ps1`, `launch_subgame.ps1`, `generate_play_cmds.py`), release packaging (`package_bps.py`, `release_manifest.json`), and dashboards (`*_dashboard.py`). |
| `tools/scenarios/` | Lua state-builder scripts for Zelda II (`state_scenarios.lua`, `edge_scenarios.lua`, etc.) and subgame checkpoints. |
| `tools/dev/` | Developer inspection utilities (`inspect_chr.py`, `check_checkpoint_palettes.py`, `trail_candidates.*`). |
| `tests/` | Zelda II Mesen Lua scenarios (`tests/*.lua`), subgame Lua scenarios (`tests/subgames/*.lua`), and Python unit tests (`tests/unit/*.py`, `tests/test_dashboard.py`). |
| `play/` | Always-fresh playable ROMs, `.bps` patches, and `.cmd` launchers (`play/Play Barba.cmd`, `play/cmd/`, `play/nes/`, `play/bps/`, `play/compat/`). |
| `web/` | Public BPS patcher & review dashboards (`index.html`, `catalog.json`, `*_ui.js`, `*_data.js`, `previews/`). |
| `docs/` | Technical docs, shared Zelda II reference ([Z2-NES-REFERENCE.md](Z2-NES-REFERENCE.md), [SHARED-GOTCHAS.md](SHARED-GOTCHAS.md)), general NES guidebook ([NES-DEVELOPMENT-GUIDE.md](NES-DEVELOPMENT-GUIDE.md)), memory map, perf log, test pack guide, and `docs/archive/` for historical changelogs and audits. |
| `roms/` | User-supplied clean base ROMs (gitignored; never modified). |
| `build/`, `dist/`, `.tools/` | Generated build outputs, release zips, and downloaded `cc65`/Mesen (all gitignored). |

---

## 4. Common Task Quick-Start

- **Zelda II assembly / gameplay / rendering:**
  1. Read `docs/MEMORY-MAP.md` (free space + RAM/WRAM/OAM/CHR) and `docs/z2-bank-index.md` (`$ADDR` → disassembly lines in `.tools/z2disassembly/`).
  2. Edit `src/*.inc` and/or `tools/build.py` (always via `overlay.prg/put` with expected original bytes).
  3. Rebuild both `python tools/build.py` and `python tools/build_mmc3.py` (if compat-affected), run `python -m unittest discover -s tests` and relevant `python tools/emulator_test.py tests/<name>.lua`.
- **Subgame work (`waldo`, `f13`, `feud`, `dk`, `smb`, `duck`, `wheel`, `snake`):**
  1. Edit the game's `tools/pack_<game>.py` (and `tools/<game>_*.py` if any).
  2. Rebuild & refresh `play/` for **both** `176` and `mmc3`:
     `powershell -File tools/launch_subgame.ps1 -Game <game> -PrepareOnly` (and `-Mapper mmc3`).
  3. Run `tests/subgames/<game>_*.lua` via `tools/emulator_test.py` and unit tests.
  4. If combined portal behavior changed, also run `python tools/build.py`.
- **Launchers & Playtest Packs:**
  - Regenerate/check `.cmd` launchers: `python tools/generate_play_cmds.py` (or `--check`).
  - Regenerate Zelda II F1–F10 checkpoints: `python tools/create_test_pack.py --force` (or `--set <set>`).
- **Release Packaging & Web Patcher:**
  - `python tools/package_bps.py` builds `dist/` zips and updates `tools/release_manifest.json` / `web/`.
  - `python tools/build_dashboard.py` updates dashboard data in `web/`.
