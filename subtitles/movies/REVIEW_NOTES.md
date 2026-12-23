# Full movie subtitle candidate — October 21, 2026

The user approved clip 06's subtitle appearance and playback. The full candidate uses that same 12px bold white text, black outline, bottom alignment, and two-line maximum for all 22 numbered movies. There are 269 cues including the opening-song lyrics. The opening occupies slot 01 again; the pilot's temporary 06-in-01 substitution is not used.

## Translation and timing review

English was translated from local Japanese Whisper medium and small transcriptions, with contextual corrections for names, homophones and grammar. This is an editorial review candidate, not a claim that a bilingual listener has checked all 20 minutes. Japanese in cue JSON is the ASR evidence for each interval, and can still contain recognition errors; the hand-authored English and timing are in `english-cues.tsv` (clip 06 retains its approved pilot JSON).

Priorities for a listening pass:

- **01, opening:** lyrics were missed by speech detection; separate passes without VAD recovered the song. Check the sung wording/timing, especially approximately 54–70 seconds. The final Japanese lyric has poor ASR recognition, and the English is a contextual draft. Music interjections such as "hey" are not captioned.
- **12, approximately 18–26 seconds:** the shouted teddy-bear/Usa-chan lines need a listener's check. Both independent passes agree on the main phrases, but shouting caused poor detection in the initial passes. The quieter dialogue at 35–61 seconds is included.
- **15:** confirm the deliberate pauses and the wording around Mori's admission. Corrected extraction restored audio missing from the first review copy; cue timing was rebased using matching PCM samples.
- Whole set: check speaker changes, reading speed and scene transitions in the review player. Nonverbal cries/yawns and incidental music are generally omitted.

These are spoken/sung subtitles over the existing animation. Japanese writing embedded in the original animation is not redrawn. Existing gallery caption artwork is unchanged.

## On-screen captions (November 18, 2026)

All 22 movies were scanned frame by frame for on-screen Japanese text. The 15 captions that carry a joke or story beat are now translated as subtitles in `onscreen-captions.tsv`, in movies 02, 03, 04, 09, 10, 12, 14, 17 and 20 (for example clip 03's uniform-price plate, clip 10's ハズレ "DUD" reveal and clip 12's closing そんなんでいいのか? punchline). They use the same font and outline in a separate Caption style at the top of the screen, or at the bottom (`|bottom`) when the Japanese itself is at the top and no dialogue overlaps. `tools/add_onscreen_captions.py` writes them into `NN.draft.json` under `captions` and re-exports the ASS; `compile_movie_cues.py` preserves them.

Deliberately not captioned: the opening's logo, staff credits and copyright (clip 01), clip 02's 800万えん (the dialogue says "eight million yen"), clip 09's イライラ sound-effect lines, and decorative English already in English. Clip 12's Mori line now ends with a period to match his deadpan delivery.

The previous encodes of the nine changed movies are kept in `work/video_subtitles/NN/before-captions-20261118/`.

## Technical validation

All 22 replacements retain the exact original frame count, dimensions, fixed-point frame rate, video-keyframe indices and per-frame audio-period counts. Original compressed SX audio bytes and codebooks are copied. Decoding the final replacements returns PCM identical to corrected decoding of each retail original. Both the custom and stock video decoders return every declared frame. Reports are under `work/video_subtitles/NN/verification.json`.

The upstream demuxer guessed an experimental audio-size suffix from arbitrary retail audio bytes, sometimes truncating video or skipping audio. `tools/patch_movie_demux.py` disables that guess for this project's retail SX inputs and always uses the private video decoder's actual consumed-byte boundary. The local patch and binary provenance are stored in `work/video_subtitles/bin`. All retail originals were decoded again with this fix and without decoder errors. Five initial review extractions were affected (02, 04, 12, 15, 18); their old outputs remain in `before-demux-fix` for traceability. `timing-corrections.json` records exact PCM matching used to rebase authored times where needed.

Re-encoding is lossy, although the comparison sheets show closely retained colors. Review MP4s are made from the custom decoder's RGB output; the stock converter does not support this codec's YCgCo-to-PNG conversion directly.

The build verifies that **only the 22 movie files differ** from the previous FAST ROM. ARM9/ARM7, every script, the original dialogue font, original scenery signs, user title/gallery art, gallery captions and AUTO badge are retained. The old AUTO T-crossbar issue remains logged separately.

Runtime: the full candidate's real opening 01 displayed English lyrics during animated playback at 60/60 in melonDS 1.1 and naturally returned to the title screen. Other movies have complete decode/audio checks, but individual in-game playthroughs remain. Screenshots are `melonds-full-subtitles-opening.png` and `melonds-full-subtitles-complete.png` in the video audit folder.

## Review files

- `work/video_subtitles/review.html`: local player for all 22 MP4 previews.
- `work/video_subtitles/NN/encoded-subtitle-preview.mp4`: individual review videos.
- `audit/2026-10-21-video/all-subtitles-1.png` through `all-subtitles-3.png`: original/subtitled native-size samples.
- `subtitles/movies/NN.draft.json` and `.ass`: editable cues and rendered subtitle source.
- `build/ouran-subtitles-20261021/manifest.json`: full ROM provenance and technical checks.

The original game movies and previous normal/pilot ROMs are not overwritten.
