#!/usr/bin/env python3
"""Replace the English ARM9 display strings (greetings, save labels, Touch Mode, results) with another
language, in their fixed slots. Input: an ARM9 from a finished English build.
Text: localization/<lang>/arm9.txt, "room|English|translation" ('\\n' = line break).

    python tools/patch_arm9_localized.py --list      print "room|English|" for a new language
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from accent_font import encode
import patch_arm9_touch_ui as touch
import patch_menu_greetings as greet
import patch_save_labels as labels

ROOT = Path(__file__).resolve().parents[1]


def slots():
    """[(offset, size including NUL, English)]"""
    out = [(o, n, en) for o, n, _, en in touch.IN_PLACE_STRINGS]
    ends = [r[0] for r in labels.LABELS[1:]] + [labels.END]
    out += [(o, end - o, en) for (o, _, en), end in zip(labels.LABELS, ends)]
    out += [(o, len(jp.encode('shift_jis')) + 1, en) for o, jp, en in greet.GREETINGS]
    return out


def load(lang):
    table = {}
    for line in (ROOT / 'localization' / lang / 'arm9.txt').read_text(encoding='utf-8').splitlines():
        if line.strip():
            _, en, text = line.split('|')
            table[en.replace('\\n', '\n')] = text.replace('\\n', '\n')
    return table


def patch(path, lang):
    path, table = Path(path), load(lang)
    data = bytearray(path.read_bytes())
    problems = []
    for off, size, en in slots():
        raw = encode(table[en]).encode('cp932') + b'\0' if en in table else None
        if raw is None or len(raw) > size:
            problems.append(f'{en!r}: ' + ('no translation' if raw is None else f'{len(raw) - size} too long'))
            continue
        if bytes(data[off:off + size]) != (en.encode('ascii') + b'\0').ljust(size, b'\0'):
            problems.append(f'{en!r}: unexpected bytes at {off:#x}')
            continue
        data[off:off + size] = raw.ljust(size, b'\0')
    if problems:
        raise ValueError('\n'.join(sorted(set(problems))))
    path.write_bytes(data)
    return len(slots())


if __name__ == '__main__':
    if '--list' in sys.argv:
        room = {}
        for _, n, en in slots():
            room[en] = min(room.get(en, 999), n - 1)
        for en, n in room.items():
            print(n, en.replace('\n', '\\n'), '', sep='|')
    else:
        print(patch(sys.argv[1], sys.argv[2]), 'strings')
