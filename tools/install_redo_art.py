#!/usr/bin/env python3
"""Install the finished English artwork into an unpacked ROM data tree.

Picks, for every text-bearing asset, the newest approved English image (see
PRIORITY) and writes it into the game's own graphics:

- NCER sprite/screen cells: every pixel of the cell is made to match the
  image. A tile pixel is rewritten only when its current colour differs, so
  untouched pixels keep their exact bytes. Opaque pixels map to the nearest
  colour of the OBJ's own palette bank (4 bpp) or palette (8 bpp).
- NSCR backgrounds (movie_back): the same, through the screen map.

File sizes and NCER layout are preserved. NSCR tiles may be repacked.
The user-selected gallery title includes a matching replacement palette.
After writing, every asset is re-rendered from the patched data and compared
with its image; any difference (for example tiles shared with another cell)
is reported and makes the run fail.

The ending credits are deliberately not installed (they stay Japanese).

Run on an unpacked tree, e.g. the candidate builder's stage:
    python tools/install_redo_art.py --data build/<stage>/data
"""

from __future__ import annotations

import argparse
import csv
import re
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import nitro_render  # noqa: E402
from apply_ui_eng_art import cell_owners, set_tile_pixel  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FLAT = ROOT / "Art_Still_Needs_Translation_20260720/FLAT_EDITABLE_PNGS"
REDO = ROOT / "art_work/seamless_redo_20260906"

# newest first: (label, folder, filename suffix replacing ".png")
PRIORITY = [
    ("FAST top-screen status badge", REDO / "fast_indicator", "eng_fast.png"),
    ("user-selected title (October 21)", REDO / "user_title_20261021", "eng_user.png"),
    ("title (hand-made, touched up)", REDO / "title_touchup", "eng_touchup.png"),
    ("title (hand-made, cleaned)", FLAT / "01_CORE", "eng_clean.png"),
    ("tutorial (hand-made, July)", REDO / "tutorial_user", "eng_user.png"),
    ("names_jp (character names stay Japanese)", REDO / "names_jp", "eng_names.png"),
    ("commentator_redo (hand lettering)", REDO / "commentator_redo", "eng_hand.png"),
    ("logo_redo (hand-made logo)", REDO / "logo_redo", "eng_logo.png"),
    ("graph_fix", REDO / "graph_fix", "eng_fix.png"),
    ("tutorial_redo", REDO / "tutorial_redo", "eng_redo.png"),
    ("counter_redo", REDO / "counter_redo", "eng_redo.png"),
    ("nameplate_reuse", REDO / "nameplate_reuse", "eng_reuse.png"),
    ("sticker_redo", REDO / "sticker_redo", "eng_redo.png"),
    ("prompt_redo", REDO / "prompt_redo", "eng_redo.png"),
    ("kuji_redo", REDO / "kuji_redo", "eng_redo.png"),
    ("scenery_redo", REDO / "scenery_redo", "eng_redo.png"),
    ("button_reuse", REDO / "button_reuse_review", "eng_reuse.png"),
    ("round2", REDO / "followup_review/round2", "eng_round2.png"),
    ("followup", REDO / "followup_review", "eng_followup.png"),
    ("v3", REDO / "revised_v3", "eng_v3.png"),
    ("eng draft", FLAT / "01_CORE", "eng.png"),
]
SCENERY = ["bg41_a", "bg67_a", "bg68_a", "bg69_a", "bg72_a"]     # story-relevant signs only
ORIGINAL_SCENERY = [("bg__BG_MAIN", asset) for asset in SCENERY] + [("chr", "ED_CM05")]
# assets outside the July checklist (stems), with their English in a PRIORITY folder
EXTRA = ["common__game_icon_tl__game_icon_tl_cell00", "chr__ED_CM05__ED_CM05_cell00", "chr__ED_CM06__ED_CM06_cell00",
         "minigame__viewer__view_count_base__view_count_base_cell00"] +         [f"bg__BG_MAIN__{t}__{t}_cell00" for t in ("tu01", "tu01b", "tu02", "tu02b", "tu03", "tu03b", "tu04", "tu04b")]
