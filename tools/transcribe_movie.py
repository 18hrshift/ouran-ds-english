"""Create a local Japanese ASR draft; output still needs bilingual review."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import wave

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work/video_subtitles"
sys.path.insert(0, str(WORK / "python"))
import numpy as np
from faster_whisper import WhisperModel


def transcribe(movie, model_name="small", model=None):
    folder = WORK / movie
    mono = folder / "asr-16k.wav"
    if not mono.exists():
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(folder / "japanese.wav"),
                        "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(mono)], check=True)
    with wave.open(str(mono), "rb") as wav:
        assert wav.getnchannels() == 1 and wav.getframerate() == 16000 and wav.getsampwidth() == 2
        audio = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2").astype(np.float32) / 32768
    model = model or WhisperModel(model_name, device="cpu", compute_type="int8", cpu_threads=4,
                                  download_root=str(WORK / "models"))
    segments, info = model.transcribe(audio, language="ja", beam_size=5, word_timestamps=True,
                                      vad_filter=True)
    rows = [{"start": s.start, "end": s.end, "text": s.text,
             "avg_logprob": s.avg_logprob, "no_speech_prob": s.no_speech_prob,
             "words": [{"start": w.start, "end": w.end, "word": w.word,
                        "probability": w.probability} for w in (s.words or [])]}
            for s in segments]
    output = folder / f"asr-{model_name}-ja.json"
    output.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("movie")
    parser.add_argument("--model", default="small")
    args = parser.parse_args()
    print(json.dumps(transcribe(args.movie,args.model),ensure_ascii=True,indent=2))
