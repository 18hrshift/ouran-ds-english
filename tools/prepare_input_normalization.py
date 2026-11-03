"""Create a small layout-conversion patch for the byte-verified full-size original."""
import json
from pathlib import Path
import struct

from build_candidate import ROOT, make_bsdiff, apply_bsdiff, sha256
from rom_verify import NitroRom


def main():
    original = ROOT / 'Game Files/Ouran Koukou Host Club DS (Japan).nds'
    canonical = ROOT / 'Game Files/original-base.nds'
    stage = ROOT / 'work/retail-input-normalization'
    stage.mkdir(parents=True, exist_ok=True)
    source, target = NitroRom.read(original), NitroRom.read(canonical)
    if source.files != target.files:
        raise ValueError('Original and canonical game files differ')
    for offset in (0x20, 0x30):
        a, _, _, n = struct.unpack_from('<4I', source.data, offset)
        b, _, _, m = struct.unpack_from('<4I', target.data, offset)
        if source.data[a:a+n] != target.data[b:b+m]:
            raise ValueError('Original and canonical executables differ')
    patch = stage / 'original-layout-to-canonical.bsdiff'
    if patch.exists():
        raise FileExistsError(patch)
    print('Verified identical game contents. Creating layout conversion patch...', flush=True)
    make_bsdiff(original, canonical, patch)
    converted = stage / 'verified-canonical.nds'
    apply_bsdiff(original, patch, converted)
    if sha256(converted) != sha256(canonical):
        raise ValueError('Conversion does not reproduce the canonical input')
    result = {'patch_input': {'bytes': original.stat().st_size, 'sha256': sha256(original), 'game_code': 'COHJ'},
              'patch': {'path': patch.name, 'bytes': patch.stat().st_size, 'sha256': sha256(patch)},
              'output_rom': {'bytes': canonical.stat().st_size, 'sha256': sha256(canonical)},
              'same_game_files': len(source.files), 'same_executables': True, 'roundtrip': True}
    (stage / 'manifest.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    main()
