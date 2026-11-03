# Timed subtitles for in-game movies

## Full candidate — October 21, 2026

The user approved the clip 06 pilot. All 22 clips now have timed English subtitles in the same style: 269 cues, including opening-song lyrics. Each replacement has passed exact frame/timing/keyframe checks, decoded-audio PCM identity checks and two video decoder passes. Native-size comparison sheets retain closely matching colors. Editable cues and remaining listening-review notes are in `subtitles/movies/REVIEW_NOTES.md`; the local review player is `work/video_subtitles/review.html`.

The full ROM is `build/ouran-subtitles-20261021/ouran-subtitles-20261021.nds`. Movie 01 is the real opening again. The build checks every non-movie game file and ARM9/ARM7 against the FAST parent, retaining the original font, scenery signs and user title/gallery assets. Previous ROMs and original movies are unchanged. Final editorial listening review remains, particularly the opening's last lyric and clip 12's shouted lines.

Full-candidate runtime check: the real opening 01 showed English lyrics during animated playback at 60/60 in melonDS 1.1, then naturally returned to the user title screen. Evidence: `audit/2026-10-21-video/melonds-full-subtitles-opening.png` and `melonds-full-subtitles-complete.png`. The other clips passed decode/audio checks but were not individually played through in the game.

The extraction tool now includes `tools/patch_movie_demux.py`: retail SX audio tails must not be guessed to contain an experimental size suffix. That upstream heuristic caused intermittent truncated video/audio. The corrected tool decoded all retail sources without errors; five affected review copies were replaced. Exact PCM matching rebased authored cue times where necessary. See `timing-corrections.json` and per-movie verification reports.

## Confirmed locally

There are 22 `data/movie/01.mods` through `22.mods` MobiClip videos, all 256x192, totaling about 20.36 minutes. `01.mods` has 1,154 frames and lasts about 77.01 seconds at approximately 14.985 fps. Frame rates and durations must be read per file rather than assumed.

The existing translated movie-caption PNGs label gallery entries; they do not provide dialogue subtitles during movie playback.

The installed stock FFmpeg can recognize the videos. It has no MobiClip encoder. Its MODS demuxer exposes video only: ffprobe finding zero audio streams is not proof that the game movies contain no audio. The first file's header includes nonzero audio-related data. Recover and verify audio using a decoder with MODS audio support, or capture synchronized playback if necessary, before transcribing.

## Proposed workflow

### First working prototype (October 21)

Clip 06 (Black Honey, 327 frames, about 21.82 seconds) now has seven draft English subtitle cues. Japanese ASR drafts from the small and medium Whisper models are saved locally, with contextual spelling/name corrections recorded in `subtitles/movies/06.draft.json`. Those corrections and English lines still need listening review. ASS source: `subtitles/movies/06.draft.ass`.

The codec tools were compiled from the Mobipeg and modified x264 sources, isolated from the system FFmpeg. The binary provenance is in `work/video_subtitles/bin/*commit.txt`. The minimal build must enable both the libx264 encoder and the MO muxer in addition to Mobiclip/MODS because this fork's objects share implementations. The stock video-only decode misses embedded stereo SX audio; the custom decode recovers it.

The working prototype burns subtitles into RGB frames, converts them to the codec's YCgCo planes, and encodes video at QP 8. It then preserves the original compressed SX audio frame by frame, including block counts, reset words, and codebooks. Video keyframes must exactly match the original audio reset points. All chunks are padded to four-byte alignment after the original audio bytes. The original frame count, dimensions, fixed-point frame rate, audio codec, channels, and sample rate are retained. Independent decode returned all 327 frames and bit-identical decoded audio (1,047,424 stereo sample frames at 48 kHz). The earlier PCM experiment is not the working prototype.

Runtime test in melonDS 1.1 succeeded: English captions were visible on the upper screen during animated playback, natural completion returned to the title, and resetting/replaying then touching Exit also returned to the title. The emulator reported 60/60. Evidence: `audit/2026-10-21-video/melonds-subtitles.png` and `melonds-after-subtitles.png`. This does not establish final translation accuracy or a listening review of lip-sync.

