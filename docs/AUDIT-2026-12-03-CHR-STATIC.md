# Static CHR Collision Audit (2026-12-03)

Read-only static audit of all Barba Edition CHR writes (`tools/build.py`, `tools/assets.py`, `src/*.inc`, `docs/MEMORY-MAP.md`) cross-referenced against original Zelda II OAM writers (`.tools/z2disassembly/src/prg*.asm`) and observed/intentional vanilla tile records (`tools/vanilla_sprite_tiles.json`).

---

## 1. Barba CHR Writes

| 4K Bank | 1K Bank(s) | Tile / Pair Range | Art | Rooms / Modes Mapping Bank |
| --- | --- | --- | --- | --- |
| `0x00`–`0x18` (even) | `0`–`99` (R2/R3/R4) | `$00`–`$3E` (except `$24`), `$40`–`$4C`, `$54`–`$5C`, `$68`, `$6A`, `$7E`, `$80` | Barba 24×48 dragon sprites (`compile_assets` / `graphics`) | All 13 side-view sprite banks: West/East Hyrule, Death Mountain, Maze Island, Palaces 1–6, Great Palace, Towns (`$06` shared w/ P1/P2/P5) |
| `0x00`–`0x18` (even) | `1, 5, 9, ... 97` (R3) | `$5E` | Waldo hat (`hat_off`) | Side-view sprite banks |
| `0x00, 0x02, 0x04, 0x08, 0x0A, 0x0C, 0x10, 0x12, 0x14, 0x16, 0x18` | R3 (`1, 9, 17, 33, 41, 49, 65, 73, 81, 89, 97`) | `$78`/`$79` | `DOUBLE` fireball corner sparks | Non-town side-view banks (excludes `0x06` town/P1/P2/P5 and `0x0E` ending) |
| `0x00`–`0x18` (even) | R4 (`2, 6, 10, ... 98`) | `$A8`/`$A9` | 1-Up Barba doll | All 13 side-view sprite banks |
| `0x00` | `3` (R5) | `$D0`/`$D1` | File Select Barba doll | File Select screen |
| `0x01` | `4`–`7` | Title logo, border, shore, wave tiles (`$5A`–`$5D`, `$67`, `$68`–`$6A`, `$6D`–`$70`) | Title screen art & lava shimmer | Title screen (`TITLE_CHR_BANK`) |
| `0x01`–`0x19` (odd) | `7, 15, ... 103` | `$C9` | Level-up `BREATH` fireball icon (`BREATH_ICON_TILE`) | Level-up pane / side-view BG |
| `0x03` | `12`–`15` | `CASTLE_FIRE_BANK`, `CASTLE_SHOUT_BANK` | North Castle fire & shout glyphs | North Castle |
| `0x05` | `23` | `$B3` | East Hyrule cloud tile | East Hyrule encounter BG |
| `0x06` | `25` | `$7E`, `$80` (`ASH_TILES`) | Town ash tiles (town-only; skipped in other banks) | Towns (note: `0x06` is shared with P1/P2/P5) |
| `0x07` | `28`–`31` | `SHOUT_PAIR_SHA256` (`$7E`–`$BE` odd), `TOWN_FIRE_BANK`, `TEXT_GLYPH_BANK` | Town shout glyphs, town scorch/fire, dialogue apostrophe | Towns BG |
| `0x0E` | `56`–`59` | `$5E`, `$62` (ending ash), `$E0`–`$E7` (ending fireball) | Ending cutscene ash & fireballs | Great Palace / Ending |
| `0x0F` | `60`–`63` | `$0F` (`?` glyph), `$28`–`$2C` (sleeping Zelda & altar bed) | Ending cutscene BG | Ending |
| `0x1E`–`0x1F` | `120`–`127` | Overworld Barba avatar, dragon palette, foliage/lava shifts | Overworld sprites & BG | Overworld (West/East Hyrule, Death Mountain, Maze Island) |
| Ext `104`–`115` | `104`–`115` (R4) | `$A6` (`DECOY_DIGIT_PAIR`) | DECOY countdown digits `3..2..1` (cloned from R4 of `0x00`..`0x18`) | Side-view R4 when DECOY digit is on screen |
| Ext `116`–`119` | `116`–`119` (R4) | `$A6` (`DECOY_POP_DIAG_PAIR`), `$9E` (`DECOY_POP_ARCH_PAIR`), `$88` (bank `118`) | DECOY pop shockwave | Side-view R4 during DECOY pop |
| Ext `132, 133, 181, 184, 255` | `132, 133, 181, 184, 255` (R4) | `$90`/`$92` (or `$8C`/`$8E` in `184`), `$9A` | `BARREL` rolling barrel & `LOCK` crosshair | Side-view R4 when BARREL or LOCK is active |
| Ext `156`–`157` | `156`–`157` | Souls boss bar | Souls-style boss HP bar | Boss rooms (when `boss_meter == 'souls'`) |
| Ext `175`–`180` | `175`–`180` (R5) | `$C1`–`$FD` | Remapped boss sprite pairs (`$08`–`$2E`, `$3E`–`$5E`, `$9E`–`$A2`) | Palace 1–6 boss rooms (MMC3 A12=1 isolation) |
| Ext `182, 183, 229` | `182, 183, 229` | Town shout glyphs, `LOCK` `$9A`, `BARREL` `$B8`/`$82` | Town-only R3/R4 clones (keeps `0x06` intact for P1/P2/P5) | Towns only |
| Ext `238, 240, 242, 244, 154` | `238, 240, 242, 244, 154` | Title lava shimmer & particles (`$C0`–`$C7`) | Title screen animated lava & embers | Title screen |

