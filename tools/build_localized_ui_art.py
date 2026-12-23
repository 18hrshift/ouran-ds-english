#!/usr/bin/env python3
"""Draw the UI buttons in other languages on blank plates.

Plates are recovered from the Japanese originals: a pixel most labels of a
button family agree on is frame; everything else is text and gets its row's
surface colour. Output keeps each original's size, transparency and colours.
Writes art/localized/<lang>/<family>/cellNN.png and a preview sheet per
language. Reads the hand-made English art only for the preview.
"""
from collections import Counter
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'Ouran_English_Current_20260720/Artwork/UI_English_Source'
OUT = ROOT / 'art/localized'
FONT = str(ROOT / 'art_work/fonts/DejaVuSansCondensed-Bold.ttf')
LABELS = json.loads((ROOT / 'localization/ui_labels.json').read_text(encoding='utf-8'))
LANGS = ['es', 'fr', 'pt-BR', 'it', 'de', 'hu']


def three(first, *keys):
    return {first + 3 * i + s: k for i, k in enumerate(keys) for s in range(3)}


U, P, O, G = 'game_menu/ui_nomal_Done', 'game_menu/palette_Done', 'game_menu/OptionTitle_Done', 'game_menu/GameSetting_Done'
SETS = {
    U: {**three(0, 'qsave', 'menu', 'qload', 'history', 'auto', 'fast', 'skip', 'next'), 30: 'qsaved'},
    'host_button/ui_host_mode_Done': three(0, 'qsave', 'menu', 'qload', 'history', 'auto', 'fast', 'skip'),
    P: three(1, 'save', 'load', 'musicroom', 'options', 'bback'),
    O: {**three(0, 'gamesettings', 'soundsettings', 'resetsettings', 'back'), 13: 'resetask', 14: 'yes', 15: 'yes', 16: 'no', 17: 'no'},
    G: {1: 'normal', 2: 'normal', 3: 'skipset', 4: 'skipset', 5: 'other', 6: 'other', 7: 'textspeed', 8: 'textspeed',
        9: 'winframe', 10: 'winframe', 11: 'skipmode', 12: 'skipmode', 13: 'dischoice', 14: 'dischoice', 15: 'skipspeed',
        16: 'skipspeed', 17: 'eyecatch', 18: 'eyecatch', 19: 'contactheart', 20: 'contactheart', 33: 'manual', 34: 'manual', 35: 'auto', 36: 'auto', 37: 'on', 38: 'on', 39: 'off', 40: 'off'},
    'game_menu/pop_up_qload_Done': {0: 'qloadask', 1: 'returnask', 2: 'yes', 3: 'yes', 4: 'no', 5: 'no'},
    'game_menu/save_done': {3: 'bback', 4: 'bback', 5: 'bback', 6: 'yes', 7: 'yes', 9: 'no', 10: 'no', 23: 'savedone', 25: 'loaddone'},
}
# assets outside the July editing folders: <stem prefix>: cells; key '' = only used to recover the blank plate
BASE = ROOT / 'build/art_base/jp'                # written by tools/dump_art_base.py
STEMS = {
    'ui__game_menu__save__save': {8: 'yes', 21: 'saveask', 22: 'overask'},
    'ui__log__log': {**three(6, 'bback', 'xplay', 'aok'), 16: 'yes', 17: 'yes', 18: 'no', 19: 'no'},
    'ui__host_button__ui_host_mode_action__ui_host_mode_action': {12: 'action'},
    'ui__host_button__ui_host_mode_talk__ui_host_mode_talk': {12: 'topic'},
    'ui__Title__TouchStartButton__TouchStartButton': {0: 'touchscreen'},
    'ui__Title__sp_nameplate__sp_nameplate': {18: 'bback', 19: 'bback'},
    'minigame__viewer__view_sys_button__view_sys_button': three(1, 'bback', 'aok', 'xplay', 'anext', 'astart'),
    'minigame__graph__graph_sys_button__graph_sys_button': three(1, 'anext'),
    'minigame__viewer__view_nameplate__view_nameplate': {**{n: '' for n in range(18)}, **three(18, 'othertab', 'movies')},
}
INNER = {21: (48, 24, 160, 72), 22: (48, 24, 160, 72)}      # save: the question box inside the window


def load(path):
    a = np.array(Image.open(path).convert('RGBA'))
    a[a[..., 3] == 0] = 0
    return a


