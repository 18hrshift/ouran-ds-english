#!/usr/bin/env python3
"""Translate the finished English script into another language.

  export LANG            write localization/LANG/todo.tsv: untranslated unique lines, story order
  build LANG OUTDIR      write game-ready JSON (main/ and scenes/) using translations*.tsv
  status LANG            progress

Translations live in localization/LANG/tr_*.tsv as "key<TAB>text" (UTF-8, normal accents).
A key is a hash of type + Japanese + English, so every repeat of a line shares one
translation and any change to the English makes the line show up again as untranslated.
Text is wrapped to the dialogue box here; never put line breaks in plain dialogue.
Lines holding format codes (#Pos, #Scale...) are overlays: "\\n" in them is kept.
"""
import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

from accent_font import encode

ROOT = Path(__file__).resolve().parents[1]
SETS = {'main': ROOT / 'translated_sergio_playable_wrapped', 'scenes': ROOT / 'translated_scenes_sugoi'}
VISIBLE = ('Dialog', 'Speaker', 'Choice', 'Chapter name')
COLS, ROWS = 32, 4


def key_of(kind, jp, en):
    return hashlib.sha1(f'{kind}\0{jp}\0{en}'.encode()).hexdigest()[:8]


def entries(doc):
    """Yield (pointer, type, full Japanese, English, speaker) for each displayed line."""
    ps = doc['pointers']
    speaker = ''
    i = 0
    while i < len(ps):
        p = ps[i]
        kind = p['Type']
        en = p.get('New Text') or ''
        if kind in VISIBLE and en.strip() and not p.get('_force_empty'):
            jp, j = p['Original Text'], i + 1
            while j < len(ps) and ps[j]['Type'] == kind and ps[j].get('_force_empty'):
                jp += ps[j]['Original Text']
                j += 1
            if kind == 'Speaker':
                speaker = en
            yield p, kind, jp, en, speaker if kind == 'Dialog' and jp.lstrip('\u3000')[:1] in '「『（' else ''
        i += 1


def documents():
    for name, folder in SETS.items():
        for path in sorted(folder.glob('*.json')):
            yield name, path, json.loads(path.read_bytes().decode('cp932'))


def load(lang):
    out = {}
    for path in sorted((ROOT / 'localization' / lang).glob('tr_*.tsv')):
        for n, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            if line.strip():
                key, sep, text = line.partition('\t')
                if not sep or len(key) != 8 or not text.strip():
                    raise SystemExit(f'{path.name}:{n}: bad line {line!r}')
                out[key] = text.strip()
    return out


def wrap(text):
    lines, cur = [], ''
    glued = re.sub(r' (?=[!?:;]+(?:[ "]|$))', '\u00a0', text)       # French "Quoi ?" stays on one row
    for word in glued.split(' '):
        if cur and len(cur) + 1 + len(word) > COLS:
            lines.append(cur)
            cur = word
        else:
            cur = f'{cur} {word}' if cur else word
    return [line.replace('\u00a0', ' ') for line in lines + [cur]]


def render(kind, en, text):
    """Return (game text, problem or None)."""
    if '#' in en or '\\n' in text:
        body = text.replace('\\n', '\n')
        if sorted(x for x in body.split('#')[1:] and [c.split(']')[0] for c in body.split('#')[1:]]) != \
           sorted(x for x in en.split('#')[1:] and [c.split(']')[0] for c in en.split('#')[1:]]):
            return body, 'format codes differ'
        return body, None
    if kind != 'Dialog':
        limit = {'Choice': 30, 'Speaker': 16}.get(kind, 40)
        return text, f'{len(text)} > {limit}' if len(text) > limit else None
    lines = wrap(text)
    if max(map(len, lines)) > COLS + 1 or len(lines) > ROWS:
        return '\n'.join(lines), f'{len(lines)} lines'
    return '\n'.join(lines), None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('action', choices=['export', 'build', 'status'])
    ap.add_argument('lang')
    ap.add_argument('outdir', nargs='?')
    a = ap.parse_args()
    tr = load(a.lang)
    seen, todo, total, missing, problems = {}, [], 0, 0, []
    out = Path(a.outdir) if a.outdir else None
    for name, path, doc in documents():
        for p, kind, jp, en, speaker in entries(doc):
            total += 1
            k = key_of(kind, jp, en)
            if k not in seen:
                seen[k] = en
                if k not in tr:
                    todo.append([k, path.stem, kind, speaker, jp, en.replace('\n', '\\n' if '#' in en else ' ')])
            if k in tr:
                text, bad = render(kind, en, tr[k])
                if bad:
                    problems.append((path.stem, k, bad, tr[k]))
                p['New Text'] = encode(text)
            else:
                missing += 1
        if a.action == 'build':
            (out / name).mkdir(parents=True, exist_ok=True)
            (out / name / path.name).write_bytes(json.dumps(doc, ensure_ascii=False, indent=4).encode('cp932'))
    print(f'{len(seen) - len(todo)}/{len(seen)} unique lines translated; {missing}/{total} displayed lines still English')
    for row in sorted(set(problems))[:60]:
        print('PROBLEM', *row)
    if a.action == 'export':
        dest = ROOT / 'localization' / a.lang
        dest.mkdir(parents=True, exist_ok=True)
        with (dest / 'todo.tsv').open('w', encoding='utf-8', newline='') as f:
            csv.writer(f, delimiter='\t', quoting=csv.QUOTE_NONE, quotechar=None, escapechar='\\', lineterminator='\n').writerows(todo)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
