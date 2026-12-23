"""Synthetic miniature DS ROMs for patcher tests. Contains no game data.

Regenerate the browser fixtures with:
    python tests/mini_nds.py sites/ouran-english-beta-publish/tests/fixtures

`build(variant)` returns one dump of the same tiny "game" in different
packaging: the canonical layout, or a retail-like layout with FF padding,
signature fields, different file order and different file numbering.
"""
from __future__ import annotations

import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from apply_verified_patch import DECRYPTED_MARKER, crc16  # noqa: E402

FILES = {'a.bin': b'alpha file ' * 9, 'b.bin': b'second file body' * 5, 'd/c.bin': b'nested file contents!' * 7}
ARM9 = DECRYPTED_MARKER + bytes((i * 7 + 3) & 255 for i in range(0x900 - 8))
ARM9_FOOTER = struct.pack('<III', 0xDEC00621, 0x1234, 0)
ARM7 = bytes((i * 13 + 5) & 255 for i in range(0x300))
BANNER = struct.pack('<H', 1) + bytes((i * 3) & 255 for i in range(0x840 - 2))
LOGO = bytes((i * 29 + 1) & 255 for i in range(0x9C))
# Stand-in for a verified encrypted-secure-area mask (real masks come from
# tools/make_secure_area_mask.py); applying it to a dump simulates encryption.
SECURE_MASK = bytes((i * 91 + 17) & 255 or 1 for i in range(0x800))


def secure_area_variant():
    import base64
    import hashlib
    encrypted_head = bytes(a ^ b for a, b in zip(ARM9[:0x800], SECURE_MASK))
    return {'encrypted_sha256': hashlib.sha256(encrypted_head).hexdigest(),
            'xor_mask': base64.b64encode(SECURE_MASK).decode('ascii')}


def encrypted(dump):
    arm9 = struct.unpack_from('<I', dump, 0x20)[0]
    out = bytearray(dump)
    out[arm9:arm9 + 0x800] = bytes(a ^ b for a, b in zip(dump[arm9:arm9 + 0x800], SECURE_MASK))
    return bytes(out)


def _fnt(root_ids, sub_ids):
    """Root directory holds a.bin, b.bin and directory d; d holds c.bin."""
    root = bytes([5]) + b'a.bin' + bytes([5]) + b'b.bin' + bytes([0x81]) + b'd' + struct.pack('<H', 0xF001) + b'\0'
    sub = bytes([5]) + b'c.bin' + b'\0'
    main = struct.pack('<IHH', 16, root_ids, 2) + struct.pack('<IHH', 16 + len(root), sub_ids, 0xF000)
    return main + root + sub


def _align(value, alignment=0x200):
    return (value + alignment - 1) // alignment * alignment


def build(variant='canonical'):
    retail = variant == 'retail'
    fill = 0xFF if retail else 0
    # Canonical numbers root files 0,1 and c.bin 2; retail numbers c.bin 0.
    ids = {'d/c.bin': 0, 'a.bin': 1, 'b.bin': 2} if retail else {'a.bin': 0, 'b.bin': 1, 'd/c.bin': 2}
    fnt = _fnt(ids['a.bin'], ids['d/c.bin'])
    order = ['b.bin', 'd/c.bin', 'a.bin'] if retail else ['a.bin', 'b.bin', 'd/c.bin']
    rom = bytearray([fill]) * 0x10000
    rom[0x200:0x4000] = bytes(0x3E00)
    position = 0x4000
    rom[position:position + len(ARM9) + 12] = ARM9 + ARM9_FOOTER
    arm9_offset, position = position, _align(position + len(ARM9) + 12)
    rom[position:position + len(ARM7)] = ARM7
    arm7_offset, position = position, _align(position + len(ARM7))
    fnt_offset, position = position, _align(position + len(fnt))
    rom[fnt_offset:fnt_offset + len(fnt)] = fnt
    fat_offset, position = position, _align(position + 24)
    banner_offset, position = position, _align(position + len(BANNER))
    rom[banner_offset:banner_offset + len(BANNER)] = BANNER
    fat = bytearray(24)
    for name in order:
        body = FILES[name]
        rom[position:position + len(body)] = body
        struct.pack_into('<II', fat, ids[name] * 8, position, position + len(body))
        position = _align(position + len(body))
    rom[fat_offset:fat_offset + 24] = fat
    if not retail:
        rom[arm7_offset - 8:arm7_offset] = b'TOOLFILL'  # Tool filler outside game data.
    used = position
    header = bytearray(0x200)
    header[0:12] = b'MINI OURAN\0\0'
    header[12:16], header[16:18] = b'COHJ', b'01'
    header[0x14] = 0
    for field, value in ((0x20, arm9_offset), (0x2C, len(ARM9)), (0x30, arm7_offset), (0x3C, len(ARM7)),
                         (0x40, fnt_offset), (0x44, len(fnt)), (0x48, fat_offset), (0x4C, 24),
                         (0x68, banner_offset), (0x80, used), (0x84, 0x4000)):
        struct.pack_into('<I', header, field, value)
    header[0xC0:0x15C] = LOGO
    struct.pack_into('<H', header, 0x15C, crc16(LOGO))
    struct.pack_into('<H', header, 0x15E, crc16(header[:0x15E]))
    rom[:0x200] = header
    if retail:
        rom[0xF80:0x1000] = bytes(range(128))  # Cartridge signature, blank in canonical.
        return bytes(rom)
    return bytes(rom[:used])


def write_fixtures(directory):
    from make_input_layout import build_layout
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    canonical, retail = build('canonical'), build('retail')
    (directory / 'mini-canonical.bin').write_bytes(canonical)
    (directory / 'mini-retail.bin').write_bytes(retail)
    layout = build_layout(canonical)
    layout['secure_area_variants'] = [secure_area_variant()]
    (directory / 'mini-layout.json').write_text(json.dumps(layout) + '\n', encoding='utf-8')


if __name__ == '__main__':
    write_fixtures(sys.argv[1])
