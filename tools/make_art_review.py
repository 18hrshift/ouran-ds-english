#!/usr/bin/env python3
"""Make a review folder of every translated artwork in a candidate build.

Each asset is rendered from the build's own graphics data (exactly what the
game shows) and from the original ROM, and saved as:
    <group>/<name>__compare.png   Japanese | English, 2x, side by side
    <group>/<name>__english.png   the English at native size
The folder also gets index.csv (asset, group, source image) and README.txt.
The folder holds game artwork: never commit or share it.

Run:  python tools/make_art_review.py --build build/ouran-candidate-20261005 --out art/reviews/20261005
"""
from __future__ import annotations

import argparse
import csv
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
import nitro_render  # noqa: E402
import install_redo_art as inst  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GROUPS = [  # (folder, test on the stem), first match wins
    ("02_nameplates", lambda s: "nameplate" in s),
    ("01_title_and_logos", lambda s: "Title" in s or "ED_CM06" in s or "view_bg_title" in s
     or s.endswith(("mv_bg__01__01_cell00", "mv_bg__ed71__ed71_cell00"))),
    ("03_buttons_and_prompts", lambda s: "sys_button" in s or "chs_next" in s or "movie_back" in s),
    ("04_movie_captions", lambda s: "mv_bg" in s),
    ("05_gallery_and_fortunes", lambda s: "viewer" in s),
    ("06_affection_and_graph", lambda s: "graph" in s),
    ("07_tutorials", lambda s: "__tu0" in s),
    ("08_chapter_cards_and_story", lambda s: any(k in s for k in ("ev80", "sc01", "zk0"))),
    ("09_scenery_signs", lambda s: any(k in s for k in ("bg41", "bg67", "bg68", "bg69", "bg72", "ED_CM05"))),
    ("10_calendar", lambda s: "calendar" in s),
]


def group_of(stem: str) -> str:
    return next((g for g, test in GROUPS if test(stem)), "11_other")


def render(data: Path, stem: str) -> np.ndarray:
    family, asset, cell = inst.parse_stem(stem)
    if cell is None:
        img = nitro_render.render_nscr(*(inst.find_asset(data, family, asset, k) for k in ("NCGR", "NCLR", "NSCR")))
        return np.array(img.convert("RGBA"))
    ncgr, nclr, ncer = (inst.find_asset(data, family, asset, k) for k in ("NCGR", "NCLR", "NCER"))
    bank = nitro_render.read_ncer(ncer)
    img = nitro_render.render_cell(nitro_render.read_ncgr(ncgr), nitro_render.read_nclr(nclr),
                                   bank["cells"][int(cell)], bank["mapping_type"])
    return np.array(img)


def on_grey(a: np.ndarray) -> Image.Image:
    bg = Image.new("RGBA", (a.shape[1], a.shape[0]), (96, 96, 104, 255))
    bg.alpha_composite(Image.fromarray(a))
    return bg.convert("RGB")


def compare(jp: np.ndarray, en: np.ndarray, title: str) -> Image.Image:
    s = 2 if max(jp.shape[:2]) > 64 else 4
    a, b = on_grey(jp), on_grey(en)
    a = a.resize((a.width * s, a.height * s), Image.NEAREST)
    b = b.resize((b.width * s, b.height * s), Image.NEAREST)
    sheet = Image.new("RGB", (a.width + b.width + 30, max(a.height, b.height) + 24), (32, 32, 32))
    d = ImageDraw.Draw(sheet)
    d.text((6, 5), f"{title}    (left: Japanese original, right: English in the build)", fill=(240, 220, 150))
    sheet.paste(a, (10, 22))
    sheet.paste(b, (a.width + 20, 22))
    return sheet


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--build", required=True, help="candidate build directory (with data/)")
    ap.add_argument("--original-rom", default=str(ROOT / "Game Files/original-base.nds"))
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    build_data, out = Path(args.build) / "data", Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        rom = Path(args.original_rom).resolve()
        if sys.platform == "win32":                  # ndstool is a Linux binary: run it through WSL
            def wsl(p: Path) -> str:
                return f"/mnt/{p.drive[0].lower()}{p.as_posix()[2:]}"
            command = ["wsl", "--", wsl(ROOT / "tools/bin/ndstool"), "-x", wsl(rom), "-d", "data"]
        else:
            command = [str(ROOT / "tools/bin/ndstool"), "-x", str(rom), "-d", "data"]
        subprocess.run(command, cwd=tmp, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        orig_data = Path(tmp) / "data"
        rows = []
        for job in inst.selections():
            stem, group = job["stem"], group_of(job["stem"])
            (out / group).mkdir(exist_ok=True)
            en, jp = render(build_data, stem), render(orig_data, stem)
            name = stem.split("__", 1)[1] if "__" in stem else stem
            compare(jp, en, name).save(out / group / f"{name}__compare.png")
            Image.fromarray(en).save(out / group / f"{name}__english.png")
            rows.append({"group": group, "asset": name, "made_by": job["source"],
                         "source_image": str(job["image"].relative_to(ROOT))})
    with (out / "index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["group"], r["asset"])))
    (out / "README.txt").write_text(
        f"Every translated artwork in {Path(args.build).name}, rendered from the build's own data.\n"
        "Open the *__compare.png files: Japanese original on the left, English as the game shows it on the right.\n"
        "*__english.png is the English at native size. index.csv lists which source image made each one;\n"
        "to fix a piece, edit that source image (or its build script) and rebuild.\n"
        "This folder contains game artwork: do not commit or share it.\n", encoding="utf-8")
    print(f"{len(rows)} assets written to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
