"""Build an isolated opening-movie subtitle compatibility test.

The replacement is smaller than the original opening movie, so keep the ROM
layout and replace only that file's payload and its FAT end offset. No working
build stage or existing ROM is mutated.
"""
import hashlib
import json
from pathlib import Path
import struct

from movie_subtitles import ROOT, WORK
from rom_verify import NitroRom


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parent = ROOT / "build/ouran-candidate-20261021-user-title/ouran-candidate-20261021-fast.nds"
    replacement = WORK / "06/subtitled-original-audio.mods"
    folder = ROOT / "build/ouran-subtitle-test-20261021"
    if folder.exists():
        raise FileExistsError(folder)
    base = NitroRom.read(parent)
    old = base.files["movie/01.mods"]
    new = replacement.read_bytes()
    if len(new) > len(old):
        raise ValueError("replacement does not fit original movie allocation")
    start = base.data.find(old)
    if start < 0 or base.data.rfind(old) != start:
        raise ValueError("opening movie extent is not unique")
    fat_offset, fat_size = struct.unpack_from("<II", base.data, 0x48)
    records = [fat_offset + i for i in range(0,fat_size,8)
               if struct.unpack_from("<II",base.data,fat_offset+i) == (start,start+len(old))]
    if len(records) != 1:
        raise ValueError("opening movie FAT extent is not unique")
    data = bytearray(base.data)
    data[start:start+len(new)] = new
    struct.pack_into("<I",data,records[0]+4,start+len(new))
    folder.mkdir(parents=True)
    output = folder / "ouran-subtitle-test-20261021.nds"
    output.write_bytes(data)
    packed = NitroRom.read(output)
    differences = [name for name in base.files if base.files[name] != packed.files[name]]
    if differences != ["movie/01.mods"] or packed.files["movie/01.mods"] != new:
        raise ValueError(f"unexpected changed game files: {differences}")
    original_font = ROOT / "Game Files/data/fonts/LD937714LD937742.NFTR"
    if packed.files["fonts/LD937714LD937742.NFTR"] != original_font.read_bytes():
        raise ValueError("font differs from original")
    manifest = {"test_only": True, "parent_rom": str(parent.relative_to(ROOT)),
                "parent_sha256": sha(base.data), "output_sha256": sha(data),
                "replacement_sha256": sha(new), "changed_game_files": differences,
                "clip": "06 - Black Honey Appears", "opening_slot": "01.mods",
                "purpose": "Show the short draft subtitled clip in place of the opening for quick emulator compatibility testing.",
                "translation_status": "draft; listening and timing review required",
                "runtime_status": "not yet tested in the game", "original_font_verified": True,
                "other_assets_and_scripts": "byte-identical to parent FAST ROM"}
    (folder / "manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    (folder / "TEST_NOTES.txt").write_text(
        "EXPERIMENTAL SUBTITLE PLAYBACK TEST - NOT A RELEASE ROM\n\n"
        "The opening movie (01.mods) is replaced with the 22-second Honey/Mori clip.\n"
        "This is deliberate so you can check subtitles without reaching its story scene.\n"
        "All other files match the October 21 FAST ROM, including original font and scenery.\n\n"
        "Run in melonDS and let the opening movie play. If it does not play at boot,\n"
        "start a fresh New Game and choose to watch the prologue/opening.\n"
        "Check: readable English, correct colors, Japanese voices in sync, smooth\n"
        "playback, ability to skip, and normal return to the game after the clip.\n"
        "The translation and timings are a draft. This does not change the normal\n"
        "ROM, your save files, or the original movies. Do not use old save states.\n")
    print(output)


if __name__ == "__main__":
    main()
