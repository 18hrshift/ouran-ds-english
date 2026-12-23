# Current package and source

Player release: `ouran-english-beta1-20261217-r9-1.zip` from GitHub Releases.
It contains the verified patch, input layout, Python patcher,
manifest/checksums, instructions, test checklist and credits. No ROM is included.
The original dialogue font is used. Old narrow-font patches are historical.

Current source includes the 144 main/event JSON scripts used in Beta 1 revision
9.1, six AI translations of them (see localization/README.md), subtitle cues,
tools and tests. The review files show the same 9.1 text.
The reviewer CSV contains 22,330 dialogue, choice and chapter-name rows.

ROMs, saves, extracted fonts, game artwork, local builds and dependencies are
excluded from the current tree. Earlier Git history still contains previously
bundled artwork.

See BUILDING.md for local build dependencies and scaffold requirements. Source
alone does not supply the original game or previously prepared artwork/movie
scaffolds; those must be supplied locally. The release ZIP is the player artifact.