- Review video: `work/video_subtitles/06/encoded-subtitle-preview.mp4`.
- Encoded movie: `work/video_subtitles/06/subtitled-original-audio.mods`.
- Isolated test ROM: `build/ouran-subtitle-test-20261021/ouran-subtitle-test-20261021.nds`.
- Test notes and manifest are beside that ROM. It intentionally substitutes clip 06 for opening slot 01, leaving every other game file identical to the FAST build. The normal ROM and original movies are untouched.

Reproduction commands (from the project root; outputs are protected from accidental overwrite):

```powershell
wsl bash /mnt/d/amanda/tools/setup_video_tools.sh
python -m pip install --target work/video_subtitles/python faster-whisper==1.2.1
python tools/movie_subtitles.py decode 06
python tools/transcribe_movie.py 06 --model small
python tools/transcribe_movie.py 06 --model medium
python tools/movie_subtitles.py export 06 --cues subtitles/movies/06.draft.json
python tools/movie_subtitles.py preview 06 --subtitles subtitles/movies/06.draft.ass
python tools/encode_subtitled_movie.py 06
python tools/build_subtitle_test_rom.py
```

The following proposed workflow and first-pilot notes are retained as development history. The full candidate above supersedes the pilot-only status.

1. Extract a review copy of each movie with its original Japanese audio. Preserve dimensions, frame count, timing, and a hash of the untouched source.
2. Transcribe the actual Japanese speech, identify speakers from context, translate, and review the meaning. Automatic transcription can draft the text but must be checked against the audio. Existing script lines may help only after confirming they actually match the clip.
3. Store each subtitle as source Japanese, reviewed English, movie ID, start/end times, and preferably start/end frame numbers. ASS or SRT can be used for editing; maintain the source transcription as well.
4. Time cues to spoken phrases and scene cuts. Keep lines short enough to read at 256x192, usually no more than two lines, with a dark outline and a safe margin. Preview at native size. Include meaningful speech and decide separately whether opening-song lyrics need translation.
5. First prove one short, representative clip end to end. Burn the reviewed subtitle text into the frames, re-encode to compatible MODS, preserve audio and exact playback duration, install in an isolated test ROM, and test playback, audio synchronization, colors, frame rate, skipping, and return to gameplay. Decode the replacement independently for comparison.
6. Only after that test passes, repeat for all clips, rebuild, and play through each one.

## How to display subtitles inside the ROM

**First route to test: subtitles burned into replacement MODS movies.** This gives anime-style text over the picture without requiring the game to read SRT files. The open-source `quatric/mobipeg` project documents DS MODS video/audio encoding and decoding, using its modified x264 library. Compatibility with this game's player is not yet tested. Do not assume ordinary FFmpeg or an MP4 renamed to MODS will work. Re-encoding can affect image quality, so compare against the source before scaling up.

**Alternative: patch the game's movie player to draw a subtitle overlay.** Keep original video/audio data and render cues against the movie's actual frame counter. This requires ARM9/player reverse engineering, available graphics resources, and correct behavior for skip/pause/replay/end-of-video. It may preserve video quality better, but feasibility and effort are not established. Copying an SRT beside a movie alone does not add subtitle support.

Recommendation: prepare reviewed, timed cues independently of the rendering method, and validate one MODS replacement first. If encoding compatibility or image quality is unacceptable, investigate the frame-synchronized overlay.

## Sources checked October 21, 2026

- FFmpeg MODS demuxer source: https://ffmpeg.org/doxygen/trunk/mods_8c_source.html
- Mobipeg source and build instructions: https://github.com/quatric/mobipeg
- Older MobiclipDecoder: https://github.com/Gericom/MobiclipDecoder (supports DS MODS decoding; its README lists encoding as unfinished).

Original game movies and the normal FAST ROM remain unchanged. Only the isolated prototype ROM contains a replacement movie.
