"""Build a full, isolated subtitle ROM, retaining every non-movie game file."""
import hashlib
import json
from pathlib import Path
import struct

import build_candidate as builder
from movie_subtitles import ROOT,WORK
from rom_verify import NitroRom


def digest(data): return hashlib.sha256(data).hexdigest()


def main():
    parent=ROOT/'build/ouran-candidate-20261021-user-title/ouran-candidate-20261021-fast.nds'
    stage=ROOT/'build/ouran-subtitles-20261021'
    output=stage/'ouran-subtitles-20261021.nds'
    if stage.exists(): raise FileExistsError(stage)
    movies=[]
    for n in range(1,23):
        movie=f'{n:02}'
        verification=json.loads((WORK/movie/'verification.json').read_text())
        body=(WORK/movie/'subtitled-original-audio.mods').read_bytes()
        if verification['replacement_sha256']!=digest(body): raise ValueError('replacement changed after verification')
        if verification['subtitle_ass_sha256']!=digest((WORK/movie/'preview.ass').read_bytes()): raise ValueError('subtitle changed after encoding')
        movies.append((movie,body,verification))
    base=NitroRom.read(parent)
    stage.mkdir(parents=True)
    builder.run_ndstool_extract(parent,stage)
    for movie,body,_ in movies: (stage/f'data/movie/{movie}.mods').write_bytes(body)
    builder.run_ndstool_create(stage,output)
    packed=NitroRom.read(output)
    expected={f'movie/{movie}.mods' for movie,_,_ in movies}
    changed={name for name,body in base.files.items() if body!=packed.files[name]}
    assert changed==expected,(changed,expected)
    assert set(base.files)==set(packed.files)
    for movie,body,_ in movies: assert packed.files[f'movie/{movie}.mods']==body
    for offset,label in ((0x20,'ARM9'),(0x30,'ARM7')):
        base_start,_,_,base_size=struct.unpack_from('<4I',base.data,offset)
        new_start,_,_,new_size=struct.unpack_from('<4I',packed.data,offset)
        assert base_size==new_size and base.data[base_start:base_start+base_size]==packed.data[new_start:new_start+new_size],label
    font=(ROOT/'Game Files/data/fonts/LD937714LD937742.NFTR').read_bytes()
    assert packed.files['fonts/LD937714LD937742.NFTR']==font
    parent_manifest=json.loads((ROOT/'release/candidate_20261021-fast/manifest.json').read_text())
    builder.assert_sources_unchanged(parent_manifest['sources'],builder.DEFAULT_MAIN_JSON,builder.DEFAULT_SCENE_JSON)
    manifest=dict(candidate='ouran-subtitles-20261021',status='full subtitle test candidate; editorial listening review pending',
                  parent_rom=str(parent.relative_to(ROOT)),parent_sha256=digest(base.data),
                  output_rom=str(output.relative_to(ROOT)),output_sha256=digest(packed.data),
                  changed_game_files=sorted(changed),movies=[v for _,_,v in movies],
                  original_font_verified=True,arm9_arm7_identical=True,
                  other_assets_and_scripts='byte-identical to parent FAST ROM; user title, gallery, original scenery and AUTO retained',
                  movie_slots='All 22 replacements are in their own numbered slots; opening is movie 01.',
                  pilot_style='user approved; same 12px bold outlined subtitle style',
                  review_notes='See subtitles/movies/REVIEW_NOTES.md; ASR-based translation is not a human listening review.',
                  runtime_status='pilot 06 approved; full candidate runtime check pending')
    (stage/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    (stage/'README.txt').write_text('FULL MOVIE SUBTITLE TEST CANDIDATE\n\n'
        'All 22 movies occupy their correct original slots. Opening 01 is restored.\n'
        'Original font, original scenery signs, user title, gallery art, FAST indicator and AUTO are retained.\n'
        'Every other game file is byte-identical to the previous FAST ROM.\n'
        'All replacement frames decode, exact frame timing is retained, and decoded audio matches each original.\n'
        'English/timing editorial listening review is still needed; see subtitles/movies/REVIEW_NOTES.md.\n'
        'Use a normal battery save if needed; avoid save states from a different ROM.\n')
    print(output)


if __name__=='__main__': main()
