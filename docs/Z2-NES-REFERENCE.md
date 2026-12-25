# Vanilla Zelda II (USA PRG0) Technical Reference

Shared source-of-truth reference for **Zelda II: The Adventure of Link** (USA PRG0, NES), maintained in `019-z2-barba` for both `019-z2-barba` (NES) and `026-z2-gb` (Game Boy DMG).

All addresses below are verified against the clean USA PRG0 ROM (`roms/z2.nes`). For full disassembly line navigation, see [z2-bank-index.md](z2-bank-index.md) and `.tools/z2disassembly/ram-map.txt`.

---

## 1. Source ROM Identity & Layout

- **File:** `roms/z2.nes` (never modified or committed)
- **Size:** `262,160` bytes (`16`-byte iNES header + `128 KiB` PRG + `128 KiB` CHR)
- **iNES Header:** `4e45531a081012000000000000000000` (Mapper 1 / MMC1, `8 × 16 KiB` PRG, `16 × 8 KiB` CHR, battery-backed SRAM)
- **SHA-256:** `ad8c0fbcf092bf84b48e69fd3964eea4ed91bfe62abc352943d537979782680c`
- **Headerless CRC32:** `BA322865`

### PRG Bank Offset Formula
- Banks `0..6` map to CPU `$8000-$BFFF`: `file_offset = 16 + bank * 0x4000 + (cpu_addr - 0x8000)`
- Bank `7` (fixed) maps to CPU `$C000-$FFFF`: `file_offset = 16 + 7 * 0x4000 + (cpu_addr - 0xC000)`

### PRG Bank Roles
| Bank | Primary Contents |
| --- | --- |
| **0** | Overworld logic, spell casting (`$8DC3`), pause/status HUD (`$968D`), free space `$AA40-$BF6F` |
| **1** | West Hyrule & Death Mountain Overworld RLE maps, WH/DM caves & encounters, North Castle (`area 0`) |
| **2** | East Hyrule & Maze Island Overworld RLE maps, EH/MI caves & encounters |
| **3** | Towns, houses, basements, Bagu's Hut, King's Tomb, NPC specs & dialogue strings |
| **4** | Palaces 1–6 room layouts, enemy lists, and room connectivity |
| **5** | Great Palace room layouts/enemies/connectivity, Title Screen PPU stream & prologue story, Ending |
| **6** | Audio Engine 1 (Title), Audio Engine 2 (Overworld/Town/Palace/GP), and SFX data |
| **7** | Fixed bank (`$C000-$FFFF`): NMI/Reset, side-view room decoder, player/enemy physics, attack/damage tables |

---

## 2. Overworld Maps & Terrain (Banks 1 & 2)

### Local encounter exits

The key-area arrays at 1:$861F (West), 2:$861F (East) and 2:$A0FC (Maze Island) have 63 entries per field. At 7:$CCDA the engine tests bit 6 of byte 3. For local encounters with this flag, $0562 selects the travel axis and $5F selects the sign (right advances east or south, left advances west or north). Byte 0 bit 7 selects the overworld direction instead for external entries. Keep cross-region destinations separate. Local examples include West (16,52), Bubble Path (61,27) and seven Maze Island pitfalls at map IDs $22, $23 and $2F through $33.

### Palace sealing

Banks 1 and 2 at `$879B` replace a palace with mountain terrain (`$0B`) only when **both** the treasure flag (`$0785,Y`) and the placed-crystal flag (`$078D,Y`) are nonzero. A player who places the crystal first can return for the treasure. The index table at `$8797` selects Y. Bank 1 checks indices 0, 1, 2 and Bank 2 maps East Hyrule to 4, 5 and Maze Island to 3 (`$FF` skips an entry). Verified against USA PRG0 at file offsets `$47AB` and `$87AB`.

### Map Dimensions & RLE Addresses
Each overworld map is `64` tiles wide. RLE format: each byte encodes `(run_length_minus_1 << 4) | terrain_id`, terminated by `$FF`.

