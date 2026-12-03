"""Validate patch integrity and build safety without requiring a Nintendo ROM."""
import json
import random
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'tools'))
from bps import apply, encode, write_bps
from build import Overlay
from build_history import (
    HISTORICAL_BASELINE,
    SUBGAME_BASELINES,
    build_subgame_if_changed,
    get_subgame_build_number,
    latest_build_info,
    next_subgame_build_number,
    record_build,
    record_subgame_build,
)
from assets import TALL_POSES, validate_layout
import build as builder
from nes import decode_tile, encode_tile, load_source, prg_offset


class BuildHistoryTests(unittest.TestCase):
    def test_rebuilds_share_sequence_and_failed_reports_do_not_consume_numbers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            history = root / 'history.sqlite3'
            metadata = {'output_dir': 'build', 'bps_sha256': 'patch', 'audio': 'sampled',
                        'waldo_portal': True, 'git_commit': None, 'git_dirty': None,
                        'release': None}
            report = {'output_sha256': 'same-rom'}
            record_build(history, root, report.copy(), metadata)
            with self.assertRaises(FileNotFoundError):
                record_build(history, root / 'missing', report.copy(), metadata)
            alternate = root / 'alternate'
            alternate.mkdir()
            record_build(history, alternate, report.copy(),
                         {**metadata, 'output_dir': 'alternate', 'release': 'example'})

            first = HISTORICAL_BASELINE + 1
            self.assertEqual(latest_build_info(history)['build_number'], first + 1)
            with closing(sqlite3.connect(history)) as connection:
                rows = connection.execute(
                    'SELECT build_number, output_sha256, release FROM builds ORDER BY build_number'
                ).fetchall()
            self.assertEqual(rows, [(first, 'same-rom', None), (first + 1, 'same-rom', 'example')])
            self.assertEqual(json.loads((alternate / 'build-report.json').read_text())['build_number'],
                             first + 1)

    def test_build_subgame_if_changed_skips_identical_rebuilds(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            history = root / 'history.sqlite3'
            out_path = root / 'dk.nes'

            # First build always allocates next_subgame_build_number
            b1, rom1, changed1 = build_subgame_if_changed(
                history, 'dk', '176', lambda n: f'dk-v1-b{n}'.encode(), out_path,
            )
            self.assertTrue(changed1)
            self.assertEqual(b1, SUBGAME_BASELINES['dk'] + 1)
            self.assertEqual(rom1, f'dk-v1-b{b1}'.encode())

            # Identical rebuild reuses the same build number without bumping
            b2, rom2, changed2 = build_subgame_if_changed(
                history, 'dk', '176', lambda n: f'dk-v1-b{n}'.encode(), out_path,
            )
            self.assertFalse(changed2)
            self.assertEqual(b2, b1)
            self.assertEqual(rom2, rom1)
            self.assertEqual(get_subgame_build_number(history, 'dk'), b1)

            # Changed ROM bytes allocate the next build number
            b3, rom3, changed3 = build_subgame_if_changed(
                history, 'dk', '176', lambda n: f'dk-v2-b{n}'.encode(), out_path,
            )
            self.assertTrue(changed3)
            self.assertEqual(b3, b1 + 1)
            self.assertEqual(rom3, f'dk-v2-b{b3}'.encode())

    def test_subgame_builds_track_independently_from_z2(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            history = root / 'history.sqlite3'
            self.assertEqual(get_subgame_build_number(history, 'dk'), SUBGAME_BASELINES['dk'])
            next_dk = next_subgame_build_number(history, 'dk')
            self.assertEqual(next_dk, SUBGAME_BASELINES['dk'] + 1)
            record_subgame_build(history, 'dk', next_dk, '176', root / 'dk.nes', 'dk-sha')
            self.assertEqual(get_subgame_build_number(history, 'dk'), next_dk)
            self.assertEqual(get_subgame_build_number(history, 'duck'), SUBGAME_BASELINES['duck'])


class PatchTests(unittest.TestCase):
    def test_round_trip_sizes_and_binary_changes(self):
        rng=random.Random(42)
        for size in [0,1,127,128,4096]:
            source=rng.randbytes(size)
            for target in (source, source+b'new', source[:size//2], bytes(size), source[::-1]):
                self.assertEqual(apply(source,encode(source,target,'test')),target)

    def test_corrupt_patch_and_wrong_source_rejected(self):
        patch=encode(b'original',b'modified')
        with self.assertRaises(ValueError): apply(b'wrong',patch)
        corrupt=bytearray(patch);corrupt[8]^=1
        with self.assertRaises(ValueError): apply(b'original',corrupt)

    def test_write_bps_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            src = root / 'source.nes'
            tgt = root / 'sub' / 'target.nes'
            tgt.parent.mkdir()
            src.write_bytes(b'NES\x1a' + bytes(range(128)))
            tgt.write_bytes(b'NES\x1a' + bytes(reversed(range(128))))
            bps_path = write_bps(src, tgt, metadata='unit test')
            self.assertEqual(bps_path, tgt.with_suffix('.bps'))
            self.assertEqual(apply(src.read_bytes(), bps_path.read_bytes()), tgt.read_bytes())

    def test_relocated_assets_use_source_references(self):
        source=bytes(range(256))*4
        target=source[700:900]+b'new art'+source[100:400]
        patch=encode(source,target,source_copies=[(0,700,200),(207,100,300)])
        self.assertEqual(apply(source,patch),target)
        self.assertLess(len(patch),64)
        with self.assertRaises(ValueError):encode(source,target,source_copies=[(0,0,200)])

    def test_guard_and_overlap_fail_before_mutation(self):
        overlay=Overlay(b'abcdefgh')
        with self.assertRaises(ValueError): overlay.put(0,b'XY',b'zz','wrong bytes')
        self.assertEqual(overlay.target,b'abcdefgh')
        overlay.put(1,b'XY',b'bc','first')
        with self.assertRaises(ValueError): overlay.put(2,b'ZZ',b'cd','overlap')
        self.assertEqual(overlay.target,b'aXYdefgh')

    def test_banked_addresses(self):
        self.assertEqual(prg_offset(0,0x8000),16)
        self.assertEqual(prg_offset(7,0xFFFA),0x2000A)
        with self.assertRaises(ValueError):prg_offset(7,0x8000)

    def test_2bpp_planar_round_trip(self):
        rows=['01230123','32103210']*4
        self.assertEqual(decode_tile(encode_tile(rows)),[[int(c) for c in row] for row in rows])
        with self.assertRaises(ValueError):encode_tile(['00000004']*8)

    def test_distributable_tall_layout_without_rom(self):
        root = Path(__file__).resolve().parents[2]
        layout = validate_layout(root)
        self.assertEqual(len(layout), len(TALL_POSES)*9)
        # The recipe must reject an accidental weapon-slot overwrite even in
        # public CI, which deliberately has no original game pixels available.
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory)
            (fixture/'src').mkdir()
            text = (root/'src/tall_layout.inc').read_text()
            (fixture/'src/tall_layout.inc').write_text(text.replace('$00', '$32', 1))
            with self.assertRaisesRegex(ValueError, 'reserved'):
                validate_layout(fixture)

    def test_build_generates_layout_before_assembly_and_forwards_rom(self):
        with tempfile.TemporaryDirectory() as directory:
            location = Path(directory)
            source = location/'custom-source.nes'
            with patch.object(builder, 'load_source', return_value=b'original'), \
                 patch.object(builder, 'compile_assets', side_effect=ValueError('asset sentinel')) as assets, \
                 patch.object(builder, 'assemble') as assembler:
                with self.assertRaisesRegex(ValueError, 'asset sentinel'):
                    builder.build(source, location/'output')
                assets.assert_called_once_with(builder.ROOT, source)
                assembler.assert_not_called()

    def test_shout_glyph_layout_matches_audited_pairs(self):
        import re
        from assets import SHOUT_PAIR_SHA256, TOWN_SPRITE_PAIRS
        root = Path(__file__).resolve().parents[2]
        text = (root/'src/shout_layout.inc').read_text()
        tiles = [int(v, 16) for v in re.findall(r'^ShoutTile_\w+\s*=\s*\$([0-9A-F]{2})', text, re.MULTILINE)]
        # Odd bytes read town BG bank 7 ($1000); even bytes read town sprite bank 6 ($0000).
        keys = sorted((7 if tile % 2 else 6, tile & 0xFE) for tile in tiles)
        self.assertEqual(keys, sorted(SHOUT_PAIR_SHA256))
        # Never the native font/dialog range or sprite 0's $C4/$C5 pair.
        self.assertTrue(all((tile & 0xFE) < 0xC4 for tile in tiles))
        # 8x16 bytes draw a whole pair: never a pair a town villager sprite uses.
        for bank, pair in keys:
            self.assertNotIn(pair, TOWN_SPRITE_PAIRS[bank], f'glyph overwrites villager pair {bank}:{pair:02X}')


class StampPlayArtifactsTests(unittest.TestCase):
    def test_stamp_prefers_newly_built_barba_over_stale_numbered(self) -> None:
        from package_bps import collect_bps_files, stamp_play_artifacts
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            play = root / 'play'
            nes_dir = play / 'nes'
            bps_dir = play / 'bps'
            compat_nes_dir = play / 'compat' / 'nes'
            compat_bps_dir = play / 'compat' / 'bps'
            nes_dir.mkdir(parents=True)
            bps_dir.mkdir(parents=True)
            compat_nes_dir.mkdir(parents=True)
            compat_bps_dir.mkdir(parents=True)
            (play / 'barba-b811.nes').write_bytes(b'old-811-nes')
            (play / 'barba.nes').write_bytes(b'new-812-nes')
            (play / 'barba-b811.bps').write_bytes(b'old-811-bps')
            (play / 'barba.bps').write_bytes(b'new-812-bps')
            (play / 'other.nes').write_bytes(b'keep-other')
            (nes_dir / 'dk-b790.nes').write_bytes(b'old-dk')
            (nes_dir / 'dk.nes').write_bytes(b'new-dk')
            (bps_dir / 'dk-b790.bps').write_bytes(b'old-dk-bps')
            (bps_dir / 'dk.bps').write_bytes(b'new-dk-bps')
            (compat_nes_dir / 'dk-compat-b790.nes').write_bytes(b'old-dk-compat')
            (compat_nes_dir / 'dk-compat.nes').write_bytes(b'new-dk-compat')
            (compat_bps_dir / 'dk-compat-b790.bps').write_bytes(b'old-dk-compat-bps')
            (compat_bps_dir / 'dk-compat.bps').write_bytes(b'new-dk-compat-bps')

            stamp_play_artifacts(root, 812, {'dk': 791})

            self.assertFalse((play / 'barba-b811.nes').exists())
            self.assertFalse((play / 'barba.nes').exists())
            self.assertEqual((play / 'barba-b812.nes').read_bytes(), b'new-812-nes')
            self.assertEqual((play / 'barba-b812.bps').read_bytes(), b'new-812-bps')
            self.assertEqual((play / 'other.nes').read_bytes(), b'keep-other')
            self.assertFalse((nes_dir / 'dk-b790.nes').exists())
            self.assertEqual((nes_dir / 'dk-b791.nes').read_bytes(), b'new-dk')
            self.assertEqual((bps_dir / 'dk-b791.bps').read_bytes(), b'new-dk-bps')
            self.assertFalse((compat_nes_dir / 'dk-compat-b790.nes').exists())
            self.assertEqual((compat_nes_dir / 'dk-compat-b791.nes').read_bytes(), b'new-dk-compat')
            self.assertEqual((compat_bps_dir / 'dk-compat-b791.bps').read_bytes(), b'new-dk-compat-bps')
            collected = [p.name for p in collect_bps_files(root)]
            self.assertEqual(collected, ['barba-b812.bps', 'dk-b791.bps', 'dk-compat-b791.bps'])

    def test_stamp_migrates_legacy_barba_and_mmc3_names(self) -> None:
        from package_bps import collect_bps_files, stamp_play_artifacts
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            play = root / 'play'
            nes_dir = play / 'nes'
            bps_dir = play / 'bps'
            compat_nes_dir = play / 'compat' / 'nes'
            compat_bps_dir = play / 'compat' / 'bps'
            nes_dir.mkdir(parents=True)
            bps_dir.mkdir(parents=True)
            compat_nes_dir.mkdir(parents=True)
            compat_bps_dir.mkdir(parents=True)
            (play / 'barba-b812.nes').write_bytes(b'core-nes')
            (play / 'barba-b812.bps').write_bytes(b'core-bps')
            (nes_dir / 'dk-barba-b20.nes').write_bytes(b'legacy-dk')
            (nes_dir / 'dk.nes').write_bytes(b'fresh-dk')
            (bps_dir / 'dk-barba-b20.bps').write_bytes(b'legacy-dk-bps')
            (compat_nes_dir / 'dk-mmc3-b20.nes').write_bytes(b'legacy-mmc3')
            (compat_bps_dir / 'dk-mmc3-b20.bps').write_bytes(b'legacy-mmc3-bps')

            stamp_play_artifacts(root, 813, {'dk': 21})

            self.assertEqual((play / 'barba-b813.nes').read_bytes(), b'core-nes')
            self.assertEqual((play / 'barba-b813.bps').read_bytes(), b'core-bps')
            self.assertFalse((nes_dir / 'dk-barba-b20.nes').exists())
            self.assertFalse((bps_dir / 'dk-barba-b20.bps').exists())
            self.assertFalse((compat_nes_dir / 'dk-mmc3-b20.nes').exists())
            self.assertFalse((compat_bps_dir / 'dk-mmc3-b20.bps').exists())
            self.assertEqual((nes_dir / 'dk-b21.nes').read_bytes(), b'fresh-dk')
            self.assertEqual((bps_dir / 'dk-b21.bps').read_bytes(), b'legacy-dk-bps')
            self.assertEqual((compat_nes_dir / 'dk-compat-b21.nes').read_bytes(), b'legacy-mmc3')
            self.assertEqual((compat_bps_dir / 'dk-compat-b21.bps').read_bytes(), b'legacy-mmc3-bps')
            collected = [p.name for p in collect_bps_files(root)]
            self.assertEqual(collected, ['barba-b813.bps', 'dk-b21.bps', 'dk-compat-b21.bps'])

    def test_stamp_numeric_ordering_past_100(self) -> None:
        from package_bps import collect_bps_files, stamp_play_artifacts
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            play = root / 'play'
            play.mkdir(parents=True)
            (play / 'barba-b99.nes').write_bytes(b'b99')
            (play / 'barba-b100.nes').write_bytes(b'b100')
            (play / 'barba-b99.bps').write_bytes(b'b99-bps')
            (play / 'barba-b100.bps').write_bytes(b'b100-bps')

            self.assertEqual([p.name for p in collect_bps_files(root)], ['barba-b100.bps'])
            stamp_play_artifacts(root, 101)
            self.assertFalse((play / 'barba-b99.nes').exists())
            self.assertFalse((play / 'barba-b100.nes').exists())
            self.assertEqual((play / 'barba-b101.nes').read_bytes(), b'b100')

    def test_public_flat_zip_leaves_combined_bps_local(self) -> None:
        import zipfile
        from package_bps import build_public_flat_zip
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'play' / 'bps').mkdir(parents=True)
            (root / 'play' / 'compat' / 'bps').mkdir(parents=True)
            (root / 'play' / 'barba-b100.bps').write_bytes(b'combined')
            (root / 'play' / 'bps' / 'dk-b21.bps').write_bytes(b'dk')
            (root / 'play' / 'compat' / 'bps' / 'dk-compat-b22.bps').write_bytes(b'dkc')
            out = root / 'dist' / 'barba-bps-b100.zip'
            written = build_public_flat_zip(out, root)
            self.assertEqual([p.name for p in written], ['dk-b21.bps', 'dk-compat-b22.bps'])
            with zipfile.ZipFile(out) as zf:
                self.assertEqual(sorted(zf.namelist()), ['dk-b21.bps', 'dk-compat-b22.bps'])

    def test_stamp_separates_compat_and_prefers_sha256_match(self) -> None:
        import hashlib
        from build_history import (
            get_all_subgame_variant_build_numbers,
            get_subgame_sha256_builds,
            record_subgame_build,
        )
        from package_bps import stamp_play_artifacts
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            history = root / 'history.sqlite3'
            feud_176 = b'feud-176-b80'
            feud_mmc3 = b'feud-mmc3-b82'
            waldo_main = b'waldo-main-b63'
            waldo_compat = b'waldo-compat-b52'
            record_subgame_build(history, 'feud', 80, '176', root / 'build/subgames/feud.nes', hashlib.sha256(feud_176).hexdigest())
            record_subgame_build(history, 'feud', 82, 'mmc3', root / 'play/compat/nes/feud-compat.nes', hashlib.sha256(feud_mmc3).hexdigest())
            record_subgame_build(history, 'waldo', 52, 'mmc3', root / 'play/compat/nes/waldo-compat.nes', hashlib.sha256(waldo_compat).hexdigest())
            record_subgame_build(history, 'waldo', 63, 'mmc3', root / 'play/nes/waldo-b63.nes', hashlib.sha256(waldo_main).hexdigest())

            play = root / 'play'
            (play / 'nes').mkdir(parents=True)
            (play / 'bps').mkdir(parents=True)
            (play / 'compat' / 'nes').mkdir(parents=True)
            (play / 'compat' / 'bps').mkdir(parents=True)
            (play / 'nes' / 'feud-b82.nes').write_bytes(feud_176)
            (play / 'bps' / 'feud-b82.bps').write_bytes(b'feud-176-bps')
            (play / 'compat' / 'nes' / 'feud-compat-b82.nes').write_bytes(feud_mmc3)
            (play / 'compat' / 'bps' / 'feud-compat-b82.bps').write_bytes(b'feud-mmc3-bps')
            (play / 'nes' / 'waldo-b63.nes').write_bytes(waldo_main)
            (play / 'bps' / 'waldo-b63.bps').write_bytes(b'waldo-main-bps')
            (play / 'compat' / 'nes' / 'waldo-compat-b53.nes').write_bytes(waldo_compat)
            (play / 'compat' / 'bps' / 'waldo-compat-b53.bps').write_bytes(b'waldo-compat-bps')

            stamp_play_artifacts(
                root,
                834,
                get_all_subgame_variant_build_numbers(history),
                sha256_builds=get_subgame_sha256_builds(history),
            )

            self.assertTrue((play / 'nes' / 'feud-b80.nes').exists())
            self.assertTrue((play / 'bps' / 'feud-b80.bps').exists())
            self.assertFalse((play / 'nes' / 'feud-b82.nes').exists())
            self.assertTrue((play / 'compat' / 'nes' / 'feud-compat-b82.nes').exists())
            self.assertTrue((play / 'compat' / 'bps' / 'feud-compat-b82.bps').exists())
            self.assertTrue((play / 'nes' / 'waldo-b63.nes').exists())
            self.assertTrue((play / 'bps' / 'waldo-b63.bps').exists())
            self.assertTrue((play / 'compat' / 'nes' / 'waldo-compat-b52.nes').exists())
            self.assertTrue((play / 'compat' / 'bps' / 'waldo-compat-b52.bps').exists())
            self.assertFalse((play / 'compat' / 'nes' / 'waldo-compat-b53.nes').exists())

    def test_stamp_never_advances_stale_compat_z2(self) -> None:
        import hashlib
        from build_history import get_z2_sha256_builds, record_build
        from package_bps import stamp_play_artifacts
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            history = root / 'history.sqlite3'
            out = root / 'out'
            out.mkdir()
            fresh = b'z2-compat-fresh'
            report = {'output_sha256': hashlib.sha256(fresh).hexdigest()}
            metadata = {'output_dir': str(out), 'bps_sha256': '', 'audio': 'sampled', 'waldo_portal': 0,
                        'git_commit': None, 'git_dirty': 0, 'release': None}
            record_build(history, out, report, metadata)
            fresh_num = report['build_number']
            compat = root / 'play' / 'compat' / 'nes'
            compat.mkdir(parents=True)
            (compat / 'barba-z2-compat-b1070.nes').write_bytes(b'unrecorded-old')
            stamp_play_artifacts(root, 2000, {}, sha256_builds=get_z2_sha256_builds(history))
            # Unknown content keeps its own number instead of the current Z2 build.
            self.assertTrue((compat / 'barba-z2-compat-b1070.nes').exists())
            (compat / 'barba-z2-compat-b1070.nes').unlink()
            (compat / f'barba-z2-compat-b{fresh_num}.nes').write_bytes(fresh)
            stamp_play_artifacts(root, 2001, {}, sha256_builds=get_z2_sha256_builds(history))
            self.assertTrue((compat / f'barba-z2-compat-b{fresh_num}.nes').exists())
            self.assertFalse((compat / 'barba-z2-compat-b2001.nes').exists())

    def test_stage_release_assets_creates_individual_bps_and_collection_zips(self) -> None:
        import zipfile
        from package_bps import stage_release_assets
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            play = root / 'play'
            (play / 'bps').mkdir(parents=True)
            (play / 'compat' / 'bps').mkdir(parents=True)
            (play / 'barba-b825.bps').write_bytes(b'combined-secret')
            (play / 'bps' / 'dk-b27.bps').write_bytes(b'dk')
            (play / 'compat' / 'bps' / 'barba-z2-mmc3-b825.bps').write_bytes(b'z2-mmc3')
            (play / 'compat' / 'bps' / 'dk-compat-b27.bps').write_bytes(b'dkc')

            out_dir, manifest = stage_release_assets(
                root,
                version='v2.0.0',
                build_number=825,
                published=False,
            )
            self.assertEqual(manifest['tag'], 'v2.0.0')
            self.assertFalse(manifest['published'])
            self.assertEqual([c['filename'] for c in manifest['collections']], [
                'barba-bps-v2.0.0-b825.zip',
                'barba-subgames-bps-v2.0.0-b825.zip',
                'barba-compat-bps-v2.0.0-b825.zip',
            ])
            self.assertEqual([p['filename'] for p in manifest['patches']], [
                'dk-b27.bps',
                'barba-z2-mmc3-b825.bps',
                'dk-compat-b27.bps',
            ])
            self.assertFalse((out_dir / 'barba-b825.bps').exists())
            for name in ('dk-b27.bps', 'barba-z2-mmc3-b825.bps', 'dk-compat-b27.bps'):
                self.assertTrue((out_dir / name).is_file())
            with zipfile.ZipFile(out_dir / 'barba-bps-v2.0.0-b825.zip') as zf:
                self.assertEqual(sorted(zf.namelist()), ['barba-z2-mmc3-b825.bps', 'dk-b27.bps', 'dk-compat-b27.bps'])
            with zipfile.ZipFile(out_dir / 'barba-subgames-bps-v2.0.0-b825.zip') as zf:
                self.assertEqual(zf.namelist(), ['dk-b27.bps'])
            with zipfile.ZipFile(out_dir / 'barba-compat-bps-v2.0.0-b825.zip') as zf:
                self.assertEqual(sorted(zf.namelist()), ['barba-z2-mmc3-b825.bps', 'dk-compat-b27.bps'])

    def test_audit_bps_catches_third_party_rom_literals(self) -> None:
        from bps import encode
        from package_bps import audit_bps_no_third_party_literals
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            roms_dir = root / 'roms'
            roms_dir.mkdir()
            z2 = bytes((i * 37) & 0xFF for i in range(16 + 1024))
            waldo = bytes(((i * 97) ^ 0x5A) & 0xFF for i in range(16 + 1024))
            (roms_dir / 'z2.nes').write_bytes(z2)
            (roms_dir / 'waldo.nes').write_bytes(waldo)

            clean_bps = root / 'barba-z2-mmc3.bps'
            clean_bps.write_bytes(encode(z2, z2[:100] + b'\xEA' * 32 + z2[132:]))
            audit_bps_no_third_party_literals([clean_bps], roms_dir)

            leaky_bps = root / 'barba.bps'
            leaky_bps.write_bytes(encode(z2, z2 + waldo[16:528]))
            with self.assertRaises(ValueError):
                audit_bps_no_third_party_literals([leaky_bps], roms_dir)


class PlayCmdLaunchersTests(unittest.TestCase):
    def test_all_play_cmd_launchers_valid_and_in_sync(self) -> None:
        from generate_play_cmds import validate_cmds
        root = Path(__file__).resolve().parents[2]
        self.assertEqual(validate_cmds(root), [])

    def test_no_compat_files_outside_play_compat(self) -> None:
        root = Path(__file__).resolve().parents[2]
        play = root / 'play'
        compat_dir = play / 'compat'
        stray = [
            p.relative_to(root).as_posix()
            for p in play.rglob('*-compat*')
            if compat_dir not in p.parents
        ]
        self.assertEqual(stray, [])


class ArcadeBoothArtTests(unittest.TestCase):
    def test_swap_23_keeps_solid_trim_line_static(self) -> None:
        from arcade_booth_art import _swap_23
        from arcade_rugs_dashboard import collect_arcade_rugs_data

        marquees = {m['id']: m for m in collect_arcade_rugs_data()['marquees']}
        h_rail = marquees['bulb_chase']['h_rail']
        swapped = _swap_23(h_rail)
        self.assertEqual(swapped[2], '13311221')
        self.assertEqual(swapped[3], '13311221')
        self.assertEqual(swapped[5], '33333333')


if __name__=='__main__':unittest.main()
