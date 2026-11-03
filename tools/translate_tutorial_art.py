#!/usr/bin/env python3
"""Translate BG_MAIN tutorial NCER art cells and patch the matching NCGRs."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import apply_ui_eng_art  # noqa: E402
import nitro_render  # noqa: E402


ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = ROOT / "Game Files/data/bg/BG_MAIN"
PREVIEW_ROOT = ROOT / "art_work/tutorial_translated/bg/BG_MAIN"
PATCH_ROOT = ROOT / "art_work/patched_assets/bg/BG_MAIN"
BUILD_ROOTS = [
    ROOT / "build/ouran-sergio-wrapped/data/bg/BG_MAIN",
    ROOT / "build/ouran-sergio-wrapped-stockfont-english-ui/data/bg/BG_MAIN",
]
FONT_REG = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FONT_NARROW_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf"


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)


def text_size(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont) -> tuple[int, int]:
    box = draw.multiline_textbbox((0, 0), text, font=fnt, spacing=1)
    return box[2] - box[0], box[3] - box[1]


def fit_font(draw: ImageDraw.ImageDraw, text: str, box: tuple[int, int, int, int], start: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    x0, y0, x1, y1 = box
    max_w = x1 - x0
    max_h = y1 - y0
    path = FONT_NARROW_BOLD if bold else FONT_REG
    for size in range(start, 5, -1):
        fnt = font(path, size)
        w, h = text_size(draw, text, fnt)
        if w <= max_w and h <= max_h:
            return fnt
    return font(path, 6)


def draw_center(
    img: Image.Image,
    box: tuple[int, int, int, int],
    text: str,
    fill: tuple[int, int, int] = (255, 255, 255),
    shadow: tuple[int, int, int] | None = (96, 43, 92),
    size: int = 12,
    bold: bool = True,
) -> None:
    draw = ImageDraw.Draw(img)
    fnt = fit_font(draw, text, box, size, bold)
    x0, y0, x1, y1 = box
    w, h = text_size(draw, text, fnt)
    x = x0 + (x1 - x0 - w) // 2
    y = y0 + (y1 - y0 - h) // 2 - 1
    if shadow:
        draw.multiline_text((x + 1, y + 1), text, font=fnt, fill=shadow, spacing=1, align="center")
    draw.multiline_text((x, y), text, font=fnt, fill=fill, spacing=1, align="center")


def draw_left(
    img: Image.Image,
    pos: tuple[int, int],
    text: str,
    fill: tuple[int, int, int] = (255, 255, 255),
    shadow: tuple[int, int, int] | None = (96, 43, 92),
    size: int = 10,
    bold: bool = True,
) -> None:
    draw = ImageDraw.Draw(img)
    fnt = font(FONT_NARROW_BOLD if bold else FONT_REG, size)
    x, y = pos
    if shadow:
        draw.multiline_text((x + 1, y + 1), text, font=fnt, fill=shadow, spacing=1)
    draw.multiline_text((x, y), text, font=fnt, fill=fill, spacing=1)


def rect(img: Image.Image, box: tuple[int, int, int, int], color: tuple[int, int, int, int]) -> None:
    ImageDraw.Draw(img).rectangle(box, fill=color)


def patch_common_buttons(img: Image.Image, dimmed: bool = False) -> None:
    white = (224, 224, 216) if dimmed else (255, 255, 244)
    shadow = (80, 64, 58) if dimmed else (92, 75, 62)
    fill = (77, 63, 36, 255) if not dimmed else (57, 51, 42, 255)
    for box, label in [((8, 164, 88, 185), "History"), ((99, 164, 178, 185), "Fast"), ((191, 164, 252, 185), "Skip")]:
        rect(img, (box[0] + 4, box[1] + 1, box[2] - 3, box[3] - 2), fill)
        draw_center(img, box, label, fill=white, shadow=shadow, size=15)


def patch_topic_action_base(img: Image.Image, label: str) -> None:
    rect(img, (157, 21, 251, 55), (200, 80, 36, 255))
    draw_center(img, (160, 25, 248, 52), label, fill=(255, 242, 222), shadow=(100, 39, 22), size=14)
    patch_common_buttons(img, False)


def patch_topic_action_help(img: Image.Image, label: str, body: str) -> None:
    patch_topic_action_base(img, label)
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rectangle((0, 0, img.width, img.height), fill=(0, 0, 0, 110))
    img.alpha_composite(overlay)
    # Restore the original speech boxes from the source by overpainting only text interiors.
    rect(img, (7, 14, 205, 82), (214, 111, 158, 255))
    rect(img, (95, 88, 255, 135), (214, 111, 158, 255))
    draw_left(img, (20, 34), body, size=10)
    draw_center(img, (151, 96, 253, 127), "Shows selected\nicon details.", size=9)
    patch_common_buttons(img, True)


def patch_graph_base(img: Image.Image) -> None:
    rect(img, (61, 6, 195, 25), (225, 198, 190, 255))
    draw_center(img, (66, 6, 190, 24), "Host Request Chart", fill=(178, 65, 72), shadow=(255, 239, 226), size=13)
    rect(img, (10, 41, 31, 71), (254, 236, 217, 255))
    draw_center(img, (8, 39, 34, 74), "High", fill=(209, 72, 62), shadow=(255, 250, 225), size=13)
    rect(img, (10, 135, 31, 166), (254, 236, 217, 255))
    draw_center(img, (8, 133, 34, 168), "Low", fill=(62, 82, 207), shadow=(255, 250, 225), size=13)
    rect(img, (30, 168, 116, 184), (232, 215, 196, 255))
    draw_center(img, (34, 168, 109, 184), "Debt Left", fill=(125, 64, 110), shadow=(255, 239, 226), size=12)
    rect(img, (219, 168, 255, 184), (232, 215, 196, 255))
    draw_center(img, (222, 168, 253, 184), "yen", fill=(125, 64, 110), shadow=(255, 239, 226), size=12)


def patch_graph_help(img: Image.Image) -> None:
    patch_graph_base(img)
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(overlay).rectangle((0, 0, img.width, img.height), fill=(0, 0, 0, 105))
    img.alpha_composite(overlay)
    for box in [(58, 4, 255, 63), (88, 70, 212, 122), (130, 112, 255, 162), (0, 96, 72, 144), (22, 151, 132, 186)]:
        rect(img, box, (214, 111, 158, 255))
    draw_left(img, (68, 13), "Graph of host request rates.\nEach point shows a month;\nthe rightmost point is latest.", size=8)
    draw_center(img, (101, 80, 200, 114), "Highest rates\nare listed first.", size=8)
    draw_center(img, (142, 121, 252, 152), "Press L/R to view\npast chart changes.", size=8)
    draw_center(img, (10, 105, 61, 134), "Request\nrate", size=8)
    draw_center(img, (29, 158, 122, 181), "Debt left", size=10)


def patch_affection_base(img: Image.Image) -> None:
    rect(img, (30, 151, 178, 184), (236, 215, 231, 255))
    draw_center(img, (34, 154, 174, 181), "Affection", fill=(164, 70, 155), shadow=(255, 242, 255), size=15)
    rect(img, (185, 150, 253, 190), (81, 53, 33, 255))
    draw_center(img, (188, 154, 250, 176), "A Next", fill=(246, 226, 126), shadow=(55, 37, 24), size=13)


def patch_affection_help(img: Image.Image) -> None:
    patch_affection_base(img)
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(overlay).rectangle((0, 0, img.width, img.height), fill=(0, 0, 0, 105))
    img.alpha_composite(overlay)
    rect(img, (43, 58, 216, 112), (214, 111, 158, 255))
    rect(img, (76, 153, 253, 189), (214, 111, 158, 255))
    draw_center(img, (50, 66, 209, 104), "Expression and background\nchange with affection.", size=9)
    draw_center(img, (80, 160, 250, 183), "Meter showing current affection.", size=9)


PATCHERS = {
    "tu01": lambda img: patch_topic_action_base(img, "Action Select"),
    "tu01b": lambda img: patch_topic_action_help(
        img,
        "Action Select",
        "These are action icons.\nChoose one with the stylus\nto pick what to do.",
    ),
    "tu02": patch_graph_base,
    "tu02b": patch_graph_help,
    "tu03": patch_affection_base,
    "tu03b": patch_affection_help,
    "tu04": lambda img: patch_topic_action_base(img, "Topic Select"),
    "tu04b": lambda img: patch_topic_action_help(
        img,
        "Topic Select",
        "These are topic icons.\nChoose one with the stylus\nto pick what to talk about.",
    ),
}


def patch_asset(name: str) -> None:
    preview_src = ROOT / f"art_work/composed_ncer/bg/BG_MAIN/NCER/{name}/{name}_cell00.png"
    ncgr = SRC_ROOT / "NCGR" / f"{name}.NCGR"
    nclr = SRC_ROOT / "NCLR" / f"{name}.NCLR"
    ncer = SRC_ROOT / "NCER" / f"{name}.NCER"
    img = Image.open(preview_src).convert("RGBA")
    PATCHERS[name](img)

    out_png = PREVIEW_ROOT / f"{name}_cell00eng.png"
    zoom_png = PREVIEW_ROOT / f"{name}_cell00eng_3x.png"
    out_png.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_png)
    img.resize((img.width * 3, img.height * 3), Image.Resampling.NEAREST).save(zoom_png)

    ncgr_data = bytearray(ncgr.read_bytes())
    bank = nitro_render.read_ncer(ncer)
    issues = apply_ui_eng_art.apply_cell(ncgr_data, nclr, bank, 0, out_png, name)
    errors = [issue for issue in issues if issue.severity == "error"]
    if errors:
        for issue in errors:
            print(f"error: {issue.asset} {issue.cell} {issue.message}", file=sys.stderr)
        raise SystemExit(1)
    out_ncgr = PATCH_ROOT / "NCGR" / f"{name}.NCGR"
    out_ncgr.parent.mkdir(parents=True, exist_ok=True)
    out_ncgr.write_bytes(ncgr_data)
    shutil.copy2(out_ncgr, ncgr)
    for build_root in BUILD_ROOTS:
        if build_root.exists():
            shutil.copy2(out_ncgr, build_root / "NCGR" / f"{name}.NCGR")
    print(f"patched {name}: {out_ncgr}")


def main() -> int:
    for name in PATCHERS:
        patch_asset(name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
