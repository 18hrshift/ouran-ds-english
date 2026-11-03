import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import bsdiff4
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from apply_verified_patch import apply

class VerifiedPatchTests(unittest.TestCase):
    def test_verified_output_and_wrong_base_refusal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = b'original test data'
            target = b'new test data'
            patch = bsdiff4.diff(source, target)
            (root/'source').write_bytes(source)
            (root/'patch').write_bytes(patch)
            manifest = {key: {'sha256':hashlib.sha256(data).hexdigest()} for key,data in
                        [('patch_input',source),('output_rom',target),('patch',patch)]}
            manifest['patch']['path']='patch'
            (root/'manifest.json').write_text(json.dumps(manifest))
            apply(root/'source',root/'output',root/'manifest.json')
            self.assertEqual((root/'output').read_bytes(), target)
            (root/'source').write_bytes(b'wrong input')
            with self.assertRaisesRegex(ValueError,'Input ROM'):
                apply(root/'source',root/'other',root/'manifest.json')
            self.assertFalse((root/'other').exists())

if __name__ == '__main__':
    unittest.main()