---

## 2. Ranked Risk List (Unguarded Original Tile Pairs)

Cross-referencing `tools/vanilla_sprite_tiles.json` (`tiles` + `intentional`) against `.tools/z2disassembly/src/prg*.asm` OAM writers (`$D55E`, `$DD7C`, `$ED81`, `$EF83`, `$F074`, `$F0FC`, `$F167`, `$F1F4`–`$F22B`, plus bank-specific writers in `prg1.asm`, `prg2.asm`, `prg4.asm`, `prg5.asm`):

1. **HIGH — `$68`/`$6A` (Dragon tiles) in non-`0x00`/`0x02` side-view banks (`0x04, 0x06, 0x08, 0x0A, 0x0C, 0x0E, 0x10, 0x12, 0x14, 0x16, 0x18`)**
   - **Original code:** `prg7.asm` `LF0FC` (`bank7_Enemy_Routines2_Fairy` / `Octorok`? `ADC #$68` / `STA $0201,y` at `$F108`) draws `$68` and `$6A` for the **Fairy** sprite.
   - **Status in `vanilla_sprite_tiles.json`:** Seen in `0x00` (`intentional`) and `0x02` (`tiles`), **unseen** in all other 11 banks.
   - **Where a player sees it:** Any palace, cave, or encounter using banks `0x04`–`0x18` where a Fairy spawns (e.g., Palace 1–6 / Great Palace red-jar Fairy drops or overworld Fairy encounters).

2. **HIGH — `$A8`/`$A9` (1-Up Barba doll) in all 13 even side-view banks (`0x00`–`0x18`)**
   - **Original code:** Shared enemy/item OAM tables in `prg7.asm` (`LF074` / `bank7_Enemy_Routines2_RedJar` and palace/overworld item tables).
   - **Status in `vanilla_sprite_tiles.json`:** **Unseen (`.`) in all 13 banks** (`0` records in `tiles` or `intentional`).
   - **Where a player sees it:** Any room where a 1-Up doll or an enemy/effect indexing `$A8` spawns (e.g., West/East Hyrule 1-Up doll locations, Palace 1–6).

3. **MEDIUM — `$78`/`$79` (`DOUBLE` fireball corner sparks) in `0x00, 0x0A, 0x0C, 0x10, 0x12, 0x14, 0x18`**
   - **Original code:** `prg7.asm` shared enemy/effect OAM writers; `$78` was observed in `vanilla_sprite_tiles.json` in `0x02, 0x04, 0x08, 0x16` (`T`), confirming original code can draw `$78`.
   - **Status in `vanilla_sprite_tiles.json`:** **Unseen** in `0x00` (West Hyrule), `0x0A`/`0x0C` (Palaces 3/4/6), `0x10` (Great Palace), `0x12`, `0x14`, `0x18`.
   - **Where a player sees it:** West Hyrule encounters (`0x00`), Palaces 3/4/6 (`0x0A`/`0x0C`), Great Palace (`0x10`).

4. **MEDIUM — `$4A`–`$4C`, `$54`–`$5C` (Dragon tiles) in `0x00, 0x04`–`0x18`**
   - **Original code:** Observed in `vanilla_sprite_tiles.json` in `0x02` (East Hyrule), indicating East Hyrule enemies/effects draw `$4A`–`$5C` (e.g., `prg2.asm` `bank2_Enemy_Routines2_Lizalfos__Rock_Tossing` / `L96A8` / `L9E3F`).
   - **Status in `vanilla_sprite_tiles.json`:** **Unseen** in `0x00` and `0x04`–`0x18`.
   - **Where a player sees it:** Any non-East-Hyrule bank if a shared effect or enemy indexes `$4A`–`$5C`.

5. **LOW — `$A6` (`DECOY` digit / pop) & `$9E` (`DECOY` pop arch) in `DECOY_R4_VARIANTS` (`104`–`115`) / `DECOY_POP_BANKS` (`116`–`119`)**
   - **Original code:** `$9E` is seen in `0x08, 0x0C, 0x14, 0x16, 0x18` (`T`); `$A6` is seen in `0x18` (`T`) (XP popup `'7'` pair).
   - **Mitigation:** `DECOY_R4_VARIANTS` is only mapped into R4 while the DECOY countdown digit is on screen and no `70`/`700` XP popup is active (`DrawDecoy8` / `DecoyChrApply6`), and `DECOY_POP_BANKS` only during the brief pop shockwave.
   - **Where a player sees it:** Any room where DECOY is cast/popped simultaneously with an enemy/effect that draws `$9E` or `$A6`.

6. **LOW — `$00`–`$3E` (Dragon R2 tiles) & `$5E` (Waldo hat)**
   - **Original code:** R2 (`$00`–`$3E`) is Link's vanilla sprite bank; Barba replaces Link's OAM renderer, so almost no original enemy/effect code indexes `$00`–`$3E` (exception: `0x02` `$24` and `0x08` had 1–2 hits in `vanilla_sprite_tiles.json`). `$5E` is unseen across all 13 banks.
   - **Where a player sees it:** Rare; only if a vanilla effect/enemy in `0x02` (`$24`) or `0x08` draws into R2.
