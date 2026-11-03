"""Encode a single experimental MODS replacement with timed subtitles.

Preserve the original compressed audio and its per-frame placement. This is a
prototype, not approved for release until the game's actual player is tested.
"""
import argparse
import json
from pathlib import Path
import subprocess
import struct
import hashlib

from movie_subtitles import ROOT, WORK, linux


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("movie")
    args = parser.parse_args()
    folder = WORK / args.movie
    source = ROOT / f"Game Files/data/movie/{args.movie}.mods"
    data = source.read_bytes()[:0x34]
    frames, width, height, fps_fixed = struct.unpack_from("<4I", data, 8)
    from fractions import Fraction
    fps = Fraction(fps_fixed, 0x1000000)
    target = folder / "subtitled-original-audio.mods"
    video_only = folder / "subtitled-video-only.mods"
    ass_hash = hashlib.sha256((folder / "preview.ass").read_bytes()).hexdigest()
    raw = folder / f"subtitled-ycgco-{ass_hash[:12]}.yuv"
    if target.exists() or video_only.exists():
        raise FileExistsError("prototype encode already exists")
    # Match the upstream encoder front-end's RGB -> YCgCo plane conversion.
    transform = ("ass=preview.ass:fontsdir=../../../art_work/fonts,format=gbrp,"
                 "geq=g='(r(X,Y)+2*g(X,Y)+b(X,Y))/4':"
                 "b='(2*g(X,Y)-r(X,Y)-b(X,Y))/4+128':"
                 "r='(r(X,Y)-b(X,Y))/2+128',"
                 "mergeplanes=0x000102:yuv444p,format=yuv420p")
    if not raw.exists():
        subprocess.run(["ffmpeg", "-nostdin", "-v", "warning", "-i", "decoded.nut",
                        "-map", "0:v:0", "-vf", transform, "-an", "-c:v", "rawvideo",
                        "-f", "rawvideo", raw.name], cwd=folder, check=True)
    if raw.stat().st_size != frames * width * height * 3 // 2:
        raise ValueError("preprocessed frame count differs from original")
    _, original_keys = chunks(source.read_bytes())
    forced_keys = "expr:" + "+".join(f"eq(n,{frame})" for frame in original_keys)
    command = ["wsl", "--exec", linux(WORK / "bin/mobipeg-ffmpeg"), "-nostdin", "-v", "warning",
               "-f", "rawvideo", "-pixel_format", "yuv420p", "-video_size", f"{width}x{height}",
               "-framerate", str(fps), "-i", linux(raw),
               "-map", "0:v:0", "-c:v", "mobiclip", "-mobiclip", "2",
               "-moflex", "0", "-preset", "medium", "-qp", "8", "-g", "100000",
               "-sc_threshold", "0", "-force_key_frames", forced_keys, "-forced-idr", "1",
               "-an", "-mo_audio", "none", "-f", "mods", linux(video_only)]
    subprocess.run(command, check=True)
    preserve_audio(source, video_only, target)
    (folder / "encode-command.json").write_text(json.dumps(command, indent=2) + "\n")
    print(f"Encoded {frames} frames at exact original timing: {target}")


def chunks(data):
    count = struct.unpack_from("<I", data, 8)[0]
    table, nkeys = struct.unpack_from("<II", data, 40)
    keys = [struct.unpack_from("<II", data, table + i*8) for i in range(nkeys)]
    position = keys[0][1]
    result = []
    for _ in range(count):
        word = struct.unpack_from("<I", data, position)[0]
        size, periods = word >> 14, word & 0x3fff
        payload = data[position+4:position+4+size]
        if len(payload) != size:
            raise ValueError("truncated MODS frame")
        result.append((periods, payload))
        position += 4 + size
    return result, [frame for frame,_ in keys]


def probe(path, *options):
    result = subprocess.run(["wsl", linux(WORK / "bin/mobipeg-ffprobe"), "-v", "error",
                             *options, "-of", "json", linux(path)],
                            capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def preserve_audio(source, video_only, target):
    original = source.read_bytes()
    replacement = video_only.read_bytes()
    source_chunks, source_keys = chunks(original)
    video_chunks, video_keys = chunks(replacement)
    if len(source_chunks) != len(video_chunks) or source_keys != video_keys:
        raise ValueError("video keyframes must match original audio reset points exactly")
    if struct.unpack_from("<2H", original, 24) != (1,2):
        raise ValueError("prototype currently supports stereo SX audio only")
    source_packets = probe(source, "-select_streams", "v:0", "-show_packets", "-show_entries", "packet=size")["packets"]
    encoded_frames = probe(video_only, "-select_streams", "v:0", "-show_frames", "-show_entries", "frame_tags=mobiclip_consumed_bytes")["frames"]
    if len(source_packets) != len(source_chunks) or len(encoded_frames) != len(video_chunks):
        raise ValueError("decoder did not return every frame")
    output = bytearray(original[:0x34])
    key_offsets = []
    max_chunk = 0
    audio_hash = hashlib.sha256()
    for index, ((periods, source_payload), (_, video_payload)) in enumerate(zip(source_chunks, video_chunks)):
        source_end = int(source_packets[index]["size"])
        video_end = int(encoded_frames[index]["tags"]["mobiclip_consumed_bytes"])
        if not 0 < source_end <= len(source_payload) or not 0 < video_end <= len(video_payload):
            raise ValueError("invalid decoder-reported video/audio split")
        audio = source_payload[source_end:]
        audio_hash.update(audio)
        payload = video_payload[:video_end] + audio
        # Retail chunks and codebooks are 32-bit aligned. Padding follows all
        # original audio bytes; the unchanged period count excludes that pad.
        payload += bytes((-len(payload)) % 4)
        if index in source_keys:
            key_offsets.append((index,len(output)))
        output.extend(struct.pack("<I", (len(payload) << 14) | periods))
        output.extend(payload)
        max_chunk = max(max_chunk, len(payload)+4)
    old_codebooks = struct.unpack_from("<I", original,36)[0]
    old_keys = struct.unpack_from("<I", original,40)[0]
    codebook_bytes = original[old_codebooks:old_keys]
    codebook_offset = len(output)
    output.extend(codebook_bytes)
    key_offset = len(output)
    for frame,offset in key_offsets:
        output.extend(struct.pack("<II", frame,offset))
    struct.pack_into("<4I", output,32,max_chunk,codebook_offset,key_offset,len(key_offsets))
    target.write_bytes(output)
    report = {"frames": len(video_chunks), "keyframes": source_keys,
              "source_sha256": hashlib.sha256(original).hexdigest(),
              "replacement_sha256": hashlib.sha256(output).hexdigest(),
              "subtitle_ass_sha256": hashlib.sha256((target.parent / "preview.ass").read_bytes()).hexdigest(),
              "original_audio_per_frame_sha256": audio_hash.hexdigest(),
              "codebooks_sha256": hashlib.sha256(codebook_bytes).hexdigest(),
              "audio_codec": "original SX, unchanged compressed bytes and frame block counts; trailing zero alignment padding only",
              "video_qp": 8, "timing_header_identical": output[8:32] == original[8:32]}
    target.with_suffix(".json").write_text(json.dumps(report,indent=2)+"\n")


if __name__ == "__main__":
    main()
