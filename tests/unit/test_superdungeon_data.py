"""Unit tests for tools/superdungeon_data.py."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

import superdungeon_data as sd  # noqa: E402


class TestSuperdungeonData(unittest.TestCase):
    def test_generated_inc_up_to_date(self) -> None:
        self.assertEqual(sd.check_all(), [])

    def test_procedural_tables_and_templates(self) -> None:
        self.assertEqual(len(sd.SD_PALETTES), 31)
        self.assertEqual(sd.SD_PROC_PAL_START + sd.SD_PROC_PAL_COUNT, len(sd.SD_PALETTES))
        for idx, pal in enumerate(sd.SD_PALETTES):
            self.assertEqual(len(pal), 16)
            if idx >= 1:
                self.assertEqual(pal[0], 0x0F, f'Palette {idx} must be palace interior ($0F)')
        self.assertEqual(len(sd.SD_BOSSES), 7)
        for idx, b in enumerate(sd.SD_BOSSES):
            self.assertEqual(len(b), 9, f'Boss {idx}')
            self.assertIn(b[8], range(8), f'Boss {idx} y_idx out of range')
        # 48px bosses (Horsehead, Gooma) spawn at y_idx=6 ($A0) so they stand on the floor
        self.assertEqual(sd.SD_BOSSES[0][8], 6)
        self.assertEqual(sd.SD_BOSSES[3][8], 6)
        for pname, pool in sd.SD_ENEMY_POOLS.items():
            self.assertEqual(len(pool), 8, pname)
        self.assertIn('W3Easy', sd.SD_ENEMY_POOLS)
        self.assertNotIn(0x18, sd.SD_ENEMY_POOLS['W5'])  # avoid glitchy Orange Fokka
        for tname, tworld, trm in sd.SD_BOSS_TEMPLATES:
            sd.validate_room_spawns(trm, tworld)
            self.assertTrue(trm.flags & sd.FLAG_BOSS_ROOM)
        for sname, sworld, srm in sd.SD_SANCTUARY_TEMPLATES:
            sd.validate_room_spawns(srm, sworld)
            self.assertTrue(srm.flags & sd.FLAG_ELEV_DOWN)

    def test_all_five_floors_valid(self) -> None:
        self.assertEqual(len(sd.FLOORS), 5)
        for idx, floor in enumerate(sd.FLOORS):
            is_final = idx == len(sd.FLOORS) - 1
            sd.validate_floor(floor, is_final_floor=is_final)
            for rm in floor.rooms:
                area = rm.encode_area(floor.world)
                self.assertEqual(area[0], len(area))
                self.assertLessEqual(len(area), 255)
                enemies = rm.encode_enemies()
                self.assertEqual(enemies[0], len(enemies))
                self.assertEqual(enemies[0], 1 + 2 * len(rm.enemies))

        # Floor 0: 1-room outdoor entrance with clouds & down elevator at col 23
        f0 = sd.FLOOR_0
        self.assertEqual(len(f0.rooms), 1)
        self.assertTrue(f0.rooms[0].flags & sd.FLAG_OUTDOOR_CLOUDS)
        self.assertTrue(f0.rooms[0].flags & sd.FLAG_ELEV_DOWN)
        self.assertEqual(f0.rooms[0].conn[1], sd.CONN_DESCEND)

        # Floors 1..3: 2 rooms, Room 0 has elev_up, Room 1 has elev_down
        for floor in sd.FLOORS[1:4]:
            self.assertEqual(len(floor.rooms), 2)
            self.assertTrue(floor.rooms[0].flags & sd.FLAG_ELEV_UP)
            self.assertEqual(floor.rooms[0].conn[2], sd.CONN_ASCEND)
            self.assertTrue(floor.rooms[1].flags & sd.FLAG_ELEV_DOWN)
            self.assertEqual(floor.rooms[1].conn[1], sd.CONN_DESCEND)

        # Floor 4: 2 rooms, Room 0 has elev_up, Room 1 has no elevator
        f4 = sd.FLOORS[4]
        self.assertEqual(len(f4.rooms), 2)
        self.assertTrue(f4.rooms[0].flags & sd.FLAG_ELEV_UP)
        self.assertEqual(f4.rooms[0].conn[2], sd.CONN_ASCEND)
        self.assertFalse(any(op.kind in ('elevator', 'elev_down', 'elev_up') for op in f4.rooms[1].ops))

    def test_bank5_encoding(self) -> None:
        rm = sd.RoomDef(
            name='b5_test',
            width_screens_minus_1=1,
            init_cf=0x0F,
            ground_type=0,
            no_ceiling=False,
            bg_pal=1,
            spr_pal=0,
            bg_map=0,
            flags=sd.FLAG_ELEV_UP | sd.FLAG_ELEV_DOWN,
            conn=(0xFC, sd.CONN_DESCEND, sd.CONN_ASCEND, 0xFC),
            ops=(
                sd.op_cf(2, 0x08),
                sd.op_elev_shaft_up(7),
                sd.op_crumbly_bridge_1h(10, 9, 2),
                sd.op_column(13, 2, 9),
                sd.op_ironknuckle_statue(15, 9),
                sd.op_elev_shaft_down(23),
            ),
            enemies=(),
        )
        area = rm.encode_area(world=5)
        body = area[4:]
        self.assertIn(0x71, body)
        self.assertIn(0xF8, body)
        self.assertIn(0x0A, body)
        self.assertEqual(body.count(0x06), 4)  # 2 cols up-shaft + 2 cols down-shaft

    def test_spawn_validator_rejects_bad_elev_x_and_blocked_spawns(self) -> None:
        bad_elev = sd.RoomDef(
            name='bad_elev',
            width_screens_minus_1=1,
            init_cf=0x0D,
            ground_type=0,
            no_ceiling=False,
            bg_pal=1,
            spr_pal=0,
            bg_map=0,
            flags=sd.FLAG_ELEV_DOWN,
            conn=(0xFC, sd.CONN_DESCEND, 0x00, 0xFC),
            ops=(sd.op_elev_shaft_down(26),),
            enemies=(),
        )
        with self.assertRaises(ValueError):
            sd.validate_room_spawns(bad_elev, world=3)

        blocked = sd.RoomDef(
            name='blocked_test',
            width_screens_minus_1=1,
            init_cf=0x0D,
            ground_type=0,
            no_ceiling=False,
            bg_pal=1,
            spr_pal=0,
            bg_map=0,
            flags=0,
            conn=(0xFC, 0x04, 0x00, 0xFC),
            ops=(sd.op_pedestal_1h(24, 10, 4),),
            enemies=(sd.EnemySpawn(page=1, x=9, y_idx=sd.Y_FLOOR, enemy_id=sd.ENEMY_RED_IRONKNUCKLE),),
        )
        with self.assertRaises(ValueError):
            sd.validate_room_spawns(blocked, world=3)

        # cf = $0D doorway overhang is solid on rows 0..6, including Y_MID (row 5)
        cf_overhang_bubble = sd.RoomDef(
            name='cf_overhang_bubble',
            width_screens_minus_1=1,
            init_cf=0x08,
            ground_type=0,
            no_ceiling=False,
            bg_pal=1,
            spr_pal=0,
            bg_map=0,
            flags=0,
            conn=(0xFC, 0x04, 0x00, 0x04),
            ops=(sd.op_cf(30, 0x0D),),
            enemies=(sd.EnemySpawn(page=1, x=14, y_idx=sd.Y_MID, enemy_id=sd.ENEMY_SLOW_BUBBLE),),
        )
        with self.assertRaises(ValueError):
            sd.validate_room_spawns(cf_overhang_bubble, world=3)

    def test_interior_palette_contrast_and_balance(self) -> None:
        # Approximate 2C02 luminance to guard against dead-black or dark-on-dark palettes.
        nes_lum = {
            0x00: 84, 0x01: 18, 0x02: 20, 0x03: 18, 0x04: 15, 0x05: 22, 0x06: 21, 0x07: 29,
            0x08: 35, 0x09: 42, 0x0A: 45, 0x0B: 43, 0x0C: 37, 0x0F: 0,
            0x10: 150, 0x11: 70, 0x12: 63, 0x13: 57, 0x14: 55, 0x15: 55, 0x16: 58, 0x17: 68,
            0x18: 82, 0x19: 90, 0x1A: 90, 0x1B: 85, 0x1C: 81, 0x1F: 0,
            0x20: 237, 0x21: 143, 0x22: 129, 0x23: 114, 0x24: 125, 0x25: 126, 0x26: 133, 0x27: 144,
            0x28: 155, 0x29: 165, 0x2A: 167, 0x2B: 164, 0x2C: 155, 0x2D: 60, 0x2F: 0,
            0x30: 237, 0x31: 198, 0x32: 190, 0x33: 187, 0x34: 191, 0x35: 189, 0x36: 192, 0x37: 199,
            0x38: 202, 0x39: 208, 0x3A: 212, 0x3B: 210, 0x3C: 205, 0x3D: 160, 0x3F: 0,
        }
        black_codes = {0x0D, 0x0E, 0x0F, 0x1D, 0x1E, 0x1F, 0x2E, 0x2F, 0x3E, 0x3F}
        self.assertEqual(
            sd.SD_PALETTES[1],
            (0x0F, 0x30, 0x12, 0x16, 0x0F, 0x12, 0x01, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F),
            'SD_PAL_DARK must match vanilla unlit grotto (blue & black)',
        )
        for idx in range(2, len(sd.SD_PALETTES)):
            pal = sd.SD_PALETTES[idx]
            for bg in range(1, 4):
                cols = pal[bg * 4: bg * 4 + 4]
                self.assertEqual(cols[0], 0x0F, f'Pal {idx} BG{bg} base must be $0F')
                for slot in range(1, 4):
                    self.assertNotIn(cols[slot], black_codes,
                                     f'Pal {idx} BG{bg}[{slot}]=${cols[slot]:02X} must not be black')
                self.assertEqual(len(set(cols[1:])), 3, f'Pal {idx} BG{bg} must have 3 distinct colors')
                lums = [nes_lum[c] for c in cols[1:]]
                self.assertGreaterEqual(max(lums), 120, f'Pal {idx} BG{bg} peak lum too dark: {lums}')
                self.assertGreaterEqual(max(lums) - min(lums), 80, f'Pal {idx} BG{bg} span too narrow: {lums}')


if __name__ == '__main__':
    unittest.main()
