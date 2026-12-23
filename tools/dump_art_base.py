#!/usr/bin/env python3
"""Render every cell of the text-bearing assets from two unpacked trees (English build, Japanese original)
to build/art_base/{en,jp}/<family>__<asset>_cellNN.png, for drawing other languages."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent))
import nitro_render
from install_art_fixes import render
from install_redo_art import find_asset, selections, parse_stem
UI = {'ui__Title': ['TopMenu', 'TouchStartButton', 'sp_nameplate'],
      'ui__game_menu': ['GameSetting', 'OptionTitle', 'palette', 'pop_up_qload', 'save', 'ui_nomal'],
      'ui__host_button': ['ui_host_mode', 'ui_host_mode_action', 'ui_host_mode_talk'], 'ui': ['log'], 'ui__real_link': ['rlUi'], 'minigame__viewer': ['view_ui', 'view_count']}
def main(tree, out):
    tree, out = Path(tree), Path(out)
    stems = {}
    for s in selections():
        fam, asset, cell = parse_stem(s['stem'])
        stems.setdefault((fam, asset), set()).add(cell)
    for fam, names in UI.items():
        for a in names:
            stems.setdefault((fam, a), set()).add('all')
    for (fam, asset), cells in sorted(stems.items(), key=str):
        try:
            if None in cells:
                p = {k: find_asset(tree, fam, asset, k) for k in ('NCGR', 'NCLR', 'NSCR')}
                Image.fromarray(render(p, None)).save(out / f'{fam}__{asset}.png'); continue
            p = {k: find_asset(tree, fam, asset, k) for k in ('NCGR', 'NCLR', 'NCER')}
            n = len(nitro_render.read_ncer(p['NCER'])['cells'])
            for c in range(n):
                try:
                    Image.fromarray(render(p, c)).save(out / f'{fam}__{asset}__{asset}_cell{c:02d}.png')
                except Exception as e:
                    print('skip', fam, asset, c, e)
        except FileNotFoundError as e:
            print('missing', e)
main(*sys.argv[1:3])
