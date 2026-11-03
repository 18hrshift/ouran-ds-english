"""Change only the top-screen FORCE badge lettering to FAST."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import numpy as np

import install_redo_art as art
from make_art_review import render


def main():
    root = art.ROOT
    out = art.REDO / "fast_indicator"
    out.mkdir(exist_ok=True)
    source = render(root / "build/ouran-candidate-20261005g/data", "common__game_icon_tl__game_icon_tl_cell00")
    image = Image.fromarray(source)
    image.save(out / "before.png")
    # The label sits in a flat brown inset; its orange frame remains intact.
    bg = (197, 98, 0, 255)
    fg = (255, 246, 246, 255)
    draw = ImageDraw.Draw(image)
    draw.rectangle((4, 3, 43, 12), fill=bg)
    scale = 4
    font = ImageFont.truetype(str(root / "art_work/fonts/DejaVuSansCondensed-Bold.ttf"), 11 * scale)
    box = font.getbbox("FAST")
    mask = Image.new("L", (48 * scale, 16 * scale))
    md = ImageDraw.Draw(mask)
    md.text(((48*scale-(box[2]-box[0]))//2-box[0], 4*scale-box[1]), "FAST", font=font, fill=255)
    mask = mask.resize((48,16), Image.Resampling.LANCZOS)
    image.paste(fg, (0,0), mask)
    # All output pixels use this badge's existing 16-color palette.
    data = root / "build/ouran-candidate-20261005g/data"
    palette = art.nitro_render.read_nclr(art.find_asset(data, "common", "game_icon_tl", "NCLR"))[1:16]
    pixels = np.array(image)
    for y in range(3,13):
        for x in range(4,44):
            pixels[y,x,:3] = min(palette, key=lambda c: sum((int(a)-int(b))**2 for a,b in zip(pixels[y,x,:3],c)))
    # Explicitly retain all pixels outside the lettering rectangle.
    pixels[:3] = source[:3]
    pixels[13:] = source[13:]
    pixels[:,:4] = source[:,:4]
    pixels[:,44:] = source[:,44:]
    result = Image.fromarray(pixels)
    result.save(out / "common__game_icon_tl__game_icon_tl_cell00eng_fast.png")
    preview = Image.new("RGBA", (96,16))
    preview.paste(Image.fromarray(source),(0,0))
    preview.paste(result,(48,0))
    preview.resize((960,160),Image.Resampling.NEAREST).save(out / "before_after_10x.png")
    print(out)


if __name__ == "__main__":
    main()