# cells drawn with another asset's tiles and palette
TILE_OWNER = {"view_count_base": "view_count"}
SP_NAMEPLATE_FIXED = REDO / "nameplate_reuse/sp_nameplate_fixed"  # Otori + Morinozuka


def parse_stem(stem: str) -> tuple[str, str, str | None]:
    """'minigame__mv_bg__01__01_cell00' -> ('minigame__mv_bg', '01', '00');
    'bg__BG_SUB__movie_back' (an NSCR background) -> ('bg__BG_SUB', 'movie_back', None)."""
    parts = stem.split("__")
    m = re.match(r"^(.*)_cell(\d+)$", parts[-1])
    if m and m.group(1) == parts[-2]:
        return "__".join(parts[:-2]), parts[-2], m.group(2)
    return "__".join(parts[:-1]), parts[-1], None


def selections() -> list[dict]:
    """[{stem, image, original, source}] for every asset to install."""
    stems = sorted(p.stem for p in (FLAT / "01_CORE").glob("*.png")
                   if not re.search(r"eng(_\w+)?$", p.stem))
    stems += EXTRA
    stems = [stem for stem in stems if stem != "chr__ED_CM05__ED_CM05_cell00"]
    out = []
    for stem in stems:
        original = next((p for p in (FLAT / "01_CORE" / f"{stem}.png", FLAT / "02_ENVIRONMENT" / f"{stem}.png") if p.exists()), None)
        for label, folder, suffix in [*PRIORITY, ("scenery_redo", REDO / "scenery_redo", "eng_redo.png")]:
            image = folder / f"{stem}{suffix}"
            if image.exists():
                out.append({"stem": stem, "image": image, "original": original, "source": label})
                break
        else:
            raise SystemExit(f"no English image for {stem}")
    for cell in range(1, 18):                     # title menu: hand-made English, artifacts removed
        out.append({"stem": f"ui__Title__TopMenu__TopMenu_cell{cell:02d}",
                    "image": REDO / "topmenu_fix" / f"cell{cell:02d}eng.png", "original": None,
                    "source": "topmenu_fix (hand-made, cleaned)"})
    for cell in (3, 4, 5, 15, 16, 17):
        out.append({"stem": f"ui__Title__sp_nameplate__sp_nameplate_cell{cell:02d}",
                    "image": SP_NAMEPLATE_FIXED / f"cell{cell:02d}eng.png", "original": None,
                    "source": "hand-made nameplate (Otori/Morinozuka fix)"})
    return out


def find_asset(data: Path, family: str, asset: str, kind: str) -> Path:
    base = data.joinpath(*family.split("__"))
    if kind in ("NCGR", "NCLR"):
        asset = TILE_OWNER.get(asset, asset)
    for p in (base / kind / f"{asset}.{kind}", base / f"{asset}.{kind}"):
        if p.exists():
            return p
    raise FileNotFoundError(f"{family}/{asset}.{kind} not found under {data}")


def rgba(path: Path) -> np.ndarray:
    return np.array(Image.open(path).convert("RGBA"))


def nearest(rgb, palette, lo, hi):
    rgb = tuple(int(c) for c in rgb)
    best, best_d = lo, None
    for i in range(lo, min(hi, len(palette))):
        d = sum((a - b) ** 2 for a, b in zip(rgb, palette[i]))
        if best_d is None or d < best_d:
            best, best_d = i, d
    return best


