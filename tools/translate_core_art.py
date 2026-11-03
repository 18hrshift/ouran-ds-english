#!/usr/bin/env python3
"""Create deterministic English first-pass PNGs for the flattened core art.

The source PNGs are never overwritten. Each output is saved beside its source
with ``eng.png`` appended to the stem, matching the project's art convention.
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "Art_Still_Needs_Translation_20260720/FLAT_EDITABLE_PNGS/01_CORE"
MANIFEST = CORE / "CORE_IMAGE_TRANSLATIONS.csv"
SANS = Path("/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf")
SERIF = Path("/usr/share/fonts/truetype/dejavu/DejaVuSerifCondensed-Bold.ttf")


def font(size: int, serif: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(SERIF if serif else SANS), size)


def fit(text: str, width: int, height: int, maximum: int, minimum: int = 5,
        serif: bool = False) -> ImageFont.FreeTypeFont:
    for size in range(maximum, minimum - 1, -1):
        candidate = font(size, serif)
        box = candidate.getbbox(text)
        if box[2] - box[0] <= width and box[3] - box[1] <= height:
            return candidate
    return font(minimum, serif)


def sample(image: Image.Image, xy: tuple[int, int]) -> tuple[int, int, int, int]:
    value = image.getpixel(xy)
    if isinstance(value, int):
        image = image.convert("RGBA")
        value = image.getpixel(xy)
    if len(value) == 3:
        return (*value, 255)
    return value


def dominant_fill(image: Image.Image, box: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """Find the dominant non-text color in a small label's interior."""
    counts: Counter[tuple[int, int, int, int]] = Counter()
    for pixel in image.crop(box).get_flattened_data():
        if len(pixel) == 3:
            pixel = (*pixel, 255)
        if pixel[3] == 0:
            continue
        brightness = sum(pixel[:3]) / 3
        if brightness > 225:  # exclude the usual white Japanese glyphs
            continue
        counts[pixel] += 1
    return counts.most_common(1)[0][0] if counts else (96, 67, 35, 255)


def text_box(image: Image.Image, box: tuple[int, int, int, int], text: str,
             *, fill_at: tuple[int, int] | None = None,
             fill: tuple[int, int, int, int] | None = None,
             color: tuple[int, int, int, int] = (255, 255, 255, 255),
             maximum: int = 14, minimum: int = 5, serif: bool = False,
             stroke: int = 0, stroke_fill=(40, 25, 30, 255)) -> None:
    draw = ImageDraw.Draw(image)
    x0, y0, x1, y1 = box
    if fill is not None:
        background = fill
    elif fill_at is not None:
        background = sample(image, fill_at)
    else:
        background = dominant_fill(image, box)
    draw.rectangle(box, fill=background)
    chosen = fit(text, x1 - x0 - 4, y1 - y0 - 2, maximum, minimum, serif)
    bounds = draw.textbbox((0, 0), text, font=chosen, stroke_width=stroke)
    tw, th = bounds[2] - bounds[0], bounds[3] - bounds[1]
    x = x0 + (x1 - x0 - tw) // 2 - bounds[0]
    y = y0 + (y1 - y0 - th) // 2 - bounds[1]
    draw.text((x, y), text, font=chosen, fill=color, stroke_width=stroke,
              stroke_fill=stroke_fill)


