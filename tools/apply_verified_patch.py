#!/usr/bin/env python3
"""Apply the English patch to any complete dump of the Japanese game.

The dump is rebuilt into the canonical layout and must then match the
canonical SHA-256 exactly; patch and output hashes are checked as well.
"""
import argparse
import base64
from contextlib import contextmanager
import errno
import hashlib
import json
import os
from pathlib import Path
import tempfile
import shutil
import struct


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


LAYOUT_FORMAT = 'ouran-nds-rebuild-v1'
# Decrypted secure areas start with this marker; some dumping tools leave the
# equivalent plain-text marker "encryObj" in place. Both mean the same code.
DECRYPTED_MARKER = bytes.fromhex('ffdeffe7ffdeffe7')
ENCRYOBJ_MARKER = b'encryObj'
LOGO = slice(0xC0, 0x15C)
MAX_INPUT_BYTES = 512 * 1024 * 1024
SECTION_NAMES = {'arm9': 'main program (ARM9)', 'arm9_footer': 'main program footer',
                 'arm7': 'sound/system program (ARM7)', 'ovt9': 'ARM9 overlay table',
                 'ovt7': 'ARM7 overlay table', 'fnt': 'file name table', 'fat': 'file table',
                 'banner': 'icon and title banner'}


def crc16(data):
    """Nintendo's reflected CRC-16 used by the NDS header."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def _u32(data, offset):
    if offset + 4 > len(data):
        raise ValueError('The ROM header is truncated; this is not a complete .nds file. No output written.')
    return struct.unpack_from('<I', data, offset)[0]


def rom_sections(data, banner_bytes, arm9_footer):
    """Locate the non-file parts of a DS ROM from its own header."""
    arm9_offset, arm9_size = _u32(data, 0x20), _u32(data, 0x2C)
    sections = {'arm9': (arm9_offset, arm9_size), 'arm7': (_u32(data, 0x30), _u32(data, 0x3C)),
                'fnt': (_u32(data, 0x40), _u32(data, 0x44)), 'fat': (_u32(data, 0x48), _u32(data, 0x4C)),
                'ovt9': (_u32(data, 0x50), _u32(data, 0x54)), 'ovt7': (_u32(data, 0x58), _u32(data, 0x5C)),
                'banner': (_u32(data, 0x68), banner_bytes if _u32(data, 0x68) else 0)}
    if arm9_footer:
        sections['arm9_footer'] = (arm9_offset + arm9_size, 12)
    return {name: extent for name, extent in sections.items() if extent[1]}


def file_names(fnt):
    """Map FAT ids to paths for error reports. Best effort only."""
    names = {}

    def walk(directory, prefix, depth):
        if depth > 32:
            return
        subtable, file_id, _ = struct.unpack_from('<IHH', fnt, (directory & 0xFFF) * 8)
        position = subtable
        while position < len(fnt) and fnt[position]:
            flag = fnt[position]
            name = bytes(fnt[position + 1:position + 1 + (flag & 0x7F)]).decode('ascii', 'replace')
            position += 1 + (flag & 0x7F)
            if flag & 0x80:
                child = struct.unpack_from('<H', fnt, position)[0]
                position += 2
                walk(child, prefix + name + '/', depth + 1)
            else:
                names[file_id] = prefix + name
                file_id += 1
    try:
        walk(0xF000, '', 0)
    except (struct.error, IndexError):
        pass
    return names


def decrypted_secure_area(arm9, layout):
    """Normalize the secure area (first 2 KB of ARM9) to its decrypted form.

    A recognised encrypted secure area is converted with a 2 KB mask that only
    fits this game's code; the rebuilt ROM must still match the canonical hash.
    """
    if arm9[:8] == ENCRYOBJ_MARKER:
        return DECRYPTED_MARKER + arm9[8:]
    head = hashlib.sha256(arm9[:0x800]).hexdigest()
    for variant in layout.get('secure_area_variants', []):
        if head == variant['encrypted_sha256']:
            mask = base64.b64decode(variant['xor_mask'])
            return bytes(a ^ b for a, b in zip(arm9[:0x800], mask)) + arm9[0x800:]
    return arm9


def differences_message(differences, encrypted=False, truncated=False):
    if truncated:
        return ('This is Ouran DS, but the file is cut short, so game data is missing. It may be an incomplete '
                'download or extraction; copy or unzip it again. Your file has not been changed.')
    if encrypted:
        return ('This is Ouran DS, but its secure area (the start of the main program) is still encrypted. '
                'This encrypted form is not recognised; please report it (never send the ROM). '
                'Your file has not been changed.')
    shown = ', '.join(differences[:8]) + (f' and {len(differences) - 8} more' if len(differences) > 8 else '')
    return (f'This is Ouran DS, but {len(differences)} part(s) of its game data differ from the verified '
            f'Japanese release: {shown}. It may be modified, damaged or a different revision, so it cannot be '
            'patched safely. Your file has not been changed. You can include this list in a report; '
            'never send the ROM itself.')


def rebuild_input(data, layout):
    """Rebuild the canonical Japanese ROM from any complete dump of the same game.

    Dumps differ in padding, trimming, file placement, signature fields and
    leftover tool data. None of that is game data. Every game part is taken
    from the player's dump and placed at its canonical position; the result
    must then match the canonical SHA-256 exactly, so any difference in actual
    game data is rejected.
    """
    if layout.get('format') != LAYOUT_FORMAT:
        raise ValueError('Unsupported input layout; please report this release.')
    if len(data) < 0x200 or len(data) > MAX_INPUT_BYTES:
        raise ValueError(f'This file is {len(data):,} bytes, which is not a DS ROM. '
                         'Use an unzipped .nds file. No output written.')
    code = bytes(data[0xC:0x10])
    if code != layout['game_code'].encode('ascii'):
        raise ValueError(f'This is not the Japanese Ouran DS game (game code {code.decode("ascii", "replace")!r}, '
                         f'expected {layout["game_code"]!r}). No output written.')
    if data[0x1E] != layout['rom_version']:
        raise ValueError(f'This Ouran DS dump is revision {data[0x1E]}; this patch supports revision '
                         f'{layout["rom_version"]}. No output written.')
    if crc16(data[LOGO]) != layout['logo_crc16']:
        raise ValueError('The ROM header is damaged (logo checksum). No output written.')
    canonical = layout['canonical']
    output = bytearray(canonical['bytes'])
    header = bytearray(base64.b64decode(layout['header']))
    header[LOGO] = data[LOGO]
    output[:0x200] = header
    sections = {item['name']: item for item in layout['sections']}
    found = rom_sections(data, sections['banner']['bytes'] if 'banner' in sections else 0,
                         'arm9_footer' in sections)
    differences, encrypted = [], False
    for name, item in sections.items():
        offset, size = found.get(name, (0, 0))
        if size != item['bytes'] or offset + size > len(data):
            differences.append(SECTION_NAMES.get(name, name) + ' (missing or wrong size)')
            continue
        if name in ('fat', 'fnt'):
            continue  # File positions and numbering legitimately differ; canonical tables are written below.
        body = bytes(data[offset:offset + size])
        if name == 'arm9':
            body = decrypted_secure_area(body, layout)
        if hashlib.sha256(body).hexdigest() != item['sha256']:
            encrypted = encrypted or (name == 'arm9' and body[:8] != DECRYPTED_MARKER)
            differences.append(SECTION_NAMES.get(name, name))
            continue
        output[item['offset']:item['offset'] + size] = body
    fat, fnt = base64.b64decode(layout['fat']), base64.b64decode(layout['fnt'])
    for field, table in ((0x48, fat), (0x40, fnt)):
        offset = struct.unpack_from('<I', header, field)[0]
        output[offset:offset + len(table)] = table
    if 'fat' not in found or 'fnt' not in found or sum(found['fat']) > len(data) or sum(found['fnt']) > len(data):
        raise ValueError(differences_message(differences or ['file tables (missing)'], encrypted))
    # Dumps may number files differently; match them by path instead.
    canonical_names = file_names(fnt)
    user_ids = {name: index for index, name in file_names(data[found['fnt'][0]:sum(found['fnt'])]).items()}
    user_fat, user_count = found['fat'][0], found['fat'][1] // 8
    extents, truncated = [], False
    for index in range(len(fat) // 8):
        name = canonical_names.get(index)
        user_index = user_ids.get(name) if name else index  # Unnamed overlays keep their ids.
        target, target_end = struct.unpack_from('<II', fat, index * 8)
        if user_index is None or user_index >= user_count:
            extents.append(None)
            continue
        start, end = struct.unpack_from('<II', data, user_fat + user_index * 8)
        if end < start or end > len(data) or end - start != target_end - target:
            truncated = truncated or end > len(data)
            extents.append(None)
            continue
        extents.append((start, end))
        output[target:target_end] = data[start:end]
    for offset, body in layout['literals']:
        body = base64.b64decode(body)
        output[offset:offset + len(body)] = body
    if not differences and hashlib.sha256(output).hexdigest() == canonical['sha256']:
        return output
    # Name the differing files so a report is useful without the ROM.
    digests = base64.b64decode(layout['file_digests'])
    for index, extent in enumerate(extents):
        if extent is None or hashlib.sha256(data[extent[0]:extent[1]]).digest()[:8] != digests[index * 8:index * 8 + 8]:
            differences.append(canonical_names.get(index, f'file #{index}') + (' (missing)' if extent is None else ''))
    raise ValueError(differences_message(differences or ['unknown (rebuilt ROM checksum mismatch)'], encrypted, truncated))


def read_layout(manifest, directory):
    entry = manifest.get('input_layout')
    if not entry:
        raise ValueError('This release has no input layout; please report it.')
    body = (Path(directory) / entry['path']).read_bytes()
    if len(body) != entry['bytes'] or hashlib.sha256(body).hexdigest() != entry['sha256']:
        raise ValueError('Input layout checksum mismatch; no output written.')
    layout = json.loads(body)
    if (layout['canonical']['sha256'] != manifest['patch_input']['sha256']
            or layout['canonical']['bytes'] != manifest['patch_input']['bytes']):
        raise ValueError('Input layout targets a different Japanese ROM; please report this release.')
    return layout


@contextmanager
def normalized_input(source, manifest, patch_directory):
    """Yield a path to the verified canonical Japanese ROM rebuilt from any dump."""
    layout = read_layout(manifest, patch_directory)
    size = source.stat().st_size
    if size > MAX_INPUT_BYTES:
        raise ValueError(f'This file is {size:,} bytes, which is not a DS ROM. No output written.')
    canonical = rebuild_input(source.read_bytes(), layout)
    with tempfile.TemporaryDirectory(prefix='ouran-input-') as directory:
        normalized = Path(directory) / 'canonical.nds'
        normalized.write_bytes(canonical)
        del canonical
        if sha256(normalized) != manifest['patch_input']['sha256']:
            raise ValueError('The rebuilt Japanese ROM changed on disk; no output written.')
        yield normalized


def publish_verified(temporary, output):
    """Publish without overwrite, including on FAT32 without hard-link support."""
    try:
        os.link(temporary, output)
        return
    except OSError as exc:
        if exc.errno not in (errno.EPERM, errno.EACCES, errno.EXDEV, errno.ENOSYS, errno.EOPNOTSUPP):
            raise
    # Exclusive creation keeps the no-overwrite guarantee on filesystems
    # without hard links. Only remove an output this operation created.
    with open(output, 'xb') as destination:
        try:
            with open(temporary, 'rb') as source:
                shutil.copyfileobj(source, destination, 1024 * 1024)
            destination.flush()
            os.fsync(destination.fileno())
        except BaseException:
            destination.close()
            os.unlink(output)
            raise


def apply(source, output, manifest_path):
    import bsdiff4
    source, output, manifest_path = map(Path, (source, output, manifest_path))
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    patch = manifest_path.parent / manifest['patch']['path']
    if output.exists():
        raise ValueError(f'Output already exists: {output}')
    if sha256(patch) != manifest['patch']['sha256']:
        raise ValueError('Patch checksum mismatch; no output written.')
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.ouran-patch-', dir=output.parent)
    os.close(fd)
    try:
        with normalized_input(source, manifest, manifest_path.parent) as normalized:
            bsdiff4.file_patch(str(normalized), temporary, str(patch))
        if sha256(temporary) != manifest['output_rom']['sha256']:
            raise ValueError('Patched ROM checksum mismatch; no output written.')
        publish_verified(temporary, output)
    finally:
        os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--manifest', type=Path, required=True)
    args = parser.parse_args()
    try:
        apply(args.input, args.output, args.manifest)
    except ImportError:
        parser.exit(1, 'Install the patch dependency first: python -m pip install bsdiff4==1.2.6\n')
    except (ValueError, OSError) as exc:
        parser.exit(1, f'{exc}\n')
    print(f'Verified ROM written to {args.output}')


if __name__ == '__main__':
    main()
