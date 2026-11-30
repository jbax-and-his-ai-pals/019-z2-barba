window.BARBA_RELEASE_NOTES = {
  releases: [
    {
      id: "v2.0",
      version: "v2.0",
      title: "The Arcade & MMC3 Overhaul",
      date: "2026-11-28",
      status: "Upcoming Release",
      badgeClass: "b-coupled",
      tags: ["NES 2.0 Mapper 176 (FK23C)", "Mapper 4 (MMC3) Compat", "5 Crossover Subgames"],
      summary:
        "Massive overhaul migrating Zelda II to MMC3 scanline IRQs, adding sampled DMC dragon voices, living scenery, dark-cave firelight, NG+ mountain melting, an 18-spell pause menu, and 5 playable Barba-fied NES subgames accessible from Hyrule portals and Rauru's Arcade.",
      groups: [
        {
          title: "Architecture, Mappers & Distribution",
          preview: {
            src: "previews/cap_barba_title.png",
            w: 256,
            h: 208,
            frames: 120,
            fps: 15,
            caption: "Barba Edition v2.0 Title Screen (NES 2.0 Mapper 176)"
          },
          items: [
            {
              name: "Unified Mapper 176 Flagship ROM",
              text: "Combines Zelda II (MMC3-compatible mode) and 5 crossover subgames in a single NES 2.0 FK23C image."
            },
            {
              name: "Standalone MMC3 (-compat) Builds",
              text: "Dedicated Mapper 4 builds for Zelda II (barba-z2-mmc3.nes) and all 5 active subgames for flashcarts and broad emulator compatibility."
            },
            {
              name: "Clean Public .bps & Collection Packaging",
              text: "Leak-audited .bps patch staging and collection .zip bundles with zero third-party ROM literals."
            },
            {
              name: "RA Telemetry Reservation",
              text: "Reserved WRAM Bank 0 telemetry block and ACTIVE_GAME_ID for post-2.0 RetroAchievements sets."
            }
          ]
        },
        {
          title: "Zelda II: Combat, Spells & Balance",
          preview: {
            src: "previews/cap_barba_grass_attack.png",
            w: 256,
            h: 176,
            frames: 84,
            fps: 20,
            caption: "5-Shot Firebreath Volley & Load Governor"
          },
          items: [
            {
              name: "18-Spell System & 26x20 Pause Menu",
              text: "2-column vanilla-palette pause menu displaying 8 Hyrule spells, 10 Arcade spell slots, MP costs, and the key-item tray."
            },
            {
              name: "5 Active Arcade Spells & Exclusivity",
              text: "DECOY, DOUBLE, BARREL, LUCKY, and LOCK active for 2.0 (AXE, STAR, BLADE, CLOCK, HEAVY archived post-2.0), with single-active exclusivity and fixed LUCKY MP balance."
            },
            {
              name: "Doubled Fireball Range & Load Governor",
              text: "Breath lifetime raised from $21 to $3F (~124 px) with BarbaLoadOk throttling in crowded rooms."
            },
            {
              name: "Boss & Enemy Fixes",
              text: "Carock rebalanced, Dark Barba 24x48 Triforce-hold polished, Gooma mace hitbox OAM index and Helmethead projectile remapping fixed, Rebonack dismount lag resolved, and vanilla Daira stray STA $95E6 MMC3 crash fixed."
            },
            {
              name: "XP 255 Rollover Fix & Random Tick Step",
              text: "Fixed 16-bit XP carry into $0775 so large awards (such as 4,000 XP palace gems) count cleanly past 255 with a 7-14 XP randomized tick step."
            },
            {
              name: "Key-Item Ceremony Silence & Freeze",
              text: "Holds music silent through the post-fanfare item roar/shake while freezing enemy spawns, AI, projectiles, and stomp."
            }
          ]
        },
        {
          title: "Zelda II: Graphics, IRQ Scenery & UI",
          preview: {
            src: "previews/cap_barba_cave_light.png",
            w: 256,
            h: 176,
            frames: 96,
            fps: 20,
            caption: "Dark-Cave Envelope Firelight & Glow Halo"
          },
          items: [
            {
              name: "MMC3 Scanline IRQ Engine",
              text: "Crisp scanline-31 HUD split, encounter and palace entrance cloud parallax, and atomic SEI NMI-tail fix eliminating nametable wrap flicker."
            },
            {
              name: "Living Overworld & Side-View Scenery",
              text: "CHR-animated swaying foliage, rippling water/swamp/lava, and desert sparkles across all 6 terrain types."
            },
            {
              name: "Dark-Cave Envelope Firelight",
              text: "Fireballs cast behind-BG stippled glow halos and drive a 10-step palette/emphasis envelope in unlit caves without the Candle."
            },
            {
              name: "Toggleable Boss Health Meters",
              text: "Choose between the Left 8-Pip Bar or Dark Souls-style Bottom Boss Health Bar (including Palace 6 Rebonack minibosses and zero-flicker HBlank/A12 stability across all 8 bosses)."
            },
            {
              name: "<BOSS> VANQUISHED Boss Defeat Banner",
              text: "Centered 1-line Zelda II villager message box with 1:1 Z2 font, blue borders/shadow, zero-judder curtain expand/collapse, low-HP beep mute, randomized defeat verbs (or LINK EVICTED for Lava Link), and key-drop/XP hold until completion."
            },
            {
              name: "Barba Poses & Crowded-Line Priority",
              text: "64px drop-shaft torpedo fall pose, unclipped looking-up jaw, odd-frame tail OAM priority cycling, Y-aware tip trimming, and full body/tail during town dialogue."
            },
            {
              name: "Cosmetic Gear Bar (Select in Pause Menu)",
              text: "Equip unlocked cross-game trophies (HAT from There's Barba!, TIE from Barba Kong) directly from the pause menu."
            },
            {
              name: "Fatal-Hit & Level-Up Polish",
              text: "Two-torso fatal-hit silhouette, Level-Up BREATH label with fireball icon, and behind-curtain ending toast."
            }
          ]
        },
        {
          title: "Zelda II: Towns, World & Title Screen",
          preview: {
            src: "previews/cap_barba_crossover_portals.png",
            w: 256,
            h: 176,
            frames: 120,
            fps: 20,
            caption: "Barba's Arcade (Rauru) & Hyrule Portals"
          },
          items: [
            {
              name: "Barba's Arcade (Rauru) & Hyrule Portals",
              text: "Rauru arcade hub with moving patrons, OUT OF ORDER / CLEAR! marquees, persistent discovery flags, and context-aware return dialogue."
            },
            {
              name: "NG+ Overworld Mountain Melting",
              text: "In New Game+, overworld firebreath melts Mountain tiles into walkable ground with live PPU attribute updates."
            },
            {
              name: "Town & Sign Refinements",
              text: "14x4 dialogue box expansion, centered intact town signs (burned signs remain top-left), higher town combo thresholds (30/60/100/150/210), restored vanilla Old Woman and Little Kid town sprites, and centered overworld flame."
            },
            {
              name: "Title Screen Overhaul",
              text: "Eviction-backstory scroll, 2nd-roar look-up with screen shake, molten lava shimmer/particles, and top-right V2.0 / B<N> badge."
            }
          ]
        },
        {
          title: "Zelda II: Sampled Audio & Presentation",
          preview: {
            src: "previews/cap_barba_game_over.png",
            w: 256,
            h: 176,
            frames: 64,
            fps: 15,
            caption: "Barba Link Game Over & Reworked Laughs"
          },
          items: [
            {
              name: "Sampled DMC Dragon Roars",
              text: "Digitized Barba roars on the title screen, item/gem pickups, palace crystal placement, Lava Link entrance, and Dark Barba victory (--native-audio fallback preserved)."
            },
            {
              name: "Roar / Screen-Shake Parity",
              text: "Standardized LAIR_SHAKE_X screen shake across all raised-head ceremonial roars, plus Giant Bot splat SFX."
            },
            {
              name: "Game Over Presentation",
              text: "Custom Barba Link Game Over portrait and 5 reworked laughs (compact 4-waveform set on standalone MMC3)."
            }
          ]
        },
        {
          title: "Crossover Subgames (5 Active in v2.0)",
          preview: {
            src: "previews/subgames/feud_stage_barba_modded.png",
            w: 256,
            h: 224,
            frames: 32,
            fps: 15,
            caption: "Barba's Beef (Family Feud) — One of 5 Crossover Subgames"
          },
          items: [
            {
              name: "Unified Transitions & Rewards",
              text: "30-frame wavy wipe-in/wipe-out transitions with clean APU mute and unified WRAM reward unlock hooks."
            },
            {
              name: "There's Barba! (Where's Waldo?)",
              text: "Postcard title, Wyrmling Skill Select cursor, Lava ticket, Overworld Map, fleeing/shouting crowds, Subway cameo, Z2-reel Rocket Slots Moon ending, and Vanilla Moon Ticket fix."
            },
            {
              name: "Barba's Beef (Family Feud)",
              text: "Barba variants vs. Z2 bosses, enemies, and townsfolk; dynamic FK23C CHR-RAM mixer (18 curated lineups on MMC3); Z2 trivia; ordinal round banners; and ambient roars."
            },
            {
              name: "Barba Kong (Donkey Kong)",
              text: "Lil' Barba vs. Big Bad Link with Flame Fury breath, vanilla Z2 Princess Zelda, tumbling Z2 Bombs, Z2 Bits/Bubbles/Shields, and key-moment roars."
            },
            {
              name: "Barba's Hunt (Duck Hunt)",
              text: "Z2 forest, grass, and desert biomes; flying villagers, Octoroks, and Moas; smooth D-pad fireball bursts; Barba P-Bag catches; and Villainous Link laughs."
            },
            {
              name: "Wheel of Barba (Wheel of Fortune)",
              text: "BARBA EDITION / HYRULE PALACE STUDIOS credits, full-body Barba vs. Dark Link, Z2 trivia puzzles, Sprite-0 split guard, 16-bit OAM X-clipping, and full MMC3 port."
            }
          ]
        },
        {
          title: "Tooling, Dashboard & Verification",
          preview: {
            src: "previews/cap_barba_palace_clouds.png",
            w: 256,
            h: 176,
            frames: 72,
            fps: 15,
            caption: "MMC3 IRQ Clouds & Zero-Lag Verification"
          },
          items: [
            {
              name: "Public & Local Web Dashboards",
              text: "Converged GitHub Pages showcase and local dev workspace with animated feature previews, Web Audio speed/pitch controls, subgame comparisons, and title/string/tile inspectors."
            },
            {
              name: "Zero-Lag Performance & Test Suite",
              text: "62/62 perf_stress scenes with 0 lag and 0 HUD shifts, 11+ F-key checkpoint sets (including 10-slot Key Items and NG+), and 95+ unit tests + automated Mesen Lua regressions."
            }
          ]
        }
      ]
    },
    {
      id: "v1.05",
      version: "v1.05",
      title: "Original MMC1 Release (v1.0 - v1.05 Consolidated)",
      date: "2026-11-16",
      status: "Released",
      badgeClass: "b-built",
      tags: ["Mapper 1 (MMC1)", "NES-Native Audio", "v1.0 - v1.05"],
      summary:
        "Consolidates the initial v1.0 release (2026-11-15) through hotfixes v1.01-v1.05 (2026-11-16): full playable Barba in Zelda II on vanilla MMC1 hardware with 5-shot firebreath, dragon spells, chaotic towns, overworld fire, boss parity, and custom ending.",
      groups: [
        {
          title: "Player & Core Mechanics",
          items: [
            {
              name: "24x48 Boss-Derived Barba",
              text: "13 side-view poses with full-body jumps, compact 24px crouch, stone-ceiling head folding, 8x16 flying Wyrmling, and 16x16 mini-Barba overworld avatar with walk chomp."
            },
            {
              name: "5-Shot Diagonal Firebreath Volley",
              text: "Mouth-anchored 5-shot fire-class volleys at every health level with glove-gated brick breaking and block-animation pool exhaustion fix."
            },
            {
              name: "Dragon Thrusts, Stomp & Hazards",
              text: "Upward breath and rising head-butt (Upward Thrust), 64px double-torso downstab (Downward Thrust), easy-enemy jump stomp, and palace/encounter lava & swamp surface support."
            },
            {
              name: "Overworld Dragon Fire",
              text: "Single-tile forest burning ($06 -> $04) with WRAM RLE map-overflow guard, Hidden Kasuto reveal, and town/palace rumble reactions."
            }
          ]
        },
        {
          title: "Spells, Bosses & Combat",
          items: [
            {
              name: "Dragon Spell Kit",
              text: "SCALES (navy/sky-blue shield palette, cast roar, blocked-hit clang & flash), WYRMLNG, METEOR (mid-air Down+B dive + dual floor shockwaves), and INFERNO (4-wave 4-way firestorm + noise roar)."
            },
            {
              name: "Lava Link, Dark Barba & Boss Parity",
              text: "Palace 6 Lava Link boss, 24x48 Dark Barba fight, fireball kills across all 6 palace bosses + Thunderbird (key-drop fix), widened Geldarm sand-sink death, and hidden Red Jar / Rock Lizalfos breath hits."
            }
          ]
        },
        {
          title: "Towns, Menus & Ending",
          items: [
            {
              name: "Town Chaos & Scorched World",
              text: "Fleeing/hiding outdoor villagers, burn-to-ash reactions, 7-glyph floating panic shouts (9 phrases), non-persistent building scorches, burned signs with rotating text, and UT-style rampage combo banner."
            },
            {
              name: "Title, File Select & Custom Ending",
              text: "BARBA I title screen with molten lava and noise-channel roar, toothless File Select / 1-Up dolls, 10-char padded message box (! and ' glyphs), 24x48 ending toast, and 20-entry credits."
            }
          ]
        },
        {
          title: "Build & Verification",
          items: [
            {
              name: "Guarded Build Pipeline & Checkpoints",
              text: "Clean-ROM guarded overlay assembler (tools/build.py), .bps patch round-trip validation, Nov 15 audit resolution, and F-key checkpoint sets (core, bosses, edges, busy, movement, etc.)."
            }
          ]
        }
      ]
    }
  ]
};
