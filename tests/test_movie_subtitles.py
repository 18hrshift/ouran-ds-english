import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import encode_subtitled_movie as movie
from movie_subtitles import export


def fixture(payloads, periods, codebook=b"CODEBOOK"):
    data = bytearray(0x34)
    data[:8] = b"MODSN3\x0a\x00"
    struct.pack_into("<4I", data, 8, len(payloads), 256, 192, 251406582)
    struct.pack_into("<HHI", data, 24, 1, 2, 48000)
    for payload, count in zip(payloads, periods):
        data.extend(struct.pack("<I", len(payload) << 14 | count))
        data.extend(payload)
    struct.pack_into("<I", data, 36, len(data))
    data.extend(codebook)
    struct.pack_into("<II", data, 40, len(data), 1)
    data.extend(struct.pack("<II", 0, 0x34))
    return bytes(data)


class SubtitleTests(unittest.TestCase):
    def test_audio_repack_preserves_original_timing_and_audio_with_alignment(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source, video, target = (folder / name for name in ("source.mods", "video.mods", "result.mods"))
            source.write_bytes(fixture([b"VVVV" + b"AUDIO_A_", b"VV" + b"AUDIO_B___"], [25,26]))
            video.write_bytes(fixture([b"NNNNNN", b"NNNN"], [0,0], b""))
            (folder / "preview.ass").write_text("test")
            packets = {"packets": [{"size": "4"}, {"size": "2"}]}
            frames = {"frames": [{"tags": {"mobiclip_consumed_bytes": "6"}},
                                  {"tags": {"mobiclip_consumed_bytes": "4"}}]}
            with patch.object(movie,"probe",side_effect=[packets,frames]):
                movie.preserve_audio(source,video,target)
            data = target.read_bytes()
            chunks, keys = movie.chunks(data)
            self.assertEqual(keys,[0])
            self.assertEqual([count for count,_ in chunks],[25,26])
            self.assertEqual(chunks[0][1],b"NNNNNN"+b"AUDIO_A_"+b"\0\0")
            self.assertEqual(chunks[1][1],b"NNNN"+b"AUDIO_B___"+b"\0\0")
            self.assertEqual(data[8:32],source.read_bytes()[8:32])
            codebooks, table = struct.unpack_from("<II",data,36)
            self.assertEqual(data[codebooks:table],b"CODEBOOK")
            self.assertEqual(codebooks % 4,0)

    def test_overlapping_subtitles_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cues.json"
            path.write_text(json.dumps({"fps":"15", "frame_count":30,"cues":[
                {"start_frame":0,"end_frame":20,"speaker":"A","english":"One"},
                {"start_frame":10,"end_frame":25,"speaker":"B","english":"Two"}]}))
            with self.assertRaises(ValueError):
                export(path)