def lum(c):
    return .3 * c[0] + .59 * c[1] + .11 * c[2]


def gather():
    """[(family, cell, key, image, (y0, y1, x0, x1))]"""
    out = []
    for fam, cells in SETS.items():
        for n, key in cells.items():
            a = load(SRC / fam / f'cell{n:02d}.png')
            if fam == P and n in (5, 6, 8, 9, 11, 12):   # the game shares cells 2/3's right edge; these exports lost it
                a[:, 112:] = load(SRC / fam / f'cell{2 + (n % 3 == 0):02d}.png')[:, 112:]
            ys, xs = np.nonzero(a[..., 3])
            out.append((fam, n, key, a, (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)))
    for fam, cells in STEMS.items():
        for n, key in cells.items():
            a = load(BASE / f'{fam}_cell{n:02d}.png')
            box = INNER.get(n) if '__save__' in fam else None
            ys, xs = np.nonzero(a[..., 3])
            out.append((fam, n, key, a, (box[1], box[3], box[0], box[2]) if box else (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)))
    return out


def blank_plates(items):
    """Group equal-size plates with the same surface colour, then strip the text."""
    groups = {}
    for i, (_, _, _, a, (y0, y1, x0, x1)) in enumerate(items):
        crop = a[y0:y1, x0:x1]
        surface = Counter(map(tuple, crop[crop[..., 3] > 0].tolist())).most_common(1)[0][0]
        groups.setdefault((crop.shape[:2], surface), []).append(i)
    blanks = {}
    for (shape, surface), idx in groups.items():
        crops = [items[i][3][items[i][4][0]:items[i][4][1], items[i][4][2]:items[i][4][3]] for i in idx]
        uniq = list({c.tobytes(): c for c in crops}.values())
        stack = np.stack(uniq).astype(np.uint32)
        code = stack[..., 0] << 24 | stack[..., 1] << 16 | stack[..., 2] << 8 | stack[..., 3]
        h, w = shape
        for i, crop in zip(idx, crops):
            b = crop.copy()
            if len(uniq) >= 3:                       # most labels agree = frame
                for y in range(h):
                    for x in range(w):
                        v = Counter(code[:, y, x].tolist()).most_common(1)[0][0]
                        b[y, x] = [v >> 24 & 255, v >> 16 & 255, v >> 8 & 255, v & 255]
            r, g, bl = (int(c) for c in surface[:3])
            if h <= 16 or (bl > g and lum(surface) < 200):        # purple plates: shaded rows, no ornaments
                e = 3 if h <= 16 else 8
                top = 1 if h <= 16 else 3
                for y in range(top, h - top):
                    ends = np.concatenate([code[:, y, e - 1:e + 1], code[:, y, w - e - 1:w - e + 1]], 1)
                    v = Counter(ends.ravel().tolist()).most_common(1)[0][0]
                    b[y, e:w - e] = [v >> 24 & 255, v >> 16 & 255, v >> 8 & 255, v & 255]
            else:                                    # flat plates: keep only what joins the frame
                ink = (b != np.array(surface, np.uint8)).any(-1)
                keep = np.zeros_like(ink)
                keep[:2], keep[-2:], keep[:, :2], keep[:, -2:] = True, True, True, True
                if h <= 28 and lum(surface) < 200:       # lettering may touch the frame: never follow it inward
                    blocked = np.zeros_like(ink)
                    blocked[4:h - 4, 18:w - 18] = True
                else:
                    blocked = np.zeros_like(ink)
                todo = [tuple(q) for q in np.argwhere(keep & ink)]
                keep &= ink
                while todo:
                    y, x = todo.pop()
                    for yy in range(max(0, y - 1), min(h, y + 2)):
                        for xx in range(max(0, x - 1), min(w, x + 2)):
                            if ink[yy, xx] and not keep[yy, xx] and not blocked[yy, xx]:
                                keep[yy, xx] = True
                                todo.append((yy, xx))
                b[ink & ~keep] = surface
                if h <= 28:                          # between the scrolls every row is one colour
                    for y in range(h):
                        mid = b[y, 26:w - 26]
                        b[y, 26:w - 26] = Counter(map(tuple, mid.tolist())).most_common(1)[0][0]
            if h <= 28:                                      # red tab: pink lettering fills it, so only trust red pixels
                px = np.concatenate([c[:, 16:w - 16] for c in uniq], 1)
                is_red = (px[:, :, 0].astype(int) - px[:, :, 1].astype(int) > 100) & (px[:, :, 2] < 32)
                if is_red.sum() > px.shape[0] * px.shape[1] * 0.08:
                    for y in range(3, h - 3):
                        red = px[y][is_red[y]]
                        if len(red):
                            b[y, 16:w - 16] = Counter(map(tuple, red.tolist())).most_common(1)[0][0]
                        b[y, 12:16] = b[y, [w - 13, w - 14, w - 15, w - 16]]     # lettering touched the left scroll
            for y in (0, 1, h - 2, h - 1):               # corners can be see-through: keep this plate's own
                b[y, :2], b[y, -2:] = crop[y, :2], crop[y, -2:]
            blanks[i] = b
    return blanks


