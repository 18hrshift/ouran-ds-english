#!/usr/bin/env python3
"""Reproducibly build the September 2026 Ouran candidate and BSDIFF patch.

This tool starts from a scaffold ROM for its UI and artwork, then explicitly
installs the selected dialogue font and translates ARM9 menu greetings.
It inserts staged copies of the 62 main and 82 scene JSON scripts into binaries
from the local unpacked original.
The resulting BSDIFF input is explicitly ``Game Files/original-base.nds``;
the tool records its hash and never assumes it is a retail dump.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ouran_tool import insert
from patch_menu_greetings import patch_greetings
from patch_release_ui import patch as patch_release_ui
from install_user_art import install as install_user_art
from install_art_fixes import install as install_art_fixes
from patch_save_labels import patch as patch_save_labels
from patch_arm9_touch_ui import patch as patch_arm9_touch_ui
from patch_banner import patch as patch_banner
from rom_verify import NitroRom, VerificationError, verify_rom


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCAFFOLD = ROOT / "Ouran_English_Current_20260720/ROMs/Ouran_English_Slim_Font_20260720.nds"
DEFAULT_PATCH_INPUT = ROOT / "Game Files/original-base.nds"
DEFAULT_ORIGINAL_ROOT = ROOT / "Game Files"
DEFAULT_MAIN_JSON = ROOT / "translated_sergio_playable_wrapped"
DEFAULT_SCENE_JSON = ROOT / "translated_scenes_sugoi"
NDSTOOL = ROOT / "tools/bin/ndstool"
EXPECTED_SCRIPTS = 144
EXPECTED_POINTERS = 74007


class BuildError(RuntimeError):
    pass


def sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def display_path(path: Path) -> str:
    """Keep manifests portable when a caller passes an input outside the repo."""
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path.resolve())


def json_sources(main_dir: Path, scene_dir: Path) -> list[Path]:
    paths = sorted(main_dir.glob("*.json")) + sorted(scene_dir.glob("*.json"))
    if len(paths) != EXPECTED_SCRIPTS:
        raise BuildError(f"expected {EXPECTED_SCRIPTS} JSON scripts, found {len(paths)}")
    if len({path.name for path in paths}) != len(paths):
        raise BuildError("main and scene JSON directories contain duplicate script names")
    return paths


def find_original_bin(original_root: Path, json_path: Path) -> Path:
    matches = list(original_root.rglob(json_path.with_suffix(".bin").name))
    if len(matches) != 1:
        raise BuildError(f"expected one original binary for {json_path.name}, found {len(matches)}")
    return matches[0]


def stage_json_sources(main_dir: Path, scene_dir: Path, stage: Path) -> tuple[Path, Path, list[dict[str, str]]]:
    staged_main, staged_scene = stage / "staged_json/main", stage / "staged_json/scenes"
    staged_main.mkdir(parents=True)
    staged_scene.mkdir(parents=True)
    records: list[dict[str, str]] = []
    for source, destination_dir, source_set in (
        *((path, staged_main, "main") for path in sorted(main_dir.glob("*.json"))),
        *((path, staged_scene, "scenes") for path in sorted(scene_dir.glob("*.json"))),
    ):
        destination = destination_dir / source.name
        shutil.copy2(source, destination)
        records.append({
            "file": source.name,
            "set": source_set,
            "source_path": display_path(source),
            "sha256": sha256(destination),
        })
    return staged_main, staged_scene, records


def assert_sources_unchanged(records: list[dict[str, str]], main_dir: Path, scene_dir: Path) -> None:
    """Reject a build if its input changed after the staged copy was made."""
    for record in records:
        source_dir = main_dir if record["set"] == "main" else scene_dir
        source = source_dir / record["file"]
        if not source.exists() or sha256(source) != record["sha256"]:
            raise BuildError(f"source changed during build: {source}")


def ndstool() -> list[str]:
    """ndstool is a Linux binary; on Windows run it through WSL (paths are relative to cwd)."""
    if sys.platform == "win32":
        drive, rest = NDSTOOL.drive, NDSTOOL.as_posix()[len(NDSTOOL.drive):]
        return ["wsl", "--", f"/mnt/{drive[0].lower()}{rest}"]
    return [str(NDSTOOL)]


def run_ndstool_extract(scaffold: Path, stage: Path) -> None:
    source = os.path.relpath(scaffold, stage).replace(os.sep, "/") if sys.platform == "win32" else str(scaffold)
    command = [
        *ndstool(), "-x", source, "-9", "arm9.bin", "-7", "arm7.bin",
        "-y9", "y9.bin", "-y7", "y7.bin", "-d", "data", "-y", "overlay",
        "-t", "banner.bin", "-h", "header.bin",
    ]
    subprocess.run(command, cwd=stage, check=True)


def run_ndstool_create(stage: Path, output_rom: Path) -> None:
    command = [
        *ndstool(), "-c", output_rom.name, "-9", "arm9.bin", "-7", "arm7.bin",
        "-y9", "y9.bin", "-y7", "y7.bin", "-d", "data", "-y", "overlay",
        "-t", "banner.bin", "-h", "header.bin",
    ]
    subprocess.run(command, cwd=stage, check=True)


def make_bsdiff(source: Path, target: Path, patch: Path) -> None:
    """Use a local bsdiff implementation without putting assets in this repo."""
    try:
        import bsdiff4  # type: ignore
    except ImportError:
        bsdiff = shutil.which("bsdiff")
        if not bsdiff:
            raise BuildError("BSDIFF support is required: install python package bsdiff4 or bsdiff/bspatch")
        subprocess.run([bsdiff, str(source), str(target), str(patch)], check=True)
    else:
        bsdiff4.file_diff(str(source), str(target), str(patch))


def apply_bsdiff(source: Path, patch: Path, target: Path) -> None:
    try:
        import bsdiff4  # type: ignore
    except ImportError:
        bspatch = shutil.which("bspatch")
        if not bspatch:
            raise BuildError("BSDIFF patch verification needs python package bsdiff4 or bspatch")
        subprocess.run([bspatch, str(source), str(target), str(patch)], check=True)
    else:
        bsdiff4.file_patch(str(source), str(target), str(patch))


def build(args: argparse.Namespace) -> dict:
    scaffold = Path(args.scaffold).resolve()
    patch_input = Path(args.patch_input).resolve()
    original_root = Path(args.original_root).resolve()
    main_json, scene_json = Path(args.main_json).resolve(), Path(args.scene_json).resolve()
    build_dir, release_dir = Path(args.build_dir).resolve(), Path(args.release_dir).resolve()
    for required in (scaffold, patch_input, original_root, main_json, scene_json, NDSTOOL):
        if not required.exists():
            raise BuildError(f"required input is missing: {required}")
    sources = json_sources(main_json, scene_json)
    if build_dir.exists():
        raise BuildError(f"candidate build directory already exists: {build_dir}")
    patch_destination = release_dir / f"ouran_en_candidate_{args.name}.bsdiff"
    manifest_destination = release_dir / "manifest.json"
    if patch_destination.exists() or manifest_destination.exists():
        raise BuildError("candidate patch or manifest already exists; refusing to overwrite artifacts")

    build_dir.mkdir(parents=True)
    try:
        staged_main, staged_scene, source_hashes = stage_json_sources(main_json, scene_json, build_dir)
        run_ndstool_extract(scaffold, build_dir)
        menu_greetings = patch_greetings(build_dir / "arm9.bin")
        save_labels = patch_save_labels(build_dir / "arm9.bin") if args.save_labels else None
        touch_ui = patch_arm9_touch_ui(build_dir / "arm9.bin") if getattr(args, "touch_ui", False) else None
        banner = patch_banner(build_dir / "banner.bin") if getattr(args, "banner", False) else None
        # Select explicitly: inheriting the scaffold silently kept the slim font.
        font_relative = Path("data/fonts/LD937714LD937742.NFTR")
        font_source = (original_root / font_relative if args.font == "original"
                       else ROOT / "build/testfonts/LD_narrow4.NFTR")
        if getattr(args, "font_file", None):      # localized builds: accented letters (tools/accent_font.py)
            font_source = Path(args.font_file).resolve()
        shutil.copy2(font_source, build_dir / font_relative)
        font_record = {"mode": args.font, "source": display_path(font_source),
                       "sha256": sha256(font_source)}
        ui_fixes = None
        if args.release_ui:
            ui_fixes = patch_release_ui(build_dir / "data", build_dir / "ui_review")
        art = None
        if args.art:
            # finished English artwork on top of the July 20 art (tools/install_redo_art.py)
            art_report = build_dir / "install_redo_art_report.csv"
            result = subprocess.run([sys.executable, str(ROOT / "tools/install_redo_art.py"),
                                     "--data", str(build_dir / "data"), "--report", str(art_report)])
            if result.returncode:
                raise BuildError(f"artwork install failed; see {art_report}")
            art = {"report": display_path(art_report), "sha256": sha256(art_report)}
        user_art = None
        if args.user_art_dir:
            user_art = install_user_art(build_dir / "data", args.user_art_dir, build_dir / "user_art_review")
        art_fixes = None
        if args.art_fixes_dir:
            art_fixes = install_art_fixes(build_dir / "data", args.art_fixes_dir, build_dir / "art_fixes_review")
        if getattr(args, "art_lang", None):
            from install_localized_art import install as install_localized_art
            count, problems = install_localized_art(build_dir / "data", ROOT / "art/localized" / args.art_lang)
            if problems:
                raise BuildError("localized artwork: " + "; ".join(problems[:20]))
            from patch_arm9_localized import patch as patch_arm9_localized
            patch_arm9_localized(build_dir / "arm9.bin", args.art_lang)
            from localize_movies import install as install_localized_movies
            install_localized_movies(build_dir / "data/movie", args.art_lang)
        for staged_json in sorted([*staged_main.glob("*.json"), *staged_scene.glob("*.json")]):
            original_bin = find_original_bin(original_root, staged_json)
            target = build_dir / original_bin.relative_to(original_root)
            target.parent.mkdir(parents=True, exist_ok=True)
            insert(str(original_bin), str(staged_json), str(target))

        output_rom = build_dir / f"ouran-candidate-{args.name}.nds"
        run_ndstool_create(build_dir, output_rom)
        verification = verify_rom(output_rom, original_root, [staged_main, staged_scene], EXPECTED_SCRIPTS, EXPECTED_POINTERS)
        packed_font = NitroRom.read(output_rom).files[font_relative.relative_to("data").as_posix()]
        if hashlib.sha256(packed_font).hexdigest() != font_record["sha256"]:
            raise BuildError("packed dialogue font does not match selected font")
        assert_sources_unchanged(source_hashes, main_json, scene_json)

        release_dir.mkdir(parents=True, exist_ok=True)
        patch = patch_destination
        make_bsdiff(patch_input, output_rom, patch)
        with tempfile.TemporaryDirectory(prefix="patch-roundtrip-", dir=build_dir) as temporary:
            roundtrip = Path(temporary) / "candidate.nds"
            apply_bsdiff(patch_input, patch, roundtrip)
            if sha256(roundtrip) != sha256(output_rom):
                raise BuildError("BSDIFF apply did not reproduce the candidate ROM byte-for-byte")

        manifest = {
            "candidate": f"ouran-candidate-{args.name}",
            "scaffold": {"path": display_path(scaffold), "sha256": sha256(scaffold)},
            "patch_input": {
                "path": display_path(patch_input),
                "sha256": sha256(patch_input),
                "note": "Explicit local patch input; no retail-base identity is assumed.",
            },
            "output_rom": {"path": display_path(output_rom), "sha256": sha256(output_rom)},
            "patch": {"path": patch.name, "sha256": sha256(patch)},
            "patch_roundtrip": True,
            "artwork": art,
            "dialogue_font": font_record,
            "ui_fixes": ui_fixes,
            "user_art": user_art,
            "art_fixes": art_fixes,
            "save_labels": save_labels,
            "touch_ui": touch_ui,
            "banner": banner,
            "menu_greetings": menu_greetings,
            "sources": source_hashes,
            "verification": verification,
        }
        manifest_path = manifest_destination
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return manifest
    except Exception:
        # The directory remains for forensic inspection, but no release directory
        # is made until after the candidate ROM passes script verification.
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scaffold", default=str(DEFAULT_SCAFFOLD), help="audited July 20 slim-font ROM")
    parser.add_argument("--patch-input", default=str(DEFAULT_PATCH_INPUT), help="explicit local ROM used as BSDIFF input")
    parser.add_argument("--original-root", default=str(DEFAULT_ORIGINAL_ROOT), help="unpacked original game files")
    parser.add_argument("--main-json", default=str(DEFAULT_MAIN_JSON))
    parser.add_argument("--scene-json", default=str(DEFAULT_SCENE_JSON))
    parser.add_argument("--name", default="20260906", help="candidate label used in output file and directory names")
    parser.add_argument("--art", action="store_true", help="install the finished English artwork (tools/install_redo_art.py)")
    parser.add_argument("--font", choices=("original", "slim"), default="original",
                        help="dialogue font, explicitly installed and verified (default: original)")
    parser.add_argument("--font-file", help="install this dialogue font instead (localized builds)")
    parser.add_argument("--art-lang", help="localized build: install art/localized/<lang> and localization/<lang>/arm9.txt on top of a finished English scaffold")
    parser.add_argument("--release-ui", action="store_true",
                        help="repair save prompts and AUTO on a fresh October 27 beta scaffold")
    parser.add_argument("--user-art-dir", help="import the user's AUTO and title PNGs from this directory")
    parser.add_argument("--art-fixes-dir", help="install the revision 6 artwork corrections (tools/install_art_fixes.py)")
    parser.add_argument("--save-labels", action="store_true", help="translate the separate ARM9 chapter-label display table")
    parser.add_argument("--touch-ui", action="store_true", help="translate ARM9 Touch Mode, Quick Load, and Activity Result strings")
    parser.add_argument("--banner", action="store_true", help="translate the NDS ROM banner.bin Western title slots")
    parser.add_argument("--build-dir", help="default: build/ouran-candidate-<name>")
    parser.add_argument("--release-dir", help="default: release/candidate_<name>")
    args = parser.parse_args(argv)
    args.build_dir = args.build_dir or str(ROOT / f"build/ouran-candidate-{args.name}")
    args.release_dir = args.release_dir or str(ROOT / f"release/candidate_{args.name}")
    try:
        manifest = build(args)
    except (BuildError, VerificationError, subprocess.CalledProcessError) as exc:
        print(f"BUILD FAILED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"output_rom": manifest["output_rom"], "patch": manifest["patch"], "verification": manifest["verification"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
