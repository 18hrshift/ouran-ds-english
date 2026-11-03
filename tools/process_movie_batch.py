"""Encode and independently decode subtitle replacements; preserve original audio."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import wave

from movie_subtitles import ROOT,WORK,linux
from encode_subtitled_movie import chunks,probe


def pcm_hash(path):
    digest=hashlib.sha256()
    with wave.open(str(path),'rb') as stream:
        metadata=(stream.getnchannels(),stream.getsampwidth(),stream.getframerate(),stream.getnframes())
        while block:=stream.readframes(65536): digest.update(block)
    return metadata,digest.hexdigest()


def process(movie):
    folder=WORK/movie
    target=folder/'subtitled-original-audio.mods'
    with (folder/'encode.log').open('a',encoding='utf-8') as log:
        if not target.exists():
            subprocess.run([sys.executable,str(ROOT/'tools/encode_subtitled_movie.py'),movie],stdout=log,stderr=log,check=True)
    source=ROOT/f'Game Files/data/movie/{movie}.mods'
    original=source.read_bytes()
    replacement=target.read_bytes()
    report=json.loads(target.with_suffix('.json').read_text())
    assert report['subtitle_ass_sha256']==hashlib.sha256((folder/'preview.ass').read_bytes()).hexdigest(), 'stale subtitle encode'
    assert original[8:32]==replacement[8:32]
    oc,ok=chunks(original); rc,rk=chunks(replacement)
    assert ok==rk and len(oc)==len(rc)
    assert [a for a,_ in oc]==[a for a,_ in rc]
    audio=folder/'encoded-original-audio.wav'
    with (folder/'verify-decode.log').open('w',encoding='utf-8') as log:
        subprocess.run(['wsl','--exec',linux(WORK/'bin/mobipeg-ffmpeg'),'-nostdin','-v','error','-y','-i',linux(target),
                        '-map','0:a:0','-c:a','pcm_s16le',linux(audio),
                        '-map','0:v:0','-c:v','rawvideo','-pix_fmt','rgb24','-f','rawvideo','/dev/null'],
                       stdout=log,stderr=log,check=True)
        # A second decoder implementation checks the final interleaved file.
        # ffprobe counts decoded frames synchronously. The stock ffmpeg CLI
        # demux thread reads ahead into trailing SX codebooks and flags a
        # corrupt packet even after the final declared frame (retail too).
        independent=subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-count_frames',
                                    '-show_entries','stream=nb_read_frames','-of','json',str(target)],
                                   capture_output=True,text=True,check=True)
        assert not independent.stderr.strip(),independent.stderr
        assert int(json.loads(independent.stdout)['streams'][0]['nb_read_frames'])==len(oc)
    original_pcm=pcm_hash(folder/'japanese.wav')
    new_pcm=pcm_hash(audio)
    assert original_pcm==new_pcm, (movie,'decoded audio differs',original_pcm,new_pcm)
    frames=probe(target,'-select_streams','v:0','-count_frames','-show_entries','stream=nb_read_frames')['streams'][0]
    assert int(frames['nb_read_frames'])==len(oc)
    result=dict(movie=movie,frames=len(oc),keyframes=ok,source_bytes=len(original),replacement_bytes=len(replacement),
                decoded_audio_metadata=new_pcm[0],decoded_audio_sha256=new_pcm[1],
                original_audio_pcm_identical=True,timing_header_identical=True,frame_audio_periods_identical=True,
                all_frames_decoded=True,independent_stock_video_decode=True,
                replacement_sha256=hashlib.sha256(replacement).hexdigest(),subtitle_ass_sha256=report['subtitle_ass_sha256'])
    (folder/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('movies',nargs='*')
    args=parser.parse_args()
    movies=args.movies or [f'{n:02}' for n in range(1,23) if (WORK/f'{n:02}/preview.ass').exists()]
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs={pool.submit(process,m):m for m in movies}
        for future in as_completed(jobs):
            result=future.result()
            print(f"Verified {result['movie']}: {result['frames']} frames, {len(result['keyframes'])} keyframes, audio PCM identical",flush=True)


if __name__=='__main__': main()
