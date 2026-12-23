"""python localization/next_batch.py es 002 300 -> print the next untranslated dialogue lines (speaker|English) and save their keys"""
import subprocess, sys
from pathlib import Path
lang, n, size = sys.argv[1], sys.argv[2], int(sys.argv[3])
root = Path(__file__).resolve().parents[1]
subprocess.run([sys.executable, str(root / 'tools/localize_script.py'), 'export', lang], check=False)
rows = [l.split('\t') for l in (root / f'localization/{lang}/todo.tsv').read_text(encoding='utf-8').splitlines()]
rows = [r for r in rows if r[2] == 'Dialog'][:size]
(root / f'localization/{lang}/.keys_{n}').write_text('\n'.join(r[0] for r in rows), encoding='utf-8')
last = ''
for r in rows:
    if r[1] != last:
        print('==', r[1]); last = r[1]
    print(f'{r[3]}|{r[5]}')
