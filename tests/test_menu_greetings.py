import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from patch_menu_greetings import GREETINGS, patch_greetings


class MenuGreetingTests(unittest.TestCase):
    def test_fixed_allocations_preserve_surrounding_bytes_and_reapply(self):
        data = bytearray(b"\xcc" * 0xF2B00)
        allowed = set()
        for offset, japanese, _ in GREETINGS:
            raw = japanese.encode("shift_jis") + b"\0"
            data[offset:offset + len(raw)] = raw
            allowed.update(range(offset, offset + len(raw)))
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "arm9.bin"
            path.write_bytes(data)
            patch_greetings(path)
            result = path.read_bytes()
            self.assertEqual(len(result), len(data))
            self.assertTrue(all(i in allowed for i, (a, b) in enumerate(zip(data, result)) if a != b))
            for offset, _, english in GREETINGS:
                self.assertEqual(result[offset:].split(b"\0", 1)[0], english.encode("ascii"))
            patch_greetings(path)
            self.assertEqual(path.read_bytes(), result)

    def test_unknown_executable_is_rejected_without_writing(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "arm9.bin"
            data = b"\xcc" * 0xF2B00
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                patch_greetings(path)
            self.assertEqual(path.read_bytes(), data)
