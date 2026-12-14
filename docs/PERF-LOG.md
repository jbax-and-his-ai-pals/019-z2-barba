# Barba Edition Performance Baselines

Build-specific NMI cycle, lag, and HUD-shift measurements. Append new runs here
(not `AGENTS.md`) so the system-prompt prefix remains cache-stable.

Game logic runs in NMI; >~29.7k cycles lags the next frame (`LateSplit` repairs overruns ending inside vblank). `BarbaLoadOk` uses `LOAD_LIMIT = 7` and caps queued shots at 2 live shots when `>= 4` enemies are active (1 on 6-Bot METEOR stress). All standard benchmarks below run at **0 lag, 0 late splits, 0 HUD shifts** unless noted:

- `perf_volley.lua` (Palace 1): idle `12,063 avg / 12,126 peak`; volley `15,169 avg / 21,048 peak` (`0/900` lag, `nearBudget(>27000)=0`). All-palace cloud build `2d40b69ecc96`, re-verified on directional cloud build `fd6de1641557`: idle `13,031 avg / 13,592 peak`; volley `16,357 avg / 21,570 peak`, with zero lag and zero frames above 27,000 cycles.
  - East Hyrule grass fix build `0833e6644899`: idle `13,061 avg / 13,622 peak`; volley `16,386 avg / 21,600 peak`, with zero lag and zero frames above 27,000 cycles.
  - Five-laugh combined build `022f24ad4c30`: idle `13,096 avg / 13,657 peak`; volley `16,422 avg / 21,635 peak`, with zero lag and no frames above 27,000 cycles.
  - One-shot laugh build `46657414e2ee`: idle `13,080 avg / 13,641 peak`; volley `16,406 avg / 21,620 peak`, with zero lag and zero frames above 27,000 cycles.
  - Palace roar build `60ca27e2ea8f`: idle `13,078 avg / 13,639 peak`; volley `16,404 avg / 21,617 peak`, with zero lag and zero frames above 27,000 cycles.
  - Full-head corridor crouch build `a5a1a3604885`: idle `12,809 avg / 13,370 peak`; volley `16,063 avg / 21,282 peak`, with zero lag and zero frames above 27,000 cycles.
- `perf_meteor.lua` (Palace 1): `13,262 avg / 15,117 peak` (`0/900` lag, 10 slams / 2 waves; MMC1 baseline, re-verified pass on MMC3).
- `perf_upward.lua` (6 active Bots): idle `22,866 avg / 23,113 peak`; upward `24,149 avg / 24,834 peak` (MMC1 baseline). Build `3a0a52742da5`: idle `23,811 avg / 24,560 peak`; upward `25,142 avg / 26,486 peak`, with `0/900` lag and no frames above 27,000 cycles.
  - Lava Link entrance build `e1951d664b8a` averaged 24,170 idle and 25,498 firing, peaking at 24,530 and 26,505 cycles respectively. The firing phase recorded `0/900` lag.
