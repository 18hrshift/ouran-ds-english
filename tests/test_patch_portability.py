import errno
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import bsdiff4
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from apply_verified_patch import apply


class PatchPortabilityTests(unittest.TestCase):
    def fixture(self, root):
        original, target = b'original verified game fixture', b'English game fixture'
        binary_patch = bsdiff4.diff(original, target)
        (root / 'patch').write_bytes(binary_patch)
        manifest = {key: {'sha256': hashlib.sha256(body).hexdigest()} for key, body in
                    [('patch_input', original), ('patch', binary_patch), ('output_rom', target)]}
        manifest['patch_input']['bytes'] = len(original)
        manifest['patch']['path'] = 'patch'
        manifest['input_normalization'] = {'padded_bytes': [len(original) + 8]}
        (root / 'manifest.json').write_text(json.dumps(manifest))
        return original, target

    def test_padding_is_verified_and_wrong_trailing_data_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original, target = self.fixture(root)
            for fill in (0, 255):
                source = root / f'original-{fill}'
                source.write_bytes(original + bytes([fill]) * 8)
                result = root / f'output-{fill}'
                apply(source, result, root / 'manifest.json')
                self.assertEqual(result.read_bytes(), target)
                self.assertEqual(source.read_bytes(), original + bytes([fill]) * 8)
            source.write_bytes(original + b'\0' * 7 + b'\xff')
            with self.assertRaisesRegex(ValueError, 'trailing data'):
                apply(source, root / 'bad-output', root / 'manifest.json')
            self.assertFalse((root / 'bad-output').exists())

    def test_filesystems_without_hardlinks_preserve_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original, target = self.fixture(root)
            (root / 'original').write_bytes(original)
            with patch('apply_verified_patch.os.link', side_effect=OSError(errno.EPERM, 'no hardlinks')):
                apply(root / 'original', root / 'output', root / 'manifest.json')
            self.assertEqual((root / 'output').read_bytes(), target)
            with self.assertRaisesRegex(ValueError, 'already exists'):
                apply(root / 'original', root / 'output', root / 'manifest.json')

    def test_verified_alternate_layout_conversion_and_corrupt_patch_refusal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            canonical, target = self.fixture(root)
            alternate = b'other layout: ' + canonical
            conversion = bsdiff4.diff(alternate, canonical)
            (root / 'conversion').write_bytes(conversion)
            manifest_path = root / 'manifest.json'
            manifest = json.loads(manifest_path.read_text())
            manifest['alternate_inputs'] = [{'patch_input': {'bytes': len(alternate), 'sha256': hashlib.sha256(alternate).hexdigest()},
                'patch': {'path': 'conversion', 'sha256': hashlib.sha256(conversion).hexdigest()}}]
            manifest_path.write_text(json.dumps(manifest))
            (root / 'alternate').write_bytes(alternate)
            apply(root / 'alternate', root / 'converted-output', manifest_path)
            self.assertEqual((root / 'converted-output').read_bytes(), target)
            (root / 'conversion').write_bytes(b'corrupt')
            with self.assertRaisesRegex(ValueError, 'conversion patch checksum'):
                apply(root / 'alternate', root / 'bad-conversion', manifest_path)
            self.assertFalse((root / 'bad-conversion').exists())


if __name__ == '__main__':
    unittest.main()
