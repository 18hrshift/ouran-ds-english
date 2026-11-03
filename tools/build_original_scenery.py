"""Repack the verified user-title candidate with original Japanese scenery."""
import json
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

import build_candidate as builder
import install_redo_art as art
from rom_verify import NitroRom, verify_rom


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="20261021-user-title-original-scenery")
    parser.add_argument("--parent-manifest", default="release/candidate_20261021-user-title/manifest.json")
    args = parser.parse_args()
    root = builder.ROOT
    label = args.name
    stage = root / "build/ouran-candidate-20261021-user-title"
    parent_manifest = root / args.parent_manifest
    manifest = json.loads(parent_manifest.read_text())
    release = root / f"release/candidate_{label}"
    output = stage / f"ouran-candidate-{label}.nds"
    if output.exists() or release.exists():
        raise RuntimeError("variant already exists; refusing overwrite")
    builder.assert_sources_unchanged(manifest["sources"], builder.DEFAULT_MAIN_JSON, builder.DEFAULT_SCENE_JSON)
    report = stage / f"install_{label}_report.csv"
    subprocess.run([sys.executable, str(root / "tools/install_redo_art.py"),
                    "--data", str(stage / "data"), "--report", str(report)], check=True)
    original_font = root / "Game Files/data/fonts/LD937714LD937742.NFTR"
    if builder.sha256(stage / "data/fonts/LD937714LD937742.NFTR") != builder.sha256(original_font):
        raise RuntimeError("stage does not have original dialogue font")
    builder.run_ndstool_create(stage, output)
    verification = verify_rom(output, builder.DEFAULT_ORIGINAL_ROOT,
                              [stage / "staged_json/main", stage / "staged_json/scenes"],
                              builder.EXPECTED_SCRIPTS, builder.EXPECTED_POINTERS)
    rom = NitroRom.read(output)
    for job in art.selections():
        family, asset, cell = art.parse_stem(job["stem"])
        packed_asset = art.find_asset(stage / "data", family, asset, "NCGR")
        relative = packed_asset.relative_to(stage / "data").as_posix()
        if rom.files[relative] != packed_asset.read_bytes():
            raise RuntimeError(f"packed artwork mismatch: {relative}")
    if rom.files["fonts/LD937714LD937742.NFTR"] != original_font.read_bytes():
        raise RuntimeError("packed original font mismatch")
    originals = []
    for family, asset in art.ORIGINAL_SCENERY:
        for kind in ("NCGR", "NCLR", "NCER", "NSCR"):
            try:
                original = art.find_asset(root / "Game Files/data", family, asset, kind)
            except FileNotFoundError:
                continue
            relative = original.relative_to(root / "Game Files/data").as_posix()
            if rom.files[relative] != original.read_bytes():
                raise RuntimeError(f"packed original scenery mismatch: {relative}")
            originals.append({"file": relative, "sha256": builder.sha256(original)})
    builder.assert_sources_unchanged(manifest["sources"], builder.DEFAULT_MAIN_JSON, builder.DEFAULT_SCENE_JSON)
    release.mkdir(parents=True)
    patch = release / f"ouran_en_candidate_{label}.bsdiff"
    builder.make_bsdiff(builder.DEFAULT_PATCH_INPUT, output, patch)
    with tempfile.TemporaryDirectory(dir=stage) as temporary:
        applied = Path(temporary) / "roundtrip.nds"
        builder.apply_bsdiff(builder.DEFAULT_PATCH_INPUT, patch, applied)
        if builder.sha256(applied) != builder.sha256(output):
            raise RuntimeError("patch roundtrip mismatch")
    manifest.update(candidate=f"ouran-candidate-{label}",
                    output_rom={"path": builder.display_path(output), "sha256": builder.sha256(output)},
                    patch={"path": patch.name, "sha256": builder.sha256(patch)},
                    artwork={"report": builder.display_path(report), "sha256": builder.sha256(report)},
                    original_scenery=originals, verification=verification, patch_roundtrip=True,
                    parent_candidate={"manifest": builder.display_path(parent_manifest),
                                      "sha256": builder.sha256(parent_manifest)})
    (release / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"rom": str(output), "original_scenery_files": len(originals),
                      "font": manifest["dialogue_font"], "patch_roundtrip": True}, indent=2))


if __name__ == "__main__":
    main()
