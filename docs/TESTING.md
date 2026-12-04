# Testing Barba: layers, timings and milestones

How the automated and human checks fit together, what each one catches, roughly how long it takes, and which
ones to run at each milestone. Command details live in `AGENTS.md` (commands), `docs/BUILD.md#full-suite`
(the runner) and `docs/TEST-PACK.md` (checkpoints and the watchdog/census reports).

Timings are wall clock on the producer's machine (Mesen 2.1.1, headless). "Measured" values come from
`build/suite-*/summary.json` and run logs from 2026-12-02/03; the rest are estimates.

## The layers

| Layer | Command | Catches | Time |
| --- | --- | --- | --- |
| Unit tests | `python -m unittest discover -s tests` | Broken tooling, protected CHR/OAM reservations reused, catalog/text tooling | ~1 min (est.) |
| Build guards | `python tools/build.py` (always on) | Writes over unexpected original bytes, overlapping patches, HUD pairs `$6E/$70` not vanilla, glyphs on town/HUD pairs, any recorded vanilla sprite pair changed (`chr_census.check_rom`) | 1–2 min per ROM (est.) |
| One scenario | `python tools/emulator_test.py tests/<x>.lua` | The behavior that scenario scripts (combat, bosses, towns, doors, audio, IRQ splits) | median ~5 s, max ~35 s (measured) |
| Full suite | `python tools/run_suite.py` | Regressions anywhere the ~127 scenarios reach | **~14 min** Mapper 176 (measured, #1244) |
| CHR watchdog | runs inside every Z2 scenario (`CHRWATCH=0` disables) | HUD meter tiles/sprites/pixels differing from vanilla; unknown R3 banks; glyphs on town sprites | included above |
| Subgame tile watchdog | runs inside every `tests/subgames/*.lua` (`SUBGAME_TILEWATCH=0` disables) | Mid-frame `$2007` writes during active rendering; blank active BG/SPR CHR tables | included above |
| Vanilla sprite census | runs inside every Z2 scenario | A sprite drawn by unchanged Zelda II code showing art that differs from the original source bank (the "fix one tile, stomp another" class) | included above (watchdog + census added ~40% to suite time) |
| Test packs | `python tools/create_test_pack.py --set <set> --force` (or `--force` for core) | Checkpoints that no longer generate or reload; many scenarios need them | ~8 s per set (measured, `world`), a few minutes for all 21 sets |
| Harness-driven checks | `tools/busy_rooms.py`, `tools/perf_stress.py run`, `darunia_exit`/`town_smoke` with `--rom` on the World pack ROM | Lag and HUD jitter in crowded rooms; town-only regressions | ~10–15 min (est.) |
| Checkpoint tour | `python tools/pack_tour.py` | Census/watchdog/perf watchdog over all 169 checkpoints (7 s each), i.e. rooms no scenario reaches | **~5 min** (measured) |
| Perf watchdog | runs inside every Z2 scenario (`PERF_WATCH=0` disables); exceptions in `tools/perf_exceptions.json` | Any enemy/projectile active on screen with no sprite for >120 frames (multi-second starvation; ordinary flicker passes) | included above |
| Headroom baseline | `busy_rooms` step of `run_suite.py` (`busy_rooms.py --perf`, baseline `tools/perf_baseline.json`, `--worst-case`, `--update-baseline --why`) | NMI p99/max creeping up (>5% or 500 cycles) or new lag per busy/movement room, before lag shows | inside the suite |
| Ownership watchdog | opt-in: `OWNWATCH=1 python tools/run_suite.py --timeout 150` (map `tools/ownership_map.json`, refresh `tools/ownership.py --update`) | Barba and vanilla code writing the same OAM slot in one frame; Barba writing vanilla RAM (or vanilla writing Barba RAM) the map doesn't grant | **~26 min** (measured, b260) |
| Frame diff | `run_suite.py --framediff-base <old.nes>` (or `tools/frame_diff.py`) | Any pixel change or desync over every checkpoint between two builds; reviewed changes recorded | **~8 min** (measured, 169 checkpoints) |
| Coverage | opt-in: `COVERAGE=1` on the suite/tour, then `tools/coverage_report.py` | Vanilla drawing/AI routines no scenario or checkpoint reaches (where to add checkpoints) | adds a few % |
| Census upkeep | `python tools/chr_census.py --update` / `--accept KEY --why "..."` / `--review` | Records newly seen vanilla pairs; deliberate art needs a written reason | seconds |
| MMC3 suite | `python tools/run_suite.py --rom build/z2-mmc3/barba.nes --label mmc3 --skip-packs` | Bugs only in the public no-portal Zelda II patch | **~8 min** (measured) |
| Subgames + sweeps | `tests/subgames/*.lua` on both mappers, scanline audit of standalone ROMs, deep graphics sweep over checkpoints | Subgame breakage, mid-frame `$2006/$2007` writes | ~15–30 min (est.) |
| Packaging | `python tools/package_bps.py --stage-release --write-manifest [--version vX]` | Patch/ROM hash mismatch, third-party ROM literals in public patches | a few minutes |
| Producer playtest | `play/cmd/*.cmd` F-key checkpoints | Feel, look, sound: what scripts can't judge | ~10 min per change |

### Known permanent "failures" in a plain suite run

`run_suite.py` reports these as FAIL on the combined ROM because they are driven by other tools or ROMs, not
because the game is broken: `state_pack`, `darunia_exit`, `town_smoke` (`busy_rooms` now runs via its driver
inside the suite; `perf_stress` is a helper). Verify them
with their own drivers (table above). Any other FAIL is real until explained.

Pack-dependent scenarios (e.g. `game_over_audio` needs `edges`) fail with a missing `.mss` error when the packs
for the current ROM digest were never generated. Generate every set first:
`python tools/create_test_pack.py --set <set> --force` for each set in `tools/checkpoint_sets.json`.

### Coverage limits

- The census only guards sprites that a scenario or checkpoint actually shows. Unreached rooms, enemies or effects
  are unguarded until a checkpoint shows them.
- Background (nametable) tiles are not census-checked, except the HUD.

### Test hardening status (2026-12-03, branch `test/hardening-integration`)

Merged: watcher registry (`tools/watchers.py`: one entry + one Lua file per passive check), ownership watchdog
(opt-in), perf watchdog + headroom baseline, frame diff, coverage. Still to build: background-tile census, PPU
timing, random-input play, extras. Release gate: every check reports zero findings on both ROMs. Open findings and
ownership-map gaps are listed in `docs/STATUS.md` (2026-12-03 hardening rerun).

## What to run at each milestone

1. **Every edit (2–5 min):** build, unit tests, the 1–3 scenarios for the area touched
   (`run_suite.py --only a,b,c`).
2. **Feature done, before commit (~25–40 min):** rebuild `play/`; unit tests; full Mapper 176 suite; regenerate the
   affected checkpoint set; producer playtest of that set.
3. **Merge to main / end of a batch (~1 h machine time):** step 2, plus all test packs, the harness-driven checks,
   the checkpoint tour, census `--update` (review anything new), and the MMC3 suite.
4. **Release candidate (~1.5–2 h machine time; 2–3 h+ with triage):** step 3 on the numbered release build
   (`build.py --release X`), plus compat rebuilds, subgame scenarios on both mappers, the scanline/graphics sweeps,
   packaging with the version, and freezing hashes. Then the producer's sign-off playtest.

Most of a release run's time is not the suite itself (14 min): it is packs, sweeps, the second ROM, reruns of
timeouts under CPU load, and explaining every FAIL.