# ------------------------------------------------------------------ NCER cells
def install_cell(ncgr_path: Path, nclr_path: Path, ncer_path: Path, cell: int, image: np.ndarray) -> int:
    data = bytearray(ncgr_path.read_bytes())
    char_off = 0x18 + int.from_bytes(data[0x2C:0x30], "little")
    char_size = int.from_bytes(data[0x28:0x2C], "little")
    tiles = data[char_off:char_off + char_size]
    bank = nitro_render.read_ncer(ncer_path)
    oams = bank["cells"][cell]
    owners, _, size = cell_owners(oams, bank["mapping_type"], len(tiles))
    if image.shape[1] != size[0] or image.shape[0] != size[1]:
        raise ValueError(f"image {image.shape[1]}x{image.shape[0]} != cell {size[0]}x{size[1]}")
    palette = nitro_render.read_nclr(nclr_path)
    current = np.array(nitro_render.render_cell(bytes(tiles), palette, oams, bank["mapping_type"]))
    written = 0
    for y, row in enumerate(owners):
        for x, owner in enumerate(row):
            if owner is None or (current[y, x] == image[y, x]).all() or (current[y, x, 3] == 0 and image[y, x, 3] == 0):
                continue
            oam_i, tile, sx, sy = owner
            oam = oams[oam_i]
            if image[y, x, 3] == 0:
                value = 0
            elif oam["bpp"] == 8:
                value = nearest(tuple(image[y, x, :3]), palette, 1, 256)
            else:
                start = oam["palette_bank"] * 16
                value = nearest(tuple(image[y, x, :3]), palette, start + 1, start + 16) - start
            set_tile_pixel(tiles, tile, oam["bpp"], sx, sy, value)
            written += 1
    data[char_off:char_off + char_size] = tiles
    ncgr_path.write_bytes(bytes(data))
    return written


def render_installed_cell(ncgr_path, nclr_path, ncer_path, cell) -> np.ndarray:
    bank = nitro_render.read_ncer(ncer_path)
    img = nitro_render.render_cell(nitro_render.read_ncgr(ncgr_path), nitro_render.read_nclr(nclr_path),
                                   bank["cells"][cell], bank["mapping_type"])
    return np.array(img)


