"""Import the user's title and AUTO PNGs without resizing or redrawing."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
from PIL import Image

from install_redo_art import find_asset, install_cell, nearest, render_installed_cell
from nitro_render import read_ncer, read_nclr


ASSETS = (
    ('AUTO_edit_this_48x16.png', 'common', 'game_icon_auto', (48, 16)),
    ('bg__BG_MAIN__Title__Title_cell00eng_clean.png', 'bg__BG_MAIN', 'Title', (256, 192)),
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def install(data_root, source_dir, review_dir):
    data_root, source_dir, review_dir = map(Path, (data_root, source_dir, review_dir))
    prepared = []
    # Validate every source before changing staged game files.
    for filename, family, asset, size in ASSETS:
        source = source_dir / filename
        image = Image.open(source).convert('RGBA')
        if image.size != size:
            raise ValueError(f'{filename}: expected {size}, got {image.size}')
        if any(alpha not in (0, 255) for alpha in image.getchannel('A').get_flattened_data()):
            raise ValueError(f'{filename}: partial transparency is unsupported')
        paths = {kind: find_asset(data_root, family, asset, kind) for kind in ('NCGR', 'NCLR', 'NCER')}
        bank = read_ncer(paths['NCER'])
        if len(bank['cells']) != 1:
            raise ValueError(f'{asset}: expected one cell')
        palette = read_nclr(paths['NCLR'])
        oams = bank['cells'][0]
        if len({(o['bpp'], o['palette_bank']) for o in oams}) != 1:
            raise ValueError(f'{asset}: mixed palette banks')
        bpp, palette_bank = oams[0]['bpp'], oams[0]['palette_bank']
        lo, hi = (1, 256) if bpp == 8 else (palette_bank * 16 + 1, palette_bank * 16 + 16)
        mapping = {rgb: palette[nearest(rgb, palette, lo, hi)]
                   for rgb in {p[:3] for p in image.get_flattened_data() if p[3]}}
        expected = image.copy()
        changed_colors = 0
        for y in range(image.height):
            for x in range(image.width):
                pixel = image.getpixel((x, y))
                replacement = (*mapping[pixel[:3]], 255) if pixel[3] else (0, 0, 0, 0)
                changed_colors += int(pixel[3] != 0 and pixel[:3] != replacement[:3])
                expected.putpixel((x, y), replacement)
        prepared.append((source, paths, image, expected, changed_colors, sha(source)))

    review_dir.mkdir(parents=True, exist_ok=False)
    sources = review_dir / 'sources'
    sources.mkdir()
    records, inputs = [], []
    for source, paths, image, expected, changed_colors, source_hash in prepared:
        # Keep an immutable copy of the exact user submission for this build.
        shutil.copy2(source, sources / source.name)
        if sha(sources / source.name) != source_hash:
            raise ValueError(f'Artwork changed during staging: {source}')
        before = sha(paths['NCGR'])
        guards = {kind: sha(paths[kind]) for kind in ('NCER', 'NCLR')}
        rendered_before = render_installed_cell(paths['NCGR'], paths['NCLR'], paths['NCER'], 0)
        Image.fromarray(rendered_before).save(review_dir / f'{source.stem}-before.png')
        install_cell(paths['NCGR'], paths['NCLR'], paths['NCER'], 0, np.array(image))
        rendered = render_installed_cell(paths['NCGR'], paths['NCLR'], paths['NCER'], 0)
        if not np.array_equal(rendered, np.array(expected)):
            raise ValueError(f'Packed artwork does not match palette-converted source: {source.name}')
        if any(sha(paths[kind]) != digest for kind, digest in guards.items()):
            raise ValueError('Palette or sprite layout changed')
        if sha(source) != source_hash:
            raise ValueError(f'Artwork changed during import: {source}')
        Image.fromarray(rendered).save(review_dir / f'{source.stem}-installed.png')
        records.append({'path': paths['NCGR'].relative_to(data_root).as_posix(),
                        'input_sha256': before, 'output_sha256': sha(paths['NCGR'])})
        inputs.append({'filename': source.name, 'sha256': source_hash,
                       'size': list(image.size), 'palette_converted_pixels': changed_colors,
                       'source_path': str(source)})
    report = {'files': records, 'sources': inputs, 'roundtrip_verified': True,
              'method': 'Existing sprite palettes; native size; no generation or redrawing.'}
    (review_dir / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report
