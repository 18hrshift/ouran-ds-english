#!/usr/bin/env python3
"""Accented Latin letters for the 11x11 dialogue font.

The scripts are Shift-JIS, which has no accented letters, but nothing in the
game text uses half-width katakana. Those 63 one-byte codes (A1-DF) get new
glyphs here, and `encode` swaps accented letters for them before insertion.
One font covers Spanish, French, Portuguese, Italian and German.
"""
import argparse
from pathlib import Path

from nftr import Nftr

CHARS = 'áéíóúüñ¿¡ÁÉÍÓÚÜÑàâçèêëîïôùûœæÀÂÇÈÊËÎÏÔÙÛŒãõÃÕìòÌÒäößÄÖ«»ªº°őűŐŰ'
CODES = {c: 0xA1 + i for i, c in enumerate(CHARS)}
assert len(CODES) == len(CHARS) <= 63
TABLE = str.maketrans({c: bytes([b]).decode('shift_jis') for c, b in CODES.items()})
TABLE.update(str.maketrans({'—': '--', '–': '-', '…': '...', '\u00a0': ' ', '\u202f': ' '}))

MARKS = {'acute': ['...1.', '..1..'], 'grave': ['.1...', '..1..'], 'circ': ['..1..', '.1.1.'],
         'uml': ['.1.1.', '.....'], 'tilde': ['.11.1', '1.11.'], 'dacute': ['.1.1.', '1.1..']}
PARTS = {}
for mark, pairs in {'acute': 'áa ée íı óo úu ÁA ÉE ÍI ÓO ÚU', 'grave': 'àa èe ìı òo ùu ÀA ÈE ÌI ÒO ÙU',
                    'circ': 'âa êe îı ôo ûu ÂA ÊE ÎI ÔO ÛU', 'uml': 'üu ëe ïı äa öo ÜU ËE ÏI ÄA ÖO',
                    'tilde': 'ñn ãa õo ÑN ÃA ÕO', 'dacute': 'őo űu ŐO ŰU'}.items():
    for a, b in (p for p in pairs.split()):
        PARTS[a] = (b, mark)
CAPS = {'A': ['.111.', '1...1', '1...1', '11111', '1...1', '1...1', '1...1'],
        'E': ['11111', '1....', '1....', '1111.', '1....', '1....', '11111'],
        'I': ['.111.', '..1..', '..1..', '..1..', '..1..', '..1..', '.111.'],
        'O': ['.111.', '1...1', '1...1', '1...1', '1...1', '1...1', '.111.'],
        'U': ['1...1', '1...1', '1...1', '1...1', '1...1', '1...1', '.111.'],
        'N': ['1...1', '11..1', '11..1', '1.1.1', '1..11', '1..11', '1...1']}
E5 = '.....'
WHOLE = {
    '¿': [E5, '..1..', E5, '..1..', '..1..', '..1..', '.1...', '1....', '1...1', '.111.', E5],
    '¡': [E5, '..1..', E5, '..1..', '..1..', '..1..', '..1..', '..1..', '..1..', '..1..', E5],
    'ç': [E5, E5, E5, '.111.', '1...1', '1....', '1....', '1...1', '.111.', '..1..', '.11..'],
    'Ç': ['.111.', '1...1', '1....', '1....', '1....', '1....', '1....', '1...1', '.111.', '..1..', '.11..'],
    'œ': [E5, E5, E5, '.1.1.', '1.1.1', '1.1.1', '1.111', '1.1..', '1.1.1', '.1.1.', E5],
    'æ': [E5, E5, E5, '11.1.', '..1.1', '..1.1', '.1111', '1.1..', '1.1.1', '.1.1.', E5],
    'Œ': ['.1111', '1.1..', '1.1..', '1.1..', '1.111', '1.1..', '1.1..', '1.1..', '1.1..', '.1111', E5],
    'ß': ['.11..', '1..1.', '1..1.', '1..1.', '1.1..', '1..1.', '1...1', '1...1', '1...1', '1.11.', E5],
    '«': [E5, E5, E5, E5, '..1.1', '.1.1.', '1.1..', '.1.1.', '..1.1', E5, E5],
    '»': [E5, E5, E5, E5, '1.1..', '.1.1.', '..1.1', '.1.1.', '1.1..', E5, E5],
    'ª': ['.11..', '...1.', '.111.', '1..1.', '.111.', E5, '1111.', E5, E5, E5, E5],
    'º': ['.11..', '1..1.', '1..1.', '1..1.', '.11..', E5, '1111.', E5, E5, E5, E5],
    '°': ['.11..', '1..1.', '1..1.', '.11..', E5, E5, E5, E5, E5, E5, E5],
}


def encode(text):
    return text.translate(TABLE)


def glyph(font, ch):
    if ch in WHOLE:
        return WHOLE[ch]
    base, mark = PARTS[ch]
    if base in CAPS:
        body = CAPS[base]
    elif base == 'ı':
        body = ['..1..'] * 7
    else:
        body = [''.join('1' if v else '.' for v in row[:5]) for row in font.get(font.cmap[ord(base)])[3:10]]
    return MARKS[mark] + [E5] + body + [E5]


def build(source, target):
    font = Nftr(Path(source).read_bytes())
    for ch, code in CODES.items():
        rows = [[1 if c == '1' else 0 for c in r] + [0] * (font.w - 5) for r in glyph(font, ch)]
        assert len(rows) == font.h, ch
        # the game spaces letters by their drawn width, so store narrow ones flush left
        used = [x for x in range(5) if any(r[x] for r in rows)]
        left, wide = used[0], used[-1] - used[0] + 1
        rows = [r[left:] + [0] * left for r in rows]
        font.put(font.cmap[code], rows)
        font.set_width(font.cmap[code], 1 + left, wide, 6)
    assert len(font.d) == Path(source).stat().st_size
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    Path(target).write_bytes(font.d)
    return font


def preview(font, lines, path, scale=3):
    from PIL import Image
    im = Image.new('RGB', (230, 13 * len(lines) + 4), (60, 45, 50))
    for n, line in enumerate(lines):
        x = 4
        for ch in encode(line):
            i = font.cmap[int.from_bytes(ch.encode('shift_jis'), 'big')]
            left, w, adv = font.width(i)
            for y, row in enumerate(font.get(i)):
                for dx in range(w):
                    if row[dx]:
                        im.putpixel((x + left + dx, 3 + n * 13 + y), (255, 255, 255))
            x += adv
    im.resize((im.width * scale, im.height * scale), 0).save(path)


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source', default=str(root / 'Game Files/data/fonts/LD937714LD937742.NFTR'))
    ap.add_argument('--out', default=str(root / 'localization/fonts/dialogue_accents.NFTR'))
    ap.add_argument('--preview')
    a = ap.parse_args()
    f = build(a.source, a.out)
    if a.preview:
        preview(f, ['¿Qué te pasa, Haruhi? ¡Ánimo!', 'El año pasado comió piñas. Ñoño.', 'Ça va être très drôle, où ça ? Œuf', 'à â ç è ê ë î ï ô ù û œ æ « oui »', 'Não, irmão! Põe você. É ótimo.', 'Perché? Così è più bello. Lì però.',
                    'Schöne Grüße, Füße! ÄÖÜ ß', 'ÁÉÍÓÚÜÑ ÀÂÇÈÊËÎÏÔÙÛŒ ÃÕÌÒ ªº°'], a.preview)
    print(len(CODES), 'characters written')
