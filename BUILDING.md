# Building locally

The current player package is `ouran-english-beta1-20261217-r9-1.zip` on GitHub
Releases. The recorded command below is from revision 5; later revisions use the
same builder with more options (`python tools/build_candidate.py --help`).
Use the original dialogue font. The older narrow-font builds are historical.

## Requirements

Python 3.11+, packages from requirements.txt, and local ndstool. On Windows,
ndstool runs through WSL. Supply your own Japanese ROM and extracted game data.
Original fonts, artwork, movies, ROMs and prepared scaffolds are not distributed
in this repository. A source checkout alone is not a self-contained ROM build.

## Revision 5 build

The recorded build starts from the locally prepared revision 4 scaffold, which
contains approved artwork and all 22 subtitled movies:

```powershell
python tools/build_candidate.py --name 20261029-beta1-r5 --scaffold build/ouran-candidate-20261029-beta1-r4/ouran-candidate-20261029-beta1-r4.nds --font original --save-labels
```

Use a new name if those outputs already exist. The builder inserts both script
sets, verifies the original font and script pointers, applies guarded chapter
label edits and verifies the patch roundtrip. All 144 published script hashes
were compared to the original revision 5 candidate manifest before publication.

## Review and checks

```powershell
python -m unittest discover -s tests -v
python tools/build_review_packet.py --out-dir work/reviewer-current
python tools/layout_qa_report.py translated_sergio_playable_wrapped --font "Game Files/data/fonts/LD937714LD937742.NFTR" --out-prefix work/main-layout
python tools/layout_qa_report.py translated_scenes_sugoi --font "Game Files/data/fonts/LD937714LD937742.NFTR" --out-prefix work/event-layout
```

The original-font checker allows four dialogue lines, confirmed in melonDS.
Zero flags do not replace contextual bilingual review or route playthroughs.
See release/BETA_TESTING.md and subtitles/movies/REVIEW_NOTES.md.
