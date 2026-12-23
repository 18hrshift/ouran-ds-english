"""Package a verified beta and a browser-native, streamed patch. Never copies ROMs to the site."""
from __future__ import annotations

import argparse
import bz2
import gzip
import hashlib
import io
import json
from pathlib import Path
import shutil
import struct
import tempfile
import zipfile

import build_candidate as builder
from apply_verified_patch import apply
from make_input_layout import write_layout
from rom_verify import NitroRom
from patch_save_labels import patch_bytes as patch_save_label_bytes
from patch_arm9_touch_ui import patch_bytes as patch_arm9_touch_ui_bytes

ROOT = Path(__file__).resolve().parents[1]
# Other locally held dumps that must rebuild to the canonical input. Never shipped.
INPUT_CHECK_DUMPS = [ROOT / 'Game Files/Ouran Koukou Host Club DS (Japan).nds']
PART_BYTES = 8 * 1024 * 1024


def split_file(path, destination, prefix):
    destination.mkdir(parents=True, exist_ok=True)
    parts = []
    with path.open('rb') as source:
        for index in range(10000):
            body = source.read(PART_BYTES)
            if not body:
                break
            target = destination / f'{prefix}-{index:03}.part'
            target.write_bytes(body)
            parts.append({'path': f'assets/patch/{target.name}', 'bytes': len(body),
                          'sha256': hashlib.sha256(body).hexdigest()})
    return parts


def convert_stream(body, path):
    total = 0
    with bz2.BZ2File(io.BytesIO(body)) as source, path.open('wb') as raw:
        with gzip.GzipFile(filename='', mode='wb', compresslevel=6, mtime=0, fileobj=raw) as output:
            for chunk in iter(lambda: source.read(1024 * 1024), b''):
                total += len(chunk)
                output.write(chunk)
    return total


