# Shared Zelda II & Multi-Target Engineering Gotchas

Cross-project lessons learned from **`019-z2-barba`** (NES ROM hack) and **`026-z2-gb`** (Game Boy DMG demake), both built from the clean USA PRG0 `roms/z2.nes` source. Maintained in `019-z2-barba` as a mutual reference.

---

## 1. Vanilla Zelda II Data & Engine Gotchas

1. **Bank 4 Palace Table Split (`$8523` vs `$A000`):**
   - Palaces 1, 2, and 5 read from `$8523` (areas), `$85A1` (enemies), and `$871B` (connectivity).
   - Palaces 3, 4, and 6 read from `$A000` (areas), `$A07E` (enemies), and `$A1F8` (connectivity).
   - *Trap:* Indexing Palaces 3/4/6 into `$8523` reads the wrong palace's rooms.

2. **Enemy Pointer `$7000`-Relative Offset Quirk:**
   - Enemy pointers at `$85A1`/`$A07E` are not direct CPU `$8000-$BFFF` addresses; they are relative to `$7000` (`$88A0 + (ep - $7000)` in Banks 1/2/4/5, or file offset `+$08A0 + (ep - $7000)` in Bank 3).

3. **Connectivity `$00` vs `$FC` on Vertical Elevators:**
   - In 4-byte room connectivity (`[L, D, U, R]`), `$FC` means blocked/no exit, and `Down`/`Up == $00` also means unused — **except** Palace 1 Room 4 `Up == $00`, which genuinely connects up to Room 0 screen 2!
   - Always check `r_idx != 4` (or check whether an elevator actually exists in the room) before treating `Up == 0` as `$FF` (blocked).
   - Preserve clearance above item ledges when compressing palace rooms. USA PRG0 Palace 5 room 17 (bank 4, area 52) has a key at column 3, row 9 between breakable $4C on row 8 and solid $4B on row 10. Omitting row 9 can put the key inside the ledge while leaving it collectible from the side. Check the spawn height as well as the pickup.
   - Check horizontal exits against collision geometry before relying on room graph reachability. USA PRG0 P1 R7 has $20 at 4:$873A (right to R8), yet its room at 4:$8CBE decodes to solid $4B in columns 62 and 63 across all 13 rows. Test the Candle approach through R6, R10 and R9. On shorter displays, preserve the passage under R10's breakable blocks before Link has the Glove.

4. **Town NPC Alt-Text (`INC $05`) Gotcha:**
   - Every NPC slot has both a normal (`$A238`/`$A2DC`) and alt (`$A29C`/`$A340`) message table entry, **but** only NPC handlers that execute `INC $05` actually switch to the alt string (`$0A/$0B`, `$0D`, `$0E` in Ruto only, `$0F`, `$14/$15/$16`, `$17/$18`). Blindly using the alt table for other NPCs shows unused/wrong text.

5. **Overworld RLE `$E` vs `$F` Normalization:**
   - Preserve the distinction between Hammer rocks (raw `$E`) and the River Devil (raw `$F`) if both use the same display tile. In East Hyrule, `(29, 39)` is a Hammer rock, `(19, 44)` is the River Devil and `(4, 43)` is Great Palace. Leave the desert at `(45, 72)` and forest at `(61, 51)` intact until their respective Flute and Hammer reveals.

6. **Shared Sprite Palette 1 (`$3F15`) on NES:**
   - Boss health bars, Link/Barba's partial LIFE bar, and fireballs all share Sprite Palette 1. Recoloring an enemy or boss on Palette 1 corrupts HUD bars and projectiles; use Sprite Palette 3 (`$3F1D`) instead.

7. **Visual Height vs. Physical Hitbox:**
   - When rendering taller/reworked player sprites (e.g., 24×48 Barba on NES), keep vertical collision and attack origins (`$047E/$0480`) anchored to the native body coordinates, not the taller art top. Also restore `$047E/$0480` immediately after any temporary collision probe (like fireball-vs-block).

8. **8×16 Sprite Odd-Tile Pattern Table 1 (`$1000`) Fetch (`CHR4.BG`):**
   - In NES PPU 8×16 sprite mode, odd tile IDs fetch `(tile & $FE)` from Pattern Table 1 (`$1000-$1FFF`, the `BG` half of the 8 KiB CHR bank).
   - *Trap:* Looking in `SPR4` (`$0000-$0FFF`) for **Horsehead** (`4:$962C` uses odd IDs `$13-$2F` → `BG4 $12-$2F`) or Iron Knuckle shield tiles (`4:$95D4` uses `$41-$5B` → `BG4 $40-$5A`) pulls the wrong sprites. Always check bit 0 of NES 8×16 OAM tile indices!

