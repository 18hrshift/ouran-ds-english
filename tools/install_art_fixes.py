"""Install the revision 6 artwork corrections into an unpacked ROM data tree.

Sources are full-size PNGs in --source-dir (default art/fixes_20261115), made by
work/art_fixes_r6/*.py from the original Japanese art, the game's own English
sprites and the owner's hand-made tutorial overlays:

  graph_back / graph_back2   in-game request-rate chart: remove leftover outline
                             of the Japanese title and 高/低 strokes behind Hi/Lo
  tu02                       chart tutorial rebuilt (was scrambled)
  tu01 / tu04                game's own "Action"/"Topic" panel label
  tu01b..tu04b               owner's overlays: remaining Japanese background
                             replaced; tu01b middle button Manual -> Fast
  GameSetting_cell17..20     (optional, revision 9.1) option labels Eyecatch and
                             Contact Heart, from work/art_fixes_r9_1/

Colours map to each asset's existing palette; palettes (NCLR) and sprite
layouts (NCER) must stay byte-identical. Every asset is re-rendered after
writing and must equal the palette-mapped source exactly. A report with input
and output hashes, plus before/after renders, goes to --review-dir.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import nitro_render  # noqa: E402
from install_redo_art import find_asset, install_cell, install_screen, nearest, parse_stem, render_installed_cell  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "art/fixes_20261115"
ASSETS = [   # (source PNG, stem)
    ("graph_back.png", "minigame__graph__graph_back"),
    ("graph_back2.png", "minigame__graph__graph_back2"),
    *[(f"{t}.png", f"bg__BG_MAIN__{t}__{t}_cell00")
      for t in ("tu01", "tu01b", "tu02", "tu02b", "tu03b", "tu04", "tu04b")],
]
OPTIONAL_ASSETS = [   # installed only when the source PNG exists (revision 9.1: option labels)
    *[(f"GameSetting_cell{n}.png", f"ui__game_menu__GameSetting__GameSetting_cell{n}") for n in (17, 18, 19, 20)],
]


def sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def render(paths: dict, cell) -> np.ndarray:
    if cell is None:
        return np.array(nitro_render.render_nscr(paths["NCGR"], paths["NCLR"], paths["NSCR"]).convert("RGBA"))
    return np.array(Image.fromarray(render_installed_cell(paths["NCGR"], paths["NCLR"], paths["NCER"], int(cell))).convert("RGBA"))


def expected_cell(paths: dict, cell: int, image: np.ndarray) -> np.ndarray:
    """The source as install_cell writes it: each pixel mapped into its OBJ's palette range."""
    palette = nitro_render.read_nclr(paths["NCLR"])
    bank = nitro_render.read_ncer(paths["NCER"])
    oams = bank["cells"][cell]
    banks = {(o["bpp"], o["palette_bank"]) for o in oams}
    if len(banks) != 1:
        raise ValueError(f"{paths['NCER']}: mixed palette banks")
    bpp, pal_bank = banks.pop()
    lo, hi = (1, 256) if bpp == 8 else (pal_bank * 16 + 1, pal_bank * 16 + 16)
    out = image.copy()
    cache = {}
    for y in range(image.shape[0]):
        for x in range(image.shape[1]):
            if image[y, x, 3] == 0:
                out[y, x] = 0
                continue
            c = tuple(int(v) for v in image[y, x, :3])
            if c not in cache:
                cache[c] = palette[nearest(c, palette, lo, hi)]
            out[y, x, :3] = cache[c]
            out[y, x, 3] = 255
    return out


def expected_screen(paths: dict, image: np.ndarray) -> np.ndarray:
    palette = nitro_render.read_nclr(paths["NCLR"])
    out = image.copy()
    cache = {}
    for y in range(image.shape[0]):
        for x in range(image.shape[1]):
            c = tuple(int(v) for v in image[y, x, :3])
            if c not in cache:
                cache[c] = palette[nearest(c, palette, 0, 256)]
            out[y, x, :3] = cache[c]
    return out


def install(data_root, source_dir=DEFAULT_SOURCE, review_dir=None) -> dict:
    data_root, source_dir = Path(data_root), Path(source_dir)
    review_dir = Path(review_dir) if review_dir else None
    if review_dir:
        review_dir.mkdir(parents=True, exist_ok=False)
        (review_dir / "sources").mkdir()
    records = []
    for filename, stem in ASSETS + [a for a in OPTIONAL_ASSETS if (source_dir / a[0]).exists()]:
        source = source_dir / filename
        family, asset, cell = parse_stem(stem)
        kinds = ("NCGR", "NCLR", "NSCR") if cell is None else ("NCGR", "NCLR", "NCER")
        paths = {k: find_asset(data_root, family, asset, k) for k in kinds}
        guards = {k: sha(paths[k]) for k in kinds if k != "NCGR"}
        before_hash = {k: sha(paths[k]) for k in kinds}
        before = render(paths, cell)
        image = np.array(Image.open(source).convert("RGBA"))
        if image.shape[:2] != before.shape[:2]:
            raise ValueError(f"{filename}: {image.shape[1]}x{image.shape[0]} != asset {before.shape[1]}x{before.shape[0]}")
        if cell is None:
            image[:, :, 3] = 255
            expected = expected_screen(paths, image)
            install_screen(paths["NCGR"], paths["NCLR"], paths["NSCR"], image)
        else:
            image[:, :, 3] = before[:, :, 3]           # keep the cell's own transparency
            expected = expected_cell(paths, int(cell), image)
            install_cell(paths["NCGR"], paths["NCLR"], paths["NCER"], int(cell), image)
        after = render(paths, cell)
        if not np.array_equal(after[:, :, :3][after[:, :, 3] > 0], expected[:, :, :3][after[:, :, 3] > 0]):
            raise ValueError(f"{filename}: installed art does not match the palette-mapped source")
        if any(sha(paths[k]) != h for k, h in guards.items()):
            raise ValueError(f"{filename}: palette or sprite layout changed")
        changed_px = int((np.abs(after[:, :, :3].astype(int) - before[:, :, :3].astype(int)).sum(2) > 0).sum())
        if review_dir:
            shutil.copy2(source, review_dir / "sources" / filename)
            Image.fromarray(before).save(review_dir / f"{Path(filename).stem}-before.png")
            Image.fromarray(after).save(review_dir / f"{Path(filename).stem}-after.png")
        records.append({
            "source": filename, "source_sha256": sha(source), "stem": stem,
            "changed_pixels": changed_px,
            "files": [{"path": paths[k].relative_to(data_root).as_posix(),
                       "input_sha256": before_hash[k], "output_sha256": sha(paths[k])} for k in kinds],
        })
    report = {"assets": records, "roundtrip_verified": True,
              "method": "Existing palettes and sprite layouts; native size; exact re-render check."}
    if review_dir:
        (review_dir / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", required=True)
    ap.add_argument("--source-dir", default=str(DEFAULT_SOURCE))
    ap.add_argument("--review-dir")
    args = ap.parse_args(argv)
    report = install(args.data, args.source_dir, args.review_dir)
    for r in report["assets"]:
        print(f"{r['source']:16} {r['changed_pixels']:6} px changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
