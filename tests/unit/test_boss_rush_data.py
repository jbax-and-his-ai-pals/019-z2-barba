"""Unit tests for tools/boss_rush_data.py."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / 'tools'))

import boss_rush_data as br  # noqa: E402
import superdungeon_data as sd  # noqa: E402


class TestBossRushData(unittest.TestCase):
    def test_generated_inc_up_to_date(self) -> None:
        self.assertEqual(br.check_all(), [])

    def test_lobby_and_arenas_valid(self) -> None:
        sd.validate_room_spawns(br.BR_LOBBY_ROOM, 3)
        self.assertTrue(br.BR_LOBBY_ROOM.flags & sd.FLAG_OUTDOOR_CLOUDS)
        self.assertFalse(br.BR_LOBBY_ROOM.flags & (sd.FLAG_ELEV_DOWN | sd.FLAG_ELEV_UP))
        self.assertTrue(any(op.kind == 'pit' for op in br.BR_LOBBY_ROOM.ops))
        self.assertFalse(any(op.kind in ('elev_down', 'elev_up', 'elevator') for op in br.BR_LOBBY_ROOM.ops))
        self.assertEqual(br.BR_LOBBY_ROOM.conn[1], sd.CONN_DESCEND)
        self.assertEqual(len(br.BR_LOBBY_ROOM.enemies), 0)

        self.assertEqual(len(br.BR_ARENA_TEMPLATES), 5)
        for name, world, rm in br.BR_ARENA_TEMPLATES:
            is_final = name == 'br_arena_darkbarba'
            sd.validate_room_spawns(rm, world, is_final_floor=is_final)
            self.assertTrue(rm.flags & sd.FLAG_BOSS_ROOM)
            self.assertFalse(rm.flags & (sd.FLAG_ELEV_DOWN | sd.FLAG_ELEV_UP))
            self.assertTrue(any(op.kind == 'drop_shaft' for op in rm.ops))
            self.assertFalse(any(op.kind in ('elev_down', 'elev_up', 'elevator') for op in rm.ops))
            if is_final:
                self.assertFalse(any(op.kind == 'pit' for op in rm.ops))
            else:
                self.assertTrue(any(op.kind == 'pit' for op in rm.ops))
                self.assertEqual(rm.conn[1], sd.CONN_DESCEND)

    def test_eight_bosses_and_palettes(self) -> None:
        self.assertEqual(len(br.BR_BOSSES), 8)
        self.assertEqual(len(br.BR_PALETTES), 9)
        for idx, pal in enumerate(br.BR_PALETTES):
            self.assertEqual(len(pal), 16)
            if idx >= 1:
                self.assertEqual(pal[0], 0x0F)
        # Verify souls indices 0..7 match stages 1..8
        self.assertEqual([b[4] for b in br.BR_BOSSES], list(range(8)))
        # 48px bosses (Horsehead, Carock, Gooma) spawn at y_idx=6 ($A0)
        self.assertEqual(br.BR_BOSSES[0][6], 6)
        self.assertEqual(br.BR_BOSSES[3][6], 6)
        self.assertEqual(br.BR_BOSSES[4][6], 6)
        # Thunderbird spawns high at y_idx=2 ($60)
        self.assertEqual(br.BR_BOSSES[6][6], 2)


if __name__ == '__main__':
    unittest.main()
