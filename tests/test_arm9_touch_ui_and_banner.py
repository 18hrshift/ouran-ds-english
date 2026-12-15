import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from patch_arm9_touch_ui import (
    IN_PLACE_STRINGS,
    RAM_BASE,
    SPEAKER_POOL,
    SPEAKER_REFS,
    patch as patch_arm9,
    patch_bytes as patch_arm9_bytes,
)
from patch_banner import (
    BANNER_SIZE,
    ENGLISH_TITLE,
    SLOT_SIZE,
    TITLE_OFFSET,
    nds_crc16,
    patch as patch_banner,
    patch_bytes as patch_banner_bytes,
)


class Arm9TouchUiTests(unittest.TestCase):
    def fixture(self) -> bytes:
        data = bytearray(b"\xa5" * 0x103000)
        for orig_off, _ptr_off, jp in {
            (orig_off, ptr_off, jp) for ptr_off, orig_off, jp, _en in SPEAKER_REFS
        }:
            jp_bytes = jp.encode("cp932") + b"\0"
            data[orig_off:orig_off + len(jp_bytes)] = jp_bytes
        for ptr_off, orig_off, _jp, _en in SPEAKER_REFS:
            struct.pack_into("<I", data, ptr_off, RAM_BASE + orig_off)
        for off, size, jp, _en in IN_PLACE_STRINGS:
            data[off:off + size] = (jp.encode("cp932") + b"\0").ljust(size, b"\0")
        return bytes(data)

    def test_patches_all_strings_and_speakers_idempotently(self) -> None:
        original = self.fixture()
        result, report = patch_arm9_bytes(original)
        self.assertEqual(len(result), len(original))
        self.assertEqual(report["speaker_refs_updated"], len(SPEAKER_REFS))
        self.assertEqual(report["in_place_updated"], len(IN_PLACE_STRINGS))
        for off, _size, en in SPEAKER_POOL:
            self.assertEqual(result[off:result.index(0, off)].decode("ascii"), en)
        for off, _size, _jp, en in IN_PLACE_STRINGS:
            self.assertEqual(result[off:result.index(0, off)].decode("ascii"), en)
        # Idempotent second pass
        result2, report2 = patch_arm9_bytes(result)
        self.assertEqual(result2, result)
        self.assertEqual(report2["speaker_refs_updated"], 0)
        self.assertEqual(report2["in_place_updated"], 0)

    def test_mismatch_never_writes_partial_changes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "arm9.bin"
            data = bytearray(self.fixture())
            data[IN_PLACE_STRINGS[-1][0]] = 0xFF
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError, "Unexpected ARM9 string"):
                patch_arm9(path)
            self.assertEqual(path.read_bytes(), data)


class BannerTests(unittest.TestCase):
    def fixture(self) -> bytes:
        data = bytearray(BANNER_SIZE)
        struct.pack_into("<H", data, 0, 1)
        jp_slot = "おうらんこうこう\nホストクラブDS\nIDEA FACTORY".encode("utf-16le").ljust(SLOT_SIZE, b"\0")
        for i in range(6):
            off = TITLE_OFFSET + i * SLOT_SIZE
            data[off:off + SLOT_SIZE] = jp_slot
        struct.pack_into("<H", data, 2, nds_crc16(bytes(data[0x20:BANNER_SIZE])))
        return bytes(data)

    def test_translates_western_slots_and_updates_crc(self) -> None:
        original = self.fixture()
        result, report = patch_banner_bytes(original)
        self.assertEqual(len(result), len(original))
        # Slot 0 (Japanese) preserved
        self.assertEqual(result[TITLE_OFFSET:TITLE_OFFSET + SLOT_SIZE], original[TITLE_OFFSET:TITLE_OFFSET + SLOT_SIZE])
        # Slots 1..5 updated
        for i in range(1, 6):
            off = TITLE_OFFSET + i * SLOT_SIZE
            txt = result[off:off + SLOT_SIZE].decode("utf-16le").split("\0", 1)[0]
            self.assertEqual(txt, ENGLISH_TITLE)
        # CRC matches
        stored_crc = struct.unpack_from("<H", result, 2)[0]
        self.assertEqual(stored_crc, nds_crc16(result[0x20:BANNER_SIZE]))
        self.assertEqual(report["crc16"], f"0x{stored_crc:04x}")
        # Idempotent
        self.assertEqual(patch_banner_bytes(result)[0], result)

    def test_rejects_short_banner(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "banner.bin"
            path.write_bytes(b"\0" * 100)
            with self.assertRaisesRegex(ValueError, "Banner too small"):
                patch_banner(path)