# ------------------------------------------------------------------ NSCR backgrounds
def install_screen(ncgr_path: Path, nclr_path: Path, nscr_path: Path, image: np.ndarray) -> tuple[int, int]:
    """Write an 8 bpp NSCR background. Map positions that share one tile but now
    need different pixels (e.g. a label reaching into the blank tile used all
    over the screen) get their own tile: one of the NCGR's tiles that the map
    never references, so no file grows. Returns (tiles written, tiles moved)."""
    data = bytearray(ncgr_path.read_bytes())
    char_off = 0x18 + int.from_bytes(data[0x2C:0x30], "little")
    char_size = int.from_bytes(data[0x28:0x2C], "little")
    tiles = data[char_off:char_off + char_size]
    palette = nitro_render.read_nclr(nclr_path)
    nscr = bytearray(nscr_path.read_bytes())
    width, height, _ = nitro_render.read_nscr(nscr_path)
    tx, count = width // 8, (width // 8) * (height // 8)
    if len(tiles) % 64 or len(palette) < 256:
        raise ValueError("only 8 bpp backgrounds are supported")
    n_tiles = len(tiles) // 64
    entries = [int.from_bytes(nscr[0x24 + i * 2:0x26 + i * 2], "little") for i in range(count)]
    cache: dict[tuple, int] = {}

    def index_of(rgb):
        rgb = tuple(int(c) for c in rgb)
        if rgb not in cache:
            cache[rgb] = nearest(rgb, palette, 0, 256)
        return cache[rgb]

    def tile_bytes(t):
        return bytes(tiles[t * 64:(t + 1) * 64])

    def wanted(i):
        """The 64 tile bytes (in the tile's own orientation) position i needs."""
        e = entries[i]
        my, mx = divmod(i, tx)
        block = image[my * 8:my * 8 + 8, mx * 8:mx * 8 + 8, :3]
        if e & 0x800:
            block = block[::-1]
        if e & 0x400:
            block = block[:, ::-1]
        current = tile_bytes(e & 0x3FF)
        out = bytearray(64)
        for y in range(8):
            for x in range(8):
                cur = current[y * 8 + x]
                want = tuple(int(c) for c in block[y, x])
                out[y * 8 + x] = cur if tuple(palette[cur]) == want else index_of(want)
        return bytes(out)

    need = [wanted(i) for i in range(count)]
    users: dict[int, list[int]] = {}
    for i, e in enumerate(entries):
        users.setdefault(e & 0x3FF, []).append(i)
    free = [t for t in range(n_tiles) if t not in users]
    written = moved = 0
    for t, idx in users.items():
        contents = {need[i] for i in idx}
        if len(contents) == 1:                       # every user agrees: edit in place
            (c,) = contents
            if c != tile_bytes(t):
                tiles[t * 64:(t + 1) * 64] = c
                written += 1
            continue
        keep = tile_bytes(t)                         # unchanged users keep the tile
        if keep not in contents:
            keep = max(contents, key=lambda c: sum(need[i] == c for i in idx))
            tiles[t * 64:(t + 1) * 64] = keep
            written += 1
        new_tiles: dict[bytes, int] = {}
        for i in idx:
            if need[i] == keep:
                continue
            if need[i] not in new_tiles:
                if not free:
                    # A large replacement can exhaust spare tiles even when
                    # duplicate tiles elsewhere leave enough total capacity.
                    # Repack the complete desired map within the existing NCGR.
                    unique = list(dict.fromkeys(need))
                    if len(unique) > n_tiles:
                        raise ValueError(f"screen needs {len(unique)} unique tiles; capacity is {n_tiles}")
                    indices = {content: index for index, content in enumerate(unique)}
                    for index, content in enumerate(unique):
                        tiles[index * 64:(index + 1) * 64] = content
                    for position, content in enumerate(need):
                        entry = (entries[position] & ~0x3FF) | indices[content]
                        nscr[0x24 + position * 2:0x26 + position * 2] = entry.to_bytes(2, "little")
                    data[char_off:char_off + char_size] = tiles
                    ncgr_path.write_bytes(bytes(data))
                    nscr_path.write_bytes(bytes(nscr))
                    return len(unique), count
                nt = free.pop(0)
                tiles[nt * 64:(nt + 1) * 64] = need[i]
                new_tiles[need[i]] = nt
                written += 1
            entries[i] = (entries[i] & ~0x3FF) | new_tiles[need[i]]
            nscr[0x24 + i * 2:0x26 + i * 2] = entries[i].to_bytes(2, "little")
            moved += 1
    data[char_off:char_off + char_size] = tiles
    ncgr_path.write_bytes(bytes(data))
    nscr_path.write_bytes(bytes(nscr))
    return written, moved


# ------------------------------------------------------------------ ARM9 strings
# Menu text in the game program missed by the July string pass. Each English
# string must fit the Japanese string's slot (its bytes plus the zero padding
# before the next string), ending with at least one zero byte.
ARM9_STRINGS = [
    (0xF4D40, "最初の選択肢へ", "First page"),   # page back to the first set of choices
    (0xF4D50, "次の選択へ", "Next page"),        # page on to the next set of choices
]


def patch_arm9(arm9: Path) -> list[str]:
    data = bytearray(arm9.read_bytes())
    done = []
    for off, jp, en in ARM9_STRINGS:
        j = jp.encode("shift_jis")
        if data[off:off + len(j)] != j:
            if data[off:off + len(en)] == en.encode("ascii"):
                continue                         # already patched
            raise ValueError(f"ARM9 {off:#x}: expected {jp!r}")
        end = off + len(j)
        while data[end] == 0:
            end += 1
        e = en.encode("ascii")
        if len(e) >= end - off:
            raise ValueError(f"ARM9 {off:#x}: {en!r} does not fit {end - off - 1} bytes")
        data[off:end] = e + bytes(end - off - len(e))
        done.append(f"{off:#x} {en}")
    arm9.write_bytes(bytes(data))
    return done


