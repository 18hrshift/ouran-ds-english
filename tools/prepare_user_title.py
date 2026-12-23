"""Prepare the user's selected PNG for the two Nintendo DS title assets."""
from collections import Counter
from pathlib import Path
import shutil

import numpy as np
from PIL import Image

import install_redo_art as art
import nitro_render


def main():
    root = art.ROOT
    out = art.REDO / "user_title_20261021"
    out.mkdir(exist_ok=True)
    source = root / "art/reviews/20261005g/01_title_and_logos/BG_MAIN__Title__Title_cell00__english1.png"
    shutil.copy2(source, out / "user_original.png")
    data = root / "build/ouran-candidate-20261005g/data"
    palette = nitro_render.read_nclr(art.find_asset(data, "bg__BG_MAIN", "Title", "NCLR"))
    original = np.array(Image.open(source).convert("RGB"))

    def mapped(image, colors):
        mapping = {tuple(c): min(colors, key=lambda p: sum((int(a)-int(b))**2 for a,b in zip(c,p)))
                   for c in np.unique(image.reshape(-1, 3), axis=0)}
        return np.array([mapping[tuple(c)] for c in image.reshape(-1,3)], dtype=np.uint8).reshape(image.shape)

    title = mapped(original, palette[1:])
    Image.fromarray(title).convert("RGBA").save(out / "bg__BG_MAIN__Title__Title_cell00eng_user.png")
    gallery = np.array(Image.open(root / "art/reviews/20261005g/01_title_and_logos/viewer__view_bg_title__english.png").convert("RGB"))
    used = {tuple(c) for c in title.reshape(-1,3)}
    reserved = set()
    for color in used:
        reserved.add(palette.index(color))
    available = [index for index in range(256) if index not in reserved]
    bottom_colors = Counter(tuple(int(v) for v in c) for c in gallery[192:].reshape(-1,3))
    missing = [c for c,_ in bottom_colors.most_common() if c not in palette]
    for index,color in zip(available, missing):
        palette[index] = color
    gallery[192:] = mapped(gallery[192:], palette)
    gallery[:192] = title
    Image.fromarray(gallery).convert("RGBA").save(out / "minigame__viewer__view_bg_titleeng_user.png")
    target = art.find_asset(data, "minigame__viewer", "view_bg_title", "NCLR")
    raw = bytearray(target.read_bytes())
    for index, color in enumerate(palette):
        components = [round(int(value) * 31 / 255) for value in color]
        packed = components[0] | (components[1] << 5) | (components[2] << 10)
        raw[0x28+index*2:0x2a+index*2] = packed.to_bytes(2,"little")
    (out / "view_bg_title.NCLR").write_bytes(raw)
    print("Prepared user's title and gallery. Gallery top matches title exactly.")


if __name__ == "__main__":
    main()