| World | Bank | CPU Addr | Dimensions | Notes |
| --- | --- | --- | --- | --- |
| **West Hyrule** | 1 | `$905C` | `64 × 75` | North Castle `(23, 22)`, Rauru `(46, 24)`, Parapa `(62, 2)`, Midoro `(11, 34)`, Island `(57, 68)` |
| **Death Mountain** | 1 | `$A64C` | `64 × 46` | Hammer Cave `(10, 34)`, Spectacle Rock `(8, 34)` |
| **East Hyrule** | 2 | `$9046` | `64 × 75` | Palace 5 `(62, 30)`, Palace 6 `(45, 72)` after Flute, Great Palace `(4, 43)` |
| **Maze Island** | 2 | `$A64C` | `64 × 46` | Palace 4 `(60, 28)` |

### Overworld Terrain IDs (`$0..$F`)
| ID | Terrain | ID | Terrain |
| --- | --- | --- | --- |
| `$0` | Town | `$8` | Graveyard |
| `$1` | Cave entrance | `$9` | Road |
| `$2` | North Castle | `$A` | Lava |
| `$3` | Wooden Bridge | `$B` | Mountain |
| `$4` | Desert | `$C` | Water (Ocean) |
| `$5` | Grass | `$D` | River |
| `$6` | Forest | `$E` | Palace |
| `$7` | Swamp | `$F` | Rock / Boulder |

> [!NOTE]
> **Raw overworld terrain** uses `$E` for Hammer rocks, `$F` for the River Devil and `$2` for visible palaces and North Castle. The table above uses GB display IDs. Bank 7 `$DF5E` maps raw `0E 0F 04 06` to `04 04 02 00` at `$DF62`.

### East Hyrule reveals (zero-based map coordinates)

- Face the River Devil at `(19, 44)` and play the Flute to clear it. Bank 2 `$8368` first checks whether Link stands at `(45, 70)` (absolute Y `$64`). There the Flute reveals Palace 6 two rows south on the desert tile at `2:$934E`.
- New Kasuto is the forest at `(61, 51)` (`2:$923D`). The Hammer check at `7:$DF99` uses X after the increment at `2:$83E3`. The nearby cave at `(57, 48)` remains a separate passage.

### Boulders (Hammer Targets)
- **West Hyrule (4):** `(47, 27)` Road, `(53, 32)` Grass, `(9, 40)` Swamp, `(46, 47)` Road
- **Death Mountain (1):** `(8, 34)` Road (Spectacle Rock)
- **East Hyrule (1)** at `(29, 39)` becomes desert.

---

## 3. Side-View Room Decoder & Data Tables (Banks 1–5, 7)

### Bank 7 Room Decoder (`$C568`, `$C755`, `$C89D`)
- Decodes a side-view area into WRAM `$6000-$633F` (`4` screens × `13` rows × `16` columns = `64 × 13` metatiles; each screen is `208` bytes = `13 × 16`, row-major within each screen).
- **Inputs:** `$D4/$D5` = 16-bit area pointer, `$0707` = world/area group (`0` = WH/Castle/etc., `1` = Town/etc., `3+` = Palaces).
- **Full backdrop pass:** Clear `$6000-$633F` to `$40`, run `$C568..$C5FB`, then `$C755` and `$C89D`.
- **Ceiling/floor bitmasks:** `7:$C735` (32 bytes, 2 bytes per `cur_cf` profile).
- **Header bytes (`area_ptr[0..3]`):**
  - `d[0]`: command stream byte length
  - `d[1]`: width in screens = `((d[1] >> 5) & 3) + 1` (`16`, `32`, `48`, or `64` columns)
  - `d[2]`: bit 7 = `no_ceil`, bits 4–6 = `gtype`, bits 0–3 = initial ceiling/floor `init_cf`
- **Command stream (`d[4..length-1]`):**
  - `(b0 & $F0) == $E0`: jump `acc_x = (b0 & 3) * 16` (2-byte command)
  - `row = (b0 >> 4) & $0F`, `acc_x += b0 & $0F`
  - `row == $0D`: update `cur_cf = b1 & $0F`, `cur_nc = bool(b1 & $80)`
  - `row == $0F` and `(b1 >> 4) == 5`: elevator at row `10` (`$EE`)
  - `hi = b1 >> 4`, `lo = b1 & $0F`:
    - `hi == 0`: `lo == 0` → stained glass (`$80/$81`), `lo == 9` → statue (`$49/$4A`)
    - `1..5`: horizontal 1-row run (`lo + 1` cols) from object tile table
    - `6..10`: horizontal 2-row run (`lo + 1` cols)
    - `11`: vertical 1-tile run (`lo + 1` rows)
    - `12..14`: vertical capped run (`lo + 1` rows, top tile `t0`, body `t1`)
    - `15`: erase/pit rectangle to `$40` (`row..12`, `lo + 1` cols)

