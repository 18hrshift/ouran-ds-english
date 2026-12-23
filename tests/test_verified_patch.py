import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

import bsdiff4

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from apply_verified_patch import ENCRYOBJ_MARKER, apply  # noqa: E402
from make_input_layout import write_layout  # noqa: E402
import mini_nds  # noqa: E402


class VerifiedPatchTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = root = Path(self.directory.name)
        self.canonical = mini_nds.build('canonical')
        self.retail = mini_nds.build('retail')
        self.target = self.canonical[:0x4000] + b'English!' + self.canonical[0x4008:]
        (root / 'canonical.nds').write_bytes(self.canonical)
        patch = bsdiff4.diff(self.canonical, self.target)
        (root / 'patch').write_bytes(patch)
        write_layout(root / 'canonical.nds', root / 'input-layout.json')
        layout = json.loads((root / 'input-layout.json').read_text())
        layout['secure_area_variants'] = [mini_nds.secure_area_variant()]
        layout = json.dumps(layout).encode()
        (root / 'input-layout.json').write_bytes(layout)
        manifest = {'patch_input': {'bytes': len(self.canonical), 'sha256': hashlib.sha256(self.canonical).hexdigest()},
                    'output_rom': {'sha256': hashlib.sha256(self.target).hexdigest()},
                    'patch': {'path': 'patch', 'sha256': hashlib.sha256(patch).hexdigest()},
                    'input_layout': {'path': 'input-layout.json', 'bytes': len(layout),
                                     'sha256': hashlib.sha256(layout).hexdigest()}}
        (root / 'manifest.json').write_text(json.dumps(manifest))

    def tearDown(self):
        self.directory.cleanup()

    def patch(self, data, name):
        (self.root / f'{name}.in').write_bytes(data)
        output = self.root / f'{name}.out'
        apply(self.root / f'{name}.in', output, self.root / 'manifest.json')
        return output.read_bytes()

    def refused(self, data, name, pattern):
        with self.assertRaisesRegex(ValueError, pattern):
            self.patch(data, name)
        self.assertFalse((self.root / f'{name}.out').exists())

    def test_every_packaging_variant_gives_the_same_output(self):
        used = struct.unpack_from('<I', self.retail, 0x80)[0]
        marker = bytearray(self.retail)
        marker[0x4000:0x4008] = ENCRYOBJ_MARKER
        variants = {'canonical': self.canonical,
                    'retail (other numbering, FF padding, signature)': self.retail,
                    'retail trimmed': self.retail[:used],
                    'retail 00 padded': self.retail[:used] + bytes(len(self.retail) - used),
                    'canonical FF padded': self.canonical + b'\xff' * 4096,
                    'encryObj marker': bytes(marker),
                    'recognised encrypted secure area': mini_nds.encrypted(self.retail),
                    'encrypted and trimmed': mini_nds.encrypted(self.retail)[:used]}
        for index, (label, data) in enumerate(variants.items()):
            with self.subTest(label):
                self.assertEqual(self.patch(data, f'variant{index}'), self.target)

    def test_differing_game_data_is_refused_and_named(self):
        fat = struct.unpack_from('<I', self.retail, 0x48)[0]
        start = struct.unpack_from('<I', self.retail, fat)[0]  # Retail file 0 is d/c.bin.
        corrupt = bytearray(self.retail)
        corrupt[start + 1] ^= 1
        self.refused(bytes(corrupt), 'corrupt', r'1 part\(s\).*d/c\.bin')
        program = bytearray(self.retail)
        program[0x4100] ^= 1
        self.refused(bytes(program), 'program', r'main program \(ARM9\)')
        encrypted = bytearray(self.retail)
        encrypted[0x4000:0x4800] = bytes((i * 37) & 255 for i in range(0x800))
        self.refused(bytes(encrypted), 'encrypted', 'still encrypted')
        used = struct.unpack_from('<I', self.retail, 0x80)[0]
        self.refused(self.retail[:used - 0x300], 'short', 'cut short')
        wrong = bytearray(self.retail)
        wrong[12:16] = b'AXXE'
        self.refused(bytes(wrong), 'wrong', 'not the Japanese Ouran')
        revision = bytearray(self.retail)
        revision[0x1E] = 1
        self.refused(bytes(revision), 'revision', 'revision 1')
        self.refused(b'PK\x03\x04' + bytes(100), 'zip', 'not a DS ROM')

    def test_tampered_layout_is_refused(self):
        layout = self.root / 'input-layout.json'
        body = json.loads(layout.read_text())
        body['rom_version'] = 1
        layout.write_text(json.dumps(body))
        self.refused(self.retail, 'tampered', 'layout checksum')


if __name__ == '__main__':
    unittest.main()
