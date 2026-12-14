# Game Boy Mode & `gb2nes` Pipeline Plans (Post-2.0)

> **Status:** Brainstorm / Parked Roadmap Tracks (see [BRAINSTORM-Z2.md](BRAINSTORM-Z2.md#parking-lot--maybe--separate-track)).
> Two distinct tracks capture the Game Boy aesthetic and DMG subgame goals without forcing a slow runtime LR35902 interpreter onto the 1.79 MHz NES 6502.

---

## Track A — *Barba Edition* "Game Boy Mode" (DMG Aesthetic & Audio Toggle)

Rather than re-injecting the separate Game Boy *Zelda II* project into `barba.nes`, provide a toggleable **Game Boy Mode** inside *Barba Edition* that shifts palettes, visuals, and audio to match the DMG look and feel.

### 1. Palette & Display Layer (MVP)
- **DMG 4-Shade Olive-Green Palette Set:**
  - Map NES PPU palettes (`$3F00-$3F1F`) through a global DMG override table when Game Boy Mode is enabled:
    - Shade 0 (lightest): `$2A` / `$39` (light olive/cream)
    - Shade 1: `$19` / `$29` (mid-light green)
    - Shade 2: `$09` / `$1A` (dark olive)
    - Shade 3 (darkest): `$0F` / `$0D` (black / deep olive-black)
  - Hook into the palette arbiter (`src/palette_arbiter.inc`) so overworld, side-view, HUD, title, and fade-in/fade-out transitions all respect the 4-shade DMG ramp without clobbering sprite transparency (`$3F00`).
- **Options Menu Toggle:**
  - Add a `GB MODE` (`OFF` / `ON`) toggle in `src/options_menu.inc` backed by a bit in `OPT_FLAGS` (persisted in the extended SRAM block).
- **Optional Viewport Framing (Phase 2):**
  - Optional letterbox/bezel or DMG Pocket-style border via `src/scanline_irq.inc` (top/bottom blanking + side mask).

### 2. Audio & Soundfont Layer
- **DMG-Style 2A03 Adaptation:**
  - Option or automatic pairing with `GB MODE` to swap envelope/duty tables for a crisper DMG Pulse 1/2 + Triangle bass + crisp Noise percussion feel (mirroring the GB *Zelda II* music sketches in reverse).
  - Keep `Sampled Roar` optional or bit-crushed/envelope-shaped to blend with DMG audio.

### 3. Optional Visual Polish (Phase 3)
- Selective CHR bank swaps or simplified 4-shade tile variants (bricks, HUD font, hearts/magic bars) to echo the companion Game Boy *Zelda II* project.

---

## Track B — `gb2nes` Static Translation Pipeline (`tools/gb2nes.py`)

**Goal:** Build-time ingestion of clean 64 KB DMG ROMs (benchmark target: ***Super Mario Land***, `DMG-MLA-USA`, MBC1) into Mapper 176 PRG/CHR banks, running at **locked 60 FPS** inside *Barba Edition* (and standalone compat ROMs).

### 1. Why Static Recompilation (Not Runtime Emulation)
- NES 2A03 (1.79 MHz 6502) cannot interpret 4.19 MHz Sharp LR35902 opcodes at 60 FPS (~1–2 FPS max).
- Static AOT translation (`LR35902 → 6502`) + native 6502 hardware shims for hot loops keeps frame time within the ~29,780-cycle NES budget.

### 2. Core Pipeline (`tools/gb2nes.py` + `tools/pack_sml.py`)
1. **Asset & CHR Extraction (build-time only, no original ROM data committed):**
   - Decode GB 2bpp interleaved tiles → NES 2bpp planar CHR banks.
   - Map `160×144` (20×18 tiles) centered inside the `256×240` NES nametable, surrounded by a DMG bezel.
2. **LR35902 → 6502 Static Translator:**
   - **Zero-Page CPU State:** `GB_A`, `GB_F`, `GB_BC`, `GB_DE`, `GB_HL`, `GB_SP` in ZP (`$00-$FF`) for fast 2–3 cycle access.
   - **Lazy Flag Optimization:** Only materialize `Z / N / H / C` when a subsequent instruction actually reads them (critical for staying under ~25k cycles/frame).
   - **`DAA` & `CB` Ops:** Compact 6502 `DAA` lookup/helper for BCD score/coins/timer; inline or table-driven `BIT`/`SET`/`RES`/rotates.
   - **Control Flow & Banking:** Map MBC1 banks to Mapper 176 PRG banks; resolve `JP (HL)` jump tables via static dispatch tables (plus optional per-game address annotations).
3. **NES Hardware Shim Runtime:**
   - **`LYC` Status Bar Split:** Map SML's `LYC` HUD split (`MARIO / WORLD / TIME`) directly to the MMC3 scanline IRQ (`$C110`).
   - **Hot-Loop Native Overrides (critical for 60 FPS):** Replace SML's HRAM OAM DMA loop, column/scroll tilemap writer, and VBlank VRAM copy loop with native 6502 routines writing shadow OAM and a compact VBlank PPU queue.
   - **2A03 Audio Bridge:** Map GB `$FF10-$FF26` writes (Pulse 1/2, Wave → Triangle, Noise) to NES APU registers (`$4000-$4013`).
   - **Input (`$FF00`):** Translate NES controller bits to GB D-pad / A / B / Start / Select matrix reads.

### 3. Benchmark Milestones (*Super Mario Land*)
1. **M1 — Boot & Title:** `gb2nes.py` decodes SML banks, converts CHR, renders centered `160×144` Title Screen with DMG bezel at 60 FPS.
2. **M2 — World 1-1 Playable:** Native OAM + scroll shims + MMC3 `LYC` HUD split + `DAA` score/timer verified at 60 FPS in Mesen.
3. **M3 — Full Game & Audio:** Worlds 1–4 (including Marine Pop / Sky Pop / Tatanga) + 2A03 audio bridge verified.
4. **M4 — Barba Crossover (Optional):** Swap Mario sprites for Lil' Barba, add portal entry/exit and reward hook (`SUBGAME-INTAKE.md`).
