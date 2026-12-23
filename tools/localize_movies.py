#!/usr/bin/env python3
"""Burn another language's subtitles into the 22 movies, with the English pipeline's timing and checks.

Text: localization/<lang>/subs.txt, one line per line of localization/subs_en.txt ('\\n' = line break).

    python tools/localize_movies.py <lang> [--check] [NN ...]
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGLISH = ROOT / 'work/video_subtitles'
MOVIES = [f'{n:02}' for n in range(1, 23)]


def work(lang):
    return ROOT / f'work/video_subtitles_{lang}'


def texts(lang):
    keys = (ROOT / 'localization/subs_en.txt').read_text(encoding='utf-8').splitlines()
    lines = (ROOT / f'localization/{lang}/subs.txt').read_text(encoding='utf-8').splitlines()
    if len(keys) != len(lines):
        raise SystemExit(f'{len(lines)} lines, expected {len(keys)}')
    return {tuple(k.split('|')[:3]): t.strip().replace('\\n', '\n') for k, t in zip(keys, lines)}


def check(table):
    from PIL import ImageFont
    font = ImageFont.truetype(str(ROOT / 'art_work/fonts/DejaVuSansCondensed-Bold.ttf'), 12)
    bad = 0
    for key, text in table.items():
        rows = text.split('\n')
        if not text or len(rows) > 2 or any(font.getlength(r) > 240 for r in rows):
            bad += 1
            print(*key, [round(font.getlength(r)) for r in rows], text.replace('\n', '\\n'))
    return bad


def install(movie_dir, lang):
    for m in MOVIES:
        folder = work(lang) / m
        body = (folder / 'subtitled-original-audio.mods').read_bytes()
        report = json.loads((folder / 'verification.json').read_text())
        if report['replacement_sha256'] != hashlib.sha256(body).hexdigest() or \
           report['subtitle_ass_sha256'] != hashlib.sha256((folder / 'preview.ass').read_bytes()).hexdigest():
            raise ValueError(f'{lang} movie {m} does not match its verification')
        (Path(movie_dir) / f'{m}.mods').write_bytes(body)


def main():
    lang, *rest = sys.argv[1:]
    table = texts(lang)
    if check(table):
        raise SystemExit('fix the lines above')
    if '--check' in rest:
        return
    from movie_subtitles import export
    out = work(lang)
    out.mkdir(exist_ok=True)
    if not (out / 'bin').exists():
        shutil.copytree(ENGLISH / 'bin', out / 'bin')
    for m in rest or MOVIES:
        data = json.loads((ROOT / f'subtitles/movies/{m}.draft.json').read_text(encoding='utf-8'))
        for kind in ('cues', 'captions'):
            for i, cue in enumerate(data.get(kind, [])):
                cue['english'] = table[m, kind[:3], str(i)]
        folder = out / m
        folder.mkdir(exist_ok=True)
        for name in ('decoded.nut', 'japanese.wav'):
            if not (folder / name).exists():
                os.link(ENGLISH / m / name, folder / name)
        draft = folder / 'preview.json'
        draft.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
        old = (folder / 'preview.ass').read_bytes() if (folder / 'preview.ass').exists() else None
        export(draft)
        if old != (folder / 'preview.ass').read_bytes():      # text changed: encode again
            for name in ('subtitled-original-audio.mods', 'subtitled-video-only.mods', 'verification.json'):
                (folder / name).unlink(missing_ok=True)
    env = dict(os.environ, OURAN_MOVIE_WORK=str(out.relative_to(ROOT)))
    subprocess.run([sys.executable, str(ROOT / 'tools/process_movie_batch.py'), *rest], env=env, check=True)
    for path in [*out.glob('*/*.yuv'), *out.glob('*/encoded-original-audio.wav')]:
        path.unlink()


if __name__ == '__main__':
    main()
