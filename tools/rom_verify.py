#!/usr/bin/env python3
"""Independently verify the Ouran candidate ROM's NitroFS and script edits.

The verifier parses the DS FNT/FAT directly.  It does not use ndstool's file
listing, so a successful build has two independent filesystem checks.
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

from sanitize import sanitize


class VerificationError(RuntimeError):
    """A candidate does not meet its release invariants."""


def _u32(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise VerificationError(f"truncated NDS header at 0x{offset:x}")
    return struct.unpack_from("<I", data, offset)[0]


def nds_crc16(data: bytes) -> int:
    """Nintendo's reflected CRC-16 used by the NDS header."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc & 0xFFFF


@dataclass(frozen=True)
class NitroRom:
    path: Path
    data: bytes
    files: dict[str, bytes]

    @classmethod
    def read(cls, path: str | Path) -> "NitroRom":
        path = Path(path)
        data = path.read_bytes()
        if len(data) < 0x200:
            raise VerificationError(f"{path}: too short for an NDS header")
        stored_crc = struct.unpack_from("<H", data, 0x15E)[0]
        actual_crc = nds_crc16(data[:0x15E])
        if stored_crc != actual_crc:
            raise VerificationError(
                f"{path}: invalid header CRC 0x{stored_crc:04x} (expected 0x{actual_crc:04x})"
            )
        fnt_offset, fnt_size = _u32(data, 0x40), _u32(data, 0x44)
        fat_offset, fat_size = _u32(data, 0x48), _u32(data, 0x4C)
        if fnt_offset + fnt_size > len(data) or fnt_size < 8:
            raise VerificationError(f"{path}: FNT is outside the ROM")
        if fat_offset + fat_size > len(data) or fat_size % 8:
            raise VerificationError(f"{path}: malformed FAT")
        fnt = data[fnt_offset:fnt_offset + fnt_size]
        file_count = fat_size // 8
        files: dict[str, bytes] = {}

        def walk(directory_id: int, prefix: str, stack: set[int]) -> None:
            directory_index = directory_id & 0x0FFF
            if directory_index in stack:
                raise VerificationError(f"{path}: cyclic FNT directory {directory_index}")
            entry = directory_index * 8
            if entry + 8 > len(fnt):
                raise VerificationError(f"{path}: FNT directory {directory_index} is invalid")
            subtable_offset, first_file_id, _parent = struct.unpack_from("<IHH", fnt, entry)
            if subtable_offset >= len(fnt):
                raise VerificationError(f"{path}: FNT subtable is outside FNT")
            position, file_id = subtable_offset, first_file_id
            while True:
                if position >= len(fnt):
                    raise VerificationError(f"{path}: unterminated FNT subtable")
                length_flag = fnt[position]
                position += 1
                if length_flag == 0:
                    return
                name_length = length_flag & 0x7F
                if not name_length or position + name_length > len(fnt):
                    raise VerificationError(f"{path}: malformed FNT filename")
                try:
                    name = fnt[position:position + name_length].decode("ascii")
                except UnicodeDecodeError as exc:
                    raise VerificationError(f"{path}: non-ASCII FNT filename") from exc
                position += name_length
                if length_flag & 0x80:
                    if position + 2 > len(fnt):
                        raise VerificationError(f"{path}: truncated FNT directory id")
                    child_id = struct.unpack_from("<H", fnt, position)[0]
                    position += 2
                    walk(child_id, prefix + name + "/", stack | {directory_index})
                else:
                    if file_id >= file_count:
                        raise VerificationError(f"{path}: FNT references FAT file {file_id}")
                    start, end = struct.unpack_from("<II", data, fat_offset + file_id * 8)
                    if end < start or end > len(data):
                        raise VerificationError(f"{path}: FAT extent {file_id} is invalid")
                    full_name = prefix + name
                    if full_name in files:
                        raise VerificationError(f"{path}: duplicate FNT file {full_name}")
                    files[full_name] = data[start:end]
                    file_id += 1

        # Directory ID 0xf000 is the root directory by NDS convention.
        walk(0xF000, "", set())
        return cls(path=path, data=data, files=files)


def _expected_text(pointer: dict) -> str:
    if pointer.get("_force_empty"):
        return ""
    return sanitize(pointer.get("New Text") or pointer["Original Text"])


def _find_unique_by_name(root: Path, name: str) -> Path:
    matches = list(root.rglob(name))
    if len(matches) != 1:
        raise VerificationError(f"expected one {name} under {root}, found {len(matches)}")
    return matches[0]


def _rom_script(rom: NitroRom, name: str) -> tuple[str, bytes]:
    matches = [(path, body) for path, body in rom.files.items() if path.endswith("/" + name)]
    if len(matches) != 1:
        raise VerificationError(f"expected one {name} in {rom.path}, found {len(matches)}")
    return matches[0]