- `perf_lava.lua`: floor `15,800 avg / 16,573 peak`; lava `15,311 avg / 17,309 peak` (`0` lag; MMC1 baseline, re-verified pass on MMC3).
- `busy_rooms.py` (`--sets core,busy`, 480 frames/state): `old-kasuto` `28,492` work / `28,515` NMI max, `p2-crowded-floor` `28,213 / 28,236`, `p5-gooma-approach` `27,349 / 27,372`, `p3-ironknuckle-blocks` `24,391 / 24,414`.
- OAM build `ed8056d42c47` saves 352 cycles on each measured native OAM clear. Against `e69808fd18a1` on the same checkpoints, clear plus column clipping lowered NMI peaks from 29,367 to 28,815 in West grass and 29,163 to 28,571 in East grass, with zero lag and HUD shifts. On Busy Areas checkpoints with the trial trail, lag fell 38→30 in Old Kasuto, 7→4 on the Palace 2 crowded floor and 12→3 on the Gooma approach. Old Kasuto still had one HUD shift.
- Sampled build `b89eba77b414` recorded zero lag and no frames above 27,000 cycles in the 900-frame firing phases. Palace 1 volleys averaged 16,405 NMI cycles and peaked at 21,618. Upward volleys with six active Bots averaged 25,436 and peaked at 26,445. The Core and Busy Areas probe recorded zero late splits or HUD shifts, with lag in Old Kasuto (13 frames), the Palace 2 crowded floor (4), and the Gooma approach (1).
- Encounter trail build `8d22f92d7d1a`, compared with `46657414e2ee` from the same checkpoints: West grass peaks at `28,908` NMI cycles (+430) and East grass at `28,357` (+432), both with 0 lag frames and 0 HUD shifts over 460 sampled gameplay frames each. The medicine bridge and Myu cave also record 0 lag and 0 HUD shifts.
- Two-piece trail build `31abc7edf2ff` peaks at `29,140` NMI cycles in West grass (+232 from the single-piece trail) and `28,608` in East grass (+251). Both have 0 lag and 0 HUD shifts over 460 gameplay frames each. The medicine bridge, Myu cave and West water also record 0 lag and 0 HUD shifts.
- Wiggling trail build `60ca27e2ea8f` peaks at `29,154` and `28,623` in West and East grass, about 15 cycles over `5ff6e886a10f`. Both have 0 lag and 0 HUD shifts. Frames with any clipped scanline in the near torso column fell `68→32` in West grass and `152→125` in East grass (460 frames per fixture). The trail displaced no ordinary sprite in either trace.
- Trail-ahead-of-enemies build `1633f7138573` peaks at `29,338` and `29,136` in West and East grass (+19 and +347 from `27518df041f4`). Both have 0 lag and 0 HUD shifts over 460 frames each.
- Extra horizontal chunk build `032e6b5abb38` peaks at `29,557` in West grass (+219 from `1633f7138573`) and `29,344` in East grass (+208). Both have 0 lag and 0 HUD shifts over 1,275 and 1,539 gameplay frames. The 460-frame opt-in busy-room trials add 10 lag frames in Old Kasuto and two each on the Palace 2 crowded floor and Gooma approach.
- Enemy-priority build `7483ee3b9d96` peaks at `29,669` in West grass and `29,232` in East grass over the same 1,275 and 1,539 frames. Both have 0 lag, VBlank recoveries or HUD shifts. In West grass, grounded Bot and Bit columns with all scanlines within the eight-sprite limit rise from 454 to 1,066 of 1,071.
- Rotating trail priority build `95f9db389858` peaks at `29,713` in West grass and `29,271` in East grass over the same runs with 0 lag, VBlank recoveries or HUD shifts. In stationary F10 the longest opaque-row blackout drops from 224 frames to three for the outer torso and from 416 to three for the tip.
- The second torso was reverted after the producer's F10 playtest. Restored build `278787fe6a02` peaks at `29,368` and `29,167` in West and East grass over the same runs with 0 lag, VBlank recoveries or HUD shifts. See [Second horizontal torso trial](BREATH-IMPLEMENTATION.md#second-horizontal-torso-trial) for the variants and revisit conditions.
- The crouched trail floor anchor build `5fc45aab1fe4` peaks at `28,846` in West grass and `28,602` in East grass with 0 lag, late splits or HUD shifts over 480 gameplay frames per fixture.
- Curved join build `27518df041f4` peaks at `29,319` and `28,789` in West and East grass (+165 and +166 from `af2076011c88`). Both have 0 lag and 0 HUD shifts over 460 frames each. Near trail clipping drops `32→26` and `125→97` respectively. The trace found zero ordinary sprites displaced by the trail.
- Default body build `dc9c4a25a40a` runs the Palace 1 volley and six-Bot upward volley with zero lag over 900 firing frames each. Peaks are 22,139 and 27,067 NMI cycles respectively. The 460-frame Busy Areas runs match the prior trail trial's 30/4/3 lag frames in Old Kasuto, Palace 2 crowded floor and Gooma approach, with one HUD shift in Old Kasuto.
- Foot-level roar trail build `d4e161fea84f` runs the same volleys with zero lag over 900 firing frames each. Peaks are 22,143 and 27,070 NMI cycles respectively.
- Open-floor crouch bend build `738c88a87d95` runs both volleys with zero lag over 900 firing frames each. Peaks are 22,145 and 27,073 NMI cycles respectively.
- Palace drop roar build `a127c2f02bdc` runs the 900-frame Palace 1 volley with zero lag and a peak of 22,165 NMI cycles.
- Full-screen Lava Link entrance shake builds `dddb732f2677` and `6c26d7b68dc0` run the 900-frame Palace 1 volley with zero lag and a peak of 22,219 NMI cycles.
- Post-roar pause build `08fabb83c7f1` matches the 900-frame Palace 1 volley result of zero lag and a peak of 22,219 NMI cycles.
- Boss meter build `4756353e62d0` records zero lag in both 900-frame firing phases. Palace 1 peaks at 22,240 NMI cycles. The six-Bot upward volley peaks at 27,163 cycles, with 13 frames above 27,000.
- Ironknuckle rebound build `88ac352c576e` records zero lag over 900 firing frames each in Palace 1 and the six-Bot upward volley. NMI peaks are 22,240 and 27,163 cycles.
- Lava Link landing beat build `12ed5bd69207` records zero lag over the 900-frame Palace 1 volley, with a 22,267-cycle NMI peak.
- Rauru town dialogue + cloud fix (build #240): moved the bank-3 town dialogue Sprite-0 skip from `$B08F` to `$B089` (`JMP $B0AB`), eliminating the dead 1,696-cycle `LB08B` busy-wait loop on every dialogue frame and fixing the `0524=$0B` box-erase VBlank overrun (`>29,780` cycles -> `28,144` cycles, `0` lag frames in Rauru room 0 with Waldo hat + GODLIKE combo). Also hoisted `$0706` H-flip out of the `DrawPalaceClouds6` per-tile loop.
- Build #329 (restored `NmiRti` probe at `$C1B2`, single-pass `DrawTownSmoke2` `SMOKE_BANDS` histogram): `perf_volley.lua` `idle nmiAvg=14,268 / nmiMax=14,829`, `volley nmiAvg=17,554 / nmiMax=22,829` (`0` lag, `0` near-budget); `busy_rooms.py --sets busy` (480 frames/room): `old-kasuto` `46` lag / `33,006` NMI max (`hudBad=4`), `p2-crowded-floor` `15` lag / `33,571` NMI max (`hudBad=4`), `p5-gooma-approach` `10` lag / `31,843` NMI max (`hudBad=0`), `rauru` `0` lag / `28,496` NMI max (`hudBad=0`).
- Build #330 (freed Bank 6 space via `ComboDraw`/`ComboHide` compaction, moved `SariaTipPriority6` to `BANK6`, gated `DrawDownstabTailHop6` to skip Bank 3 round-trip on non-downstab frames): `perf_volley.lua` `idle nmiAvg=14,030 / nmiMax=14,591`, `volley nmiAvg=17,317 / nmiMax=22,592` (`0` lag, `-238` cycles/frame); `busy_rooms.py --sets busy` (480 frames/room): `p5-gooma-approach` `1` lag / `30,449` NMI max (`hudBad=0`), `old-kasuto` `43` lag / `32,751` NMI max (`hudBad=2`, `update=2,932`, `enemy=9,456`), `p2-crowded-floor` `31` lag / `35,043` NMI max (`hudBad=15`, `enemy=15,288`, `update=2,150`), `rauru` `0` lag / `28,220` NMI max (`hudBad=0`).
- Build #460 (table-driven `ComputeSoulsSteps` `SoulsMul2Div3Table` and 4x-unrolled table-driven `RemapBossSpr1` in `src/souls_boss_bar.inc`): Rebonack boss fight Mesen probe (`1,546` mounted frames, `300` dismounted frames): mounted `0` lag / `18,022` NMI avg / `28,633` NMI max (down from `14` lag / `31,522` max); dismounted `2` lag / `25,701` NMI avg / `30,868` NMI max (down from `65–98` lag / `36,588` max).
- Build #460 audit (`126adc4210e2`, no game changes; [archive/PERF-AUDIT-2026-11-24.md](archive/PERF-AUDIT-2026-11-24.md)): `perf_volley` idle `14,216 avg / 14,777 peak`, volley `17,504 / 22,783` (`0` lag); `perf_upward` idle `25,244 / 25,715`, upward `26,583 / 27,652` with `268/900` frames above 27,000 (`0` lag); `perf_meteor` `15,678 / 18,239`; `perf_lava` floor `18,621 / 20,266`, lava `17,859 / 21,902`. `busy_rooms.py --sets busy --frames 480`: `old-kasuto` `37` lag / `32,734` (`hudBad=4`), `p2-crowded-floor` `13` / `33,529` (`hudBad=7`), `p5-gooma-approach` `6` / `31,672`, other busy rooms `0` lag. New `tools/perf_stress.py matrix` (aggressive autopilot, 64 side-view checkpoints × 2-3 runs × 360 frames): only Old Kasuto lags regularly (`74/1,080`, peak `44,220` from the chimney scan); heavy frames (≥25k) average `27,519` cycles, of which vanilla code `14.2k`, OAM shadow + priority `2.5k`, town chaos `1.6k`, bank switching `1.4k`, body `1.2k`, fire `1.1k`, sprite clouds `0.9k`, tail `0.85k`. Marginal costs: live shot ~`1,110`, enemy ~`1,650`, enemy projectile ~`750`, sampled roar ~`340`. Real boss fights with B every 6 frames (`perf_stress.py overlay --fire 6`): Rebonack `8` lag / `2,766` frames, peak `39,637` (`3.8k` in `ExtraCollision` record swaps, `2.5k` bank switching); Horsehead `28,379`, Helmethead `28,631`, Gooma `27,492`, Carock `25,010`, Dark Barba `25,934`, Lava Link `29,440` peaks with `0` lag.
- Build #486 (`abc8a1c99b4e`, perf-audit fixes): moved Waldo portal melt/restore (`BarbaWaldoEnter2`, `BarbaWaldoRestore2`, `BarbaMelt2`, `BarbaWipeIn2`) and Mode-9 overworld scenery scan (`ScanOwScenery2`) to `BANK2_SMOKE`, inlined `HeadColumnFirst6`, unrolled `CopyOamShadow6` 8×, added an on-screen fast path + shared `CLOUD_OAM_START` (`$64F4`) backward scan and `>= 4` hostile-enemy gate in `DrawPalaceClouds6`, skipped Bank 3 trail hop on normal gameplay (`EncounterTorsoHop6` → `DrawEncounterTorso` → `DrawEncounterTrailSprites6` in `BANK6`), skipped `TownSmokeHop6` when `SMOKE_COUNT == 0` (chimneys scanned on Mode-9 load in `ScanTownSmoke2`, `SMOKE_BANDS` moved to `$6700`, trail placed behind enemies), gated block/burn checks (`BarbaBlockSlot`/`BarbaExtraBlocks`) to every other frame per shot, tightened `ComboDraw` Row 1 and `ScorchRun` (1 flame slot/frame). `perf_volley.lua` idle `14,129 avg / 14,691 peak`, volley `17,129 avg / 22,278 peak` (`0` lag, `0` near-budget); `perf_upward.lua` idle `25,095 avg / 25,453 peak`, upward `26,282 avg / 27,386 peak` (`0` lag, `22/900` frames >27,000, down from `268`); `perf_stress.py` `busy/old-kasuto` (`1,080` frames): **`0` lag**, `22,549` avg / `25,978` p95 / `28,174` peak (`11` >27k, `hudBad=0`); `busy_rooms.py --sets busy --frames 480`: `old-kasuto` `37→1` lag / `30,569` NMI max (`hudBad=0`), `p2-crowded-floor` `13→8` lag / `32,747` NMI max (`hudBad=4`), `p5-gooma-approach` `6→1` lag / `30,447` NMI max (`hudBad=0`), other 7 busy rooms `0` lag.
- Build #701 (fireball distance `VOLLEY_LIFE = $3F` / 63 updates = 124 px, `BarbaLoadOk` 2-shot cap raised to `>= 4` enemies): `perf_volley.lua` idle `14,133 avg / 14,695 peak`, volley `18,385 avg / 26,552 peak` (`0` lag, `0` near-budget); `perf_upward.lua` idle `25,099 avg / 25,457 peak`, upward `26,286 avg / 27,389 peak` (`0` lag, `23/900` >27,000).
- Build #713 (`b747930ede5f`, overworld `$E001` RLE bank-swap removal): 1,970-frame West Hyrule walk + fire probe (`ow_perf_probe.lua`): before `93` lag / `93` missed sound frames (`13,456` avg / `57,239` max, `103` >27k, `93` >29.78k); vanilla `roms/z2.nes` `51` lag (`8,175` avg / `44,146` max); after `0` lag / `0` missed sound frames (`11,829` avg / `18,401` p95 / `23,117` p99 / `24,371` max, `0` >27k). `perf_volley.lua` idle `14,250 avg / 14,812 peak`, volley `18,501 avg / 26,669 peak` (`0` lag, `0` near-budget).
- Build #755 (`bc9f42a81097`, `BarbaLoadOk` `LOAD_LIMIT = 6` with first-shot `$01 == 0` bypass, plus dimmed `CaveLightPalettes` max `$16`): `perf_stress.py` on `fireballs/fb-dark-grotto` (3 phases × 360 frames): peak NMI dropped `29,547 -> 28,798` (`>27k` frames `15 -> 6`, `0` lag, `0` HUD shifts). `perf_volley.lua`: idle `14,279 avg / 14,841 peak`, volley `18,431 avg / 26,138 peak` (`0` lag, `0` near-budget). `perf_upward.lua`: idle `25,246 avg / 25,606 peak`, upward `26,435 avg / 27,540 peak` (`0` lag).
- Build #778 (`5bfe53b7e495`, `EnemyFireGateway` Bank 7 native pass + `ShieldFireGateway` `$C8/$C9` fast-return + `ExtraCollision` lazy `$10/$11/$8E` save + `ldy #$00; jsr $E498` slot-0-only check + `BarbaExtraUpdate` cleanup):
  - `perf_stress.py --sets fireballs --phases 3`: **`0` lag across all 10 checkpoints (10,800 frames)**, `0` HUD shifts; `fb-p6-lava-ledge` `1 -> 0` lag (peak `30,620 -> 29,784`), `fb-dark-grotto` peak `28,963 -> 27,824` (`>27k` `6 -> 3`), `fb-p3-blocks` peak `27,252 -> 26,943`, `fb-p2-crowd` avg `24,564 -> 24,232` (`>27k` `45 -> 38`).
  - `perf_stress.py --sets busy --phases 3`: **`0` lag on 9/10 checkpoints** (`p1-horsehead-approach` lag `9 -> 3`, `>27k` `135 -> 66`, p95 `28,023 -> 27,196`, peak `31,418 -> 30,969`; `p5-gooma-approach` `0` lag, peak `29,786 -> 29,652`).
  - `perf_volley.lua`: idle `14,295 avg / 14,857 peak`, volley `18,271 avg / 25,359 peak` (`-779` cycle peak vs Build #755, `0` lag, `0` near-budget); `perf_upward.lua`: idle `25,276 / 25,636`, upward `26,465 / 27,570` (`0` lag); `perf_meteor.lua`: idle `14,357 / 14,919`, meteor `16,321 / 19,039` (`0` lag); `perf_lava.lua`: floor `18,639 / 20,133`, lava `17,831 / 21,983` (`0` lag).
- Build #803 (`c47fb03d53ce`, Phase 1 finish: unified 10-subgame rewards + RA telemetry `$6800-$683F` + `DrawTie4`/`DrawBelt4` fix + `BarbaExtraUpdate` `@kill_slot` OAM hide): `perf_volley.lua` idle `14,316 avg / 14,877 peak`, volley `18,297 avg / 25,383 peak` (`0` lag, `0` near-budget); `perf_upward.lua` idle `25,296 / 25,654`, upward `26,485 / 27,592` (`0` lag, `79` >27k, `25` upward shots, `1,199` 6-enemy frames); `perf_meteor.lua` idle `14,378 / 14,940`, meteor `16,344 / 19,061` (`0` lag, `10` slams, `19` waves); `perf_lava.lua` floor `18,660 / 20,153`, lava `17,866 / 22,005` (`0` lag).
- Build #812 (`94327a38247b`, **Phase 2 — Zero-Lag Performance & Flicker Pass**):
  - **Core NMI optimizations:** PPU buffer-0 starvation yield in `SoulsBossBar1` (`$0301 >= $0E`, eliminating `hudBad=11` on `boss-dark-link` and `ovf-rebonack`) + boss-specific 4x-unrolled `RemapBossSpr1` (`src/souls_boss_bar.inc`); fixed-bank `$E62A` `ShieldFireGateway` fast path + `$E646` `ShieldReboundGateway` + `$D346` single-read `DmcPadRetry0` fast path + `$C1CD` redundant `SwapToPRG0` removal (`src/barba.asm`, `tools/build.py`); lazy `$0B` save & `ExtraShieldOne0` (`src/extra_fire.inc`); WRAM metatile pre-check in `BarbaBlockRun` (`src/blocks.inc`); `BarbaLoadOk` enemy-projectile discount `floor(eshots/2)` with preserved caller `Y` (`src/breath.inc`); `BarbaPickup` `$A1` check ahead of `$B6` (`src/stomp.inc`); fast ticking-bitmask early-out (`$7B` / `$01`) in `ArcadeSpellHook0` & `ArcadeTick2` with expiry bit clearing (`src/arcade_spells.inc`); unrolled `NmiRng6` & `HeadMoveToY6`, cached `IS_CLOUD_ROOM` (`IsSpriteCloudRoom6`), `$C4` head column priority promotion in `HeadColumnFirst6`, behind-BG `DrawPalaceClouds6` placed before foreground tail (`src/scanline_irq.inc`), fast 2/4-piece trail paths + non-town outer-tip crowd trimming (`$0E/$0F = $F8` when `>= 6` overlapping scanline sprites) in `DrawEncounterTrailSprites6` (`src/encounter_trail.inc`) and `DrawDarkTrail4` (`src/palace_roar.inc`).
  - **`perf_stress.py matrix` (62 side-view scenes):** **`lag=0` and `hud=0` across all 62 scenes!** Global peak `29,026` (`movement/west-grass`). Key drops vs Build #803 pre-pass baseline: `endgame/east-grass` `lag 4->0` (`peak 31,734->28,346`, `>27k 24->10`), `palaces/p1-before-boss` `lag 3->0` (`peak 30,987->28,302`, `>27k 52->9`), `busy/p1-horsehead-approach` `lag 3->0` (`peak 30,987->28,395`, `>27k 70->12`), `busy/p5-gooma-approach` `0` lag (`peak 29,673->27,919`, `>27k 44->8`), `busy/p2-crowded-floor` `0` lag (`peak 27,708`, `>27k 6`), `busy/old-kasuto` `0` lag (`peak 28,456`, `>27k 15`), `palaces/p4-entrance` `0` lag (`peak 28,603`, `>27k 19`), `bosses/boss-dark-link` `hud 11->0` (`peak 26,042->25,507`).
  - **`perf_stress.py overlay --fire 6 --profile rebonack` (`ovf-rebonack`, 3,446 frames):** **`lag=0` (was `44` / 3,047), `hudBad=0` (was `11`), `wallAvg=19,951` (was `20,277`), `wallMax=29,643` (was `33,907`), `over27k=21` (was `278`), `framesDrop=875` `25.4%` (was `1,371` `45.0%`), `dropBarbaFrames=636` (was `1,167`).**
  - **`busy_rooms.py --sets busy,movement,endgame --frames 480`:** `RESULT PASS`, `hudBad=0` across all 29 runs, `lag=0` on 28/29 (`busy/p2-crowded-floor` & `movement/p2-floor`: `lag 1->0, nmiMax=29,400`, `busy/p5-gooma-approach`: `lag 1->0, nmiMax=29,197`, `busy/old-kasuto`: `0` lag / `28,823`, `busy/p1-horsehead-approach`: `0` lag / `26,386`; `endgame/east-grass` hit one 2-frame RNG burst `nmiMax=31,282` while its 3-phase matrix run was `0` lag / `28,346`).
  - **`ow-stress` (`world/death-mountain`, `ngplus/ng-west-mountains`):** `RESULT PASS`, `world/death-mountain` `0` lag (`wallMax=14,946`, `0` >27k); `ngplus/ng-west-mountains` `wallAvg=11,456..11,909` (`0` lag on clean pass, 3-frame melt transition burst in passes `#0/#1`).
  - **Core benchmarks (`Build #812`):** `perf_volley.lua` idle `14,061 avg / 14,623 peak`, volley `17,725 avg / 24,614 peak` (`0` lag, `0` >27k); `perf_upward.lua` idle `24,837 / 25,195`, upward `25,905 / 26,846` (**`nearBudget(>27000)=0`, down from `79` in #803**, `0` lag, `maxSpritesOnLine=7`); `perf_meteor.lua` idle `14,123 / 14,685`, meteor `15,598 / 17,954` (`0` lag, `10` slams, `19` waves); `perf_lava.lua` floor `18,393 / 19,886`, lava `17,644 / 22,111` (`0` lag).
  - **`perf_arcade_spells.lua` (90 frames/case, `lag=0, late=0, hudBad=0` on all 16 cases):**
    - `p2-crowded-floor`: `idle` `23,397 / 27,172` (`tickHits=0`), passive (`DOUBLE`/`LUCKY`/`HEAVY`) `23,397 / 27,172` (`tickHits=0`), `DECOY` `24,261 / 28,036` (`89`), `AXE` `24,255 / 27,972` (`89`), `BARREL` `24,304 / 28,029` (`89`), `STAR` `22,502 / 23,978` (`89`), `LOCK` `23,880 / 27,289` (`89`), `BLADE` `23,680 / 27,443` (`89`), `CLOCK` `22,708 / 26,765` (`89`).
    - `p5-gooma-approach`: `idle` `22,641 / 25,855` (`0`), passive `21,947 / 25,770` (`0`), `BARREL` `23,328 / 26,870` (`89`), `CLOCK` `20,428 / 24,038` (`89`).
- Build #838 (`01800be27ca9`, pre-2.0 release perf sweep across Zelda II, `barba-z2-mmc3`, and all 5 active subgames):
  - **Zelda II (`build/barba.nes`):** `perf_volley.lua` idle `14,068 / 14,630`, volley `17,732 / 24,620` (`0` lag, `0` >27k); `perf_upward.lua` idle `24,844 / 25,203`, upward `25,912 / 26,854` (`0` lag, `0` >27k, `maxSpritesOnLine=7`); `perf_meteor.lua` idle `14,130 / 14,692`, meteor `15,605 / 17,960` (`0` lag); `perf_lava.lua` floor `18,800 / 19,981`, lava `17,803 / 22,996` (`0` lag); `perf_arcade_spells.lua` `16/16 PASS` (`lag=0, late=0, hudBad=0`).
  - **`busy_rooms.py --sets busy,movement,endgame --frames 480`:** `RESULT PASS`, `hudBad=0` across all 29 scenes, `lag=0` on 28/29 (`endgame/east-grass` `lag=7, nmiMax=31,762` on standing RNG burst).
  - **`perf_stress.py run --sets busy,endgame,bosses,fireballs --phases 3 --tag rel-z2` (37 scenes, 111 cases, 44,400 frames):** `RESULT PASS`, `lag=0` and `hudBad=0` on 36/37 scenes (`busy/p5-gooma-approach` `1/1,080` lag frame / `hudBad=1` on `#1`, `p95=26,790`).
  - **`barba-z2-mmc3` (`build/z2-mmc3/barba.nes`):** `perf_volley.lua` idle `13,894 / 14,456`, volley `17,558 / 24,447` (`0` lag, `0` >27k); `perf_upward.lua` idle `24,670 / 25,028`, upward `25,738 / 26,680` (`0` lag, `0` >27k, `maxSpritesOnLine=7`).
  - **Active 2.0 Subgames (primary + `-compat` MMC3, instrumented over gameplay Lua tests):** `0` lag frames across all 10 ROMs — `dk` / `dk-compat` (`1,130` frames), `duck` / `duck-compat` (`3,817` frames), `feud` / `feud-compat` (`5,884` / `5,791` frames), `waldo` / `waldo-compat` (`2,117` frames), `wheel` / `wheel-compat` (`2,514` / `2,541` frames, `maxSpritesOnLine=7`, `0` frames >8 sprites/line).
- Build #941 (`583e65faba63`, Rebonack dismount lag fix): unrolled the 4-byte OAM swap in `TrailOddSwap2` (`src/encounter_trail.inc`), skipped `BarbaNativeBlocks` / `BarbaExtraBlocks` during locked boss fights (`$0728 != 0`) and removed a duplicate `BarbaExtraEnsure` call in `BarbaBlocks` (`src/blocks.inc`), and lowered `BarbaLoadOk`'s 2-shot cap from `>= 4` to `>= 3` weighted enemies (`src/breath.inc`, capping 3-enemy dismount + horse at 2 live fireballs until the horse leaves).
  - `perf_stress.py overlay rebonack --fire 6`: `ovf-rebonack` (`4,167` frames) dropped from `lag=2, wallMax=30,538` to **`lag=0, wallMax=29,733`** (`wallAvg=20,531`, `hudBad=0`).
  - `perf_volley.lua`: idle `14,479 avg / 14,869 peak`, volley `17,529 avg / 22,262 peak` (`0` lag, `0` >27k); `perf_upward.lua`: idle `25,335 / 25,955`, upward `26,439 / 27,646` (`0` lag, `maxSpritesOnLine=7`).
- Build #955 (`e3c32060794a`, mid-OAM `FinishBossOam6` VBlank overrun guard + `RemapBossSpr1` hidden-OAM skip):
  - `perf_stress.py overlay rebonack --fire 4`: `ovf-rebonack` (`3,808` frames) `wallAvg=20,010, wallMax=30,733, lag=2, hudBad=0`.
  - `perf_volley.lua`: idle `14,488 avg / 14,875 peak`, volley `17,538 avg / 22,270 peak` (`0` lag, `0` >27k).
- Build #968 (`b16a648002d9`, multi-point `NmiRng6`/`CopySceneOam6` VBlank overrun guards + `CopyBossOamShadow6` 128-byte direct remap + single-hop Bank-2 `DrawSceneSprites2` / `TrailOddPlace2` + inlined `$850C` terrain thresholds):
  - `perf_stress.py overlay rebonack --fire 6` (`ovf-rebonack`, `4,167` frames): **`lag=0`**, `wallAvg=19,802`, `wallMax=29,125` (down from Build #961 `lag=1, wallMax=30,218, over27k=94`), **`over27k=8`**, `hudBad=0`, `nested=0`.
  - `perf_stress.py overlay p6_rebonack --fire 6` (`ovf-p6_rebonack`, `2,184` frames): `lag=3` (down from #965 `4`), `wallAvg=19,772`, `wallMax=32,009`, `over27k=88` (down from #965 `103`), **`hudBad=0`**, heavy avg `27,660` cyc/frame (Build #966 equivalent, down `631` from #965 `28,291`).
  - Scratch `p6_reb_downstab.lua` (Palace 6 Rebonack with Downward Thrust unlocked, jump + Downstab + 6-frame fire, `2,184` frames): `lag=1`, `wallAvg=19,613`, `wallMax=30,887`, `over27k=39`, **`hudBad=0`**, `nested=0`.
  - `perf_volley.lua`: idle `14,017 avg / 14,839 peak`, volley `17,092 avg / 22,226 peak` (`0` lag, `0` >27k); `perf_upward.lua`: idle `24,865 / 25,386`, upward `25,969 / 27,078` (`0` lag, `3` >27k, `maxSpritesOnLine=7`). On Build #966 (`957d5da4466b`, identical code pre-stamp): `perf_meteor.lua` `14,079/14,901` idle, `15,736/18,574` meteor (`0` lag); `perf_lava.lua` `18,375/20,119` floor, `17,729/21,944` lava (`0` lag).
- Build #997 (`016b2a6bd36a`, Mounted/Dismounted Rebonack single-pass `$EF11`/`$E617`, `CheckSoulsBossIrq6` Bank-6 fast path, `CopyBossOamShadow6` entry/midpoint overrun guards & odd-only `$F5` check, `NmiEndRestore6` `bit $2002` guard):
  - `perf_stress.py run --states bosses/boss-rebonack --phases 3 --frames 1800`: `#0` `lag=0 wallAvg=19,292 wallMax=27,978 over27k=2` (down from #988 `lag=1 wallMax=30,670 over27k=46`), `#1` `lag=0 wallAvg=18,129 wallMax=26,272 over27k=0` (down from `28,770`), `#2` `lag=0 wallAvg=19,118 wallMax=27,911 over27k=8` (down from `lag=1 wallMax=30,553 over27k=82`); `hudBad=0, nested=0` across all `5,400` frames.
  - `perf_stress.py overlay rebonack --fire 6` (`ovf-rebonack`, `4,047` frames): **`lag=0`**, `wallAvg=19,224`, **`wallMax=26,936`** (down from #988 `29,165` / #968 `29,125`), **`over27k=0`**, `hudBad=0`, `nested=0`.
  - `perf_stress.py overlay p6_rebonack --fire 6` (`ovf-p6_rebonack`, `2,098` frames): **`lag=0`** (down from #988 `lag=3, nested=2`), `wallAvg=19,340`, **`wallMax=29,418`** (down from `32,050`), `over27k=54`, `hudBad=0`, `nested=0`.
  - `perf_volley.lua`: idle `14,076 / 14,895`, volley `17,152 / 22,289` (`0` lag, `0` >27k); `perf_upward.lua`: idle `24,924 / 25,442`, upward `26,027 / 27,133` (`0` lag, `3` >27k, `maxSpritesOnLine=7`).
- Build #1057 (`564c60d47e16`, BARREL busy-room CPU optimization):
  - `TickBarrel2` (`src/arcade_spells.inc`) skips `TickBarrelStep8` bank switches + `SwapBarrelSlot8` for empty slots; `CheckBarrelWall8` short-circuits on `Y+4` wall / `X+3` floor, skips redundant same-tile `$EAE8` lookups (`Y & $0F < 5`, `X & $0F < 4`), and skips floor probes when `FALL < 0`; `BarbaBlocks` (`src/blocks.inc`) + `BarbaBarrelFind8` alternates top/bottom leading-edge corner (1 far call/frame instead of 4).
  - `perf_arcade_spells.lua` (`tickHits=88/85` full-run): `p2-barrel` `lag 40->1`, `nmiAvg 30,859->26,263` (`-4,596`), `nmiMax 32,187->30,573`; `p5-barrel` `lag 40->4`, `hudBad 1->0`, `nmiAvg 31,797->27,448` (`-4,349`), `nmiMax 34,026->30,899`.
- Build #1068/#1070 (`a5cbdcd11b51` / `ce2474b2ee0d`, DECOY digit R4 variant banks + XP popup check in `DecoyPickSv8`, one-shot `DecoyChrApply6` R4 write in VBlank):
  - `perf_arcade_spells.lua` `p2-decoy`: `nmiAvg 25,904 -> 26,086` (`+182`), `nmiMax 30,399 -> 30,581`, `lag 1 -> 1`; #1070 identical within 1 cycle (baseline = unchanged HEAD `9749176` built in a scratch worktree, same run). Other cases match HEAD within 10 cycles (`p2-barrel` `lag=1`, `p5-barrel` `lag=4` are pre-existing). Outside DECOY the only added per-frame cost is the `DECOY_R4_WANT` test in VBlank (~7 cycles).
- Combined LOCK and Arcade fixes (`637696672425`), `perf_arcade_spells.lua`: `p2-lock` averaged 25,383 NMI cycles and peaked at 28,695, with 0 lag, late splits, or HUD shifts. The probe reproduced the existing `p2-decoy` (1), `p2-barrel` (1), and `p5-barrel` (4) lag counts. All three had 0 HUD shifts.
- Build #1079 (`ee8451ab2426`), `perf_arcade_spells.lua`: Palace 2 DECOY averaged 26,110 NMI cycles and peaked at 30,605. With the Waldo Hat equipped on Barba and the decoy, it averaged 26,594 and peaked at 30,655. Each 90-frame case had 1 lag frame, 1 late split, and 0 HUD shifts. The two BARREL cases reproduced their previous lag counts of 1 and 4.
- Build #1085 (`41b9071b3059`), `perf_arcade_spells.lua`: Palace 2 DECOY averaged 26,113 NMI cycles and peaked at 30,614. With the hat equipped and the head columns promoted in OAM, it averaged 26,732 and peaked at 30,798. Both DECOY cases still had 1 lag frame, 1 late split, and 0 HUD shifts. BARREL still had 1 and 4 lag frames in Palaces 2 and 5.
- Build #1089 (`388523666511`), `perf_arcade_spells.lua`: Palace 2 DECOY averaged 26,360 NMI cycles and peaked at 30,652. With the Waldo Hat equipped it averaged 26,986 and peaked at 31,418. Both DECOY cases retained 1 lag frame, 1 late split, and 0 HUD shifts. The BARREL cases retained their previous lag counts of 1 and 4.
- Build #1094 (`a5dabe4383e5`), `perf_arcade_spells.lua`: with full trails and torso sharing, Palace 2 DECOY averaged 26,512 NMI cycles and peaked at 31,012. The hat case averaged 27,171 and peaked at 31,814. Each case recorded 2 lag frames, up from 1, and 0 HUD shifts. BARREL retained 1 and 4 lag frames in Palaces 2 and 5. `perf_lava.lua` recorded 0 lag on both the dry floor (18,369 average, 19,986 peak) and lava (17,832 average, 21,920 peak).
- Build #1098 (`caa24f2bdd40`) computes the decoy's screen-relative X, facing table, and sprite attributes once per frame. The seven body sprites share those values. `perf_arcade_spells.lua` now also probes both Ironknuckle checkpoints with the Waldo Hat, DECOY, and repeated breath inputs.
  - In Palace 5 before Gooma, missed frames fell from 12 to 9 over 90 frames versus Build #1096. Average and peak NMI cycles fell from 28,452 / 31,901 to 28,227 / 31,739. Both runs recorded zero HUD shifts.
  - Palace 3 stayed at zero missed frames (23,972 / 28,200 to 23,744 / 27,973 cycles). Palace 2 DECOY went from two missed frames to one, and the Palace 2 hat case stayed at two. The two BARREL cases still missed one and four frames.
- With the wider DECOY hitbox, Build #1103 (`ca66f18a8a61`) repeated the #1098 missed-frame counts in `perf_arcade_spells.lua`: Palace 2 DECOY 1, Palace 2 with the hat 2, Palace 3 with the hat 0, and Palace 5 with the hat 9. The BARREL cases still missed 1 and 4 frames. All cases recorded zero HUD shifts.
- Build #1107 (`79a56f51e563`) moves the LOCK reticle to the front of DMA OAM. The Palace 2 LOCK case in `perf_arcade_spells.lua` averaged 25,980 NMI cycles and peaked at 29,407, with zero lag, late splits, or HUD shifts across 90 frames. The DECOY and BARREL cases repeated the #1103 lag counts.
- **West Hyrule forest encounter (Overworld F7, 2026-11-30, probe ROM `718e835d6715`, same code as Build #1125 apart from the splash tiles).** 1,780 frames per run, `busy_rooms.lua` counters, fire every 240 frames so Moblins and Deelers pile up, the spell re-cast every 600 frames:

  | Spell | Lag frames | Frames over 27k | Peak NMI |
  | --- | --- | --- | --- |
  | none | 2 | 102 | 30,352 |
  | LUCKY | 2 | 102 | 30,350 |
  | DOUBLE | 4 | 128 | 30,749 |
  | DECOY | 7 | 53 | 32,021 |
  | LOCK | 12 | 162 | 31,792 |
  | BARREL | 17 | 146 | 33,459 |

  - Room 39 with no trees (East layout) peaks at 24-27k, and East grass at 28-32k.
  - The enemy update averages about 2,000 cycles each for a Dumb Moblin (`$22`, peak 6,392) and a Deeler (`$0D`). Mostly this is native draw and collision code (`$F1B5-$F2CE` sprite draw alone is 24% of enemy-update instructions).
  - **Largest Barba-only cost in the enemy loop:** the DECOY aggro hook at `$DC93`. It runs `FarCall0(DecoyTargetX0)`, which hops on to bank 8, for every face-Barba check, even when DECOY is not cast. Each call costs about 170 instructions (~450 cycles) against 12 for the native code. That is about 11% of enemy-update time, ~1.3k cycles on peak frames.
  - Precomputing the target once per frame in `BarbaPreEnemy` (`$D4FE`, which runs just before the enemy loop) would remove those calls. It needs about 28 bytes in bank 0, and bank 0 has only 2-5 byte scraps free.
  - Other per-frame Barba costs on forest peaks: OAM shadow copy ~2.2k, bank switches (`$FFC5-$FFCC`) ~5% of NMI instructions.
- **After the DECOY face-target fix (Build #1126 `0862dd13b4d8`, same probe, Overworld F7):**

  | Spell | Lag frames | Frames over 27k | Peak NMI |
  | --- | --- | --- | --- |
  | none | 0 | 39 | 29,615 |
  | LUCKY | 0 | 39 | 29,617 |
  | DOUBLE | 0 | 57 | 29,726 |
  | DECOY | 1 | 37 | 30,762 |
  | LOCK | 0 | 21 | 29,430 |
  | BARREL | 2 | 34 | 30,470 |

  - `busy_rooms.py --sets busy`, #1125 -> #1126: Old Kasuto lag 12 -> 0 (peak 31,542 -> 28,396). The other nine rooms keep their lag counts (Rauru 1), and their peaks move by at most ~1.5k.
  - Cost elsewhere: one extra bank-1 round trip per frame (`ArcadeTick2` always runs). Palace 2 cases in `perf_arcade_spells` rose by about 30-40 cycles at peak.
  - Remaining forest peaks come from enemy pile-ups in native code: sprite draw `$F1B5-$F2CE`, the OAM clear (~700 cycles), and ~19 PRG bank switches per frame (~1.3k cycles, mostly native and existing hooks).
- **Three BARRELs (Build #1130, `5bc5ecb98f52`; baseline #1126 `0862dd13b4d8`).** Spells pack F-key Palace 2 green corridor: cast BARREL three times, then stand still or hold right. Lag frames while any barrel is active:

  | Case | #1126 | #1130 |
  | --- | --- | --- |
  | Palace 2 corridor, 3 barrels, still | 267 / 600 frames | 1 / 354 (`perf_barrel_chase`) |
  | Palace 2 corridor, 3 barrels, chase | 278 / 660 | 55 / 452 (`perf_barrel_chase`) |
  | Barrel pack Palace 2 step-down, chase | 140 / 600 | 6 / 570 |
  | Barrel pack Palace 6 lava ledge, chase | 18 / 150 | 0 / 150 |
  | Spells Palace 5 Magos, chase | 31 / 600 | 0 / 600 |
  | Spells Palace 6 lava, chase | 14 / 210 | 0 / 180 |
  | `perf_arcade_spells` `p2-barrel` / `p5-barrel` | 1 / 4 | 0 / 0 |

  - #1126 profile per game tick with three barrels (Palace 2, still): `TickBarrel2` ~9k. `SwapBarrelSlot8` ~2.8k (4 table-loop swaps), `CheckBarrelWall8` ~1.8k, `BarbaBarrelFind8` ~1.1k, `CheckBoxOverlap2` ~1.1k (18 calls), `DrawBarrel1` ~0.9k, palace lava `$EAE8` lookups ~0.75k, rest is movement, bounce and far calls. One barrel costs ~2k, two ~5k.
  - #1130 removes ~5k per tick: unrolled swap (~0.6k left), probe skip while rolling inside the same tile columns, lava lookup only while airborne, box test before the target lookup, unrolled `BarbaBarrelFind8`. Slot traces are byte-identical to #1126 in all six rooms above.
  - The Palace 2 chase still drops frames at the stall around x=`$0230`: without barrels that spot peaks ~27.5k (2 lag frames per 30), so three barrels need under ~2k there. Further options: one bank-8 far call for all three slots (~0.3k), an inline `$B6,x` check before `CheckBoxOverlap2` (~0.15k), or a governor (shatter or skip ticks at 3 barrels + 2 enemies) - a design call.
- **Barba's Arcade (`Rauru $1C`, Build #1152, `c879d35de794`):** `UpdateArcadeSigns8` (`src/waldo_portal.inc`) previously ran all 50 booth-column checks every NMI (~6,735 avg / ~8,521 max cycles), pushing walking NMI totals to ~25.6k avg / 57.1k max with `20/300` lag frames. Added a pre-save early-out when `cam_x` (`$072C/$072A`) is unchanged and `ARCADE_SIGN_PEND == 0` (~25 cycles), plus a 10-column bounding-box cull per booth.
  - Idle (300 frames): `0/300` lag, `nmiAvg 25,957 -> 18,977`, `nmiMax 28,104 -> 24,372`, `vbAvg 10,224 -> 3,156`, `signs8Avg = 137`.
  - Walking right across all 4 pages (300 frames): `lag 20/300 -> 0/300`, `nmiAvg 25,599 -> 21,929`, `nmiMax 57,145 -> 28,555`, `vbAvg 10,017 -> 5,301`, `signs8Avg 6,735 -> 1,968`, `signs8Max 8,521 -> 4,416`.
- **Encounter nested-NMI & bank-swap fix (Build #1193 / Compat #1194):** Moved NMI re-enable (`NmiEnable0`) to Bank 0 so `NmiEndRestore6` never enables NMI while Bank 6 is mapped; hardened `VblankHudReset6` (`bit $2002`) and `RestoreSoulsOverrun6`; added Start-held fast-out at `$9D96` (`PauseGate2`) and World-0 fast-out in `BarbaWaldoPortal6`; and updated `BarbaLoadOk` to count `(eshots + 1) >> 1` (reverted in Build #1210: it starved the Dark Wyrmling fight, and removing it left `perf_volley`, `perf_meteor`, `perf_upward` and `perf_barrel_chase` unchanged). `perf_stress.py` on `overworld/ow-east-grass` & `overworld/ow-west-forest` (`5,400` frames): **`lag=0`, `hudBad=0`, `nested=0`** across all 6 cases (`ow-west-forest#1` `nested 2 -> 0`, `ow-east-grass#2` `wallAvg 20,549 -> 19,563`, R6 swaps/frame `19.1 -> 15.0`). `busy_rooms.py --sets busy --frames 480`: **`lag=0`, `late=0`, `hudBad=0`** across all 10 rooms (`RESULT PASS`).
- Build #1244 v2.0 release baseline (2026-12-03): `busy_rooms.py` over `busy`, `movement`, `world`, `town_npcs`, `barrel`, `fireballs`, `dark_caves`, `palaces` etc. (600 frames/room): `hudBad=0` everywhere; lag only in `world/darunia` `6/580` (NMI max `32,098`), `world/new-kasuto` `2/580`, `world/nabooru` `1/580`; every other room `0`. `perf_stress.py run --sets busy`: `0` lag except `busy/rauru#2` `1/217`. Chimney smoke what-if (`perf_stress.py run --patch nosmoke`, new preset; presets are now built lazily so stale labels only fail when chosen) on Darunia, Nabooru, New and Old Kasuto, 3 phases × 360 frames: `0` lag with and without smoke; the only difference is Darunia, ~`250` cycles/frame avg and ~`200` peak. Smoke stays.



## 2026-12-03: persistent headroom and starvation regression checks

ROM SHA-256 ed7f06225799dcd8d1560b08aeaeb3dcdc1f1faa9ee369965ae6b3ede7d81406.
The tracked source of truth is tools/perf_baseline.json. A key is
checkpoint-set/state @ F-key slot @ world:region:room @ normal/worst. Baselines
are observations, not approval of lag. Known p2-decoy-hat and three-BARREL chase
allowances are recorded with reasons; their existing scenario limits are unchanged.

Commands (after building and generating the matching busy/movement packs):

~~~text
python tools/busy_rooms.py --sets busy,movement --perf --repeat 2
python tools/busy_rooms.py --sets busy,movement --perf --worst-case --repeat 2
python tools/busy_rooms.py --sets busy,movement --perf --update-baseline --why "explain deliberate change" --repeat 2
python tools/run_suite.py
~~~

The full suite runs the normal busy/movement compare for busy_rooms. Worst-case
injection is deliberately opt-in. PERF_WATCH=0 disables the passive watcher and
headroom comparison; it cannot be used to update a baseline. CHRWATCH is independent.
The compare fails if p99 or max grows by more than max(500 cycles, 5% of the
baseline metric), if lag increases, or if steady-room sample coverage drops by
more than 10%. Per-room threshold.cycles/fraction values are tunable; explain
such changes in the room's why field. A missing room or changed sampling window
is a failure, not an implicit baseline update. Use a separate --baseline for a
different frame window. --update-baseline --why is the only deliberate CLI update.
Updates retain failing observations in unresolved_findings and still exit nonzero;
recording a stress measurement never suppresses the Lua starvation or HUD checks.

Sampling: 500 emulated frames/checkpoint, first 20 discarded; gate $0736=$0B,
$074C<2, $0726=0, origin room only. NMI wall cycles are $C07B through NmiRti;
this includes interrupt work and scanline waits, not just instruction cost.
Nearest-rank percentiles exclude zero/incomplete NMIs; lag counts remain separate.
Since Zelda II's main game loop lives in NMI, reported main/frame headroom is
29,780 minus NMI wall time: minimum and p01 spare cycles, not a second independent
main-thread measurement. Room-load and later rooms are not folded into the baseline.
Two runs of the same checkpoints/ROM produced exactly equal cycle distributions,
lag and sample counts (observed noise 0 cycles); default thresholds exceed that noise.

Reports: build/busy-perf.csv (age, room, NMI, lag, starvation and injected load),
build/<tag>-N.json, build/<tag>.txt, and peak PNGs named
busy-perf-<set>-<state>-peak.png. For a regression, locate its exact frame in the
CSV. Passive build/<scenario>-perfwatch.txt contains INFO maxima per room/object,
FAIL lines with frame/identity/box and relevant RAM/OAM addresses, one RESULT,
and <scenario>-perfwatch-N.png evidence. run_suite.py grades these reports.

Starvation means more than 120 consecutive *emulated* steady side-view frames
with an active, screen-intersecting actor box and no candidate sprite in that
box surviving first-eight OAM arbitration. Enemy records are $B6/$A1/$2A/$3C/$4E;
native breath records $8D/$36/$48/$5A; backed breath records $6400/$6410/$6420
(state,Y,Xlo,Xhi). The watcher uses DMA shadow $6500, not obsolete native $0200.
Enemy box is X-8..X+23, Y-8..Y+31; projectiles use 8x16. A visible frame resets
the run, so normal alternating flicker is allowed. Room changes, non-play gates,
slot deactivation and type changes reset the run. This is a geometric OAM proxy:
an unrelated overlapping sprite can mask starvation, and it does not inspect
opaque CHR pixels. It is not a screenshot-level visibility assertion.

Intentional undrawn actors belong in tools/perf_exceptions.json with explicit
worlds, enemy code and a written native-code reason. Current entries are hidden
red jars in worlds 3/4/5 and the world-0 Bago Bago generator; an ordinary world-0
Bit (code 5) is NOT excluded. Never exempt a real rendering failure just to pass.

Worst-case RAM fixture: tests/busy_inject.lua clones observed initialized enemy
types within the origin room into vacant enemy slots, refills the two native and
three backed projectile records from a real shot (correct $3C/$44/$48 OAM slots),
and enables METEOR outside towns with jump/down+B inputs. It never edits PRG or
src/. It does not invent enemies for empty rooms or clone elevators/hidden jars/
items. load.enemies, load.shots and load.meteor report achieved maxima, not promised
coverage. This is a pool-capacity upper envelope, bypassing the queued-shot
governor; reachability of every combination in ordinary play is not established.
A room lacking a visible enemy template cannot honestly be called a six-enemy
worst case. Treat stress findings as investigation evidence, not automatic game
bug verdicts or permission to weaken the watcher. See build/HARDENING-perf-REPORT.md
for validated coverage, planted-bug proof, timings and unresolved findings.

### First normal baseline (cycles)

| Checkpoint / slot / room | p50 | p95 | p99 | max | min spare | lag | max invisible frames |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| busy/old-kasuto@F9@2:2:21 | 23301 | 26330 | 27056 | 28340 | 1440 | 0 | 0 |
| busy/p1-horsehead-approach@F8@3:0:12 | 21191 | 23603 | 25164 | 26042 | 3738 | 0 | 0 |
| busy/p2-crowded-floor@F5@3:0:20 | 23171 | 25981 | 26477 | 27113 | 2667 | 0 | 0 |
| busy/p3-ironknuckle-blocks@F6@4:0:13 | 21395 | 23385 | 25213 | 27050 | 2730 | 0 | 0 |
| busy/p5-first-mago@F3@3:2:44 | 21090 | 22730 | 24032 | 24957 | 4823 | 0 | 4 |
| busy/p5-gooma-approach@F4@3:2:40 | 23295 | 25014 | 26408 | 27711 | 2069 | 0 | 0 |
| busy/p5-mago-statues@F2@3:2:48 | 20796 | 23445 | 23890 | 24416 | 5364 | 0 | 4 |
| busy/p5-two-magos@F1@3:2:62 | 17619 | 21528 | 22043 | 22622 | 7158 | 0 | 15 |
| busy/p6-wizzrobe-hall@F7@4:2:60 | 17161 | 21071 | 22379 | 23427 | 6353 | 0 | 0 |
| busy/rauru@F10@1:0:0 | 23192 | 25503 | 26743 | 28171 | 1609 | 0 | 82 |
| movement/gp-elevator@F4@5:2:1 | 19307 | 20694 | 21164 | 21627 | 8153 | 0 | 0 |
| movement/gp-tunnel@F5@5:2:44 | 15651 | 17624 | 18346 | 18949 | 10831 | 0 | 0 |
| movement/medicine-bridge@F7@0:0:14 | 20376 | 23244 | 25081 | 28513 | 1267 | 0 | 0 |
| movement/myu-cave@F9@0:0:16 | 16448 | 20042 | 20719 | 22466 | 7314 | 0 | 0 |
| movement/p1-low-ceiling@F2@3:0:3 | 15343 | 17125 | 17851 | 18616 | 11164 | 0 | 0 |
| movement/p1-shaft@F3@3:0:1 | 18340 | 19889 | 20552 | 20986 | 8794 | 0 | 0 |
| movement/p6-drop-shaft@F8@4:2:40 | 20724 | 23609 | 24334 | 24978 | 4802 | 0 | 0 |
| movement/p6-water-lava@F1@4:2:51 | 21910 | 23642 | 24482 | 25947 | 3833 | 0 | 0 |
| movement/west-grass@F10@0:0:34 | 23485 | 25789 | 27828 | 28639 | 1141 | 0 | 1 |
| movement/west-water@F6@0:0:1 | 17873 | 19241 | 19540 | 19540 | 10240 | 0 | 0 |

## 2026-12-04: `perf_upward` rebased on six on-screen Bots

The fixture never set the enemy screen page `$1A+i`, so 4 of its "6 Bots" were off-page: they ran AI but were never
drawn or hit. With all six on-page (b1255 code): idle `26,373 avg / 27,029 peak`, 0 overruns; upward `28,208 avg`,
697/900 frames above 27,000, 15 sprites/line every frame, and 3 overrun frames (1623, 2007, 2391: every 384 frames,
`~58,4xx` cycles = one NMI spilling a frame). Pass rule: overrun frames <= 4 (an overrun is a frame with no NMI or
one NMI > 29,700 cycles). Producer accepts lag in this extreme case (release bar 2026-12-04).

## 2026-12-09: Superdungeon area sweep, boss OAM fast path, and Horsehead flicker (#1405)

Baseline vs post-fix on `#1405` (`superdungeon` 22-scene sweep in `build/sd-area-sweep.txt`, 360f per scene unless noted):

- **Horsehead sprite flicker (360f probe vs vanilla `roms/z2.nes`):** Vanilla P1 had `0/360 (0.0%)` dropped frames (`maxLine=8`, `hhDropLinesAvg=0.00`). Pre-fix `#1405`-base P1 had `127/360 (35.3%)` (`hhDropLinesAvg=3.60`, `maxLine=14`, `visToggles=58`) because `TrailOddPlace2` wrote Barba's 4 trail pieces to `$6550..$655C`, evicting Horsehead's upper sprites. Skipping `TrailOddPlace2` when `$0728 != 0` reduced P1 to `71/360 (19.7%)` (`hhDropLinesAvg=3.00`, `visToggles=55`, `0` drops idle/walking) and Superdungeon FL-5 to `37/360 (10.3%)` (`hhDropLinesAvg=0.77`, `maxLine=12`, `0` drops idle/walking).
- **Superdungeon area & boss rooms (before -> after on `#1405`):**
  - `fl1_r1_s1` (W3): `lag=10 -> 0`, `>27k=67 -> 6`, `avg=20322 p95=25136 max=28508`.
  - `fl2_r0_s1` (W3): `lag=1 -> 0`, `>27k=34 -> 0`, `avg=24572 -> 20807`.
  - `fl4_r1_s2` (W3): `lag=1 -> 0`, `>27k=6`, `avg=18925`.
  - `fl5_horse` (FL-5 boss): `lag=1 -> 0`, `>27k=82 -> 21`, `dE=35 -> 0`, `avg=25402 -> 24106`.
  - `fl10_helmet` (FL-10 boss, `BossFastMode6[1]=$CF`): `lag=10 -> 5`, `hud=1 -> 0`, `avg=27076 -> 26679`, `>27k=206 -> 177`.
  - `fl21_r1_w5` (W5): `lag=60..112 -> 12`, `avg=26883 -> 25406`, `enemy=13075 -> 7653`, `eshot=1320`.
  - `fl25_carock` (FL-25 boss, `BossFastMode6[3]=$DD`): `lag=0`, `avg=22393 -> 21733`, `p95=25873 -> 24606`, `>27k=4 -> 1`, `dE=81 -> 21`.
  - `fl35_tbird` (FL-35 boss): `lag=16 -> 0`, `>27k=91 -> 0`, `avg=24924 -> 22841`, `max=29508 -> 26097`.
- **Core `perf_volley.lua` (`#1405`):** `RESULT PASS` — idle `300f` `lagFrames=0`, `nmiAvg=14869`, `nmiMax=17258`; volley `900f` `lagFrames=0`, `nmiAvg=18037`, `nmiMax=24665`, `nearBudget(>27000)=0`.
