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
| Vanilla sprite census | runs inside every Z2 scenario | A sprite drawn by unchanged Zelda II code showing art that differs from the original source bank (the "fix one tile, stomp another" class) | included above (watchdog + census added ~40% to suite time) |
| Test packs | `python tools/create_test_pack.py --set <set> --force` (or `--force` for core) | Checkpoints that no longer generate or reload; many scenarios need them | ~8 s per set (measured, `world`), a few minutes for all 21 sets |
| Harness-driven checks | `tools/busy_rooms.py`, `tools/perf_stress.py run`, `darunia_exit`/`town_smoke` with `--rom` on the World pack ROM | Lag and HUD jitter in crowded rooms; town-only regressions | ~10–15 min (est.) |
| Checkpoint tour | `python tools/pack_tour.py` | Census/watchdog over all 161 checkpoints (7 s each), i.e. rooms no scenario reaches | **~5 min** (measured) |
| Census upkeep | `python tools/chr_census.py --update` / `--accept KEY --why "..."` / `--review` | Records newly seen vanilla pairs; deliberate art needs a written reason | seconds |
| MMC3 suite | `python tools/run_suite.py --rom build/z2-mmc3/barba.nes --label mmc3 --skip-packs` | Bugs only in the public no-portal Zelda II patch | **~8 min** (measured) |
| Subgames + sweeps | `tests/subgames/*.lua` on both mappers, scanline audit of standalone ROMs, deep graphics sweep over checkpoints | Subgame breakage, mid-frame `$2006/$2007` writes | ~15–30 min (est.) |
| Packaging | `python tools/package_bps.py --stage-release --write-manifest [--version vX]` | Patch/ROM hash mismatch, third-party ROM literals in public patches | a few minutes |
| Producer playtest | `play/cmd/*.cmd` F-key checkpoints | Feel, look, sound: what scripts can't judge | ~10 min per change |

### Known permanent "failures" in a plain suite run

`run_suite.py` reports these as FAIL on the combined ROM because they are driven by other tools or ROMs, not
because the game is broken: `busy_rooms`, `perf_stress`, `state_pack`, `darunia_exit`, `town_smoke`. Verify them
with their own drivers (table above). Any other FAIL is real until explained.

Pack-dependent scenarios (e.g. `game_over_audio` needs `edges`) fail with a missing `.mss` error when the packs
for the current ROM digest were never generated. Generate every set first:
`python tools/create_test_pack.py --set <set> --force` for each set in `tools/checkpoint_sets.json`.

### Coverage limits

- The census only guards sprites that a scenario or checkpoint actually shows. Unreached rooms, enemies or effects
  are unguarded until a checkpoint shows them.
- Background (nametable) tiles are not census-checked, except the HUD.

### In progress (2026-12-03): test hardening

Codex workstreams on `test/hardening-<id>` branches add more passive checks in the same style (proven on a
planted bug, clean on the current build, switchable by env var): OAM/RAM ownership watchdog (`own`),
build-to-build screenshot diff (`framediff`), unreached vanilla drawing code mapped to new checkpoints
(`coverage`), lag headroom baseline and worst-case injection (`perf`), then background-tile census (`bgcensus`),
PPU timing (`ppu`), random-input play (`monkey`) and extras. When merged, update this table.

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