def package(args):
    candidate_path = Path(args.candidate_manifest).resolve()
    candidate = json.loads(candidate_path.read_text(encoding='utf-8'))
    target = ROOT / candidate['output_rom']['path']
    source = ROOT / candidate['patch_input']['path']
    patch = candidate_path.parent / candidate['patch']['path']
    for path, expected in [(target, candidate['output_rom']['sha256']),
                           (source, candidate['patch_input']['sha256']),
                           (patch, candidate['patch']['sha256'])]:
        if builder.sha256(path) != expected:
            raise ValueError(f'Build artifact changed: {path}')
    if not candidate['patch_roundtrip']:
        raise ValueError('Candidate did not pass patch roundtrip.')
    if candidate.get('dialogue_font', {}).get('mode') != 'original':
        raise ValueError('Player releases require the original dialogue font.')
    builder.assert_sources_unchanged(candidate['sources'], builder.DEFAULT_MAIN_JSON, builder.DEFAULT_SCENE_JSON)
    # The scaffold has the previously verified movie replacements and approved art.
    parent = NitroRom.read(ROOT / candidate['scaffold']['path'])
    packed = NitroRom.read(target)
    if set(parent.files) != set(packed.files):
        raise ValueError('Game file inventory changed.')
    changed = sorted(name for name in parent.files if parent.files[name] != packed.files[name])
    ui_fixes = candidate.get('ui_fixes')
    reviewed_ui = {item['path']: item for item in ui_fixes['files']} if ui_fixes else {}
    user_art = candidate.get('user_art')
    if user_art:
        if not user_art.get('roundtrip_verified'):
            raise ValueError('User artwork did not pass pixel roundtrip verification.')
        reviewed_ui.update({item['path']: item for item in user_art['files']})
    art_fixes = candidate.get('art_fixes')
    seen_fix_paths = set()
    if art_fixes:
        if not art_fixes.get('roundtrip_verified'):
            raise ValueError('Artwork corrections did not pass re-render verification.')
        for asset in art_fixes['assets']:
            for item in asset['files']:
                # Several cells of one file are installed in turn: check the
                # first input against the scaffold and the last output.
                first = reviewed_ui.get(item['path'])
                reviewed_ui[item['path']] = ({**item, 'input_sha256': first['input_sha256']}
                                             if first and first is not item and item['path'] in seen_fix_paths else item)
                seen_fix_paths.add(item['path'])
    public_user_art = ({**user_art, 'sources': [
        {key: value for key, value in source.items() if key != 'source_path'}
        for source in user_art['sources']]} if user_art else None)
    for name, item in reviewed_ui.items():
        if (hashlib.sha256(parent.files[name]).hexdigest() != item['input_sha256']
                or hashlib.sha256(packed.files[name]).hexdigest() != item['output_sha256']):
            raise ValueError(f'UI repair hash mismatch: {name}')
    if any(name not in reviewed_ui and (not name.startswith('scr/bin/') or not name.endswith('.bin')) for name in changed):
        raise ValueError(f'Unexpected non-script changes: {changed}')
    for offset in (0x20, 0x30):
        a, _, _, length = struct.unpack_from('<4I', parent.data, offset)
        b, _, _, new_length = struct.unpack_from('<4I', packed.data, offset)
        expected_code = parent.data[a:a+length]
        if offset == 0x20 and candidate.get('save_labels'):
            expected_code, label_report = patch_save_label_bytes(expected_code)
            # ndstool's unpacked arm9.bin includes a 12-byte footer outside
            # the executable length declared by the ROM header. Its full-file
            # hashes differ from this packed segment; compare the approved
            # edit list, then require every packed executable byte to match.
            if (label_report['labels'] != candidate['save_labels']['labels']
                    or label_report['method'] != candidate['save_labels']['method']):
                raise ValueError('Save-label edit report differs from the approved fixed-slot patch.')
        if offset == 0x20 and candidate.get('touch_ui'):
            expected_code, touch_report = patch_arm9_touch_ui_bytes(expected_code)
            if (touch_report['speaker_refs_total'] != candidate['touch_ui']['speaker_refs_total']
                    or touch_report['in_place_total'] != candidate['touch_ui']['in_place_total']):
                raise ValueError('Touch-UI edit report differs from the approved fixed-slot patch.')
        if length != new_length or expected_code != packed.data[b:b+new_length]:
            raise ValueError('Game executable changed.')
    movie_paths = [name for name in packed.files if name.startswith('movie/') and name.endswith('.mods')]
    if len(movie_paths) != 22:
        raise ValueError('Expected 22 movies.')
    release = ROOT / 'release' / args.label
    archive = release.with_suffix('.zip')
    if release.exists() or archive.exists():
        raise FileExistsError('Use a new release label; existing packages are preserved.')
    release.mkdir(parents=True)
    shutil.copy2(patch, release / f'{args.label}.bsdiff')
    shutil.copy2(ROOT / 'tools/apply_verified_patch.py', release / 'apply_patch.py')
    shutil.copy2(ROOT / 'ACKNOWLEDGEMENTS.md', release / 'ACKNOWLEDGEMENTS.md')
    (release / 'CREDITS.txt').write_text('''Ouran DS English fan translation

English patch, selected title artwork and project coordination: 18hrshift.
Original community project: Kari / Scarylyn.
Original extraction tool: jaga8285, with thanks to JJJewel and azerty1.

Machine translation and AI assistance were used, with subsequent corrections.
Complete bilingual review remains pending. See ACKNOWLEDGEMENTS.md for the
original project note. Game rights belong to their respective owners.
''', encoding='utf-8')
    manifest = {
        'version': args.label,
        'display_version': args.display_version,
        'status': 'Public beta; full bilingual review and route/hardware testing pending',
        'patch_input': {'game': 'Ouran High School Host Club DS (Japan)', 'game_code': 'COHJ',
                        'bytes': source.stat().st_size, 'sha256': builder.sha256(source)},
        'patch': {'path': f'{args.label}.bsdiff', 'bytes': patch.stat().st_size, 'sha256': builder.sha256(patch)},
        'output_rom': {'path': f'{args.label}.nds', 'bytes': target.stat().st_size, 'sha256': builder.sha256(target)},
        'movie_count': 22, 'subtitle_cues': 269, 'patch_roundtrip': True,
        'verification': candidate['verification'], 'changed_game_files_from_scaffold': changed,
        'scaffold': candidate['scaffold'],
        'dialogue_font': candidate['dialogue_font'], 'ui_fixes': ui_fixes, 'user_art': public_user_art, 'art_fixes': art_fixes,
        'save_labels': candidate.get('save_labels'),
        'touch_ui': candidate.get('touch_ui'),
        'banner': candidate.get('banner'),
        'preserved': 'All unlisted game files match the scaffold. ARM9 edits cover the recorded save labels, touch dialogue, speaker references and interface text. ARM7 is unchanged.',
        'testing_limits': ['No fresh full-game playthrough or hardware test.', 'Complete contextual bilingual script review pending.',
                           'Complete bilingual listening review of subtitles pending.', 'Some scenery, movie text and ending credits remain Japanese.',
                           'Full route/save compatibility coverage remains incomplete.'],
        'feedback_url': args.feedback_url or None,
        'feedback_email': args.feedback_email or None,
    }
    # Any complete dump is rebuilt into the canonical input; see make_input_layout.py.
    layout_path = release / 'input-layout.json'
    checks = [path for path in INPUT_CHECK_DUMPS if path.exists()]
    layout = write_layout(source, layout_path, checks)
    if not layout['secure_area_variants']:
        raise ValueError('No verified encrypted-secure-area mask; run tools/make_secure_area_mask.py')
    manifest['input_layout'] = {'path': layout_path.name, 'bytes': layout_path.stat().st_size,
                                'sha256': builder.sha256(layout_path), 'checked_other_dumps': len(checks),
                                'encrypted_secure_area_variants': len(layout['secure_area_variants']),
                                'rule': 'Every game part must match the canonical dump; packaging may differ.'}
    (release / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    (release / 'requirements.txt').write_text('bsdiff4==1.2.6\n', encoding='utf-8')
    (release / 'START_HERE.txt').write_text(f'''OURAN DS ENGLISH TRANSLATION — PUBLIC BETA 1
Build: {args.label}

EASIEST WAY TO PATCH
{args.site_url}
Use the project's browser patcher. Select your own unmodified Japanese .nds,
create the English ROM, then save it and open it in your emulator.
ROM processing stays on your device. No ROM or BIOS is included in this ZIP.

OFFLINE FALLBACK (Python 3)
Extract the ZIP first. Open a terminal inside the extracted folder.
Windows:
  py -m pip install bsdiff4==1.2.6
  py apply_patch.py "C:\\path\\to\\Japanese.nds" "{args.label}.nds" --manifest manifest.json
macOS / Linux:
  python3 -m pip install bsdiff4==1.2.6
  python3 apply_patch.py "/path/to/Japanese.nds" "{args.label}.nds" --manifest manifest.json

The patcher checks the original, patch and finished game. It will not
overwrite an existing output. Your original is read only. FAT32 output is
supported. Enough free space is required for temporary files and the output.

SUPPORTED INPUT
Any complete, unmodified dump of the Japanese game (game code COHJ, revision 0):
full-size or trimmed, any padding, any file layout, with or without the
cartridge signature fields. The patcher checks every game file against the
verified Japanese release and rebuilds the canonical ROM:
  {source.stat().st_size:,} bytes, SHA-256 {manifest['patch_input']['sha256']}
Modified, damaged or unrecognized encrypted dumps are refused, with a list of the parts
that differ. Never bypass a failed check; never send your ROM in a report.

PLAY
Download melonDS from https://melonds.kuribo64.net/downloads.php and open the
patched .nds, or copy the file to your compatible hardware setup.
Back up battery saves first. Start a fresh New Game for clean beta testing.
For an existing battery save, use a copy with the same basename as the ROM.
Compatibility has not been fully tested. Avoid save states from other builds.

BETA LIMITS
This build incorporates current script corrections and all 22 subtitled movies.
Machine translation and AI assistance were used with subsequent corrections.
Complete bilingual script/listening review and route/hardware testing remain.
Some scenery signs, movie text and ending credits remain Japanese.
The reported opening calendar jump is
considered likely original behavior after the player's original-ROM comparison.

Read TEST_CHECKLIST.md. Use BUG_REPORT_TEMPLATE.txt and attach screenshots if
helpful. Report at {args.feedback_url or 'the project maintainer'}.
{('Public contact: ' + args.feedback_email) if args.feedback_email else ''}
This is an unofficial fan project; game rights belong to their owners.
''', encoding='utf-8')
    (release / 'TEST_CHECKLIST.md').write_text('''# Public beta checklist

- Record build, emulator version or hardware, route, chapter, day and location.
- Start a fresh New Game; test normal and skipped prologue progression.
- Exercise choices, minigames, events, every route and ending, save and reload.
- Check dialogue clipping, wrong names/pronouns and wording against Japanese.
- Watch, skip and replay movies; check sound, timing and return to gameplay.
- Prioritize opening lyrics at 54–70s, clip 12 at 18–26s and clip 15's pauses.
- Report hardware and other-emulator successes as well as failures.
- The original-like calendar jump is not an open localization defect.
- Known: untranslated scenery/movie text/credits, incomplete editorial review.

## Checks performed for this build

All 144 scripts / 74,007 pointers verified independently after insertion.
ROM header/FNT/FAT parsed; assets and executables preserved from the recorded
scaffold except listed scripts, verified artwork and recorded display labels. Original dialogue
font verified. Standard BSDIFF application reproduces the output.
Browser patching and input-padding tests are recorded separately in release QA.
Prior subtitle candidate: all 22 movie frame/audio checks and opening playback
in melonDS 1.1. No fresh full-game playthrough is implied by these checks.
''', encoding='utf-8')
    (release / 'BUG_REPORT_TEMPLATE.txt').write_text(f'''Build: {args.label}
Emulator + version / hardware:
Fresh New Game or existing battery save:
Route / chapter / day / location:
Movie number + approximate timestamp:

What happened:
What you expected:
Steps to reproduce:
1.
2.
3.

Exact line / suggested correction / Japanese explanation:
Screenshot filename (attach separately):
Does it happen every time?:

Send to: {args.feedback_url or 'the project maintainer'}
{args.feedback_email or ''}
Please do not attach a ROM.
''', encoding='utf-8')
    (release / 'SHA256SUMS.txt').write_text(''.join(f'{builder.sha256(p)}  {p.name}\n' for p in sorted(release.iterdir())), encoding='utf-8')
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as output:
        for path in sorted(release.iterdir()):
            output.write(path, f'{args.label}/{path.name}')
    with zipfile.ZipFile(archive) as check:
        if check.testzip() is not None or any(n.lower().endswith(('.nds', '.srl', '.sav', '.mods', '.nftr', '.mp4')) for n in check.namelist()):
            raise ValueError('Archive failed integrity or no-ROM check.')
    site = Path(args.site_dir).resolve()
    destination = site / 'dist/assets/patch'
    if destination.exists():
        raise FileExistsError('Browser patch parts already exist; use a clean destination.')
    work = ROOT / 'work' / args.label
    work.mkdir(parents=True, exist_ok=True)
    raw = patch.read_bytes()
    if raw[:8] != b'BSDIFF40':
        raise ValueError('Unsupported binary patch.')
    control_size, diff_size, target_size = struct.unpack_from('<3q', raw, 8)
    if target_size != target.stat().st_size or min(control_size, diff_size) < 0:
        raise ValueError('Invalid BSDIFF header.')
    blocks = {'control': raw[32:32+control_size], 'diff': raw[32+control_size:32+control_size+diff_size],
              'extra': raw[32+control_size+diff_size:]}
    streams = {}
    for name, body in blocks.items():
        compressed = work / f'{name}.gz'
        length = convert_stream(body, compressed)
        streams[name] = {'bytes': length, 'parts': split_file(compressed, destination, name)}
    shutil.copyfile(layout_path, site / 'dist/input-layout.json')
    web_manifest = dict(manifest)
    web_manifest['web_patch'] = {'format': 'ouran-bsdiff-gzip-v1', 'streams': streams}
    shutil.copy2(layout_path, site / 'dist' / layout_path.name)
    web_manifest['offline_archive'] = {'path': archive.name, 'bytes': archive.stat().st_size,
                                       'sha256': builder.sha256(archive), 'parts': split_file(archive, destination, 'offline')}
    (site / 'dist/manifest.json').write_text(json.dumps(web_manifest, indent=2) + '\n', encoding='utf-8')
    # Verify the shipped offline patcher independently, not just the builder helper.
    with tempfile.TemporaryDirectory(prefix='offline-check-', dir=work) as check_dir:
        checked = Path(check_dir) / 'verified.nds'
        apply(source, checked, release / 'manifest.json')
        offline_roundtrip = builder.sha256(checked) == builder.sha256(target)
        for index, dump in enumerate(checks):
            other = Path(check_dir) / f'other-{index}.nds'
            apply(dump, other, release / 'manifest.json')
            offline_roundtrip = offline_roundtrip and builder.sha256(other) == builder.sha256(target)
    result = {'archive': str(archive), 'archive_sha256': builder.sha256(archive), 'contains_rom': False,
              'offline_roundtrip': offline_roundtrip,
              'preserved_movies': len(movie_paths), 'changed_game_files': changed,
              'browser_validation': 'pending'}
    (work / 'package-verification.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-manifest', required=True)
    parser.add_argument('--label', default='ouran-english-beta1-20261027')
    parser.add_argument('--display-version', default='Beta 1 · October 27, 2026')
    parser.add_argument('--site-dir', default=str(ROOT / 'sites/ouran-english-beta-publish'))
    parser.add_argument('--feedback-url')
    parser.add_argument('--feedback-email')
    parser.add_argument('--site-url', default='https://ouran.18hrshift.com')
    package(parser.parse_args())