### Area, Enemy & Connectivity Tables by Bank
| Bank | Scope | Area Ptrs | Enemy Ptrs | Enemy Base Quirk | Conn Table | Layer / Obj Tables |
| --- | --- | --- | --- | --- | --- | --- |
| **1** | WH/DM/Caves/Castle | `$8523` | `$85A1` | `$88A0 + (ep - $7000)` | `$871B` | `$819B` layer, `$81D5` obj |
| **2** | EH/MI/Caves/Battles | `$8523` / `$A000` | `$85A1` / `$A07E` | `$88A0 + (ep - $7000)` | `$871B` / `$A1F8` | — |
| **3** | Towns & Interiors | `$8523` | `$85A1` | `file +$08A0 + (ep - $7000)` | — | — |
| **4** | Palaces **1, 2, 5** | `$8523` | `$85A1` | `$88A0 + (ep - $7000)` | `$871B` | `$8165/$8166` layer, `$817B` obj |
| **4** | Palaces **3, 4, 6** | `$A000` | `$A07E` | `$88A0 + (ep - $7000)` | `$A1F8` | `$8165/$8166` layer, `$817B` obj |
| **5** | Great Palace (`0..54`) | `$8523` | `$85A1` | `$88A0 + (ep - $7000)` | `$871B` | `$818F` obj |

- **Bank 4 Palace Area Index Ranges:**
  - Table 1 (`$8523`): Palace 1 = `0..13`, Palace 2 = `14..34`, Palace 5 = `35..62`
  - Table 2 (`$A000`): Palace 3 = `0..14`, Palace 4 = `15..35`, Palace 6 = `36..62`
- **Connectivity Format (4 bytes/room `[Left, Down, Up, Right]`):**
  - Target area = `byte >> 2`, target screen = `byte & 3`
  - `$FC` = blocked/unused; `Down`/`Up == $00` = unused (except Palace 1 Room 4 `Up == $00` → Room 0 screen 2).
- **Enemy/Object Entry Format (`2` bytes/entry after length byte `ed[0]`):**
  - `b0`: bits 4–7 = `y_row`, bits 0–3 = `x_col_in_page`
  - `b1`: bits 6–7 = `page` (`0..3`), bits 0–5 = `object_id` (`$00-$3F`)

### Palace hazard dispatch

In both Bank 4 routine tables (`$948D`, `$A98D`), ID `$08` points to the falling-block generator at `$AB98`. IDs `$16` and `$17` share the directional energy-ball shooter at `$9BDD`. In Bank 5's `$948D` table, ID `$20` is the Great Palace electric barrier at `$A234`, which reads the remaining crystal count at `$0794`. These entries represent hazards and progression logic. All seven pointers were checked against USA PRG0.

---

## 4. Towns, NPCs & Dialogue Strings (Bank 3)

- **String Pointer Tables:**
  - West Hyrule: `3:$AFBE` (`52` strings, `0..51`)
  - East Hyrule: `3:$B026` (`46` strings, `0..45`)
- **Town Text Character Encoding:**
  - `$D0..$D9` → `'0'..'9'`
  - `$DA..$F3` → `'A'..'Z'`
  - `$CE` = `'/'`, `$CF` = `'.'`, `$F4`/`$F5` = `' '`, `$F6` = `'-'`, `$FB` = `','`, `$F8`/`$36` = `'!'`, `$F9`/`$34` = `'?'`
  - `$FD`/`$FE` = newline, `$FF` = string terminator
