# Zelda II: Barba Edition v2.0 — Release Notes & Patch Guide

## What is Barba Edition?

**Zelda II: Barba Edition** is a Zelda II ROM hack starring **Barba**, the Palace 6 dragon, in a role-swap with Link. Alongside the main adventure, v2.0 introduces **five NES crossover subgames**—accessible both through in-game Hyrule portals and **Barba's Arcade** in Rauru (in the combined build) and as **standalone ROMs**. Each subgame preserves its guest game's core gameplay while bringing over Barba, Zelda II art, and thematic twists.

---

## Patches, Base ROMs & Compatibility

Barba Edition v2.0 is distributed as **BPS** patches in two mapper tiers:

- **Flagship Tier — NES 2.0 Mapper 176 (FK23C):** Used for the combined Zelda II + Subgames experience and flagship standalone subgames (including dynamic character mixing in *Barba's Beef*). Requires a modern NES 2.0-capable emulator such as **Mesen**.
- **Compatibility Tier — Mapper 4 (MMC3):** Standard MMC3 patches for standalone *Zelda II: Barba Edition* and all five standalone subgames. Designed for broad compatibility with older emulators and flashcarts.

| Patch Title | Base ROM Required | Mapper |
| --- | --- | --- |
| **Zelda II: Barba Edition** (Standalone MMC3) | *Zelda II: The Adventure of Link* (USA PRG0)* | Mapper 4 (MMC3) |
| **There's Barba!** | *Where's Waldo?* (USA) | Mapper 176 / Mapper 4 (MMC3) |
| **Barba Kong** | *Donkey Kong* (USA / Rev A) | Mapper 176 / Mapper 4 (MMC3) |
| **Barba's Hunt** | *Duck Hunt* (World) | Mapper 176 / Mapper 4 (MMC3) |
| **Barba's Beef** | *Family Feud* (USA) | Mapper 176 / Mapper 4 (MMC3) |
| **Wheel of Barba** | *Wheel of Fortune* (USA) | Mapper 176 / Mapper 4 (MMC3) |

*\*Zelda II base ROM must be a clean, headered USA PRG0 dump with SHA-256:*
`ad8c0fbcf092bf84b48e69fd3964eea4ed91bfe62abc352943d537979782680c`

---

## Headline Features Since v1.05

- **Full 24×48 Dragon Hero:** Play as Barba with animated head, neck, and wiggling tail sprites, plus sampled dragon roar audio and screen shake on the title screen, item pickups, and palace crystal placements.
- **Five-Shot Fire Breath & Spells:** Breathe five-shot fireballs, cast **Inferno** and **Meteor**, and use **Scales** (Shield) with custom visuals and audio.
- **Bosses & Palaces Overhaul:**
  - Dark Souls-style bottom boss health bar across all 8 bosses (including Palace 6 Rebonack).
  - Boss defeat banners (*Vanquished* / *Link Evicted*) in the combined build.
  - Updated Lava Link confrontation, palace/overworld cloud parallax, and animated scenery.
- **Living Towns & Barba's Arcade:**
  - Fleeing and burning villagers, town combo banners, and centered town signs.
  - **Barba's Arcade** in Rauru (combined build) featuring a status-bar ticker, a **Player Card** on pause to track discovered games and unlocked spells, and **5 discoverable crossover subgames** hidden across Hyrule that reward Arcade spells and cosmetic gear.
- **Five Standalone Crossover Subgames:** *There's Barba!*, *Barba Kong*, *Barba's Hunt*, *Barba's Beef*, and *Wheel of Barba*—all playable standalone from start to finish.

---

## Known Differences & Notes

- **Standalone MMC3 Zelda II:** The standalone Mapper 4 (MMC3) Zelda II patch does not include the *Vanquished* or *Dark Barba* defeat banners (and does not include the Arcade/portal crossover).
- **Three-Barrel Chase:** The three-barrel chase sequence has some minor lag and ships as is.

---

## How to Apply a BPS Patch

1. Obtain a clean, headered copy of the required base ROM listed in the table above.
2. Open a BPS patcher such as **Flips (Floating IPS)** (Windows/Linux), **MultiPatch** (macOS), or **RomPatcher.js** (web).
3. Select **Apply Patch**, choose the `.bps` patch file, and then select your matching base ROM.
4. Save the patched output `.nes` file and load it in your emulator or flashcart.