def verify_script(original: bytes, candidate: bytes, script: dict, label: str) -> int:
    """Check expected strings and ensure code changed only in allowed fields."""
    if len(original) < 24 or len(candidate) < 24:
        raise VerificationError(f"{label}: script is truncated")
    original_text_address = _u32(original, 4)
    candidate_text_address = _u32(candidate, 4)
    if original_text_address != candidate_text_address:
        raise VerificationError(f"{label}: text address changed")
    if original_text_address > len(original) or candidate_text_address > len(candidate):
        raise VerificationError(f"{label}: text address outside script")
    pointers = script.get("pointers")
    if not isinstance(pointers, list):
        raise VerificationError(f"{label}: JSON has no pointers list")

    # All pre-text code must be identical except the text-block size and the
    # six bytes at every known pointer table entry (size and offset).
    if len(original[:original_text_address]) != len(candidate[:candidate_text_address]):
        raise VerificationError(f"{label}: code region length changed")
    masked_original = bytearray(original[:original_text_address])
    masked_candidate = bytearray(candidate[:candidate_text_address])
    for offset in range(8, 12):
        masked_original[offset] = masked_candidate[offset] = 0

    for index, pointer in enumerate(pointers):
        try:
            position = int(pointer["Pointer Position"])
        except (KeyError, TypeError, ValueError) as exc:
            raise VerificationError(f"{label} pointer {index}: bad Pointer Position") from exc
        if position < 0 or position + 8 > original_text_address:
            raise VerificationError(f"{label} pointer {index}: pointer table location outside code")
        if original[position:position + 2] != b"\x03\x01" or candidate[position:position + 2] != b"\x03\x01":
            raise VerificationError(f"{label} pointer {index}: pointer marker changed")
        for offset in range(position + 2, position + 8):
            masked_original[offset] = masked_candidate[offset] = 0

        size, low, high = struct.unpack_from("<HHH", candidate, position + 2)
        text_offset = low + high * 0x7FFF
        start, end = candidate_text_address + text_offset, candidate_text_address + text_offset + size
        if end > len(candidate):
            raise VerificationError(f"{label} pointer {index}: text extends past script")
        try:
            actual = candidate[start:end].decode("shiftjis")
        except UnicodeDecodeError as exc:
            raise VerificationError(f"{label} pointer {index}: invalid Shift-JIS") from exc
        expected = _expected_text(pointer)
        if actual != expected:
            raise VerificationError(
                f"{label} pointer {index}: expected {expected!r}, got {actual!r}"
            )
    if masked_original != masked_candidate:
        first = next(i for i, pair in enumerate(zip(masked_original, masked_candidate)) if pair[0] != pair[1])
        raise VerificationError(f"{label}: code changed at 0x{first:x}")
    return len(pointers)


def verify_rom(
    rom_path: str | Path,
    original_root: str | Path,
    json_dirs: list[str | Path],
    expected_scripts: int = 144,
    expected_pointers: int = 74007,
) -> dict[str, int]:
    rom = NitroRom.read(rom_path)
    root = Path(original_root)
    json_paths = sorted(path for directory in json_dirs for path in Path(directory).glob("*.json"))
    if len(json_paths) != expected_scripts:
        raise VerificationError(f"expected {expected_scripts} staged JSON scripts, found {len(json_paths)}")
    names = [path.name for path in json_paths]
    if len(set(names)) != len(names):
        raise VerificationError("duplicate JSON script names across staged directories")
    pointer_count = 0
    for json_path in json_paths:
        script = json.loads(json_path.read_text(encoding="shiftjis"))
        original_path = _find_unique_by_name(root, json_path.with_suffix(".bin").name)
        rom_name, candidate = _rom_script(rom, original_path.name)
        pointer_count += verify_script(original_path.read_bytes(), candidate, script, rom_name)
    if pointer_count != expected_pointers:
        raise VerificationError(f"expected {expected_pointers} pointers, found {pointer_count}")
    return {"scripts": len(json_paths), "pointers": pointer_count, "nitro_files": len(rom.files)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", required=True, help="candidate NDS ROM")
    parser.add_argument("--original-root", default="Game Files", help="unpacked original game files")
    parser.add_argument("--json-dir", action="append", required=True, help="staged JSON directory; specify twice")
    parser.add_argument("--expected-scripts", type=int, default=144)
    parser.add_argument("--expected-pointers", type=int, default=74007)
    args = parser.parse_args(argv)
    try:
        result = verify_rom(args.rom, args.original_root, args.json_dir, args.expected_scripts, args.expected_pointers)
    except VerificationError as exc:
        print(f"VERIFY FAILED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