- **NPC Normal / Alt Message Tables:**
  - West Hyrule: normal `3:$A238`, alt `3:$A29C`
  - East Hyrule: normal `3:$A2DC`, alt `3:$A340`
  - Indexed by `(tid - $0A) * 4 + (town & 3)`.
  - **Alt-Text Gotcha:** Only NPC handlers that execute `INC $05` actually switch to the alt table (`$0A/$0B` 4× talk, `$0D` Saria Guard / Sword Master, `$0E` in Ruto only, `$0F` Wise Man, `$14/$15/$16` Quest Door Openers, `$17/$18` Healers).

---

- **Town ambushes** occur in Saria and Darunia. At 3:$B7CC the actor ID must be $19 through $1C (generated townsfolk). The comparison at $B7DC accepts random bytes below $67 (103 of 256). Fixed clue villagers are excluded even when walking.
- **River guard** uses OAM IDs $01/$03/$05/$07 at 3:$9618. Odd 8x16 IDs select the background pattern table, so extract BG3 pairs $00/$02/$04/$06.

## 5. Title Screen & Prologue Story (Bank 5)

- **PPU Nametable Stream:** File offset `0x16F71` (Bank 5 `$AF61` CPU), terminated by `$FF`.
  - Header: `addr_hi`, `addr_lo`, `ctrl` (`bit 7` = vertical +32 increment, `bit 6` = RLE, `bits 0..5` = count, `0` = `64`).
- **Prologue Story Text:** File offset `0x16941..0x16AB3`, using the same character encoding as towns with `$FD` as segment separator and `$0E` = `'@'`.

---

## 6. Audio Engines & SFX (Bank 6)

### Engine 1 (Title Screen)
- **Song table:** `6:$84DA` (chains bits `1 → 2 → 3 → 4 → loop bit 1` per `6:$82AD..$82CF`)
- **Period table (11-bit NES):** `6:$808F` (hi, `& 7`), `6:$8090` (lo)
- **Duration table:** `6:$8084 + tb + (b & $0F)` when `b & $80 != 0`

### Engine 2 (Overworld, Town, Palace, Great Palace)
- **Song tables:** `6:$A000` (Area 0 Intro, Overworld, Battle, Game Over), `6:$A3CA` (Town Intro/Main/Interior/Item), `6:$A62F` (Palace Intro/Main/Boss/Item/Triforce), `6:$A936` (GP Intro/Main/Dark Link/Boss/Triforce/Ending)
- **Period table (11-bit NES):** `6:$918F` (hi, `& 7`), `6:$9190` (lo)
- **Duration table:** `6:$914D + tb + dur_idx`
- **Packed event byte:** `dur_idx = ((b & 1) << 2) | (b >> 6)`, `note_bits = b & $3E` (`0` = rest/end)
- **NES Pulse frequency:** `freq = 1789773.0 / (16.0 * (T_nes + 1))`

The area music engine saves the previous low-nibble selection in $07DB at 6:$9B6D for an item cue and reads it at 6:$9B5E when selecting the return music.

### SFX Tables (Bank 6)
- **Sword noise:** `6:$912C` (`& $0F`)
- **Explosion noise:** `6:$90E8` (`& $0F`)
- **Jump:** 0:`$94F8..$952A` sets velocity, gravity and airborne state without queuing audio. `$EF=$01` branches at 6:`$92F9` to the SFX reset at `$929C`.
- **Low life:** 7:`$D4D1..$D4F1` requests `$EF |= $40` when displayed life `$0565 < $20` and audio state permits. 7:`$CB18` uses 32 units per container minus one from the total. 6:`$93AE` sets the 48-tick timer and pulse 1 control `$96`, timer `$060`, length index 14 (26 half-frames). The hardware length ends the tone before the software timer expires.
- **Other requests:** 0:`$851F` flute `$EC=$08`, 0:`$8E1D` magic `$EC=$04`, 7:`$D3DA` death `$EC=$01`, 7:`$D8EF` lift movement `$EF=$20`, 7:`$D92D` fairy `$EC=$C0`, 7:`$D9F1` unlocking `$EC=$80`, 3:`$B748` text `$EC=$60`, 0:`$A323` pause `$EE=$08`, 7:`$E8D1` drop `$EF=$04`, 7:`$E79C` key pickup `$EF=$08`.
- **Overworld monster collision:** 0:`$83F3..$83F5` writes `$02` to `$EE`. Both pulses sweep together. In a clean Bank 6 capture, frames 0–78 are the cue and frame 79 begins music.
- **World 0 side-view exit:** 7:`$CF9D..$CF9F` stores `$04` in `$05E9` (cleared for region 0, area 0 at `$CFAC`). 0:`$8899..$889C` copies it to `$EE`. This is a separate rising pulse 2 sweep.
- **Hurt period indices:** `6:$963F` (`5` bytes)