def draw(blank, original, text):
    h, w = blank.shape[:2]
    pal = np.array(sorted({tuple(c) for c in original[original[..., 3] > 0][:, :3].tolist()}), int)
    surface = blank[h // 2, w // 2, :3]
    light = max(pal.tolist(), key=lum)
    mids = [c for c in pal.tolist() if 50 < lum(c) < 150 and abs(lum(c) - lum(surface)) > 18]
    if lum(surface) > 200:
        outline = min(pal.tolist(), key=lambda c: abs(lum(c) - 95))
    else:
        outline = min(mids or [pal.tolist()[0]], key=lambda c: abs(lum(c) - (60 if lum(surface) > 110 else 110)))
    lines = text.split('/')
    room = w - (10 if h <= 16 or w < 60 else 20)
    for size in range(22 if h > 50 else 13, 6, -1):
        f = ImageFont.truetype(FONT, size)
        gap = size + 1
        if max(f.getlength(t) for t in lines) + 2 <= room and gap * len(lines) <= h - 3:
            break
    S = 1
    m_fill, m_out = Image.new('L', (w, h)), Image.new('L', (w, h))
    asc = f.getbbox('H', anchor='ls')
    cap = -asc[1]
    y = (h + cap) / 2 - gap * (len(lines) - 1) / 2
    for t in lines:
        x = round((w - f.getlength(t)) / 2)
        ImageDraw.Draw(m_fill).text((x, round(y)), t, 255, f, anchor='ls')
        ImageDraw.Draw(m_out).text((x, round(y)), t, 255, f, anchor='ls', stroke_width=1, stroke_fill=255)
        y += gap
    base = blank[..., :3].astype(float)
    for m, c in ((m_out, outline), (m_fill, light)):
        k = np.array(m)[..., None] / 255
        base = base * (1 - k) + np.array(c) * k
    touched = np.array(m_out) > 0
    out = blank.copy()
    d = ((base[touched][:, None] - pal[None]) ** 2).sum(-1)
    out[touched, :3] = pal[d.argmin(1)]
    out[blank[..., 3] == 0] = 0
    return out, size


def main():
    items = gather()
    blanks = blank_plates(items)
    for lang in ['blank'] + LANGS:
        done, small = [], set()
        for i, (fam, n, key, a, (y0, y1, x0, x1)) in enumerate(items):
            if not key:
                continue
            full = a.copy()
            crop = blanks[i]
            if lang != 'blank':
                crop, size = draw(blanks[i], a, LABELS[key][lang])
                if size <= 8:
                    small.add(f'{key}@{size}')
            full[y0:y1, x0:x1] = crop
            p = OUT / lang / fam.replace('_Done', '').replace('_done', '') / f'cell{n:02d}.png'
            if fam in STEMS:
                p = OUT / lang / 'stems' / f'{fam}_cell{n:02d}.png'
            p.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(full).save(p)
            done.append(Image.fromarray(full))
        W, x, y, rh, pos = 760, 0, 0, 0, []
        for im in done:
            if x + im.width > W:
                x, y, rh = 0, y + rh + 3, 0
            pos.append((x, y, im)); x += im.width + 3; rh = max(rh, im.height)
        sheet = Image.new('RGB', (W, y + rh), (90, 110, 130))
        for x, y, im in pos:
            sheet.paste(im, (x, y), im)
        sheet.resize((sheet.width * 2, sheet.height * 2), 0).save(OUT / f'preview_{lang}.png')
        print(lang, len(done), 'pieces; small text:', ', '.join(sorted(small)) or 'none')


if __name__ == '__main__':
    main()
