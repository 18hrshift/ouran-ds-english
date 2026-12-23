"""python localization/fixline.py fr key "new text" [key "text" ...] -> replace translations by key"""
import sys
from pathlib import Path
d = Path(__file__).parent / sys.argv[1]
fix = dict(zip(sys.argv[2::2], sys.argv[3::2]))
for p in sorted(d.glob('tr_*.tsv')):
    rows = [l.split('\t', 1) for l in p.read_text(encoding='utf-8').splitlines()]
    if any(k in fix for k, _ in rows):
        p.write_text(''.join(f'{k}\t{fix.get(k, t)}\n' for k, t in rows), encoding='utf-8')
