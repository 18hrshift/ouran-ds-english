"""Re-extract retail audio with deterministic video/audio boundaries."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from movie_subtitles import ROOT,WORK,linux
from process_movie_batch import pcm_hash


def refresh(movie):
    folder=WORK/movie
    source=ROOT/f'Game Files/data/movie/{movie}.mods'
    corrected=folder/'retail-sx-source.wav'
    previous_errors=(folder/'decode.log').exists() and any(t in (folder/'decode.log').read_text(errors='replace') for t in ('Error','failed','invalid'))
    old=pcm_hash(folder/'japanese.wav')
    command=['wsl','--exec',linux(WORK/'bin/mobipeg-ffmpeg'),'-nostdin','-v','error','-y','-i',linux(source),
             '-map','0:a:0','-c:a','pcm_s16le',linux(corrected)]
    if previous_errors:
        command+=['-map','0:v:0','-map','0:a:0','-c:v','rawvideo','-pix_fmt','rgb24','-c:a','pcm_s16le','-f','nut',linux(folder/'retail-sx-source.nut')]
    log=folder/'retail-sx-source-decode.log'
    with log.open('w') as stream: subprocess.run(command,stdout=stream,stderr=stream,check=True)
    assert not log.read_text().strip(),(movie,log.read_text())
    new=pcm_hash(corrected)
    if previous_errors or old!=new:
        backup=folder/'before-demux-fix'
        backup.mkdir(exist_ok=True)
        for name in ('japanese.wav','asr-16k.wav','decoded.nut','review.mp4','contact.png','source.json'):
            p=folder/name
            if p.exists(): shutil.move(p,backup/name)
        shutil.copy2(corrected,folder/'japanese.wav')
        assert (folder/'retail-sx-source.nut').exists()
        shutil.move(folder/'retail-sx-source.nut',folder/'decoded.nut')
        # Preserve the old ASR files: the authored cue times refer to those.
        for p in folder.glob('asr-*-ja.json'): shutil.copy2(p,backup/p.name)
    result=dict(movie=movie,previous_pcm=old,corrected_pcm=new,pcm_changed=old!=new,
                source_video_reextracted=previous_errors,tool_sha256=hashlib.sha256((WORK/'bin/mobipeg-ffmpeg').read_bytes()).hexdigest())
    (folder/'source-demux-verification.json').write_text(json.dumps(result,indent=2)+'\n')
    return result


with ThreadPoolExecutor(max_workers=2) as pool:
    for f in as_completed([pool.submit(refresh,f'{n:02}') for n in range(1,23)]):
        r=f.result(); print(r['movie'],'corrected' if r['source_video_reextracted'] else 'unchanged',r['corrected_pcm'][0][-1],flush=True)
