"""Translate the ARM9 display-only chapter-label table in its fixed slots.

The 24 string references at 0xA6994 belong to the label-vector initializer
at 0x20A680C. The separate Prologue control identifier at 0xF6C44 is untouched.
No instructions, references, allocations or save data are changed.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import struct

TABLE = 0xA6994
END = 0xFD704
LABELS = (
    (0xFD520, "プロローグ", "Prologue"),
    (0xFD52C, "第１話", "Ep. 1"),
    (0xFD534, "第１話\n恋のプロデュース大作戦", "Ep. 1\nLove Production Plan"),
    (0xFD554, "第２話", "Ep. 2"),
    (0xFD55C, "第２話\n庶民文化の研究", "Ep. 2\nCommoner Culture"),
    (0xFD574, "第２話\n誘拐と温泉とホスト部", "Ep. 2\nKidnap & Hot Springs"),
    (0xFD590, "第３話", "Ep. 3"),
    (0xFD598, "第３話\n青い瞳のお客様登場", "Ep. 3\nThe Blue-Eyed Guest"),
    (0xFD5B4, "第４話", "Ep. 4"),
    (0xFD5BC, "第４話\nホスト部は活動停止せよ", "Ep. 4\nSuspend the Club!"),
    (0xFD5DC, "第５話", "Ep. 5"),
    (0xFD5E4, "第５話\n絆は何よりも強く", "Ep. 5\nBonds Above All"),
    (0xFD5FC, "エピローグ\nいつも２人で", "Always the Two of Us"),
    (0xFD614, "エピローグ\n理想の関係？", "An Ideal Relationship?"),
    (0xFD62C, "エピローグ\n線の内側", "Inside the Line"),
    (0xFD640, "エピローグ\n僕たちの聖域", "Our Sanctuary"),
    (0xFD658, "エピローグ\nあま〜い生活", "A Sweeeet Life"),
    (0xFD670, "エピローグ\n気になる存在", "Someone on My Mind"),
    (0xFD688, "お父さんと一緒", "With Dad"),
    (0xFD698, "鏡夜と猫澤先輩の\n熱き戦い", "Kyoya vs.\nNekozawa-senpai"),
    (0xFD6B4, "光の悩み相談", "Hikaru's Advice"),
    (0xFD6C4, "双子のサービスデー", "Twins' Service Day"),
    (0xFD6D8, "ハニー先輩の悩み", "Honey's Worries"),
    (0xFD6EC, "モリ先輩と熱烈なファン", "Mori & His Fans"),
)
# English shipped by earlier revisions, accepted as input so a build can be
# scaffolded on a ROM that already carries translated labels.
PREVIOUS = {0xFD670: ("Someone Special",), 0xFD5BC: ("Ep. 4\nShut Down the Club",)}


def patch_bytes(original):
    data = bytearray(original)
    records = []
    for index, (offset, japanese, english) in enumerate(LABELS):
        size = (LABELS[index + 1][0] if index + 1 < len(LABELS) else END) - offset
        source = (japanese.encode('shift_jis') + b'\0').ljust(size, b'\0')
        replacement = english.encode('ascii') + b'\0'
        if len(replacement) > size:
            raise ValueError(f'Save label exceeds fixed allocation: {english}')
        replacement = replacement.ljust(size, b'\0')
        earlier = [(old.encode('ascii') + b'\0').ljust(size, b'\0') for old in PREVIOUS.get(offset, ())]
        if len(data) < offset + size or data[offset:offset + size] not in (source, replacement, *earlier):
            raise ValueError(f'Unexpected display label at {offset:#x}')
        if struct.unpack_from('<I', data, TABLE + index * 4)[0] != 0x2000000 + offset:
            raise ValueError(f'Unexpected display-label reference: {index}')
        data[offset:offset + size] = replacement
        records.append({'offset': hex(offset), 'bytes': size, 'english': english})
    result = bytes(data)
    assert len(result) == len(original)
    assert result[:LABELS[0][0]] == original[:LABELS[0][0]]
    assert result[END:] == original[END:]
    return result, {'input_sha256': hashlib.sha256(original).hexdigest(),
                    'output_sha256': hashlib.sha256(result).hexdigest(),
                    'labels': records, 'method': 'Fixed display-label allocations only; no code or identifier changes.'}


def patch(path):
    path = Path(path)
    result, report = patch_bytes(path.read_bytes())
    path.write_bytes(result)
    return report