---

## 7. RPG & Combat Tables (Bank 7)

- **Attack Power per Level (1–8):** `7:$E66D` → `[2, 3, 4, 6, 9, 12, 18, 24]`
- **XP to Next Level (Levels 1→2 .. 7→8, 8th = 9000 1-UP):**
  - Attack: `200, 500, 1000, 2000, 3000, 5000, 8000, 9000`
  - Magic: `100, 300, 700, 1200, 2200, 3500, 6000, 9000`
  - Life: `50, 150, 400, 800, 1500, 2500, 4000, 9000`
- **Spell MP Cost Matrix (8 spells × 8 Magic levels, `0:$8D7B` display scale):**
  - Shield: `32, 24, 24, 16, 16, 16, 16, 16`
  - Jump: `48, 40, 32, 32, 20, 16, 12, 8`
  - Life: `70, 70, 60, 60, 50, 50, 50, 50`
  - Fairy: `80, 80, 60, 60, 40, 40, 40, 40`
  - Fire: `120, 80, 60, 30, 16, 16, 16, 16`
  - Reflect: `120, 120, 80, 48, 40, 32, 24, 16`
  - Spell: `120, 112, 96, 80, 48, 32, 24, 16`
  - Thunder: `120, 120, 120, 120, 120, 120, 100, 64`

### Palace combat exceptions

Boss keys and crystal placement persist independently. Rebonack (4:$AF91), Horsehead (4:$BCA1) and Thunderbird (5:$A33B) test screen 1 via 7:$C2A6. The crystal tests screen 3 at 4:$9A73. The death paths at 4:$B202, 4:$BC69 and 5:$A3E5 write $FF to $6E1D indexed by enemy ID ($6E3F for Thunderbird). Bank 7 checks that runtime value at $DE07 and produces key $08 at $DE18. Collecting the key clears its presence bit at 7:$E778. Count these drops separately from keys placed in room data.

Rebonack stays mounted at exactly 36 HP. The unsigned branch at `4:$B00B-$B00D` skips dismount when HP is at least `$24`. Below that threshold, `4:$B025-$B032` spawns enemy `$0A` in slot 3 with a fresh 48 HP. Its contact damage code is 0 (`4:$AA03`), while mounted `$20` uses code 3.
The mounted patrol dispatches through `4:$A9CD` to `$AFBC` and does not shoot. The projectile routine at `$B0AD` belongs to a different entry (`$A9C9`). The rider ($0A) dispatches through `$A9A1` to `$B23F`, which calls the Iron Knuckle routine. At `$9C91-$9C97` the temporary enemy code becomes $1A, enabling flying blade type 5 at `$9CAC`. World 4 loads the $A900 table, so the blade deals DC 3 (`4:$A91C = $53`, masked at `7:$E45F`).

- Bank 7 `$D6AD` reads initial HP from `$6D21,Y`. Bank 4 type A (`$9421`) gives Horsehead 32. The regional override at `4:$BC89` uses `$BC76` for Helmethead (48) and Gooma (144). Type B (`$A921`) gives Rebonack 72, Barba 192 and Carock 16. Bank 5 `$9421` gives Thunderbird 192.
- Helmethead and his floating helmets use different damage codes. Bank 7 `$CE77` copies the type A table from `4:$9400` to `$6D00`. Projectile hits at `7:$E45C` use `$6D17[type] & 7`. Helmethead fires type 2 (`4:$BAE8`, `$9419 = $03`, DC 3) on a 128-frame cadence. A detached helmet is enemy `$22` (`4:$BB2D`), so contact uses `$951B = $31` (DC 1 via `7:$E308`). Its shots follow `4:$BD6F` to `$9BE5` and select type 1 at `$9C39` (`$9418 = $00`, DC 0).
- Dark Link's `$23` entry is a trigger. The actual fight starts with 8 at `5:$979A` and decrements once per successful hit at `5:$9AD3`, independent of Attack level.
- Bank 7 `$E6DD` checks bit 5 of `$6DF9,Y` for Flying Blade and Fire immunity. The boss IDs in `4:$94F9`, `4:$A9F9` and `5:$94F9` have this bit set. Handle reflected magic separately.
- Thunder clears projectiles (`0:$91FB`) and tests `$6E41,Y` at `0:$921D`. Bit 7 grants immunity. Bit 5 selects attack index 1 (2 damage for Thunderbird) instead of 9 (50 damage). See `7:$E732` and `7:$E675`. The corresponding attribute tables start at `4:$9541`, `4:$AA41` and `5:$9541`.

