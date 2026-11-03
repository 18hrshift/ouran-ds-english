#!/usr/bin/env python3
"""Fit dialogue to the real textbox width and remove '~' from dialogue.

Calibrated in-game on 2026-10-05 with the shipped font
(data/fonts/LD937714LD937742.NFTR): "Hey, Mori-senpai! Usa-chan wants" (190 px)
fits on one line, and "Apparently, seven out of ten guests" was cut by the game
after "gue" (193 px, before an 's' that would make 200). So a line holds 193-199
px; this tool uses 193. Width = sum of glyph widths + 2 px per character +
4 px per ',' or '.' (layout_qa_report.pixel_len). The old 224 px budget was
too wide, so the game wrapped long lines mid-word.

'~' is not a printable character for the dialogue renderer and broke layout
in-game ("some cake~ Can I give him a" jumped to the next line, indented).
It becomes '!' at the end of a sentence or before the next word, and is
dropped before punctuation or inside a word.

For each Dialog entry (skipping force-empty continuations and #-formatted
overlay text): tildes are replaced; if any line is wider than the budget, the
whole entry is re-wrapped as one paragraph at word boundaries (its old line
breaks were only wrapping). Entries that would need more than MAX_LINES lines
are reported, not changed.

Every changed file is first copied to --backup-dir. A CSV of every change is
written for review.

Run:  python tools/fix_dialog_width.py --apply
      (without --apply it only reports)
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout_qa_report as q  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIRS = ["translated_sergio_playable_wrapped", "translated_scenes_sugoi"]
FONT = os.path.join(ROOT, "build/ouran-candidate-20261005e/data/fonts/LD937714LD937742.NFTR")
BUDGET = 193
MAX_LINES = 4          # four lines were seen fitting inside the box in-game


def fix_tildes(text: str) -> str:
    text = re.sub(r"~+(?=[!?.,)\"'…♪])", "", text)          # before punctuation: drop
    text = re.sub(r"~+(?=\s|$)", "!", text)                 # end of line / before next word: '!'
    return text.replace("~", "")                            # inside a word: drop


def wrap(words: list[str]) -> list[str]:
    lines, cur = [], ""
    for w in words:
        trial = f"{cur} {w}" if cur else w
        if cur and q.pixel_len(trial) > BUDGET:
            lines.append(cur)
            cur = w
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


def fit(text: str) -> tuple[str, bool]:
    """(new text, fits)."""
    lines = text.split("\n")
    if all(q.pixel_len(l) <= BUDGET for l in lines):
        return text, True
    # the existing breaks were only wrapping, so re-flow the whole box as one paragraph
    whole = wrap(" ".join(lines).split(" "))
    ok = len(whole) <= MAX_LINES and all(q.pixel_len(l) <= BUDGET for l in whole)
    return "\n".join(whole), ok


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--backup-dir", default=os.path.join(ROOT, "backups/dialog_width_20261005"))
    ap.add_argument("--report", default=os.path.join(ROOT, "audit/dialog_width_20261005.csv"))
    args = ap.parse_args(argv)
    q.load_pixel_widths(FONT)
    rows, unfit = [], []
    for d in DIRS:
        for path in sorted(glob.glob(os.path.join(ROOT, d, "*.json"))):
            with open(path, encoding="shiftjis") as f:
                data = json.load(f)
            changed = False
            for i, p in enumerate(data["pointers"]):
                old = p.get("New Text") or ""
                if p["Type"] != "Dialog" or p.get("_force_empty") or not old or "#" in old:
                    continue
                new = fix_tildes(old)
                new, ok = fit(new)
                if not ok:
                    unfit.append((d, os.path.basename(path), i, old))
                    continue
                if new != old:
                    new.encode("shiftjis")
                    rows.append({"file": f"{d}/{os.path.basename(path)}", "pointer": i,
                                 "old": old.replace("\n", " / "), "new": new.replace("\n", " / ")})
                    p["New Text"] = new
                    changed = True
            if changed and args.apply:
                dst = os.path.join(args.backup_dir, d)
                os.makedirs(dst, exist_ok=True)
                if not os.path.exists(os.path.join(dst, os.path.basename(path))):
                    shutil.copy2(path, dst)
                tmp = path + ".tmp"
                with open(tmp, "w", encoding="shiftjis") as f:
                    json.dump(data, f, ensure_ascii=False, indent=4)
                os.replace(tmp, path)
    if not rows and not args.apply:
        print('nothing to change')
        return 0
    os.makedirs(os.path.dirname(args.report), exist_ok=True)
    with open(args.report, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["file", "pointer", "old", "new"])
        w.writeheader()
        w.writerows(rows)
    print(f"{'changed' if args.apply else 'would change'} {len(rows)} dialogue entries; report: {args.report}")
    print(f"{len(unfit)} entries still too long for {MAX_LINES} lines (left unchanged):")
    for d, f_, i, t in unfit:
        print(f"  {f_} #{i}: {t.replace(chr(10), ' / ')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
