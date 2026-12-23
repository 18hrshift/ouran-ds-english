import errno
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import bsdiff4
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from apply_verified_patch import apply  # noqa: E402
from make_input_layout import write_layout  # noqa: E402
import mini_nds  # noqa: E402


class PatchPortabilityTests(unittest.TestCase):
    def fixture(self, root):
        original = mini_nds.build('canonical')
        target = original[:0x4000] + b'English game fixture' + original[0x4014:]
        binary_patch = bsdiff4.diff(original, target)
        (root / 'patch').write_bytes(binary_patch)
        (root / 'canonical.nds').write_bytes(original)
        write_layout(root / 'canonical.nds', root / 'input-layout.json')
        layout = (root / 'input-layout.json').read_bytes()
        manifest = {key: {'sha256': hashlib.sha256(body).hexdigest()} for key, body in
                    [('patch_input', original), ('patch', binary_patch), ('output_rom', target)]}
        manifest['patch_input']['bytes'] = len(original)
        manifest['patch']['path'] = 'patch'
        manifest['input_layout'] = {'path': 'input-layout.json', 'bytes': len(layout),
                                    'sha256': hashlib.sha256(layout).hexdigest()}
        (root / 'manifest.json').write_text(json.dumps(manifest))
        return original, target

    def test_filesystems_without_hardlinks_preserve_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original, target = self.fixture(root)
            (root / 'original').write_bytes(mini_nds.build('retail'))
            with patch('apply_verified_patch.os.link', side_effect=OSError(errno.EPERM, 'no hardlinks')):
                apply(root / 'original', root / 'output', root / 'manifest.json')
            self.assertEqual((root / 'output').read_bytes(), target)
            self.assertEqual((root / 'original').read_bytes(), mini_nds.build('retail'))
            with self.assertRaisesRegex(ValueError, 'already exists'):
                apply(root / 'original', root / 'output', root / 'manifest.json')

    def test_corrupt_patch_is_refused_before_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            (root / 'original').write_bytes(mini_nds.build('retail'))
            (root / 'patch').write_bytes(b'corrupt')
            with self.assertRaisesRegex(ValueError, 'Patch checksum'):
                apply(root / 'original', root / 'bad-output', root / 'manifest.json')
            self.assertFalse((root / 'bad-output').exists())


if __name__ == '__main__':
    unittest.main()
