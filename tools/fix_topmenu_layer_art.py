#!/usr/bin/env python3
"""Build a layer-safe English TopMenu NCGR from the completed PNG artwork.

TopMenu cell 02 is the always-visible menu layer. Cells 03-17 are three
animated overlays for each of its five rows. The Japanese art uses identical
pixel masks for a row and its overlays, but the hand-edited English overlays
were drawn independently. When the game stacks them, the mismatched edges of
the base layer remain visible. This tool uses the completed English base menu
as the geometry for every state and transfers the original state colors.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

import apply_ui_eng_art
import nitro_render


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DONE = ROOT / "release/community_source_20260702_v3/art_work/ui_translated/ui/Title/TopMenu_Done"
DEFAULT_DATA = ROOT / "Game Files/data/ui/Title"
DEFAULT_PREVIEWS = ROOT / "art_work/ui_translated/ui/Title/TopMenu_LayerFixed"
DEFAULT_NCGR = ROOT / "art_work/patched_assets/ui/Title/TopMenu.NCGR"
STATE_GROUPS = ((3, 0), (6, 24), (9, 48), (12, 72), (15, 96))


def nearest_color(pixel: tuple[int, int, int, int], colors: list[tuple[int, int, int, int]]) -> tuple[int, int, int, int]:
    r, g, b, _a = pixel
    return min(colors, key=lambda c: (r - c[0]) ** 2 + (g - c[1]) ** 2 + (b - c[2]) ** 2)


def transfer_state_colors(
    english_row: Image.Image,
    japanese_base_row: Image.Image,
    japanese_state: Image.Image,
) -> Image.Image:
    votes: dict[tuple[int, int, int, int], Counter] = defaultdict(Counter)
    for base_pixel, state_pixel in zip(
        japanese_base_row.get_flattened_data(),
        japanese_state.get_flattened_data(),
    ):
        if base_pixel[3]:
            votes[base_pixel][state_pixel] += 1

    source_colors = sorted(votes)
    color_map = {color: counts.most_common(1)[0][0] for color, counts in votes.items()}
    output = Image.new("RGBA", english_row.size, (0, 0, 0, 0))
    src = english_row.load()
    dst = output.load()
    for y in range(english_row.height):
        for x in range(english_row.width):
            pixel = src[x, y]
            if not pixel[3]:
                continue
            mapped = color_map[nearest_color(pixel, source_colors)]
            dst[x, y] = (mapped[0], mapped[1], mapped[2], pixel[3])
    return output


def make_previews(done_dir: Path, preview_dir: Path) -> list[Path]:
    preview_dir.mkdir(parents=True, exist_ok=True)
    japanese_base = Image.open(done_dir / "cell02.png").convert("RGBA")
    english_base = Image.open(done_dir / "cell02eng.png").convert("RGBA")

    outputs: list[Path] = []
    for cell in (1, 2):
        image = Image.open(done_dir / f"cell{cell:02d}eng.png").convert("RGBA")
        output = preview_dir / f"cell{cell:02d}eng.png"
        image.save(output)
        outputs.append(output)

    for first_cell, y_offset in STATE_GROUPS:
        box = (0, y_offset, 128, y_offset + 24)
        english_row = english_base.crop(box)
        japanese_row = japanese_base.crop(box)
        for cell in range(first_cell, first_cell + 3):
            if cell == first_cell:
                image = english_row
            else:
                japanese_state = Image.open(done_dir / f"cell{cell:02d}.png").convert("RGBA")
                image = transfer_state_colors(english_row, japanese_row, japanese_state)
            output = preview_dir / f"cell{cell:02d}eng.png"
            image.save(output)
            outputs.append(output)
    return outputs


def build_ncgr(data_dir: Path, previews: list[Path], output_ncgr: Path) -> None:
    source_ncgr = data_dir / "TopMenu.NCGR"
    nclr = data_dir / "TopMenu.NCLR"
    ncer = data_dir / "TopMenu.NCER"
    ncgr_data = bytearray(source_ncgr.read_bytes())
    bank = nitro_render.read_ncer(ncer)
    issues: list[apply_ui_eng_art.Issue] = []
    for preview in previews:
        cell = int(preview.stem.removeprefix("cell").removesuffix("eng"))
        issues.extend(apply_ui_eng_art.apply_cell(ncgr_data, nclr, bank, cell, preview, "Title/TopMenu"))
    for issue in issues:
        print(f"{issue.severity}: {issue.asset} {issue.cell} {issue.message}")
    if any(issue.severity == "error" for issue in issues):
        raise SystemExit(1)
    output_ncgr.parent.mkdir(parents=True, exist_ok=True)
    output_ncgr.write_bytes(ncgr_data)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--done-dir", type=Path, default=DEFAULT_DONE)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--preview-dir", type=Path, default=DEFAULT_PREVIEWS)
    parser.add_argument("--output-ncgr", type=Path, default=DEFAULT_NCGR)
    args = parser.parse_args()

    previews = make_previews(args.done_dir, args.preview_dir)
    build_ncgr(args.data_dir, previews, args.output_ncgr)
    print(f"fixed_previews={len(previews)}")
    print(f"output_ncgr={args.output_ncgr}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
