#!/usr/bin/env python3
"""Describe the canonical Japanese ROM so any complete dump can be rebuilt into it.

The layout records where every game part sits in the canonical ROM, the hash of
each non-file part, a short digest of every file (for error reports only), the
canonical FAT and file-name table and the few non-zero filler bytes outside
game data. It contains
no game data beyond the header fields and tool filler that the canonical
rebuild needs; the player's own dump supplies everything else.

    python tools/make_input_layout.py "Game Files/original-base.nds" out.json [other-dump.nds ...]

Every extra dump given is rebuilt and must reproduce the canonical SHA-256.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path
import struct

from apply_verified_patch import LAYOUT_FORMAT, LOGO, crc16, file_names, rebuild_input, rom_sections

BANNER_BYTES = {0x0001: 0x840, 0x0002: 0x940, 0x0003: 0xA40, 0x0103: 0x23C0}
MAX_LITERAL_BYTES = 64 * 1024


SECURE_AREA_MASKS = Path(__file__).resolve().parent / 'data'


def secure_area_variants(data: bytes) -> list:
    """Verified encrypted-secure-area masks for this game (see make_secure_area_mask.py)."""
    variants = []
    for path in sorted(SECURE_AREA_MASKS.glob('secure-area-mask-*.json')):
        mask = json.loads(path.read_text(encoding='utf-8'))
        if mask['game_code'].encode('ascii') != data[0xC:0x10]:
            continue
        arm9 = struct.unpack_from('<I', data, 0x20)[0]
        plain = data[arm9:arm9 + 0x800]
        if hashlib.sha256(plain).hexdigest() != mask['decrypted_sha256']:
            continue  # Another build of the same game code (e.g. synthetic test ROMs).
        if not mask['verified']['roundtrip']:
            raise ValueError(f'{path.name} was not verified')
        encrypted = bytes(a ^ b for a, b in zip(plain, base64.b64decode(mask['xor_mask'])))
        if hashlib.sha256(encrypted).hexdigest() != mask['encrypted_sha256']:
            raise ValueError(f'{path.name} mask is inconsistent')
        variants.append({'encrypted_sha256': mask['encrypted_sha256'], 'xor_mask': mask['xor_mask']})
    return variants


def build_layout(data: bytes) -> dict:
    u32 = lambda offset: struct.unpack_from('<I', data, offset)[0]
    banner_offset = u32(0x68)
    banner_bytes = BANNER_BYTES[struct.unpack_from('<H', data, banner_offset)[0]] if banner_offset else 0
    footer = u32(u32(0x20) + u32(0x2C)) == 0xDEC00621
    sections = rom_sections(data, banner_bytes, footer)
    logo_crc = struct.unpack_from('<H', data, 0x15C)[0]
    if crc16(data[LOGO]) != logo_crc or crc16(data[:0x15E]) != struct.unpack_from('<H', data, 0x15E)[0]:
        raise ValueError('Canonical header checksums are invalid')
    fat_offset, fat_size = sections['fat']
    fat = data[fat_offset:fat_offset + fat_size]
    files = [struct.unpack_from('<II', fat, index * 8) for index in range(fat_size // 8)]
    fnt_offset, fnt_size = sections['fnt']
    fnt = data[fnt_offset:fnt_offset + fnt_size]
    names = file_names(fnt)
    if len(set(names.values())) != len(names) or any(index >= len(files) for index in names):
        raise ValueError('Canonical file names are not unique or exceed the FAT')
    used = [(0, 0x200)] + [(offset, offset + size) for offset, size in sections.values()]
    used += [(start, end) for start, end in files if end > start]
    used.sort()
    literals, position = [], 0
    for start, end in used + [(len(data), len(data))]:
        if start > position:
            gap = data[position:start]
            index = 0
            while index < len(gap):
                if not gap[index]:
                    index += 1
                    continue
                run_end = index
                while run_end < len(gap) and any(gap[run_end:run_end + 16]):
                    run_end += 1
                literals.append([position + index, base64.b64encode(gap[index:run_end]).decode('ascii')])
                index = run_end
        position = max(position, end)
    literal_bytes = sum(len(base64.b64decode(body)) for _, body in literals)
    if literal_bytes > MAX_LITERAL_BYTES:
        raise ValueError(f'Unexpectedly large filler outside game data ({literal_bytes} bytes)')
    header = bytearray(data[:0x200])
    header[LOGO] = bytes(LOGO.stop - LOGO.start)
    return {
        'format': LAYOUT_FORMAT,
        'game_code': data[0xC:0x10].decode('ascii'),
        'rom_version': data[0x1E],
        'canonical': {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()},
        'header': base64.b64encode(header).decode('ascii'),
        'logo_crc16': logo_crc,
        'sections': [{'name': name, 'offset': offset, 'bytes': size,
                      'sha256': hashlib.sha256(data[offset:offset + size]).hexdigest()}
                     for name, (offset, size) in sorted(sections.items(), key=lambda item: item[1][0])],
        'fat': base64.b64encode(fat).decode('ascii'),
        'fnt': base64.b64encode(fnt).decode('ascii'),
        'file_digests': base64.b64encode(b''.join(hashlib.sha256(data[s:e]).digest()[:8] for s, e in files)).decode('ascii'),
        'literals': literals,
        'secure_area_variants': secure_area_variants(data),
    }


def write_layout(canonical: Path, output: Path, checks=()) -> dict:
    data = canonical.read_bytes()
    layout = build_layout(data)
    if bytes(rebuild_input(data, layout)) != data:
        raise ValueError('The layout does not rebuild the canonical ROM from itself')
    for path in checks:
        if hashlib.sha256(rebuild_input(Path(path).read_bytes(), layout)).hexdigest() != layout['canonical']['sha256']:
            raise ValueError(f'{path} did not rebuild to the canonical ROM')
    output.write_text(json.dumps(layout, separators=(',', ':')) + '\n', encoding='utf-8')
    return layout


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('canonical', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('checks', nargs='*', type=Path)
    args = parser.parse_args()
    layout = write_layout(args.canonical, args.output, args.checks)
    print(json.dumps({'output': str(args.output), 'bytes': args.output.stat().st_size,
                      'files': len(base64.b64decode(layout['fat'])) // 8,
                      'sections': [item['name'] for item in layout['sections']],
                      'literals': [[hex(offset), len(base64.b64decode(body))] for offset, body in layout['literals']],
                      'checked_dumps': [str(path) for path in args.checks]}, indent=2))
