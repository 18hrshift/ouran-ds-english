"""Repair beta save prompts and AUTO using existing palettes and original glyphs.

Apply only to a fresh unpacked October 27 beta scaffold. No font, palette,
NCER, executable, movie or script files are modified. All shared frame tiles
are preserved. The report records exact input/output hashes and byte counts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from nftr_tool import NFTR
from nitro_render import read_ncer, read_ncgr, read_nclr, render_cell, u32
from patch_ncer_text import patch_ncgr_bytes, region_bbox

EXPECTED = {
    'ui/game_menu/save.NCGR': '0ba53b3dc4cca5e42419c15fe07f8c3e8f0a55709fa86b4d6b77b4c578cbecc9',
    'common/game_icon_auto.NCGR': '89372f38e35342e5b0bfa744193d8ce15091862d2cef2b40a94e481603912d73',
    'fonts/LD937714LD937742.NFTR': 'e311e20c20f8adc71a7aa735691530c422e53a4797a6bfb712d8256e24b6c55b',
}
PROMPTS = {21: 'Save?', 22: 'Overwrite?', 24: 'Load?'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def original_text_mask(font, text):
    """Render the original NFTR bitmap at native resolution, without thinning."""
    mask = Image.new('L', (len(text) * 8 + font.cell_w, font.cell_h), 0)
    pen = 0
    for char in text:
        glyph = font.glyph_index(char)
        if glyph is None:
            raise ValueError(f'Missing original glyph: {char!r}')
        for y, row in enumerate(font.glyph_bitmap(glyph)):
            for x, value in enumerate(row):
                if value:
                    mask.putpixel((pen + x, y), 255)
        pen += font.metrics(glyph)[2] + 1
    bounds = mask.getbbox()
    if bounds is None:
        raise ValueError('Blank prompt')
    return mask.crop(bounds)


def pack(raw, tiles):
    offset = 0x18 + u32(raw, 0x2C)
    result = bytearray(raw)
    result[offset:offset + len(tiles)] = tiles
    assert len(result) == len(raw)
    return bytes(result)


def palette_image(image, palette):
    """Use the transparent palette entry's RGB when packing zero pixels."""
    result = image.convert('RGB')
    for y in range(image.height):
        for x in range(image.width):
            if image.getpixel((x, y))[3] == 0:
                result.putpixel((x, y), palette[0])
    return result


def patch(data_root, review_dir):
    data_root, review_dir = Path(data_root), Path(review_dir)
    # Check every precondition before writing any files.
    for name, digest in EXPECTED.items():
        if sha((data_root / name).read_bytes()) != digest:
            raise ValueError(f'Unexpected scaffold/font: {name}; use a fresh October 27 beta stage')
    review_dir.mkdir(parents=True, exist_ok=True)
    font = NFTR(data_root / 'fonts/LD937714LD937742.NFTR')
    outputs = {}
    records = []
    for name in ('ui/game_menu/save.NCGR', 'common/game_icon_auto.NCGR'):
        path = data_root / name
        raw = path.read_bytes()
        tiles = bytearray(read_ncgr(path))
        palette = read_nclr(path.with_suffix('.NCLR'))
        bank = read_ncer(path.with_suffix('.NCER'))
        if name.startswith('ui/'):
            frame = bank['cells'][20]
            for cell_index, text in PROMPTS.items():
                # These seven OAMs hold only the inset prompt plaque. The
                # larger shared confirmation frame is excluded explicitly.
                oams = [o for o in bank['cells'][cell_index] if o not in frame]
                bounds = region_bbox(oams)
                if len(oams) != 7 or bounds != (-56, -48, 56, 0):
                    raise ValueError(f'Unexpected prompt OAMs: {cell_index}')
                image = palette_image(render_cell(bytes(tiles), palette, oams, bank['mapping_type']), palette)
                image.save(review_dir / f'prompt-{cell_index}-before.png')
                before = image.copy()
                # Preserve every border pixel; only the plaque interior is cleared.
                ImageDraw.Draw(image).rectangle((9, 8, 102, 39), fill=palette[228])
                glyphs = original_text_mask(font, text)
                if glyphs.width + 2 > 94 or glyphs.height + 2 > 32:
                    raise ValueError(f'Prompt does not fit: {text}')
                glyphs = ImageOps.expand(glyphs, border=1, fill=0)
                position = ((112 - glyphs.width) // 2, (48 - glyphs.height) // 2)
                image.paste(palette[230], position, glyphs.filter(ImageFilter.MaxFilter(3)))
                image.paste(palette[235], position, glyphs)
                # Full tile roundtrip must preserve the plaque exactly.
                patch_ncgr_bytes(tiles, oams, image, bounds[0], bounds[1], palette, bank['mapping_type'])
                rendered = render_cell(bytes(tiles), palette, oams, bank['mapping_type'])
                after = palette_image(rendered, palette)
                if after.tobytes() != image.tobytes():
                    raise ValueError(f'Prompt roundtrip mismatch: {cell_index}')
                for y in range(48):
                    for x in range(112):
                        if not (9 <= x <= 102 and 8 <= y <= 39) and before.getpixel((x, y)) != after.getpixel((x, y)):
                            raise ValueError('Prompt border changed')
                rendered.save(review_dir / f'prompt-{cell_index}-after.png')
        else:
            oams = bank['cells'][0]
            before = render_cell(bytes(tiles), palette, oams, bank['mapping_type'])
            before.save(review_dir / 'auto-before.png')
            image = palette_image(before, palette)
            # The existing T stem is at x=27. Add its missing crossbar with
            # the same off-white already used by the other letters.
            for x in range(24, 32):
                image.putpixel((x, 4), before.getpixel((27, 4))[:3])
            patch_ncgr_bytes(tiles, oams, image, 72, -80, palette, bank['mapping_type'])
            after = render_cell(bytes(tiles), palette, oams, bank['mapping_type'])
            changed_pixels = [(x, y) for y in range(16) for x in range(48)
                              if before.getpixel((x, y)) != after.getpixel((x, y))]
            if not changed_pixels or any(y != 4 or not 24 <= x < 32 for x, y in changed_pixels):
                raise ValueError(f'AUTO repair changed unexpected pixels: {changed_pixels}')
            after.save(review_dir / 'auto-after.png')
        result = pack(raw, tiles)
        outputs[path] = result
        records.append({'path': name, 'input_sha256': sha(raw), 'output_sha256': sha(result),
                        'bytes_changed': sum(a != b for a, b in zip(raw, result))})
    for path, result in outputs.items():
        path.write_bytes(result)
    report = {'original_font_sha256': EXPECTED['fonts/LD937714LD937742.NFTR'],
              'prompts': PROMPTS, 'files': records, 'roundtrip_verified': True}
    (review_dir / 'report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', required=True)
    parser.add_argument('--review-dir', required=True)
    args = parser.parse_args()
    print(json.dumps(patch(args.data, args.review_dir), indent=2))
