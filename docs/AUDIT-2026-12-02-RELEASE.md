# Barba 2.0 pre-release audit — 2026-12-02 (afternoon)

Full-suite pass on combined Build #1216 (`9dc0e3b76d31`, Mapper 176) and standalone Zelda II MMC3 Build #1217
(`0693fc8a734b`). This follows [the morning audit](AUDIT-2026-12-02.md). New runner: `python tools/run_suite.py`
runs every top-level `tests/*.lua` scenario one at a time and grades the reports it writes (see
[BUILD.md](BUILD.md#full-suite)). Reports: `build/suite-176/`, `build/suite-mmc3/`, plus `*-rerun/` folders.

## Producer decisions (2026-12-02, in chat)

- `perf_arcade_spells` p2-decoy-hat (1 lag frame): **signed off**, ships as is.
- Three-barrel chase lag (58 of 455 frames): **deferred**, still an open gate.
- Arcade Hub F2 pause and Tricky Movement F2 playtests: **not played yet**, still owed.

## Results

| Pass | PASS | FAIL | Notes |
| --- | --- | --- | --- |
| Unit tests | 101 | 0 | `python -m unittest discover -s tests` |
| Mapper 176 #1216 | 117 of 124 | 7 | Re-verified afterwards: `busy_rooms` (driver), `darunia_exit` (World ROM), `perf_barrel_chase` (runner fix), `perf_stress` (driver, one case). `state_pack` is covered by the 22-set validation in `build/all-packs-1216.log`. Open: `perf_arcade_spells` (signed off), `town_smoke` (regression, below) |
| MMC3 #1217 | 83 of 124 (+3 after the test fixes below) | 25 | 15 pack-dependent scenarios skipped (no MMC3 packs). After triage, the rest are absent no-portal features (below). No gameplay bug was found, but the banner gap is a producer call |

### Mapper 176 failures, resolved as harness cases
- `busy_rooms`, `perf_stress` and `state_pack` are driven by `tools/busy_rooms.py`, `tools/perf_stress.py` and
  `create_test_pack.py`. They are not standalone scenarios. `busy_rooms.py` failed because its default list still
  named `movement/p2-floor`, which was removed from the movement set in `9749176`. **Fixed:** the default is now
  `busy/p2-crowded-floor`. The sweep passes: 0 lag, except 1 frame of 480 in New Kasuto, and `hudBad=0` everywhere.
- `darunia_exit` and `town_smoke` need `--rom` set to the World pack ROM. `darunia_exit` passes that way.
- `perf_barrel_chase`: the first runner draft gave a false FAIL by grading the previous scenario's report. Fixed
  in the runner, and the scenario passes.

### Regression: outdoor town chimney smoke no longer animates
- **Priority: P2.** `tests/town_smoke.lua` with the World pack ROM: Darunia detects both chimneys, but "smoke cycles
  through all 3 puff stages", "puffs rise vertically" and "combo banner active" all fail.
- Bisected over stored World packs, it last passed on `13ab00ab8065` (2026-11-28 16:29) and first failed on
  `b560a745aa6f` (2026-11-28 20:41). Every build since fails, including #1216. Not yet triaged: it may be
  a real smoke or combo regression, or test drift. The 11-24 perf audit's open question "restore town smoke or
  retire it?" is related.
- Next: a playtest look in Darunia (World pack F6), then bisect the 11-28 evening builds in code.

### MMC3 failures, resolved as test artifacts (fixed)
- `projectile_only` and `perf_meteor` filtered on `mapper.mmc3Registers6`, which Mesen exposes only for Mapper 176.
  Plain Mapper 4 uses `mapper.registers6`, so every shot was dropped (fire itself works: `combat`, `burst`,
  `extra_fire`, `perf_volley` and `meteor` pass on MMC3). Both scenarios now fall back to `registers6`, as do
  `perf_arcade_spells` and `perf_stress`. Both pass on MMC3, and `perf_stress.py run --states
  busy/p2-crowded-floor` still passes on #1216 (0 lag, `hudBad=0`).
- `roar_gameplay` read `build/sample-roar-params.inc` (combined, `ROAR_LENGTH = 130`), but the no-portal build's
  roar is 132. `emulator_test.py` now passes `ROM_DIR`, and `roar_gameplay`, `item_roar` and `fall_roar` read the
  params beside the ROM. All three pass on both ROMs.

### MMC3: features absent by design (`waldo_portal=False`)
- Arcade, portals and booths: `arcade_players`, `arcade_rauru_entry`, `arcade_sign_burn`, `arcade_signs`,
  `arcade_smoke`, `portal_new_games`, `subgame_rewards_e2e`, `subgame_rng`. Waldo hat and DECOY digit art:
  `downstab_hat`, `arcade_spells_p3`. `doors` and `arcade_rauru_entry` assume the Arcade at room `$1C`. Without
  portals, the Rauru `$02` page 1 door is the original game's house. `arcade_rauru_entry` reports the same two
  room transitions on the untouched `roms/z2.nes`, so this is vanilla behavior, not a broken door.
- Grepping every boss, hat and DECOY report for FAIL lines that don't name the banner, hat, DECOY, booth or Arcade
  found none.
- **The Vanquished banner and the Dark Barba defeat banner are not in the standalone MMC3 build.** No-portal
  builds use the `$FD31` Souls-bar split in place of the `$FC28` Souls + Vanquished + rug split, and skip the
  `VanquishedGate7`, `VanqLowHpGate7` and `DarkBarbaPreTriforce5` hooks (`tools/build.py`, `boss_meter == 'souls'`
  branch). So `carock`, `carock_reflect`, `gooma`, `helmethead`, `horsehead`, `lava_link_kill`, `rebonack`,
  `p6_rebonack` and `dark_link` fail only their banner checks. Nothing documents this, and the MMC3 build is the
  **public** Zelda II patch. **Producer question:** ship 2.0 without the banner in the public patch, or find room
  for it in the no-portal layout?

## Code-side gates closed

- **IRQs on the `NmiEndRestore6` bank-5 path** (12-01 code note): `IrqSetup6` always writes `$E000` first and has
  no arm branch for game mode 1 outside the title roar. A Mesen probe over the ending → New Game+ reload
  (`build/audit-nmi-bank5-irq.lua`) visited the path on 7 frames. It saw 0 IRQ-enable writes, 0 IRQs taken and
  6 disables. **Closed:** IRQs are disarmed there, so the missing `IRQ_GEN` retry is safe.
- **In-portal Start+Select return for DK, Duck and Wheel:** `subgame_rewards_e2e` now runs the silent-return
  negative case for Feud, DK, Duck and Wheel. That covers the APU mute, `$6804` left at 0 and the reward flag left
  locked. All 12 new checks pass on #1216. Waldo's return stays covered by `tests/subgames/waldo_*`. Timeout
  raised to 180 s.

## Release packaging (draft)

- `python tools/package_bps.py --stage-release --write-manifest` (no version, not published) refreshed
  `tools/release_manifest.json` to the current `play/` names: Z2 MMC3 `b1217`, `wheel-b72`, `wheel-compat-b73`,
  `waldo-compat-b75`. 11 patches in 3 collections. The third-party-literal audit passed. `dist/` is gitignored.
- The final manifest waits for `python tools/build.py --release 2.0.0`, the compat rebuild and both suite passes.

## Older producer questions still listed

- 11-22 audit §7: portals versus a single arcade house (likely answered by the Arcade), customizer Barba-only,
  public release goal (answered: yes), Old Kasuto/Palace 2 lag.
- 11-24 perf audit §6: tail versus enemies in crowds, sprite clouds in busy fights, town smoke restore or retire,
  where reclaimed cycles go.
