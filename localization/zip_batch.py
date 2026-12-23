"""python localization/zip_batch.py es 001  -> joins .keys_001 + .text_001 into tr_001.tsv (line counts must match)"""
import sys
from pathlib import Path
d = Path(__file__).parent / sys.argv[1]
n = sys.argv[2]
k = (d / f'.keys_{n}').read_text(encoding='utf-8').split()
t = (d / f'.text_{n}').read_text(encoding='utf-8').splitlines()
assert len(k) == len(t), f'{len(k)} keys, {len(t)} lines'
(d / f'tr_{n}.tsv').write_text(''.join(f'{a}\t{b}\n' for a, b in zip(k, (x.replace('\\\\n', '\\n') for x in t))), encoding='utf-8')
print(len(k), 'lines')
