# Playtest: Barba 2.0 release candidate, start to finish

**Time:** ~15 min with checkpoints, or a full playthrough if you want · **Where:** emulator (Mesen) · **Build:** 2.0.0 (#1265)

## What changed
This is the 2.0 release build. Since your last playtest, nothing in the game changed; only the automated tests did.
The question now is "good enough to ship?": the art and text look right, nothing feels broken, and the game can be
played from the title screen to the ending.

## Setup
1. Double-click `play/Play Barba.cmd` for the title screen and a new game.
2. For the jumps: `play/cmd/zelda 2 - core.cmd`, then press F1–F10 once the game appears.

## Do this, and expect
1. New game from the title screen: watch the title, start a file, walk out of the castle → **Expect:** clean title
   art and roar; Barba fully drawn; no stray or garbled tiles anywhere on screen or in the HUD.
2. Core **F2** (Palace 1): fight in both directions with the five-shot volley → **Expect:** enemies take hits and
   die; nothing stays invisible for more than a moment.
3. Core **F8** (Rauru): breathe on villagers, read a sign, enter a door → **Expect:** villagers flee and shout in
   readable text; the burned sign reads cleanly; the door works.
4. Let Barba die once (any checkpoint) and continue → **Expect:** a readable GAME OVER screen, then back in play.
5. Core **F9**: walk right and beat Lava Link → **Expect:** roar, a working fight, boss meter, and the crystal
   celebration after.
6. Core **F10**: walk to and beat Thunderbird, then Dark Barba → **Expect:** both fights finish and the ending and
   credits play through with readable text.

## Pass if
- You reach the ending (step 6) and saw no garbled letters, broken tiles or wrong art on the way.
- Any lag or flicker you saw was brief and didn't stop play.

## Fail if
- Any garbled or wrong tile, letter or sprite (note the step and take a screenshot if you can).
- The game freezes or traps you so you can't continue, or an enemy stays invisible for seconds.

## Tell me
Reply in chat with **pass**, **fail: <step number and what happened>**, or **unsure: <why>**, plus:
- Is anything you saw bad enough to hold 2.0, or is it fine for a later patch?

## Already checked for you
The automated tile checks pass on both ROMs, and the full test run on the release build is in progress; I'll flag
anything it finds.
