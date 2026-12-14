# Barba Edition Post-2.0 Architecture Specification (Phase 0)

This document defines the unified ROM, WRAM, CHR, OAM, and Scanline IRQ architecture shared identically by both **Mapper 176 (FK23C combined)** and **Mapper 4 (MMC3 standalone)** builds.

---

## 1. PRG-ROM Bank Map & `CUR_PRG_BANK`

Both standalone MMC3 (`256 KB` PRG, Banks 0–15) and combined FK23C's Zelda II slot (`0..256 KB`) share the same 16 KB bank layout:

| Bank | Range | Domain | Notes |
| --- | --- | --- | --- |
| `0–6` | `0..112 KB` | Vanilla Z2 + Hot Loops | Thin hooks and hot per-frame loops only; cold code evicted |
| `7` | `112..128 KB` | Fixed Bank (`$C000–$FFFF`) | Mirrored at Bank 15 (last 16 KB) in MMC3 |
| `8` | `128..144 KB` | `PORTAL_BANK` | Portal / Arcade / Transitions (combined) + shared town/sign dialogue |
| `9` | `144..160 KB` | `CARD_BANK` / `UI_BANK` | Player Card, Options, Menus, Maps |
| `10` | `160..176 KB` | `BANK10` (`COMBAT_BANK`) | Combat, Spells, Unified Particle Engine (`src/particles.inc`) |
| `11` | `176..192 KB` | `BANK11` (`BOSS_BANK`) | Bosses, Setpieces, Cutscenes |
| `12` | `192..208 KB` | `BANK12` (`TOWN_BANK`) | Towns, Dialogue, Secrets |
| `13–14` | `208..240 KB` | Reserved | Superdungeon / Extras |
| `15` | `240..256 KB` | Fixed Bank Mirror | `$C000–$FFFF` in 256 KB MMC3 |

### Atomic `CUR_PRG_BANK` Lag-NMI Contract
- `CUR_PRG_BANK` (`$675A`) records the active 16 KB PRG bank on every `SwapPRG` (`$FFCC`) call.
- On lag-frame NMI (`$C06B`), `LDA $64D5; PHA; JMP LagNmiBank6` (`$FFEC`) pushes `CUR_PRG_BANK` and swaps to Bank 6.
- `LagNmiInBank6` restores `CUR_PRG_BANK` and `$64D5` directly, retiring `LagNmiBankFp6` (`$8506` fingerprint table).

---

## 2. WRAM Layout (`$6000–$7FFF`, Bank 0)

Generated from a single source of truth (`tools/wram_schema.py`), which emits `src/wram_layout.inc` and syncs `tools/ownership_map.json` with compile-time overlap checks.

- `$6000–$633F`: Vanilla area/room buffer (guarded by `RoomTile3`).
- `$6340–$683F`: Existing Barba runtime state, `$6500` OAM shadow, and frozen RA Telemetry (`$6800–$683F`).
- `$6840–$689F` (`96 B`): **Versioned Save Block (`SAVE_EXT_BASE`)** — `MAGIC0 ('B')`, `MAGIC1 ('3')`, `VER ($01)`, `CHK`, `OPT_FLAGS`, `PALETTE_SEL`, `PALETTE_UNLOCK_MASK`, `TROPHY_FLAGS` (8 B), `RUN_STATS`, `BOSS_RUSH_FLAGS`.
- `$68A0–$68DF` (`64 B`): **Unified 8-Slot Particle Pool** — 8 parallel 8-byte arrays (`PTCL_KIND`, `PTCL_TMR`, `PTCL_X_LO`, `PTCL_X_HI`, `PTCL_Y`, `PTCL_VX`, `PTCL_VY`, `PTCL_ATTR_TILE`).
- `$68E0–$690F` (`48 B`): **Unified Scanline Split Queue (`IRQ_Q_*`)** — `MAX_IRQ_SPLITS = 5`.

---

## 3. CHR-ROM Allocation & HUD Isolation

- **Vanilla banks `0–127`:** Read-only except for intentional 1:1 Link→Barba replacements.
- **Declarative allocator (`tools/chr_allocator.py`):** Manages extended 1 KB banks `104–255`, validates zero collisions against `vanilla_sprite_tiles.json` / `vanilla_bg_tiles.json` / `HUD_SPRITE_PAIRS` / `TOWN_SPRITE_PAIRS`, enforces `<= 256` banks (MMC3 limit), and emits `src/chr_banks.inc`.
- **Immutable HUD Sprite Bank (`CHR_BANK_HUD_SPR = 185`):** Mapped to `R3` during VBlank for scanlines `0–30` in side-view (`$0736 == $0B`), then swapped to gameplay `R3` at the scanline-31 HUD split. (Reclaimed from the unused Rebonack `$12` slot; `128–131` hold Arcade R0/R1, and 36 odd-half duplicates exist across 2 KB `R0/R1` animation pairs.)

---

## 4. Single-Pass 5-Lane OAM Compositor (`$6500` Shadow)

Replaces multi-pass OAM swap routines with one cursor-allocated (`OAM_CURSOR`) priority pipeline in side-view:
1. **Lane 0:** HUD meter fills (`$02F8/$02FC`) & LOCK reticle.
2. **Lane 1:** Barba head/torso/trail + Waldo hat / equipped gear.
3. **Lane 2:** Villager shouts, town combo banner/counter, boss meter pips.
4. **Lane 3:** Filtered vanilla actors (`$0200–$02FF`, preserving enemy OAM rotation, skipping `$F5` and `Y >= $F0`, rebasing bit 0).
5. **Lane 4:** Ambient particles (`ParticleEmitOam6`), behind-BG clouds, and chimney smoke (gracefully shed first under sprite pressure).

---

## 5. Unified Table-Driven Scanline Split Queue

One sorted per-frame split list (`MAX_IRQ_SPLITS = 5`) built by `IrqBuildQueue6` in VBlank:
- `IRQ_Q_DELTA[5]`, `IRQ_Q_FLAGS[5]` (bit 0: scroll, bit 1: mask, bit 2: CHR, bit 3: BG color `$3F00`), `IRQ_Q_SCROLLX[5]`, `IRQ_Q_CTRL[5]`, `IRQ_Q_MASK[5]`, `IRQ_Q_CHR_REG[5]`, `IRQ_Q_CHR_BANK[5]`.
- Executed by one constant-cycle, HBlank-aligned IRQ handler in Fixed Bank 7 that latches the next delta immediately, applies flagged writes in HBlank, restores `$64D5 -> $8000`, and increments `IRQ_GEN`.
