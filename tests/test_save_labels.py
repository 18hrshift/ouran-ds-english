import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from patch_save_labels import END, LABELS, TABLE, patch, patch_bytes


class SaveLabelTests(unittest.TestCase):
    def fixture(self):
        data = bytearray(b'\xa5' * 0x110000)
        for index, (offset, jp, _en) in enumerate(LABELS):
            size = (LABELS[index + 1][0] if index + 1 < len(LABELS) else END) - offset
            data[offset:offset + size] = (jp.encode('shift_jis') + b'\0').ljust(size, b'\0')
            struct.pack_into('<I', data, TABLE + index * 4, 0x2000000 + offset)
        return bytes(data)

    def test_all_labels_fit_and_unrelated_code_identifiers_and_references_are_unchanged(self):
        original = self.fixture()
        result, report = patch_bytes(original)
        self.assertEqual(result[:LABELS[0][0]], original[:LABELS[0][0]])
        self.assertEqual(result[END:], original[END:])
        self.assertEqual(result[0xF6C44:0xF6C50], original[0xF6C44:0xF6C50])
        self.assertEqual(len(result), len(original))
        self.assertEqual(len(report['labels']), 24)
        for offset, _jp, english in LABELS:
            self.assertEqual(result[offset:result.index(0, offset)].decode('ascii'), english)
            self.assertLessEqual(len(english.splitlines()), 2)
            self.assertTrue(all(len(line) * 6 <= 138 for line in english.splitlines()))
        self.assertEqual(patch_bytes(result)[0], result)

    def test_late_mismatch_never_writes_partial_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'arm9.bin'
            data = bytearray(self.fixture())
            data[LABELS[-1][0]] = 0xFF
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'Unexpected display label'):
                patch(path)
            self.assertEqual(path.read_bytes(), data)

    def test_unexpected_reference_is_rejected(self):
        data = bytearray(self.fixture())
        struct.pack_into('<I', data, TABLE, 0x020F6C44)
        with self.assertRaisesRegex(ValueError, 'Unexpected display-label reference'):
            patch_bytes(data)