---

### Flying blade and FIRE

The shared projectile path sets Y at 0:$9831. At 0:$98AB it calls 7:$D1CE, which updates horizontal position and jumps from $D207 to $D247, skipping the Y movement code at $D20A. The ordinary FIRE shot travels straight. The following call to 7:$F27D checks clipping.

## 8. CHR Bank Roles (4 KiB SPR / 4 KiB BG)

Each `8 KiB` CHR chunk in `z2.nes` is split into `4 KiB` Sprite (`$0000-$0FFF`) and `4 KiB` Background (`$1000-$1FFF`):

| CHR | Sprite Half (`SPRn`) | Background Half (`BGn`) |
| --- | --- | --- |
| **0** | Title screen sword (`$EA..$FE`), stars | Title screen logo/waterfall/cliff, HUD punctuation (`$0E`, `$9C`, `$CF`, `$F6`, `$F8`, `$FA`, `$FB`) |
| **1** | Outdoor/Cave enemies (Bot, Ache, Tektite, Goriya, Daira, Octorok, Deeler, Megmat, Lowder, BagoBago, Myu, Moa), Torch flame (`$52/$53`) | Outdoor/Cave/North Castle BG (grass, clouds, cactus, rocks, lava/water, Zelda bier `$28-$2C`, font `$D0-$F3`) |
| **2** | East Hyrule / Maze Island enemies (Leever, AruLowder, Zora, Girobokku, Boon, Lizalfos), Wosu (`$C0-$CA`), Elevator (`$AC`) | Town brick/roof/bush/window (`$90-$A9`) |
| **3** | Town NPCs (Wise Man `$D0-$D7`, Woman `$D8-$E7`, Man `$E8-$F3`, Young Lad walk pair `$CA/$CB` and Wise Man spell frame `$CC/$CE`) | Town exteriors, interiors, Bagu's Hut, King's Tomb (`$2C-$B2`) |
| **4** | Link (`$00-$5F`), Keys/Jars/P-Bags/Fairy/Key Items (`$68-$AA`), Stalfos (`$E0-$E7`), Iron Knuckle (`$F0-$FF`) | Palace 1–6 bricks, columns, statues, pedestals, windows, curtains, breakable blocks; Horsehead (`$12-$2F` via odd 8×16 OAM IDs `$13-$2F`) |
| **5** | Palace 2–4 bosses: Helmethead (`$D0-$D6`), Carock (`$E0-$E6`), Rebonack (`$DC-$DF`, `$F0-$F2`) | — |
| **6** | Palace 5–6 bosses: Gooma (`$E0-$E6`), Barba (`$F2-$F8`) | — |
| **7** | Great Palace enemies & boss: Fokka (`$C6-$CA`), Wizrobe (`$D0-$D2`), Thunderbird (`$D8-$DE`) | — |
| **8** | — | Overworld terrain tiles (`$56-$71`, `$FE`), Overworld Link (`$74-$7B`), Overworld monsters (`$48-$53`, `$80-$87`) |

### Enemy sprite pairs

- 2:$95DC lists Girobokku frames ($01/$03 and $05/$03). At $95E4 Boon uses $0B/$0D and $0B/$0F. These odd IDs select BG2. Zora uses SPR2 pairs $DE/$E0 and $E2/$E4. Lizalfos alternate legs at $95FE use BG2 $18/$1A.
- 7:$F0B9 selects Bago Bago frame offsets $0C or $0E. The tile bytes at $EE5D are $C0/$C2 and $C0/$C4, with the same first half in both frames.
