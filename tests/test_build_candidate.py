from __future__ import annotations

import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))

from build_candidate import BuildError, assert_sources_unchanged, display_path, find_original_bin, json_sources, sha256, stage_json_sources
from rom_verify import VerificationError, verify_script


def make_script(text: bytes, pointer_position: int = 24) -> bytes:
    """A tiny script-format fixture, not a ROM asset."""
    text_address = 40
    body = bytearray(text_address + len(text))
    struct.pack_into("<I", body, 4, text_address)
    struct.pack_into("<I", body, 8, len(text))
    body[pointer_position:pointer_position + 2] = b"\x03\x01"
    struct.pack_into("<HHH", body, pointer_position + 2, len(text), 0, 0)
    body[text_address:] = text
    return bytes(body)


def pointer() -> dict:
    return {"Pointer Position": 24, "Original Text": "JP", "New Text": "English"}


class BuildCandidateTests(unittest.TestCase):
    def test_verify_script_accepts_only_text_table_changes(self) -> None:
        original = make_script(b"JP")
        candidate = make_script(b"English")
        self.assertEqual(verify_script(original, candidate, {"pointers": [pointer()]}, "sample.bin"), 1)

    def test_verify_script_rejects_unrelated_code_change(self) -> None:
        original = make_script(b"JP")
        candidate = bytearray(make_script(b"English"))
        candidate[20] = 0x99
        with self.assertRaisesRegex(VerificationError, "code changed"):
            verify_script(original, bytes(candidate), {"pointers": [pointer()]}, "sample.bin")

    def test_verify_script_honors_force_empty(self) -> None:
        original = make_script(b"JP")
        candidate = make_script(b"")
        p = pointer()
        p["_force_empty"] = True
        self.assertEqual(verify_script(original, candidate, {"pointers": [p]}, "sample.bin"), 1)

    def test_source_inventory_and_unique_original_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            main, scenes, original = root / "main", root / "scenes", root / "original"
            main.mkdir()
            scenes.mkdir()
            original.mkdir()
            for index in range(62):
                (main / f"main_{index}.json").write_text("{}", encoding="shiftjis")
            for index in range(82):
                (scenes / f"scene_{index}.json").write_text("{}", encoding="shiftjis")
            self.assertEqual(len(json_sources(main, scenes)), 144)
            target = original / "nested" / "main_0.bin"
            target.parent.mkdir()
            target.write_bytes(b"fixture")
            self.assertEqual(find_original_bin(original, main / "main_0.json"), target)
            (original / "other").mkdir()
            (original / "other/main_0.bin").write_bytes(b"duplicate")
            with self.assertRaisesRegex(BuildError, "found 2"):
                find_original_bin(original, main / "main_0.json")

    def test_json_sources_rejects_incomplete_inventory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            main, scenes = Path(temporary) / "main", Path(temporary) / "scenes"
            main.mkdir()
            scenes.mkdir()
            with self.assertRaisesRegex(BuildError, "expected 144"):
                json_sources(main, scenes)

    def test_sha256_is_content_hash(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            file = Path(temporary) / "input.bin"
            file.write_bytes(b"candidate fixture")
            self.assertEqual(sha256(file), "87a3ed6cec2454f5ecead55b8015d72359b9bebeff37a74bde4c0e91b9bd7ffe")

    def test_staged_hash_detects_source_change(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            main, scenes, stage = root / "main", root / "scenes", root / "stage"
            main.mkdir()
            scenes.mkdir()
            (main / "one.json").write_text("first", encoding="shiftjis")
            staged_main, _staged_scene, records = stage_json_sources(main, scenes, stage)
            self.assertEqual((staged_main / "one.json").read_text(encoding="shiftjis"), "first")
            assert_sources_unchanged(records, main, scenes)
            (main / "one.json").write_text("second", encoding="shiftjis")
            with self.assertRaisesRegex(BuildError, "source changed"):
                assert_sources_unchanged(records, main, scenes)

    def test_display_path_handles_external_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "candidate-input.nds"
            self.assertEqual(display_path(path), str(path))
