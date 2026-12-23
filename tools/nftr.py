"""Minimal reader/writer for the game's NFTR fonts (glyph bitmaps and widths)."""
import struct


class Nftr:
    def __init__(self, data: bytes):
        self.d = bytearray(data)
        self.sections = {}
        off = struct.unpack_from('<H', self.d, 12)[0]
        while off < len(self.d) - 8:
            magic = bytes(self.d[off:off + 4])
            self.sections.setdefault(magic, []).append(off)
            off += struct.unpack_from('<I', self.d, off + 4)[0]
        g = self.sections[b'PLGC'][0]
        self.w, self.h, self.size, self.base, self.maxw, self.bpp, self.rot = struct.unpack_from('<BBHbBBB', self.d, g + 8)
        self.glyphs = g + 16
        self.count = (struct.unpack_from('<I', self.d, g + 4)[0] - 16) // self.size
        self.cmap = {}
        for s in self.sections[b'PAMC']:
            a, b, m = struct.unpack_from('<HHH', self.d, s + 8)
            q = s + 0x14
            if m == 0:
                first = struct.unpack_from('<H', self.d, q)[0]
                self.cmap.update({c: first + c - a for c in range(a, b + 1)})
            elif m == 1:
                for k, c in enumerate(range(a, b + 1)):
                    v = struct.unpack_from('<H', self.d, q + 2 * k)[0]
                    if v != 0xFFFF:
                        self.cmap[c] = v
            else:
                for k in range(struct.unpack_from('<H', self.d, q)[0]):
                    c, v = struct.unpack_from('<HH', self.d, q + 2 + 4 * k)
                    self.cmap[c] = v

    def _width_at(self, i):
        for s in self.sections[b'HDWC']:
            a, b = struct.unpack_from('<HH', self.d, s + 8)
            if a <= i <= b:
                return s + 16 + 3 * (i - a)
        return None

    def width(self, i):
        """(left bearing, glyph width, advance)"""
        return struct.unpack_from('<bBB', self.d, self._width_at(i))

    def set_width(self, i, left, w, adv):
        struct.pack_into('<bBB', self.d, self._width_at(i), left, w, adv)

    def get(self, i):
        o = self.glyphs + i * self.size
        bits = int.from_bytes(self.d[o:o + self.size], 'big')
        n = self.size * 8
        m = (1 << self.bpp) - 1
        return [[bits >> (n - self.bpp * (y * self.w + x + 1)) & m for x in range(self.w)] for y in range(self.h)]

    def put(self, i, rows):
        o = self.glyphs + i * self.size
        n = self.size * 8
        bits = 0
        for y in range(self.h):
            for x in range(self.w):
                bits |= rows[y][x] << (n - self.bpp * (y * self.w + x + 1))
        self.d[o:o + self.size] = bits.to_bytes(self.size, 'big')
