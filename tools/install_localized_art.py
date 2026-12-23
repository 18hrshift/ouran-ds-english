#!/usr/bin/env python3
"""Install art/localized/<lang> into an unpacked data tree and verify every cell.

UI plates: <lang>/<family>/<asset>/cellNN.png     -> data/ui/<family>/<asset>
Other art: <lang>/stems/<stem>.png                -> the asset the stem names
Each image is compared with a fresh render afterwards (colours mapped to the palette).
"""
import argparse
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from install_art_fixes import expected_cell, expected_screen, render
from install_redo_art import find_asset, install_cell, install_screen, parse_stem

ROOT = Path(__file__).resolve().parents[1]


def sources(folder):
    for p in sorted(folder.rglob('*.png')):
        rel = p.relative_to(folder)
        if rel.parts[0] == 'stems':
            yield p, parse_stem(p.stem)
        else:
            yield p, ('__'.join(('ui', *rel.parts[:-2])), rel.parts[-2], re.fullmatch(r'cell(\d+)', p.stem)[1])


def install(data, folder):
    data, done, bad, checks = Path(data), 0, [], []
    for p, (family, asset, cell) in sources(Path(folder)):
        kinds = ('NCGR', 'NCLR', 'NSCR') if cell is None else ('NCGR', 'NCLR', 'NCER')
        paths = {k: find_asset(data, family, asset, k) for k in kinds}
        image = np.array(Image.open(p).convert('RGBA'))
        before = render(paths, cell)
        if image.shape != before.shape:
            h, w = before.shape[:2]                 # editing canvases carry transparent margins
            y, x = (image.shape[0] - h) // 2, (image.shape[1] - w) // 2
            if y < 0 or x < 0 or image[..., 3].sum() != image[y:y + h, x:x + w, 3].sum():
                bad.append(f'{p.name} {family}/{asset}: size {image.shape[1]}x{image.shape[0]}, asset {w}x{h}')
                continue
            image = image[y:y + h, x:x + w]
        if cell is None:
            image[..., 3] = 255
            want, slack = expected_screen(paths, image), 0
            install_screen(paths['NCGR'], paths['NCLR'], paths['NSCR'], image)
        else:
            if p.parent.name != 'stems':         # drawn screens bring their own shape (menu lettering)
                image[..., 3] = before[..., 3]
            try:
                want, slack = expected_cell(paths, int(cell), image), 0
            except ValueError:                       # cell drawn from several palettes: compare loosely
                want, slack = image, 120
            install_cell(paths['NCGR'], paths['NCLR'], paths['NCER'], int(cell), image)
        checks.append((p, paths, cell, want, slack))
        done += 1
    for p, paths, cell, want, slack in checks:             # after everything, so shared tiles show up
        got = render(paths, cell)
        on = got[..., 3] > 0
        n = int((np.abs(got[on][:, :3].astype(int) - want[on][:, :3].astype(int)).sum(1) > slack).sum())
        if n:
            bad.append(f'{p.parent.name}/{p.name}: {n} pixels differ after install')
    return done, bad


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--data', required=True)
    ap.add_argument('--lang', required=True)
    a = ap.parse_args()
    n, problems = install(a.data, ROOT / 'art/localized' / a.lang)
    print(n, 'images installed')
    print('\n'.join(problems))
    sys.exit(bool(problems))
