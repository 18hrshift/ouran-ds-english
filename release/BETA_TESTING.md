# Beta 1 revision 5 testing

Build: `ouran-english-beta1-20261029-r5`. Report results through
https://github.com/18hrshift/ouranpublic-en/issues/new/choose .
Include build, emulator/browser version or hardware, route/chapter/day,
reproduction steps, and screenshots where helpful. Report successful runs too.
Do not upload ROMs, BIOS files, extracted movies, or emulator save states.

## Recorded coverage

32 Python and 11 JavaScript tests pass. Prior release evidence verifies
144 scripts / 74,007 pointers, both supported original input layouts,
desktop Chrome patching/downloads, original-font four-line dialogue, and one
existing battery save loading into the English prologue. These checks do not
establish full-game or hardware compatibility.

## Gameplay assignments

Each volunteer can claim a row in a GitHub issue. Record the exact ending
and choices reached; one completed route does not cover every ending.

| Area | Required checks | Status |
| --- | --- | --- |
| Fresh game | Opening, normal/skip progression, choices, save/restart/load | Full pass pending |
| Tamaki | Route, events/minigames, ending, saves at chapter transitions | Pending |
| Kyoya | Route, events/minigames, ending, saves at chapter transitions | Pending |
| Hikaru | Route, events/minigames, ending, saves at chapter transitions | Pending |
| Kaoru | Route, events/minigames, ending, saves at chapter transitions | Pending |
| Honey | Route, events/minigames, ending, saves at chapter transitions | Pending |
| Mori | Route, events/minigames, ending, saves at chapter transitions | Pending |
| Other endings | Identify exact ending and path; gallery unlock/replay | Pending |
| Existing saves | Copy battery save first; load, progress, save, restart/load | Prologue only verified |
| Hardware | Identify DS/flashcart/kernel; movies, controls, save/reload | Pending |
| Other emulators | Identify emulator/version; progression, audio, save/reload | Pending |
| Mobile browsers | Identify device/browser; patch, download ROM and ZIP | Pending |

## Bilingual and subtitle review

Review Japanese dialogue in context for meaning, names/pronouns, character
voice, choices, and textbox clipping. Record exact quoted text or source file/id.
The original font is intentional; remaining Japanese scenery signs, embedded
movie text, and original ending credits are disclosed limitations.

All 22 movies need individual in-game watch/skip/replay and return-to-game
checks. A bilingual listener should review wording, speaker changes, timing,
reading speed, and sound. Prioritize opening 01 at 54–70 seconds, shouted
Usa-chan dialogue in 12 at 18–26 seconds, and pauses/wording in 15.
Clip 06's appearance was owner-approved; this is not full listening coverage.

## Release triage

Treat reproducible crashes, progression blockers, save loss, incorrect output
hashes, and unusable downloads as urgent. Record translation/timing corrections
separately with their exact location. Retest fixes in a new revision; preserve
revision 5 and its checksum for comparison. Full coverage and contextual review
are required before claiming a fully reviewed 1.0.
