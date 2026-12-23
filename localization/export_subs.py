"""List every movie subtitle: localization/subs_en.txt, "movie|kind|index|speaker|Japanese|English"."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
out = []
for i in range(1, 23):
    d = json.loads((ROOT / f'subtitles/movies/{i:02}.draft.json').read_text(encoding='utf-8'))
    for kind in ('cues', 'captions'):
        for n, c in enumerate(d.get(kind, [])):
            out.append('|'.join([f'{i:02}', kind[:3], str(n), c.get('speaker', ''), c.get('japanese', '').replace('\n', ' '), c['english'].replace('\n', '\\n')]))
(ROOT / 'localization/subs_en.txt').write_text('\n'.join(out) + '\n', encoding='utf-8')
