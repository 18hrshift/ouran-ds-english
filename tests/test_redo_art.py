import struct
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import install_redo_art as art
import nitro_render


class ScreenRepackingTests(unittest.TestCase):
    def test_shared_tiles_repack_without_growing_files_and_keep_flips(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            ncgr, nclr, nscr = (root / name for name in ("test.NCGR", "test.NCLR", "test.NSCR"))
            graphics = bytearray(0x30 + 128)
            graphics[:4] = b"RGCN"
            graphics[0x10:0x14] = b"RAHC"
            struct.pack_into("<II", graphics, 0x28, 128, 0x18)
            ncgr.write_bytes(graphics)
            palette = bytearray(0x28 + 512)
            palette[:4] = b"RLCN"
            palette[0x10:0x14] = b"TTLP"
            struct.pack_into("<I", palette, 0x20, 512)
            for index in range(256):
                struct.pack_into("<H", palette, 0x28 + index * 2, min(index, 31))
            nclr.write_bytes(palette)
            screen = bytearray(0x24 + 8)
            screen[:4] = b"RCSN"
            screen[0x10:0x14] = b"NRCS"
            struct.pack_into("<HH", screen, 0x18, 32, 8)
            struct.pack_into("<I", screen, 0x20, 8)
            struct.pack_into("<4H", screen, 0x24, 0, 0, 1 | 0x400, 1 | 0x800)
            nscr.write_bytes(screen)
            colors = np.array(nitro_render.read_nclr(nclr), dtype=np.uint8)
            a = colors[np.tile(np.arange(1, 9), (8, 1))]
            b = colors[np.tile(np.arange(9, 17), (8, 1))]
            rgb = np.concatenate([a, b, a[:, ::-1], b[::-1]], axis=1)
            expected = np.concatenate([rgb, np.full((8, 32, 1), 255, dtype=np.uint8)], axis=2)
            sizes = [p.stat().st_size for p in (ncgr, nclr, nscr)]
            art.install_screen(ncgr, nclr, nscr, expected)
            actual = np.array(nitro_render.render_nscr(ncgr, nclr, nscr).convert("RGBA"))
            np.testing.assert_array_equal(actual, expected)
            self.assertEqual([p.stat().st_size for p in (ncgr, nclr, nscr)], sizes)
            self.assertEqual(nclr.read_bytes(), palette)
