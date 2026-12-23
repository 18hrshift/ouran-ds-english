#!/usr/bin/env python3
"""Draw the full-screen art (chapter cards, movie captions, tutorials, title menu, graphs...) in other languages.

Run tools/dump_art_base.py (twice) and tools/build_localized_ui_art.py first. Reuses the erase and
lettering code written for the English art; starts from the Japanese originals, or from the finished
English image where the owner's own artwork must stay (logo, title screen).
Writes art/localized/<lang>/stems/<stem>.png and preview_screens_<lang>.png. Usage: ... [lang ...]
"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
REDO = ROOT / 'art_work/seamless_redo_20260906'
for d in ('commentator_redo', 'kuji_redo', 'followup_review', 'revised_v3'):
    sys.path.insert(0, str(REDO / d))
import backgrounds as bgs  # noqa: E402
import build_commentator as bc  # noqa: E402
import build_followup as bf  # noqa: E402
import build_kuji as bk  # noqa: E402
import build_localized_ui_art as ui  # noqa: E402
import pixelfont as pf  # noqa: E402
from common import dilate  # noqa: E402
import common  # noqa: E402

TXT = json.loads((ROOT / 'localization/screen_labels.json').read_text(encoding='utf-8'))
BASE, OUT = ROOT / 'build/art_base', ROOT / 'art/localized'
SCRIPT = str(ROOT / 'art_work/fonts/Z003-MediumItalic.otf')
DEJAVU, SEGOE = ui.FONT, 'C:/Windows/Fonts/segoeuib.ttf'
WHITE = (255, 255, 255)
pf.FONT7.update(pf._parse({'V': "#...#|#...#|#...#|.#.#.|.#.#.|.#.#.|..#.."}, 9))
pf.FONT5.update(pf._parse({'V': "#.#|#.#|#.#|#.#|.#.", 'P': "##.|#.#|##.|#..|#..", 'H': "#.#|#.#|###|#.#|#.#",
                           'K': "#.#|#.#|##.|#.#|#.#", 'Z': "###|..#|.#.|#..|###",
                           'Y': "#.#|#.#|.#.|.#.|.#.", 'J': "..#|..#|..#|#.#|.#."}, 5))


def _tall5(glyph, accent=('...', '...')):
    top = np.array([[c == '#' for c in row] for row in accent])
    width = max(glyph.shape[1], top.shape[1])
    out = np.zeros((8, width), bool)
    out[:2, :top.shape[1]] = top
    out[3:, :glyph.shape[1]] = glyph
    return out


# the 5 px slip font gets three rows of headroom, so capitals can carry accents
FONT5_UP = 3
_plain5 = dict(pf.FONT5)
pf.FONT5.update({c: _tall5(g) for c, g in _plain5.items()})
pf.FONT5.update({c: _tall5(_plain5[b], a) for c, b, a in (
    ('Á', 'A', ('..#', '.#.')), ('É', 'E', ('..#', '.#.')), ('Ó', 'O', ('..#', '.#.')),
    ('Ä', 'A', ('...', '#.#')), ('Ö', 'O', ('...', '#.#')), ('Ő', 'O', ('.#.#', '#.#.')))})


def load_queue():
    q = common.load_queue()
    for a in q:                                       # the folder was renamed after the queue was written
        a['original'] = a['original'].replace('Art_Still_Needs_Translation_20260720', 'art/untranslated_inventory_20260720')
    return q


def base(which, stem):
    return np.array(Image.open(BASE / which / f'{stem}.png').convert('RGBA'))


def snap(out, *refs):
    pal = np.unique(np.concatenate([r[r[..., 3] > 0][:, :3] for r in refs]), axis=0).astype(int)
    res = out.copy()
    on = out[..., 3] > 0
    res[on, :3] = bgs.snap(out[on][None, :, :3], pal)[0]
    return res


def fill_rows(img, rect, sample=None, flat=False):
    """Erase a label: every row gets its most common colour (looking only at `sample` column spans if given)."""
    x0, y0, x1, y1 = rect
    cols = np.concatenate([np.arange(a, b) for a, b in (sample or [(x0, x1)])])
    out = img.copy()
    if flat:
        out[y0:y1, x0:x1] = Counter(map(tuple, img[y0:y1, cols].reshape(-1, 4).tolist())).most_common(1)[0][0]
        return out
    for y in range(y0, y1):
        out[y, x0:x1] = Counter(map(tuple, img[y, cols].tolist())).most_common(1)[0][0]
    return out


def font(name, size, variation=None):
    f = ImageFont.truetype(name if '/' in name or '\\' in name else 'C:/Windows/Fonts/' + name, size)
    if variation:
        f.set_variation_by_name(variation)
    return f


def put(img, lines, rect, fnt, sizes, fill, stroke=None, variation=None, align='c', lead=2, mono=False):
    """Centre `lines` in rect at the largest size that fits; returns a copy."""
    x0, y0, x1, y1 = rect
    sw = 1 if stroke is not None else 0
    for size in sizes:
        f = font(fnt, size, variation)
        cap = -f.getbbox('H', anchor='ls')[1]
        step = round(cap * 1.25) + lead + 1
        if max(f.getlength(t) for t in lines) + 2 * sw <= x1 - x0 and step * (len(lines) - 1) + cap + 2 * sw <= y1 - y0 + 1:
            break
    else:
        print('  TIGHT', lines)
    y = y0 + (y1 - y0 - (step * (len(lines) - 1) + cap)) // 2 + cap
    im = Image.fromarray(np.ascontiguousarray(img[..., :3]))
    for pas in ((1, 0) if sw else (0,)):
        d = ImageDraw.Draw(im)
        if mono:
            d.fontmode = '1'
        for n, t in enumerate(lines):
            x = x0 + sw if align == 'l' else round((x0 + x1 - f.getlength(t)) / 2)
            if pas:
                d.text((x, y + n * step), t, font=f, fill=stroke, stroke_width=1, stroke_fill=stroke, anchor='ls')
            else:
                d.text((x, y + n * step), t, font=f, fill=fill, anchor='ls')
    out = img.copy()
    out[..., :3] = np.array(im)
    return out


def captions(t):
    q = load_queue()
    idx = [i for i, a in enumerate(q) if '__mv_bg__' in a['filename']]
    for i in idx:
        n = q[i]['filename'].split('__')[2]
        q[i]['english'] = t('med' + n[2] if n.startswith('ed') else 'm' + n)
    saved, bgs.draw_text = bgs.draw_text, lambda b, s, box, *a, **k: saved(b, s, box, a[0], range(15, 7, -1), **k)
    out, _ = bgs.build_captions(q, idx)
    bgs.draw_text = saved
    for i in idx:
        stem = q[i]['filename'][:-4]
        im = out[i]
        if stem.split('__')[2] in ('01', 'ed71'):      # owner's logo stays: only the caption plate is new
            full = base('en', stem)
            full[145:188, 28:232] = im[145:188, 28:232]
            im = full
        yield stem, im


def graphs(t):
    for name in ('graph_back', 'graph_back2'):
        stem = f'minigame__graph__{name}'
        en = base('en', stem)
        out = fill_rows(en, (44, 8, 204, 24), [(45, 52)])
        fills = Counter(map(tuple, en[10:22, 60:190, :3].reshape(-1, 3).tolist())).most_common(6)
        light = max((c for c, _ in fills), key=sum)
        dark = min((c for c, _ in fills), key=sum)
        out = put(out, [t('rates')], (38, 9, 210, 23), 'bahnschrift.ttf', range(15, 9, -1), light, dark, 'Bold SemiCondensed')
        out = hilo(out, (16, 54, 35, 73), (16, 133, 35, 152))
        if name == 'graph_back':
            for rect, key in (((22, 170, 92, 182), 'debtleft'), ((208, 170, 228, 182), 'yen')):
                colours = en[170:182, 24:60, :3].reshape(-1, 3)
                lt, dk = max(map(tuple, colours.tolist()), key=sum), min(map(tuple, colours.tolist()), key=sum)
                out = fill_rows(out, rect, [(92, 96), (148, 160)])
                out = put(out, [t(key)], (rect[0] + 1, 170, rect[2] + (1 if key == 'yen' else 0), 182), 'bahnschrift.ttf',
                          range(11, 7, -1), lt, dk, 'SemiBold SemiCondensed', 'l')
        else:
            colours = en[171:181, 70:180, :3].reshape(-1, 3)
            lt, dk = max(map(tuple, colours.tolist()), key=sum), min(map(tuple, colours.tolist()), key=sum)
            clean = fill_rows(base('jp', stem), (52, 167, 191, 184), [(51, 56)])     # the Japanese banner has a clean gap here
            out[167:184, 48:198] = clean[167:184, 48:198]
            out = put(out, [t('debtpaid')], (49, 170, 192, 182), 'bahnschrift.ttf', range(13, 8, -1), lt, dk, 'SemiBold SemiCondensed')
        yield stem, snap(out, en, base('jp', stem))


def hilo(img, hi, lo):
    """Axis stamps: + and - read the same in every language."""
    out = img.copy()
    for (x0, y0, x1, y1), bar in ((hi, True), (lo, False)):
        reg = img[y0 + 4:y1 - 4, x0 + 4:x1 - 4, :3].reshape(-1, 3)
        sat = reg[(reg.max(1).astype(int) - reg.min(1)) > 90]
        fill = Counter(map(tuple, sat.tolist())).most_common(1)[0][0]
        out[y0 + 4:y1 - 4, x0 + 4:x1 - 4, :3] = fill
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        out[cy - 1:cy + 1, cx - 4:cx + 4, :3] = WHITE
        if bar:
            out[cy - 4:cy + 4, cx - 1:cx + 1, :3] = WHITE
    return out


def affection(t):
    stem = 'minigame__graph__graph_love_frame'
    en, jp = base('en', stem), base('jp', stem)
    purple = (90, 16, 115)
    out = fill_rows(jp, (11, 168, 157, 183), [(11, 30)])     # the Japanese lettering reaches the border rows
    out = put(out, [t('affection')], (12, 170, 156, 182), DEJAVU, range(10, 7, -1), WHITE, purple)
    yield stem, snap(out, en, jp)
    stem = 'minigame__graph__graph_love_title__graph_love_title_cell00'
    jp = base('jp', stem)
    ys, xs = np.nonzero(jp[..., 3])
    x0, x1, y0, y1 = xs.min() + 3, xs.max() - 2, ys.min() + 2, ys.max() - 1
    out = fill_rows(jp, (x0, ys.min(), x1, ys.max() + 1), [(x0, x0 + 20)])
    out = put(out, [t('affection')], (x0, y0 - 1, x1, y1 + 1), DEJAVU, range(10, 7, -1), WHITE, purple)
    out[..., 3] = jp[..., 3]
    yield stem, snap(out, jp)


def menu(t):
    """Title menu: the ribbon is recovered from the shortest Japanese label, lettering in a chancery script."""
    keys = ('newgame', 'continue', 'menuoptions', 'album', 'special')
    stem = 'ui__Title__TopMenu__TopMenu_cell'
    jp = {c: base('jp', f'{stem}{c:02d}') for c in range(3, 18)}
    rows = []
    for state in range(3):
        im = base('en', f'{stem}{3 + state:02d}')                # lettering colours: the owner's New Game row
        cols = Counter(map(tuple, im[im[..., 3] > 0][:, :3].tolist()))
        light = max((c for c in cols if cols[c] > 60), key=sum)
        ring = Counter()
        for y, x in zip(*np.nonzero((im[..., :3] == light).all(-1) & (im[..., 3] > 0))):
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= yy < 24 and 0 <= xx < 128 and im[yy, xx, 3] and tuple(im[yy, xx, :3].tolist()) != light:
                    ring[tuple(im[yy, xx, :3].tolist())] += 1
        dark = min((c for c, n in ring.most_common(8) if n > 25), key=ui.lum)
        stack = np.stack([jp[3 + 3 * r + state] for r in range(5)])
        blank = np.zeros_like(stack[0])
        ref = jp[12 + state]                                     # アルバム: ribbon visible from x=75 on
        blank[:, 75:] = ref[:, 75:]
        blank[:, 12:75] = ref[:, 90:91]
        for y in range(24):                                      # left knob: what most labels agree on
            for x in range(12):
                blank[y, x] = Counter(map(tuple, stack[:, y, x].tolist())).most_common(1)[0][0]
        blank[:9] = 0
        for r, key in enumerate(keys):
            text = t(key)
            for size in range(27, 12, -1):
                f = ImageFont.truetype(SCRIPT, size)
                l, top, rr, b = f.getbbox(text, anchor='ls')
                if rr - l <= 108 and b - top <= 21:
                    break
            m, o = Image.new('L', (128, 24)), Image.new('L', (128, 24))
            x, y = 7 - l, min(20, 22 - b) if b > 3 else 19
            y = max(y, 1 - top)
            ImageDraw.Draw(m).text((x, y), text, 255, f, anchor='ls')
            for dx in (0, 1):                                     # thicken: the script face has one light weight
                m = Image.fromarray(np.maximum(np.array(m), np.roll(np.array(m), dx, 1)))
            m = np.array(m) > 110
            o = dilate(m, 1) & ~m
            out = blank.copy()
            out[o] = (*dark, 255)
            out[m] = (*light, 255)
            rows.append((f'{stem}{3 + 3 * r + state:02d}', snap(out, jp[3 + 3 * r + state])))
    yield from rows
    stem = 'ui__Title__TopMenu__TopMenu_cell01'
    en, jp1 = base('en', stem), base('jp', stem)
    black = jp1.copy()
    ys, xs = np.nonzero((jp1[..., :3] == 0).all(-1) & (jp1[..., 3] > 0))
    x0, x1, y0, y1 = 41, 170, 19, 49
    black[y0:y1, x0:x1] = (0, 0, 0, 255)
    out = put(black, [t('sign')], (x0 + 1, y0, x1 - 1, y1), DEJAVU, range(16, 8, -1), WHITE)
    yield stem, snap(out, jp1)


def tutorials(t, lang):
    k = {}
    btn = {(14, 12): 'qsave', (98, 12): 'menu', (182, 12): 'qload', (14, 168): 'history', (98, 168): 'fast', (182, 168): 'skip'}
    L = lambda key: ui.LABELS[key][lang]  # noqa: E731
    new = {}
    for n in ('tu01', 'tu02', 'tu03', 'tu04'):
        stem = f'bg__BG_MAIN__{n}__{n}_cell00'
        jp, en = base('jp', stem), base('en', stem)
        out = (en if n == 'tu02' else jp).copy()
        if n in ('tu01', 'tu04'):
            for (x, y), key in btn.items():
                px = jp[y + 1:y + 16, x + 6:x + 52].reshape(-1, 4)
                surface = Counter(map(tuple, px[px[:, :3].sum(1) < 220].tolist())).most_common(1)[0][0]
                out[y + 1:y + 16, x + 6:x + 52] = surface
                out[y - 1:y + 17, x + 12:x + 45] = surface           # between the corner scrolls the lettering is taller
                light = (255, 255, 246)
                out = put(out, [L(key)], (x + 1, y, x + 56, y + 17), DEJAVU, range(11, 7, -1), light, (106, 98, 57))
            r = (176, 45, 233, 59)
            shades = [Counter(map(tuple, jp[y, 180:228].tolist())).most_common(1)[0][0] for y in (43, 60)]
            for y in range(44, 60):                              # the tab is one red above, a darker one below
                out[y, r[0]:r[2]] = shades[y > 52]
                out[y, 172:176] = jp[y, [235, 234, 233, 232]]         # mirror the clean right scroll
            out = put(out, [L('action' if n == 'tu01' else 'topic')], (172, 44, 237, 60), DEJAVU, range(12, 8, -1), (255, 238, 222), (123, 41, 0))
        if n == 'tu02':
            out = fill_rows(out, (44, 8, 204, 24), [(42, 46), (202, 206)])
            c = [x for x, _ in Counter(map(tuple, en[10:21, 60:190, :3].reshape(-1, 3).tolist())).most_common(6)]
            out = put(out, [t('rates')], (46, 8, 202, 23), 'bahnschrift.ttf', range(15, 9, -1), max(c, key=sum), min(c, key=sum), 'Bold SemiCondensed')
            out = hilo(out, *stamps(en))
            c = en[170:182, 24:60, :3].reshape(-1, 3).tolist()
            out = fill_rows(out, (22, 170, 72, 182), [(72, 100)])
            out = put(out, [t('debtleft')], (23, 170, 80, 182), 'bahnschrift.ttf', range(11, 7, -1), tuple(max(c, key=sum)), tuple(min(c, key=sum)), 'SemiBold SemiCondensed', 'l')
            if t('yen') != 'yen':
                out = fill_rows(out, (209, 170, 229, 182), [(72, 100)])
                out = put(out, [t('yen')], (209, 170, 230, 182), 'bahnschrift.ttf', range(11, 6, -1), tuple(max(c, key=sum)), tuple(min(c, key=sum)), 'SemiBold SemiCondensed', 'l')
        if n == 'tu03':
            out = fill_rows(out, (12, 167, 156, 183), [(12, 40)])
            out = put(out, [t('affection')], (12, 167, 156, 180), DEJAVU, range(10, 7, -1), WHITE, (90, 16, 115))
            out = fill_rows(out, (190, 168, 236, 185), flat=True)
            out = put(out, [L('anext')], (184, 167, 242, 184), DEJAVU, range(11, 7, -1), (156, 139, 90), (74, 57, 16))
        new[n] = snap(out, jp, en)
        yield stem, new[n]
    bubbles = {'tu01': [((6, 18, 204, 51), 't1a'), ((107, 85, 251, 110), 't1b')],
               'tu02': [((29, 9, 249, 44), 't2a'), ((92, 66, 189, 92), 't2b'), ((29, 92, 82, 115), 't2c'),
                        ((131, 109, 248, 143), 't2d'), ((38, 151, 133, 163), 't2e')],
               'tu03': [((51, 72, 213, 94), 't3a'), ((80, 170, 252, 184), 't3b')],
               'tu04': [((7, 18, 207, 52), 't4a'), ((109, 85, 255, 110), 't4b')]}
    for n, boxes in bubbles.items():
        stem = f'bg__BG_MAIN__{n}b__{n}b_cell00'
        jb, jp = base('jp', stem), base('jp', f'bg__BG_MAIN__{n}__{n}_cell00')
        a, b = jp[..., :3].astype(float), jb[..., :3].astype(float)
        ks = np.linspace(.4, .9, 101)
        kk = ks[int(np.argmax([(np.abs(x * a - b).sum(2) < 24).mean() for x in ks]))]
        r, g, bl = (b[..., i] for i in range(3))
        over = ((r >= 170) & (bl >= 120) & (r - g >= 50)) | (b.min(2) >= 215) | ((bl >= 190) & (r <= 150) & (g <= 180))
        out = jb.copy()
        change = (new[n][..., :3] != jp[..., :3]).any(-1) & ~dilate(over & (np.abs(kk * a - b).sum(2) > 60), 1)
        out[change, :3] = np.clip(kk * new[n][..., :3].astype(float), 0, 255).astype(np.uint8)[change]
        for rect, key in boxes:
            x0, y0, x1, y1 = rect
            reg = jb[y0:y1, x0:x1, :3].reshape(-1, 3)
            pink = reg[(reg[:, 0].astype(int) - reg[:, 1] > 60)]
            out[y0:y1, x0:x1, :3] = Counter(map(tuple, pink.tolist())).most_common(1)[0][0]
            out = put(out, t(key).split('/'), (x0 + 1, y0, x1 - 1, y1), DEJAVU, range(10, 6, -1), WHITE, (139, 49, 98), lead=0)
        yield stem, snap(out, jb)


def stamps(en):
    """hi / lo stamp boxes on tu02 (same size as the graph's, different position)."""
    return (15, 54, 36, 73), (15, 133, 36, 152)


def title(t):
    for stem, rect, size in (('bg__BG_MAIN__Title__Title_cell00', (8, 58, 101, 69), 10), ('minigame__viewer__view_bg_title', (6, 56, 101, 68), 10)):
        en = base('en', stem)
        out = en.copy()
        x0, y0, x1, y1 = rect
        out[y0:y1 + 3, x0:x1, :3] = (0, 0, 0)
        out = put(out, [t('patchby')], rect, SEGOE, range(12, 6, -1), WHITE)
        yield stem, snap(out, en)


def others(t):
    for n in [f'ev80{i:02d}' for i in range(1, 13)] + ['sc01']:
        for cell in ((0, 1) if n == 'sc01' else (0,)):
            key = n if n != 'sc01' else ('ev8012', 'ev8002')[cell]
            stem = f'bg__BG_MAIN__{n}__{n}_cell{cell:02d}'
            lines = t(key).split('/')
            for size in range(13, 8, -1):
                if bgs.font('timesbd.ttf', size).getlength(lines[1]) <= 182:
                    break
            bf.CARD_FONT = ('timesbd.ttf', size)
            card = bf.title_card(base('jp', f'bg__BG_MAIN__{key}__{key}_cell00'), lines)[0]
            if n == 'sc01':                              # same card; only the label area comes from the clean one
                full = base('jp', stem)
                full[71:115, 14:242] = card[71:115, 14:242]
                card = snap(full, base('jp', stem))
            yield stem, card
    stem = 'bg__BG_MAIN__ev8020__ev8020_cell00'
    real = bf.draw_lines

    def lines_(b, _, box, fnt, size, *a, **k):
        want = t('disclaimer').split('/')
        while max(bgs.font(fnt, size, k.get('variation')).getlength(x) for x in want) > 232:
            size -= 1
        return real(b, want, (12, box[1], 244, box[3]), fnt, size, *a, **k)
    bf.draw_lines = lines_
    yield stem, bf.disclaimer(base('jp', stem))[0]
    bf.draw_lines = real
    hand = bc.hand_line
    bc.hand_line = lambda s, *a: hand(t('commentator') if s == 'Commentator' else s, *a)
    for n, cards in bc.CARDS.items():
        stem = f'bg__BG_MAIN__{n}__{n}_cell00'
        jp = base('jp', stem)
        out = jp.copy()
        for rect, name in cards:
            out = bc.letter(out, rect, name)
        yield stem, bc.snap(out, jp)
    bc.hand_line = hand
    stem = 'bg__BG_SUB__movie_back'
    jp, en = base('jp', stem), base('en', stem)
    out = fill_rows(en, (24, 163, 232, 182), [(24, 44), (212, 232)])
    yield stem, snap(put(out, [t('touchexit')], (24, 162, 232, 183), SEGOE, range(16, 10, -1), WHITE, (49, 24, 16)), jp, en)
    tpl = base('jp', 'minigame__chs__chs_next__chs_next_cell01')[3:22, 12:14]
    for c, key in ((0, 'touchhim'), (1, 'endcontact')):
        stem = f'minigame__chs__chs_next__chs_next_cell{c:02d}'
        jp = base('jp', stem)
        out = jp.copy()
        out[3:22, 10:247] = np.tile(tpl, (1, 120, 1))[:, :237]
        yield stem, snap(put(out, [t(key)], (10, 3, 247, 22), SEGOE, range(14, 9, -1), WHITE, (41, 32, 24)), jp)
    bk.WORDS = t('kuji').split('/')
    q = load_queue()
    i = next(n for n, a in enumerate(q) if a['filename'] == bk.NAME + '.png')
    yield bk.NAME, bk.build_kuji(q, i, bk.TEXT_Y - FONT5_UP)
    stem = 'minigame__viewer__view_bg_kuji'
    yield stem, bgs.build_kuji_tab(base('jp', stem), t('kujitab'))
    stem = 'minigame__viewer__view_bg_viewer'
    yield stem, bgs.build_viewer_watermark(base('jp', stem), t('gallery'))
    stem = 'minigame__viewer__view_count_base__view_count_base_cell00'
    en = base('en', stem)
    out = en.copy()
    out[3:13, 3:44, :3] = (82, 41, 24)
    g = pf.render(t('found'))
    for dy, dx, c in ((1, 1, (139, 131, 123)), (0, 1, (139, 131, 123)), (1, 0, (139, 131, 123)), (0, 0, WHITE)):
        ys, xs = np.nonzero(g)
        out[4 + dy + ys, 4 + dx + xs, :3] = c
    yield stem, out
    for n, key in ((5, 'may'), (6, 'june')):
        stem = f'minigame__calendar__calendar_{n}'
        en = base('en', stem)
        x0, y0, x1, y1 = 26, 11, 72, 29
        out = fill_rows(en, (x0, y0, x1, y1), [(x0 - 2, x0 + 1), (x1 - 1, x1 + 2)])
        yield stem, snap(put(out, [t(key)], (x0 - 4, y0, x1 + 4, y1), DEJAVU, range(17, 10, -1), WHITE, (57, 90, 139)), en)
    stem = 'common__game_icon_tl__game_icon_tl_cell00'
    en = base('en', stem)
    x0, y0, x1, y1 = 5, 3, 43, 13
    surface = Counter(map(tuple, en[y0:y1, x0:x1, :3].reshape(-1, 3).tolist())).most_common(1)[0][0]
    out = en.copy()
    out[y0:y1, x0:x1, :3] = surface
    c = en[en[..., 3] > 0][:, :3].tolist()
    yield stem, snap(put(out, [t('fasticon')], (3, 2, 45, 14), DEJAVU, range(9, 6, -1), WHITE, tuple(min(c, key=sum))), en)


def build(lang):
    def t(key):
        return TXT[key][lang]
    folder = OUT / lang / 'stems'
    folder.mkdir(parents=True, exist_ok=True)
    done = []
    for part in (others(t), graphs(t), affection(t), menu(t), tutorials(t, lang), title(t), captions(t)):
        for stem, im in part:
            en = base('en', stem)
            assert im.shape == en.shape, (stem, im.shape, en.shape)
            if '__sc01__' in stem:                        # the Japanese card has see-through specks inside the glyphs
                im[..., 3] = 255
            elif 'TopMenu' not in stem:
                im[..., 3] = en[..., 3]
            Image.fromarray(im).save(folder / f'{stem}.png')
            done.append((stem, Image.fromarray(im)))
    x = y = rh = 0
    W, pos = 1048, []
    for stem, im in done:
        im = im.crop(im.getbbox())
        if im.height > 192:
            im = im.crop((0, 0, 256, 192))
        if x + im.width > W:
            x, y, rh = 0, y + rh + 4, 0
        pos.append((x, y, im)); x += im.width + 4; rh = max(rh, im.height)
    sheet = Image.new('RGB', (W, y + rh), (70, 90, 110))
    for x, y, im in pos:
        sheet.paste(im, (x, y), im)
    sheet.save(OUT / f'preview_screens_{lang}.png')
    print(lang, len(done), 'screens', sheet.size)


if __name__ == '__main__':
    for lang in sys.argv[1:] or ui.LANGS:
        build(lang)
