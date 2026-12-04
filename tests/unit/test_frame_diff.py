"""ROM-free frame-diff math, trace, HTML and acceptance tests."""
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'tools'))
import frame_diff as fd


class FrameDiffTests(unittest.TestCase):
    def test_exact_and_masked_pixels(self):
        a = bytes(256*240*3)
        b = bytearray(a)
        b[(20*256+10)*3] = 255
        self.assertEqual(fd.pixel_diff(a, a)[0], 0)
        self.assertEqual(fd.pixel_diff(a, bytes(b))[0], 1)
        self.assertEqual(fd.pixel_diff(a, bytes(b), [(10,20,11,21)])[0], 0)
        self.assertEqual(fd.pixel_diff(a, bytes(b), [(11,20,12,21)])[0], 1)
        with self.assertRaises(ValueError):
            fd.pixel_diff(b'', b'')

    def test_player_box_uses_screen_coordinates(self):
        self.assertEqual(fd.player_box((3,0,2,200,4,160,0,0,80)), (64,144,112,216))

    def test_png_valid_crc_and_pixels(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'diff.png'
            fd.png(path, bytes([255,0,255]), 1, 1)
            data = path.read_bytes()
            self.assertEqual(data[:8], bytes([137,80,78,71,13,10,26,10]))
            offset = 8
            while offset < len(data):
                size = struct.unpack('>I', data[offset:offset+4])[0]
                kind = data[offset+4:offset+8]
                body = data[offset+8:offset+8+size]
                crc = struct.unpack('>I', data[offset+8+size:offset+12+size])[0]
                self.assertEqual(crc, zlib.crc32(kind+body))
                if kind == b'IDAT':
                    self.assertEqual(zlib.decompress(body), bytes([0,255,0,255]))
                offset += size+12

    def test_trace_rejects_partial_duplicate_and_missing_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'trace.tsv'
            for content in ('', 'RESULT PASS\n', '1 1 0 0 0 0 0 0 0 0 0\nRESULT PASS\n'):
                p.write_text(content)
                with self.assertRaises(ValueError):
                    fd.read_trace(p, 1)
            p.write_text(''.join(f'1 {f} 0 0 0 0 0 0 0 0 0\n' for f in range(1,421))+'RESULT PASS\n')
            self.assertEqual(len(fd.read_trace(p,1)),420)

    def test_desync_stops_later_comparison_and_acceptance_is_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            for side in ('base','head'):
                (out/side).mkdir()
                (out/side/'1-30.rgb').write_bytes(bytes(256*240*3))
            b = bytearray(256*240*3)
            b[0] = 255
            (out/'head/1-30.rgb').write_bytes(b)
            a = {(1,f):(0,)*9 for f in range(1,421)}
            h = dict(a)
            h[1,31] = (1,)*9
            result = fd.compare(a,h,['<room>'],out,False,[])
            self.assertEqual((result['frames_compared'],result['changed'],result['desynced']),(1,1,1))
            self.assertEqual(result['records'][0]['first_different_frame'],30)
            result['pair_key'] = 'pair-a'
            p = out/'summary.json'
            p.write_text(json.dumps(result))
            fd.accept(p)
            db = json.loads((out/'accepted.json').read_text())
            self.assertNotIn('pair-b',db)
            accepted = fd.compare(a,h,['<room>'],out,False,db['pair-a']['signatures'])
            self.assertEqual(accepted['unreviewed'],0)
            fd.render(accepted,out)
            self.assertNotIn('<h2>',(out/'index.html').read_text())
            fd.render(result,out)
            self.assertIn('&lt;room&gt;', (out/'index.html').read_text())
            self.assertIn('desync at frame 31', (out/'index.html').read_text())
            b[3] = 255
            (out/'head/1-30.rgb').write_bytes(b)
            self.assertEqual(fd.compare(a,h,['<room>'],out,False,db['pair-a']['signatures'])['unreviewed'],1)


class FrameDiffIntegrationTests(unittest.TestCase):
    def test_disable_needs_no_rom(self):
        from unittest.mock import patch
        with patch.dict('os.environ', {'FRAMEDIFF':'0'}), patch.object(sys, 'argv', ['frame_diff.py']):
            self.assertEqual(fd.main(), 0)

    def test_post_suite_failure_is_informational_and_helper_is_excluded(self):
        from unittest.mock import patch
        import run_suite
        self.assertIn('frame_diff', run_suite.HELPERS)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'tests').mkdir()
            (root/'tests/frame_diff.lua').write_text('helper')
            with patch.object(run_suite,'ROOT',root), patch.object(sys,'argv',
                    ['run_suite.py','--framediff-base','missing.nes']), patch.object(
                    run_suite.subprocess,'call',return_value=2) as call:
                self.assertEqual(run_suite.main(),0)
                self.assertIn('--base',call.call_args.args[0])
                summary=json.loads((root/'build/suite-176/summary.json').read_text())
                self.assertEqual(summary['results'],[])

    def test_alternate_rom_xp_tables_are_used(self):
        import create_test_pack as pack
        with tempfile.TemporaryDirectory() as tmp:
            rom = bytearray(16+0x4000)
            for stat in range(3):
                for level in range(8):
                    rom[16+0x1658+stat*8+level] = 3
                    rom[16+0x1670+stat*8+level] = 7
            path=Path(tmp)/'base.nes'
            path.write_bytes(rom)
            scene=pack.RECIPES['sets']['items'][0]
            writes,_=pack.checkpoint_writes(scene,path)
            self.assertEqual((writes[0x770],writes[0x771]),(3,7))
            self.assertIn('[1904]=3',pack.scene_prefix('items',path))