# ------------------------------------------------------------------ driver
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", required=True, help="unpacked ROM data/ directory to patch in place")
    ap.add_argument("--report", help="CSV report path")
    args = ap.parse_args(argv)
    data = Path(args.data)
    # User preference: keep every asset in the scenery-signs review group
    # exactly as it appears in the Japanese game, regardless of the scaffold.
    restored = []
    for family, asset in ORIGINAL_SCENERY:
        for kind in ("NCGR", "NCLR", "NCER", "NSCR"):
            try:
                original = find_asset(ROOT / "Game Files/data", family, asset, kind)
            except FileNotFoundError:
                continue
            target = find_asset(data, family, asset, kind)
            shutil.copy2(original, target)
            if target.read_bytes() != original.read_bytes():
                raise ValueError(f"original scenery restoration failed: {target}")
            restored.append(str(target.relative_to(data)))
    print(f"restored {len(ORIGINAL_SCENERY)} original scenery assets ({len(restored)} files)")
    rows, failed = [], 0
    jobs = selections()
    for job in jobs:
        family, asset, cell = parse_stem(job["stem"])
        image = rgba(job["image"])
        status = "ok"
        try:
            if cell is None:                                    # NSCR background
                ncgr, nclr, nscr = (find_asset(data, family, asset, k) for k in ("NCGR", "NCLR", "NSCR"))
                if job["image"].parent == REDO / "user_title_20261021" and asset == "view_bg_title":
                    replacement = (job["image"].parent / "view_bg_title.NCLR").read_bytes()
                    if len(replacement) != nclr.stat().st_size:
                        raise ValueError("replacement gallery palette has unexpected size")
                    nclr.write_bytes(replacement)
                written, _ = install_screen(ncgr, nclr, nscr, image)
            else:
                ncgr, nclr, ncer = (find_asset(data, family, asset, k) for k in ("NCGR", "NCLR", "NCER"))
                written = install_cell(ncgr, nclr, ncer, int(cell), image)
            rows.append({"stem": job["stem"], "source": job["source"], "image": str(job["image"].relative_to(ROOT)),
                         "pixels_written": written, "mismatch_after": "", "status": status})
        except Exception as exc:                                 # noqa: BLE001
            failed += 1
            rows.append({"stem": job["stem"], "source": job["source"], "image": str(job["image"].relative_to(ROOT)),
                         "pixels_written": 0, "mismatch_after": "", "status": f"ERROR: {exc}"})
    # a cell drawn with another asset's tiles may also ship an identical copy of
    # them under its own name; keep that copy identical so either one shows English
    for asset, owner in TILE_OWNER.items():
        for own in data.rglob(f"{owner}.NCGR"):
            twin = own.with_name(f"{asset}.NCGR")
            if twin.exists():
                twin.write_bytes(own.read_bytes())
    # verify every cell after all writes (catches tiles shared between cells)
    for row, job in zip(rows, jobs):
        if row["status"] != "ok":
            continue
        family, asset, cell = parse_stem(job["stem"])
        image = rgba(job["image"])
        if cell is None:
            ncgr, nclr, nscr = (find_asset(data, family, asset, k) for k in ("NCGR", "NCLR", "NSCR"))
            got = np.array(nitro_render.render_nscr(ncgr, nclr, nscr).convert("RGBA"))
            got[..., 3] = 255
            want = image.copy()
            want[..., 3] = 255
        else:
            ncgr, nclr, ncer = (find_asset(data, family, asset, k) for k in ("NCGR", "NCLR", "NCER"))
            got = render_installed_cell(ncgr, nclr, ncer, int(cell))
            want = image
        diff = (got != want).any(-1) & ~((got[..., 3] == 0) & (want[..., 3] == 0))
        row["mismatch_after"] = int(diff.sum())
        if diff.any():
            row["status"] = "MISMATCH"
            failed += 1
    arm9 = data.parent / "arm9.bin"
    if arm9.exists():
        print("ARM9 strings:", ", ".join(patch_arm9(arm9)) or "already patched")
    report = Path(args.report) if args.report else data.parent / "install_redo_art_report.csv"
    with report.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"installed {sum(r['status'] == 'ok' for r in rows)} of {len(rows)} assets; report: {report}")
    for r in rows:
        if r["status"] != "ok":
            print(f"  {r['status']}: {r['stem']} ({r['source']}) mismatch={r['mismatch_after']}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
