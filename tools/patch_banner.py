"""Translate the Nintendo DS ROM banner.bin Western language title slots."""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path

BANNER_SIZE = 0x840
TITLE_OFFSET = 0x240
SLOT_SIZE = 0x100
SLOT_COUNT = 6  # JP, EN, FR, DE, IT, ES

ENGLISH_TITLE = "Ouran High School\nHost Club DS\nIDEA FACTORY"


def nds_crc16(buf: bytes) -> int:
    crc = 0xFFFF
    for byte in buf:
        crc ^= byte
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc


def patch_bytes(original: bytes, title: str = ENGLISH_TITLE) -> tuple[bytes, dict]:
    if len(original) < BANNER_SIZE:
        raise ValueError(f"Banner too small: {len(original)} < {BANNER_SIZE}")
    version = struct.unpack_from("<H", original, 0)[0]
    if version < 1:
        raise ValueError(f"Unexpected banner version: {version}")

    encoded = title.encode("utf-16le")
    if len(encoded) + 2 > SLOT_SIZE:
        raise ValueError(f"Banner title too long: {len(encoded)} bytes")
    slot_bytes = encoded.ljust(SLOT_SIZE, b"\0")

    data = bytearray(original)
    # Keep slot 0 (Japanese) intact; update slots 1..5 (EN, FR, DE, IT, ES).
    for slot_index in range(1, SLOT_COUNT):
        off = TITLE_OFFSET + slot_index * SLOT_SIZE
        data[off:off + SLOT_SIZE] = slot_bytes

    crc = nds_crc16(bytes(data[0x20:BANNER_SIZE]))
    struct.pack_into("<H", data, 2, crc)

    result = bytes(data)
    return result, {
        "input_sha256": hashlib.sha256(original).hexdigest(),
        "output_sha256": hashlib.sha256(result).hexdigest(),
        "title": title,
        "crc16": f"0x{crc:04x}",
    }


def patch(path: str | Path, title: str = ENGLISH_TITLE) -> dict:
    path = Path(path)
    result, report = patch_bytes(path.read_bytes(), title=title)
    path.write_bytes(result)
    return report
