"""Unit tests for tools/ppu_scene.py 2C02 compositor and dashboard integration."""
from __future__ import annotations

import base64
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import build_dashboard  # noqa: E402
import ppu_scene  # noqa: E402


def _make_chr_1kb(tile_defs: dict[int, list[int]]) -> str:
    """Build a 1024-byte 1KB CHR bank from {tile_idx: 64-px list}."""
    buf = bytearray(1024)
    for t_idx, px in tile_defs.items():
        off = t_idx * 16
        for y in range(8):
            p0 = 0
            p1 = 0
            for x in range(8):
                v = px[y * 8 + x] & 3
                bit = 7 - x
                p0 |= (v & 1) << bit
                p1 |= ((v >> 1) & 1) << bit
            buf[off + y] = p0
            buf[off + 8 + y] = p1
    return base64.b64encode(bytes(buf)).decode("ascii")


class TestPpuScene(unittest.TestCase):
    def test_behind_bg_occlusion_and_oam_priority(self) -> None:
        # Tile 0: transparent (0), Tile 1: solid color 1, Tile 2: solid color 2 (sprite)
        chr_b64 = _make_chr_1kb({
            0: [0] * 64,
            1: [1] * 64,
            2: [2] * 64,
        })
        nt = bytearray(2048)
        # Put opaque BG tile 1 at (tx=1, ty=4 -> y=32..39, x=8..15)
        nt[4 * 32 + 1] = 1
        pal = [0x22, 0x16, 0x27, 0x30] + [0x0F] * 12 + [0x0F, 0x11, 0x30, 0x20] + [0x0F] * 12
        scene = {
            "palette": pal,
            "chr_pool": [chr_b64],
            "clips": {
                "c": {
                    "nametables": base64.b64encode(bytes(nt)).decode("ascii"),
                    "frames": [{
                        "scroll_x": 0,
                        "sky_scroll_x": 0,
                        "ow_parallax_line": 0,
                        "chr_map": [0] * 8,
                        "nt_patches": [],
                        # Sprite 0: behind BG ($20) at x=4, y=31 (scr_y=32), spans x=4..11
                        "oam": [[31, 2, 0x20, 4, 0]],
                    }],
                }
            },
        }
        out = ppu_scene.render_ppu_frame(scene, 0, "c", crop_y=32, crop_h=16)
        # x=4..7 is over BG color 0 -> sprite color 2 (0x30) wins
        self.assertEqual(out[4], 0x30)
        # x=8..11 is over opaque BG tile 1 (color 1 = 0x16) -> BG wins!
        self.assertEqual(out[8], 0x16)

    def test_shift_tile_pair_16(self) -> None:
        tl = [0] * 64
        tr = [0] * 64
        tl[7] = 3  # rightmost pixel of left tile (x=7, y=0)
        out_l, out_r = ppu_scene.shift_tile_pair_16(tl, tr, [1] + [0] * 7)
        self.assertEqual(out_l[7], 0)
        self.assertEqual(out_r[0], 3)  # shifted right into x=0 of right tile

    def test_nes_ppu_js_only_in_local_dashboard(self) -> None:
        template = build_dashboard.TEMPLATE_PATH.read_text(encoding="utf-8")
        pub_html = build_dashboard.render_flavor(template, "public")
        loc_html = build_dashboard.render_flavor(template, "local")
        self.assertNotIn("nes_ppu.js", pub_html)
        self.assertIn("nes_ppu.js", loc_html)


if __name__ == "__main__":
    unittest.main()
