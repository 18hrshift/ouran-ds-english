"""Resume extraction and two local Japanese ASR passes for every movie."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import subprocess
import sys
import time

from movie_subtitles import ROOT, WORK


def prepare(movie):
    folder = WORK / movie
    folder.mkdir(parents=True,exist_ok=True)
    if not (folder / "source.json").exists():
        with (folder / "decode.log").open("w") as log:
            subprocess.run([sys.executable,str(ROOT/"tools/movie_subtitles.py"),"decode",movie],
                           stdout=log,stderr=subprocess.STDOUT,check=True)
    image = folder / "contact.png"
    if not image.exists():
        subprocess.run(["ffmpeg","-nostdin","-v","error","-i",str(folder/"review.mp4"),
                        "-vf","fps=1/15,scale=384:288,tile=3x3","-frames:v","1",str(image)],check=True)
    return movie


def main():
    movies = [f"{number:02}" for number in range(1,23)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(prepare,movie) for movie in movies]
        for future in as_completed(futures):
            print("Media ready:",future.result(),flush=True)
    from transcribe_movie import WhisperModel, transcribe
    for name in ("medium","small"):
        model = WhisperModel(name,device="cpu",compute_type="int8",cpu_threads=4,
                             download_root=str(WORK/"models"))
        for movie in movies:
            path = WORK/movie/f"asr-{name}-ja.json"
            if path.exists():
                continue
            start = time.monotonic()
            rows = transcribe(movie,name,model)
            print(f"ASR {name} {movie}: {len(rows)} segments ({time.monotonic()-start:.1f}s)",flush=True)
    summary = []
    for movie in movies:
        d = json.loads((WORK/movie/'asr-medium-ja.json').read_text(encoding='utf-8'))
        summary.append({"movie":movie,"segments":[{"start":s['start'],"end":s['end'],"text":s['text'],"logprob":s['avg_logprob']} for s in d]})
    (WORK/"all-japanese-drafts.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")


if __name__ == "__main__":
    main()
