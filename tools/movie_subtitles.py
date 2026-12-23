"""Extract movie review media and render ASS subtitle previews.

Run setup_video_tools.sh in WSL first. Outputs are local game-derived media.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
from fractions import Fraction

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / os.environ.get("OURAN_MOVIE_WORK", "work/video_subtitles")   # localized movies: tools/localize_movies.py


def linux(path):
    path = Path(path).resolve()
    return f"/mnt/{path.drive[0].lower()}{path.as_posix()[2:]}"


def run(command):
    subprocess.run([str(x) for x in command], check=True)


def decode(movie):
    source = ROOT / f"Game Files/data/movie/{movie}.mods"
    folder = WORK / movie
    folder.mkdir(parents=True, exist_ok=True)
    tool = WORK / "bin/mobipeg-ffmpeg"
    raw = folder / "decoded.nut"
    if raw.exists():
        raise FileExistsError(f"Review media already exists: {raw}")
    run(["wsl", linux(tool), "-nostdin", "-v", "warning", "-i", linux(source),
         "-map", "0:v:0", "-map", "0:a:0", "-c:v", "rawvideo", "-pix_fmt", "rgb24",
         "-c:a", "pcm_s16le", "-f", "nut", linux(raw)])
    run(["ffmpeg", "-nostdin", "-v", "warning", "-i", raw, "-map", "0:a:0",
         "-c:a", "pcm_s16le", folder / "japanese.wav"])
    run(["ffmpeg", "-nostdin", "-v", "warning", "-i", raw,
         "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac",
         "-b:a", "192k", folder / "review.mp4"])
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                            "-of", "json", str(raw)], capture_output=True, text=True, check=True)
    metadata = {"source": str(source.relative_to(ROOT)),
                "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "decoded": json.loads(probe.stdout), "translation_status": "not transcribed"}
    (folder / "source.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Review video and Japanese audio: {folder}")


def preview(movie, subtitles):
    folder = WORK / movie
    # Use a relative ASS path to avoid FFmpeg filter escaping of Windows drives.
    subtitles = Path(subtitles).resolve()
    local_ass = folder / "preview.ass"
    if local_ass.exists() and local_ass.resolve() != subtitles:
        raise FileExistsError(local_ass)
    local_ass.write_bytes(subtitles.read_bytes())
    subprocess.run(["ffmpeg", "-nostdin", "-v", "warning", "-i", "decoded.nut",
                    "-vf", "ass=preview.ass:fontsdir=../../../art_work/fonts", "-c:v", "libx264", "-crf", "16",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                    "subtitled-preview.mp4"], cwd=folder, check=True)


def export(cues):
    data = json.loads(Path(cues).read_text(encoding="utf-8"))
    fps = Fraction(data["fps"])
    previous_end = 0
    def timestamp(frame):
        cs = round(Fraction(frame, 1) / fps * 100)
        return f"{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}"
    lines = ["[Script Info]", "Title: Ouran movie subtitles - DRAFT", "ScriptType: v4.00+",
             "PlayResX: 256", "PlayResY: 192", "WrapStyle: 2", "ScaledBorderAndShadow: yes", "",
             "[V4+ Styles]", "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
             "Style: Default,DejaVu Sans Condensed,12,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,1,0,2,8,8,7,1",
             # Translated on-screen Japanese text (captions, title cards): same look, top of screen.
             "Style: Caption,DejaVu Sans Condensed,12,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,1,0,8,8,8,6,1",
             "Style: CaptionLow,DejaVu Sans Condensed,12,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,1,0,2,8,8,7,1", "",
             "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for cue in data["cues"]:
        start, end = cue["start_frame"], cue["end_frame"]
        if not previous_end <= start < end <= data["frame_count"]:
            raise ValueError("invalid or overlapping subtitle frame interval")
        previous_end = end
        text = cue["english"].replace("\n", r"\N")
        if len(cue["english"].splitlines()) > 2 or "{" in text or "}" in text:
            raise ValueError("subtitle exceeds two lines or contains ASS markup")
        lines.append(f"Dialogue: 0,{timestamp(start)},{timestamp(end)},Default,{cue['speaker']},0,0,0,,{text}")
    previous_end = 0
    for caption in data.get("captions", []):
        start, end = caption["start_frame"], caption["end_frame"]
        if not previous_end <= start < end <= data["frame_count"]:
            raise ValueError("invalid or overlapping on-screen caption interval")
        previous_end = end
        text = caption["english"].replace("\n", r"\N")
        if len(caption["english"].splitlines()) > 2 or "{" in text or "}" in text:
            raise ValueError("caption exceeds two lines or contains ASS markup")
        low = caption.get("position") == "bottom"
        if low and any(c["start_frame"] < end and start < c["end_frame"] for c in data["cues"]):
            raise ValueError("a bottom caption may not overlap dialogue")
        lines.append(f"Dialogue: 1,{timestamp(start)},{timestamp(end)},{'CaptionLow' if low else 'Caption'},,0,0,0,,{text}")
    output = Path(cues).with_suffix(".ass")
    output.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
    print(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["decode", "preview", "export"])
    parser.add_argument("movie", help="Two-digit movie ID, for example 06")
    parser.add_argument("--subtitles", type=Path)
    parser.add_argument("--cues", type=Path)
    args = parser.parse_args()
    if len(args.movie) != 2 or not args.movie.isdecimal():
        parser.error("movie must be a two-digit ID")
    if args.command == "export" and args.cues:
        export(args.cues)
    elif args.command == "export":
        parser.error("export requires --cues")
    elif args.command == "decode":
        decode(args.movie)
    elif args.subtitles:
        preview(args.movie, args.subtitles)
    else:
        parser.error("preview requires --subtitles")
