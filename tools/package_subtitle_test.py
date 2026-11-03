"""Package a verified full translation patch for outside testers; no ROMs."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import zipfile

import build_candidate as builder
from apply_verified_patch import apply

ROOT=Path(__file__).resolve().parents[1]
LABEL='ouran-en-test-20261021-subtitles'


def main():
    source=ROOT/'Game Files/original-base.nds'
    target=ROOT/'build/ouran-subtitles-20261021/ouran-subtitles-20261021.nds'
    build_manifest=json.loads(target.with_name('manifest.json').read_text())
    assert builder.sha256(target)==build_manifest['output_sha256']
    release=ROOT/'release'/LABEL
    archive=release.with_suffix('.zip')
    if release.exists() or archive.exists(): raise FileExistsError(release)
    release.mkdir(parents=True)
    patch=release/f'{LABEL}.bsdiff'
    print('Creating patch against the original Japanese ROM...',flush=True)
    builder.make_bsdiff(source,target,patch)
    manifest=dict(version=LABEL,status='Public testing candidate; translation/listening review pending',
                  patch_input=dict(game='Ouran High School Host Club DS (Japan)',bytes=source.stat().st_size,
                                   sha256=builder.sha256(source),game_code=source.read_bytes()[12:16].decode('ascii')),
                  patch=dict(path=patch.name,bytes=patch.stat().st_size,sha256=builder.sha256(patch)),
                  output_rom=dict(path=f'{LABEL}.nds',bytes=target.stat().st_size,sha256=builder.sha256(target)),
                  movie_count=22,subtitle_cues=269,original_font=True,
                  original_scenery_signs=True,fast_indicator=True,
                  tested='All 22 movie frame counts/timing and decoded audio verified; real opening played and completed in melonDS 1.1. Individual full-game and hardware testing remain.',
                  patch_roundtrip=False)
    manifest_path=release/'manifest.json'
    manifest_path.write_text(json.dumps(manifest,indent=2)+'\n')
    shutil.copy2(ROOT/'tools/apply_verified_patch.py',release/'apply_patch.py')
    with tempfile.TemporaryDirectory(prefix='test-package-',dir=ROOT/'build') as temp:
        result=Path(temp)/'patched.nds'
        apply(source,result,manifest_path)
        assert builder.sha256(result)==builder.sha256(target)
    manifest['patch_roundtrip']=True
    manifest_path.write_text(json.dumps(manifest,indent=2)+'\n')
    (release/'START_HERE.txt').write_text(f'''OURAN HIGH SCHOOL HOST CLUB DS - ENGLISH TEST BUILD
Version: {LABEL}

This ZIP contains a patch, not a game ROM. You need your own unmodified
Japanese game dump. Apply this patch directly to the original ROM, not to
an older English build. It includes the full translation and all 22 movies.

HOW TO APPLY (Windows)
1. Extract this ZIP to a normal folder on your computer.
2. Install Python 3 if needed, with the Python launcher enabled.
3. Open a terminal in the extracted folder. Run:

   py -m pip install bsdiff4==1.2.6
   py apply_patch.py "C:\\path\\to\\your-original.nds" "{LABEL}.nds" --manifest manifest.json

   Replace the first path with your own Japanese ROM's path.
   Keep the quotes. The original ROM is read only and is not overwritten.
   Patch to a local computer folder first, then copy the result to your
   flashcart if testing hardware. The verified patcher uses a hard link
   when publishing its output, so patching directly onto FAT32 will fail.

macOS/Linux: use python3 instead of py in both commands.

The patcher checks the original ROM, patch and final ROM hashes. If the
input is rejected, do not bypass the check: record your dump's SHA256 and
report it. Only the exact base below has been verified.

Required original ROM size: {source.stat().st_size} bytes
Required original SHA256:
{manifest['patch_input']['sha256']}

HOW TO PLAY
Open {LABEL}.nds in your DS emulator, or copy the patched file to your
existing compatible hardware setup. This build was smoke-tested in
melonDS 1.1; other emulators and hardware still need testing.

Back up your existing battery save before testing. Start a fresh New Game
for a clean test. If checking an existing save, use a COPY and give the
.sav file the same basename as this .nds. Avoid save states from other builds.

WHAT IS INCLUDED
- Current English story/event text and approved translated artwork.
- Original dialogue font; original scenery-sign graphics.
- User-approved title/gallery artwork and FAST skipping indicator.
- Timed English subtitles in all 22 movies, including opening lyrics.

TEST BUILD LIMITS
The translation used machine translation and AI assistance with subsequent
correction. Movie text is based on local Japanese speech recognition and
contextual translation; it has not had a complete bilingual listening pass.
Please treat this as a test candidate, not a finished release.

Read TEST_CHECKLIST.md and use BUG_REPORT_TEMPLATE.txt for feedback.
Send reports back to the person who gave you this package. Include this
version name, emulator/hardware, reproduction steps and screenshots.
Do not attach your ROM when reporting a problem.
''',encoding='utf-8')
    (release/'TEST_CHECKLIST.md').write_text('''# Tester checklist

Please include the build version in every report. A short, reproducible report
is more useful than simply saying something broke.

- Start a fresh New Game. Note any unexpected day jump or story transition.
- Play dialogue and choices: report clipped text, untranslated text, broken
  names/pronouns, unclear wording, wrong speakers and choices that malfunction.
- Save, reload, switch scenes and test normal progression on a route.
- Check AUTO and FAST behavior. The existing AUTO badge has a missing T
  crossbar; this is already known and was not changed for this build.
- Watch movies through to the end. Check subtitle timing, readability,
  missing/wrong lines, colors, sound, smooth playback and return to the game.
- Skip a movie, replay it and revisit it through the gallery when available.
- Bilingual reviewers: prioritize the opening's final lyrics (about 54-70s),
  clip 12's shouted lines (about 18-26s), and clip 15's pauses/admission.
- Japanese writing embedded inside the original animation and the original
  scenery signs has not been redrawn. Gallery caption art is unchanged.
- If testing hardware or another emulator, identify the device/version and
  report both successful playback and any failure.

## Already checked

All 22 replacement movies decode with their original frame timing and
keyframes, and their decoded audio matches the originals exactly. Only the
22 movie files differ from the preceding FAST build. The real opening
displayed subtitles and returned to the title screen in melonDS 1.1.
Other movies have not all been played through inside the game.
''',encoding='utf-8')
    (release/'BUG_REPORT_TEMPLATE.txt').write_text(f'''Build version: {LABEL}
Emulator + version / hardware + flashcart:
Fresh New Game or existing battery save:
Route / chapter / day / location:
Movie number + approximate timestamp (if relevant):

What happened:
What you expected:
Steps to reproduce:
1.
2.
3.

Exact English line (if relevant):
Suggested correction + Japanese explanation (if available):
Screenshot / short clip filename:
Does it happen every time?:

Attach a screenshot or short capture if helpful. Do not attach a ROM.
''',encoding='utf-8')
    (release/'requirements.txt').write_text('bsdiff4==1.2.6\n')
    checks=[]
    for path in sorted(release.iterdir()): checks.append(f'{builder.sha256(path)}  {path.name}')
    (release/'SHA256SUMS.txt').write_text('\n'.join(checks)+'\n')
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as output:
        for path in sorted(release.iterdir()): output.write(path,f'{LABEL}/{path.name}')
    with zipfile.ZipFile(archive) as check:
        assert check.testzip() is None
        assert len(check.namelist())==8
        assert not any(n.lower().endswith(('.nds','.mods','.sav','.wav','.mp4')) for n in check.namelist())
    print(json.dumps(dict(zip=str(archive),bytes=archive.stat().st_size,sha256=builder.sha256(archive),
                          patch_roundtrip=True,contains_rom=False),indent=2),flush=True)


if __name__=='__main__': main()