def multiline_box(image: Image.Image, box: tuple[int, int, int, int], lines: list[str],
                  **kwargs) -> None:
    x0, y0, x1, y1 = box
    fill_at = kwargs.pop("fill_at", None)
    background = kwargs.pop("fill", None) or sample(
        image, fill_at or ((x0 + x1) // 2, (y0 + y1) // 2)
    )
    ImageDraw.Draw(image).rectangle(box, fill=background)
    line_h = max(1, (y1 - y0) // len(lines))
    for index, line in enumerate(lines):
        text_box(image, (x0, y0 + index * line_h, x1,
                         y1 if index == len(lines) - 1 else y0 + (index + 1) * line_h),
                 line, fill=background, **kwargs)


def logo_plate(image: Image.Image, box: tuple[int, int, int, int], include_ds: bool) -> None:
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rounded_rectangle(box, radius=8, fill=(255, 238, 247, 245),
                           outline=(132, 15, 77, 255), width=2)
    image.alpha_composite(overlay)
    x0, y0, x1, y1 = box
    lines = ["OURAN HIGH SCHOOL", "HOST CLUB"]
    if include_ds:
        lines.append("DS")
    multiline_box(image, (x0 + 5, y0 + 5, x1 - 5, y1 - 5), lines,
                  fill=(255, 238, 247, 255), color=(139, 0, 70, 255),
                  maximum=22, minimum=8, serif=True)


def vertical_label(image: Image.Image, box: tuple[int, int, int, int], text: str,
                   background: tuple[int, int, int, int]) -> None:
    draw = ImageDraw.Draw(image)
    draw.rectangle(box, fill=background)
    x0, y0, x1, y1 = box
    temporary = Image.new("RGBA", (y1 - y0, x1 - x0), (0, 0, 0, 0))
    temp_draw = ImageDraw.Draw(temporary)
    chosen = fit(text, temporary.width - 4, temporary.height - 4, 10, 6, True)
    bounds = temp_draw.textbbox((0, 0), text, font=chosen)
    temp_draw.text(((temporary.width - (bounds[2] - bounds[0])) // 2,
                    (temporary.height - (bounds[3] - bounds[1])) // 2 - bounds[1]),
                   text, font=chosen, fill=(226, 211, 220, 255))
    rotated = temporary.rotate(90, expand=True)
    image.alpha_composite(rotated, (x0, y0))


def render(source: Path, english: str) -> Image.Image:
    name = source.name
    image = Image.open(source).convert("RGBA")

    if "__Title__" in name:
        logo_plate(image, (20, 26, 236, 158), True)
    elif re.search(r"__ev80(?:0[1-9]|1[0-2])__", name) or "__sc01__" in name:
        title = english.replace("Epilogue: ", "Epilogue\n")
        if title.startswith("Ep. ") and len(title) > 30:
            head, rest = title.split(": ", 1)
            lines = [head, rest]
        else:
            lines = title.split("\n")
        multiline_box(image, (31, 81, 225, 112), lines, fill=(247, 218, 233, 255),
                      color=(42, 28, 38, 255), maximum=13, minimum=7, serif=True)
    elif "__ev8020__" in name:
        multiline_box(image, (10, 78, 246, 118),
                      ["This is a work of fiction.",
                       "Any resemblance to actual persons or", "organizations is coincidental."],
                      fill_at=(128, 94), color=(255, 255, 255, 255), maximum=10,
                      minimum=6, stroke=1)
    elif "__zk01__" in name:
        text_box(image, (80, 87, 177, 104), "Host: Renge Houshakuji",
                 fill=(245, 245, 242, 255), color=(35, 35, 35, 255), maximum=8)
    elif "__zk02__" in name:
        text_box(image, (80, 87, 177, 104), "Commentary: Sayuri Himemiya",
                 fill=(245, 245, 242, 255), color=(35, 35, 35, 255), maximum=7)
    elif "__zk03__" in name:
        text_box(image, (0, 78, 101, 96), "Commentary: Sayuri",
                 fill=(245, 245, 242, 255), color=(35, 35, 35, 255), maximum=7)
        text_box(image, (155, 78, 255, 96), "Host: Renge",
                 fill=(245, 245, 242, 255), color=(35, 35, 35, 255), maximum=8)
    elif "movie_back" in name:
        text_box(image, (15, 165, 241, 188), "TOUCH TO EXIT", fill_at=(128, 176),
                 maximum=15, serif=True)
    elif "calendar_5" in name:
        text_box(image, (17, 5, 84, 29), "MAY", fill=(79, 145, 194, 255), maximum=19,
                 serif=True, stroke=1, stroke_fill=(80, 108, 142, 255))
    elif "calendar_6" in name:
        text_box(image, (17, 5, 84, 29), "JUNE", fill=(79, 145, 194, 255), maximum=17,
                 serif=True, stroke=1, stroke_fill=(80, 108, 142, 255))
    elif "chs_next" in name:
        text_box(image, (8, 8, 248, 23), english.upper(), fill_at=(128, 15),
                 maximum=10, minimum=6, stroke=1)
    elif name.endswith("graph_back.png"):
        text_box(image, (27, 5, 221, 23), "HOST CLUB REQUEST RANKINGS",
                 fill_at=(128, 14), maximum=11, minimum=7, stroke=1)
        text_box(image, (15, 49, 32, 69), "HI", fill_at=(23, 59), maximum=10, stroke=1)
        text_box(image, (15, 130, 32, 149), "LO", fill_at=(23, 140), maximum=9, stroke=1)
        text_box(image, (14, 168, 238, 184), "DEBT REMAINING: ¥",
                 fill=(107, 66, 155, 255), maximum=10, minimum=7)
    elif name.endswith("graph_back2.png"):
        text_box(image, (27, 5, 221, 23), "HOST CLUB REQUEST RANKINGS",
                 fill_at=(128, 14), maximum=11, minimum=7, stroke=1)
        text_box(image, (15, 49, 32, 69), "HI", fill_at=(23, 59), maximum=10, stroke=1)
        text_box(image, (15, 130, 32, 149), "LO", fill_at=(23, 140), maximum=9, stroke=1)
        text_box(image, (28, 168, 228, 184), "CONGRATULATIONS! DEBT PAID OFF!",
                 fill_at=(128, 176), maximum=9, minimum=6, stroke=1)
    elif name.endswith("graph_love_frame.png"):
        entries = [
            ((0, 0, 84, 34), "TAMAKI"), ((86, 0, 170, 34), "KAORU"),
            ((171, 0, 255, 34), "HIKARU"), ((0, 80, 84, 115), "KYOYA"),
            ((86, 80, 170, 115), "MITSUKUNI"), ((171, 80, 255, 115), "TAKASHI"),
        ]
        for box, label in entries:
            text_box(image, box, label, fill=(66, 49, 82, 255),
                     maximum=11, minimum=7, stroke=1)
        text_box(image, (9, 168, 160, 184), "AFFECTION CHECK", fill_at=(80, 176),
                 maximum=10, minimum=7)
    elif "graph_love_title" in name:
        text_box(image, (12, 2, 148, 14), "AFFECTION CHECK", fill_at=(80, 8),
                 maximum=9, minimum=6)
    elif "graph_sys_button" in name:
        text_box(image, (10, 6, 70, 25), "A: NEXT",
                 maximum=9, minimum=6, stroke=1)
    elif "minigame__mv_bg" in name:
        if "__01__" in name:
            logo_plate(image, (8, 75, 244, 154), True)
            caption = "OPENING"
        elif "__ed71__" in name:
            logo_plate(image, (8, 72, 244, 153), True)
            caption = "NORMAL ENDING"
        else:
            caption = english.upper()
        text_box(image, (43, 160, 216, 182), caption, fill_at=(128, 171),
                 color=(255, 255, 255, 255), maximum=13, minimum=6, serif=True,
                 stroke=1, stroke_fill=(112, 74, 40, 255))
    elif name.endswith("view_bg_kuji.png"):
        text_box(image, (0, 1, 175, 29), "FORTUNE IMAGE GALLERY", fill=(31, 117, 78, 255),
                 maximum=15, minimum=8, serif=True, stroke=1)
    elif name.endswith("view_bg_title.png"):
        logo_plate(image, (22, 18, 234, 120), False)
    elif name.endswith("view_bg_viewer.png"):
        vertical_label(image, (208, 35, 255, 188), "GALLERY", sample(image, (200, 82)))
    elif "view_kuji_status" in name:
        labels = ["GREAT", "GOOD", "SMALL", "FUTURE", "BAD"]
        centers = [36, 78, 119, 161, 202]
        for center, label in zip(centers, labels):
            text_box(image, (center - 13, 7, center + 13, 25), label,
                     maximum=6, minimum=4, stroke=1)
    elif "view_nameplate" in name:
        text_box(image, (10, 5, 118, 25), english.upper(),
                 maximum=10, minimum=5, serif=True, stroke=1)
    elif "view_sys_button" in name:
        text_box(image, (10, 6, 70, 25), english.upper(),
                 maximum=9, minimum=6, stroke=1)
    else:
        raise ValueError(f"No renderer rule for {name}")

    return image


def main() -> int:
    rows = list(csv.DictReader(MANIFEST.open(encoding="utf-8")))
    made = 0
    for row in rows:
        source = CORE / row["filename"]
        output = source.with_name(f"{source.stem}eng.png")
        translated = render(source, row["english"])
        translated.save(output)
        made += 1
    print(f"Created {made} English PNGs in {CORE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
