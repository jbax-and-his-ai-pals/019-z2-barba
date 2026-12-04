"""Policy invariants and Lua serialization; ROM-free."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import ownership


class OwnershipTests(unittest.TestCase):
    def setUp(self):
        self.data = ownership.load_map()
        self.labels = {'CopyNormalOamShadow6': 0xAC00, 'HeadColumnFirst6': 0xAD00,
                       'CopyBossOamShadow6': 0xB000, 'BossRebRemap6': 0xB100,
                       'TownBurning': 0xBAE0, 'TownAsh': 0xBB40,
                       'DarkBarbaTriforcePose': 0xBF70, 'HiddenJarHit': 0xBF90,
                       'RestRamStoreEnd8': 0xB438, 'RestRamAfter8': 0xB439,
                       'RestZpStoreEnd8': 0xB449, 'RestZpAfter8': 0xB44A}

    def test_meter_slots_never_granted_in_side_contexts(self):
        policy = ownership.compile_map(self.data, self.labels)
        for ctx in ('side', 'town', 'arcade', 'boss'):
            self.assertNotIn(0x2F8, policy['oam'][ctx])
            self.assertNotIn(0x2FC, policy['oam'][ctx])
            self.assertIn(0x2F4, policy['oam'][ctx])
        self.assertIn(0x2FC, policy['oam']['overworld'])

    def test_owned_shared_and_unallocated(self):
        policy = ownership.compile_map(self.data, self.labels)
        for addr in (0x5F0, 0x6500, 0x66FA, 0x6800):
            self.assertIn(addr, policy['owned'])
        self.assertIn(0x100, policy['shared'])
        self.assertIn(0xF, policy['shared'])
        self.assertNotIn(0x6FFF, policy['allowed'])
        self.assertNotIn(0x6FFF, policy['owned'])
        self.assertIn(0x69D2, policy['allowed'])

    def test_delegates_do_not_grant_hud_slots(self):
        policy = ownership.compile_map(self.data, self.labels)
        self.assertTrue(policy['delegates'])
        for item in policy['delegates']:
            self.assertNotIn(item['addr'], (0x2F8, 0x2FC))
            self.assertLess(item['lo'], item['hi'])
        self.assertEqual(policy['guest_bank'], 16)
        self.assertEqual(set(policy['excluded_wram']), {1, 2, 3})

    def test_vanilla_reset_exception_does_not_whitelist_barba(self):
        policy = ownership.compile_map(self.data, self.labels)
        resets = [r for r in policy['ignored'] if r['lo'] == 0xD299]
        self.assertTrue(resets[0]['vanilla_only'])
        self.assertEqual((resets[0]['start'], resets[0]['end']), (0x5EA, 0x5FF))

    def test_exception_reason_required(self):
        data = copy.deepcopy(self.data)
        data['ignored_writers'][0]['why'] = ''
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'map.json';path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, 'reason'):
                ownership.load_map(path)

    def test_serializer_preserves_numeric_keys_and_escapes(self):
        self.assertEqual(ownership.lua({512: True}), '{[512]=true}')
        self.assertEqual(ownership.lua('line\nquote"'), json.dumps('line\nquote"'))

    def test_census_refresh_never_grants_permissions(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'x-own.txt'
            path.write_text('INFO OAM context=town slot=$02FC owner=Barba\nFAIL example\n')
            self.assertEqual(ownership.observations(Path(temp)), ['INFO OAM context=town slot=$02FC owner=Barba'])
