"""Remove ambiguous SX suffix guessing for retail movie extraction.

An arbitrary audio tail can look like the experimental encoder's size suffix.
For codec 1, determine the boundary by decoding every video frame instead.
This project only reads/repackages retail SX movies, never suffix-muxed SX.
"""
from pathlib import Path
import sys

path=Path(sys.argv[1])
source=path.read_text()
old='if (stored_asize > 0 && spad <= 3 && stored_asize + spad + 4 <= (int)size) {'
new='if (0) { /* Ouran retail SX: always use the private video decoder; no guessed suffix. */'
if new not in source:
    if source.count(old)!=1: raise ValueError('unexpected SX suffix code')
    source=source.replace(old,new)
    path.write_text(source)