9. **Bank 4 Type A vs. Type B & Bank 5 Enemy Tables + Real Palace Boss/Item Rooms:**
   - Bank 4 Palaces 1, 2, 5 (Type A, `$0707=3`) use enemy routine table `$948D`, while Palaces 3, 4, 6 (Type B, `$0707=4`) use `$A98D`, and Bank 5 Great Palace (`$0707=5`) uses `$948D` and layer pointer table `$8177`.
   - Real NES boss rooms: `P1=13` (Horsehead), `P2=20` (Helmethead), `P3=14` (Rebonack), `P4=13` (Carock), `P5=6` (Gooma), `P6=22` (Barba, plus mini-boss Rebonacks in Rooms `8` and `17`), `GP=53/54` (Thunderbird / Dark Link). Real Key Item rooms: `P1=8` (Candle), `P2=6` (Glove), `P3=11` (Raft), `P4=16` (Boots), `P5=26` (Flute), `P6=8` (Cross).
   - Locked doors (`$0758`) and elevators (`$0757`) are recorded by Bank 7's room decoder during map command execution (not just in enemy lists), and P2–P6/GP all have genuine Room `N -> Room 0` (`U_room == 0`, `U_scr > 0`) elevator connections.

---

## 2. Clean-Room Build & Recipe Pipelines

- **Never commit original ROM bytes, pixels, audio, or full upstream disassemblies:**
  - Both projects keep `roms/z2.nes` read-only and gitignored, and verify its exact hash/size at build time.
  - Both extract tiles, rooms, towns, audio, and tables via **build-time Python recipes** (`tools/boss_art.py` / `tools/build.py` in Barba; `tools/import_z2_assets.py`, `tools/import_z2_audio.py`, `tools/gen_towns.py`, `tools/gen_unique_areas.py` in `026-z2-gb`).
- **Don't rebuild upstream disassemblies as your ROM:**
  - `z2disassembly` differs from USA PRG0 at 853 PRG bytes and omits 2 of 16 CHR chunks. Use it as a **read-only research reference** (via `docs/z2-bank-index.md`), never as the build source.
- **Guarded overlays (`overlay.put`) on NES:**
  - Every ROM patch in `tools/build.py` asserts exact original bytes and rejects overlapping writes.

---

## 3. Tile / VRAM / CHR Collision Prevention ("Fix One Tile, Stomp Another")

Both platforms hit the exact same failure mode: adding or moving a sprite/BG tile for one scene silently overwrites a tile needed by another scene or HUD.

- **NES (`019-z2-barba`):**
  - Isolate scene-specific art into dedicated CHR banks instead of editing shared banks.
  - Assert at build time (`chr_census.check_rom`) and in Mesen watchdogs that HUD meter pairs (`$6E/$70`), item tiles (`$8A-$9B`), and villager tiles remain vanilla in shared banks.
- **Game Boy (`026-z2-gb`):**
  - `tools/verify_rom.py` (`check_vram`) parses `build/z2gb.sym` on every build to assert:
    - Every Block 2 BG tileset (`$9000-$97FF`) fits in `<= 128` tiles (`2048` bytes).
    - Every scene (`Palace1`, `Town`, `Overworld`, `Battle`) has zero overlapping `$8000-$8FFF` sprite/font ranges and never overflows `$9000`.

---

## 4. Banking, Interrupts & Shadow Registers

- **Cross-bank call safety:**
  - **NES:** Shadow MMC3 `$8000` in WRAM (`$64D5`) so NMI restores the interrupted bank-select register; wrap `$A001` WRAM bank switches in `SEI`/`CLI`; use ROM bank identity bytes for nested `FarCall0`; keep hot inner-loop early-outs in the fixed bank.
  - **Game Boy:** `tools/verify_rom.py` (`check_cross_bank_calls`) statically scans every `src/*.asm` `call`/`jp` against `build/z2gb.sym` and fails the build if a cross-bank target lacks an explicit `SetRomBank` guard within the preceding 40 lines.
- **Audio & IRQ transition hygiene:**
  - Mute audio channels and disable/acknowledge IRQs cleanly on every mode or subgame transition so stuck notes or stray IRQs never fire during load.

---

## 5. Automated Testing & Deterministic Checkpoints

- **Never hardcode volatile addresses in Lua/Python tests:**
  - Read symbol addresses and dynamic lengths from `build-report.json` (`019-z2-barba`) or `z2gb.sym` (`026-z2-gb`).
- **Filter Mesen execution callbacks by ROM bank** (not just CPU address) so another bank mapped at the same address doesn't trigger false callbacks.
- **Run headless Mesen scenarios sequentially** in a single checkout so they don't clobber shared `build/` outputs.
- **Deterministic F-key checkpoints / test saves:**
  - Generate save-state packs (`create_test_pack.py` in Barba; `gen_mesen_states.lua` + `gen_test_saves.py` in `026-z2-gb`) directly from the current build, and validate them by reloading and checking invariants (recomputing derived stats like next-level XP targets rather than leaving stale values).
- **Keep `play/` fresh:**
  - Always update `play/` on every build and remove stale `-b<N>` artifacts that could shadow the latest ROM.
