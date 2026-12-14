"""Create and launch save-state packs for standalone subgames in play/nes/."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from bps import write_bps
from subgame_pack import ROOT, find_play_rom, run_cli


def _build_subgame(game: str, mmc3: bool = False) -> None:
    if mmc3:
        subprocess.run([sys.executable, str(ROOT / 'tools/build_mmc3.py'), '--game', game], check=True)
        return
    subprocess.run([sys.executable, str(ROOT / f'tools/pack_{game}.py')], check=True)
    src = ROOT / f'build/subgames/{game}.nes'
    dst = ROOT / f'play/nes/{game}.nes'
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    if game == 'snake':
        base_rom_name = 'z2.nes'
    elif game == 'sml':
        base_rom_name = 'sml.gb'
    else:
        base_rom_name = f'{game}.nes'
    write_bps(
        ROOT / 'roms' / base_rom_name,
        dst,
        out_bps_path=ROOT / f'play/bps/{game}.bps',
        metadata=f'{game} | Barba Edition',
    )


GAMES: dict[str, dict] = {
    'dk': {
        'rom': ROOT / 'play/nes/dk.nes',
        'scenarios': ROOT / 'tools/scenarios/dk_scenarios.lua',
        'timeout': 90,
        'slots': [
            ('title', 'Title Screen (Barba Kong)', 'Barba Kong title screen with fireball cursor. Press Start to begin.'),
            ('stage_25m', '25m Stage (Girders)', "Lil' Barba at the start of 25m with Big Bad Link tossing barrels and Princess Zelda at the top."),
            ('fury_25m', '25m Flame Fury', "Lil' Barba in 25m with Flame Fury (hammer) active! Smash barrels and fireballs."),
            ('stage_50m', '50m Stage (Conveyors)', "Lil' Barba on 50m (conveyor/pie stage) with Big Bad Link and fireballs."),
            ('stage_75m', '75m Stage (Elevators)', "Lil' Barba on 75m (elevators & springs stage)."),
            ('stage_100m', '100m Stage (Rivets)', "Lil' Barba on 100m (rivets stage) with Big Bad Link and Z2 Bubbles."),
        ],
    },
    'duck': {
        'rom': ROOT / 'play/nes/duck.nes',
        'scenarios': ROOT / 'tools/scenarios/duck_scenarios.lua',
        'timeout': 120,
        'slots': [
            ('title', 'Title Screen (Villager Hunt)', 'Villager Hunt title screen. Press A to start Game A, Game B, or Game C.'),
            ('barba_intro', 'Barba Intro & Jump', 'Full-body Barba walking across the grass and leaping in with the Z2 downstab graphic.'),
            ('game_a', 'Forest (Game A, 1 Villager)', 'Round 1 Forest with a Zelda II villager flying across the sky. Aim with D-pad and press A for fireball burst!'),
            ('plains', 'Plains (Round 2 Grass)', 'Round 2 Overworld Grass with a Zelda II villager flying across the sky.'),
            ('desert', 'Desert (Round 3 Desert)', 'Round 3 Desert with a Zelda II villager flying across the sky.'),
            ('barba_catch', 'Barba Catch Celebration', 'Barba popping up from the grass holding the caught villager.'),
            ('link_laugh', 'Villainous Link Laugh', 'Villainous Link popping up laughing after a miss!'),
            ('game_b', 'Game B (2 Villagers)', 'Game B with two Zelda II villagers flying at once.'),
            ('game_c', 'Game C (Octoroks & Moas)', 'Game C with Zelda II Octoroks, Moas, and Palace Plates flying.'),
            ('perfect_round', '10/10 Perfect Round Clear', 'End of a 10/10 round right before the PERFECT!! fanfare, roar, and screen shake.'),
        ],
    },
    'smb': {
        'rom': ROOT / 'play/nes/smb.nes',
        'scenarios': ROOT / 'tools/scenarios/smb_scenarios.lua',
        'timeout': 240,
        'slots': [
            ('end_1_1', 'World 1-1 Flagpole (-> 1-2)', 'Super Barba right at the World 1-1 flagpole. Jump onto the flag and watch the palace + transition to 1-2.'),
            ('end_1_2', 'World 1-2 Flagpole (-> 1-3)', 'Inferno Barba right at the World 1-2 flagpole. Jump onto the flag and watch the palace + transition to 1-3.'),
            ('end_1_3', 'World 1-3 Flagpole (-> 1-4)', 'Super Barba right at the World 1-3 flagpole. Jump onto the flag and watch the palace + transition to Castle 1-4.'),
            ('end_1_4', 'World 1-4 Bridge (Villainous Link)', 'Inferno Barba on the Castle 1-4 bridge right before Villainous Link and the Triforce Axe.'),
            ('end_2_2', 'World 2-2 Flagpole (-> 2-3)', 'Super Barba right at the World 2-2 flagpole. Jump onto the flag and watch the palace + transition to 2-3.'),
            ('end_2_3', 'World 2-3 Flagpole (-> 2-4)', 'Inferno Barba right at the World 2-3 flagpole. Jump onto the flag and watch the palace + transition to Castle 2-4.'),
            ('end_3_1', 'World 3-1 Flagpole (-> 3-2)', 'Super Barba right at the nighttime World 3-1 flagpole. Jump onto the flag and watch the palace + transition to 3-2.'),
            ('end_4_1', 'World 4-1 Flagpole (-> 4-2)', 'Inferno Barba right at the World 4-1 flagpole. Jump onto the flag and watch the palace + transition to 4-2.'),
        ],
    },
    'sml': {
        'rom': ROOT / 'play/nes/sml.nes',
        'scenarios': ROOT / 'tools/scenarios/sml_scenarios.lua',
        'timeout': 60,
        'slots': [
            ('title', 'Title Screen (Super Mario Land)', 'Super Mario Land title screen (GB -> NES static translation). Press Start to begin World 1-1.'),
            ('world_1_1', 'World 1-1 (Birabuto Kingdom)', 'Mario at the start of World 1-1 with MMC3 HUD split, scrolling, DAA timer, and 2A03 audio.'),
        ],
    },
    'snake': {
        'rom': ROOT / 'play/nes/snake.nes',
        'scenarios': ROOT / 'tools/scenarios/snake_scenarios.lua',
        'timeout': 90,
        'slots': [
            ('title', 'Title Screen (Barba Snake)', 'Barba Snake title screen. Select Quest Mode (4 stages) or Endless Mode.'),
            ('stage1_grass', 'Stage 1: Hyrule Field', 'Quest Stage 1 in Hyrule Field. Eat 10 Red Jars to advance!'),
            ('stage2_mountain', 'Stage 2: Death Mountain', 'Quest Stage 2 with craggy Death Mountain boulders.'),
            ('stage3_palace', 'Stage 3: Palace Halls', 'Quest Stage 3 inside the Palace colonnade.'),
            ('stage4_lava', 'Stage 4: Great Palace Lava Lair', 'Final Quest stage with animated bubbling lava pools and corner torches!'),
            ('endless', 'Endless Mode', 'Endless arcade mode with progressive speed-ups, bonus Fairies, and session Best.'),
        ],
    },
    'wheel': {
        'rom': ROOT / 'play/nes/wheel.nes',
        'scenarios': ROOT / 'tools/scenarios/wheel_scenarios.lua',
        'timeout': 180,
        'slots': [
            ('title', 'Title Screen (Wheel of Barba)', 'Wheel of Barba title screen. Press Start to begin.'),
            ('menu', 'Game Setup Menu', 'Menu board showing WHEEL OF BARBA EDITION.'),
            ('board', 'Main Board (Barba & Dark Link)', 'Main puzzle board with Barba, Dark Link contestant, and Zelda II puzzle.'),
            ('barba_walk', 'Barba Unveiling Letter', 'Barba walking across the stage to unveil a letter on the board.'),
            ('spin_wheel', 'Big Wheel Spin', 'Big Wheel spin screen ready to launch the wheel.'),
            ('bonus_prize', 'Bonus Round Prize Select', 'BARBA TREASURE prize selection (switch NO through prizes, then YES).'),
            ('bonus_puzzle', 'Bonus Round Final Puzzle', 'Bonus Round puzzle after accepting a prize; pick letters and solve to win.'),
        ],
    },
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', required=True, choices=sorted(GAMES.keys()))
    parser.add_argument('--mmc3', action='store_true', help='Use play/compat/nes/<game>-compat.nes instead of standalone.')
    parser.add_argument('--force', action='store_true', help='Regenerate all save states.')
    parser.add_argument('--prepare-only', action='store_true', help='Prepare profile without opening Mesen.')
    args = parser.parse_args()

    cfg = GAMES[args.game]
    game_id = f'{args.game}-mmc3' if args.mmc3 else args.game
    rom_path = find_play_rom(f'{args.game}-compat' if args.mmc3 else args.game)
    run_cli(
        game=game_id,
        rom_path=rom_path,
        build_fn=lambda: _build_subgame(args.game, mmc3=args.mmc3),
        slots=cfg['slots'],
        scenarios_lua=cfg['scenarios'],
        timeout=cfg['timeout'],
        force=args.force,
        prepare_only=args.prepare_only,
    )


if __name__ == '__main__':
    main()
