"""Map authored timings across corrected extraction using identical PCM blocks."""
from difflib import SequenceMatcher
import hashlib
import json
import wave
from movie_subtitles import ROOT,WORK


def blocks(path):
    with wave.open(str(path),'rb') as f:
        assert (f.getnchannels(),f.getsampwidth(),f.getframerate())==(2,2,48000)
        data=f.readframes(f.getnframes())
    return [hashlib.blake2s(data[i:i+512],digest_size=12).digest() for i in range(0,len(data),512)]


result={}
for n in range(1,23):
    movie=f'{n:02}'
    old=WORK/movie/'before-demux-fix/japanese.wav'
    if not old.exists(): continue
    a,b=blocks(old),blocks(WORK/movie/'japanese.wav')
    matches=SequenceMatcher(None,a,b).get_matching_blocks()
    spans=[dict(old_start=m.a/375,new_start=m.b/375,duration=m.size/375) for m in matches if m.size]
    result[movie]=dict(old_duration=len(a)/375,new_duration=len(b)/375,matches=spans,
                       method='identical stereo PCM at 128-sample granularity; interpolate only inside damaged extraction spans')
    print(movie,len(spans),'matched',sum(m.size for m in matches)/len(a),'duration delta',(len(b)-len(a))/375)
(ROOT/'subtitles/movies/timing-corrections.json').write_text(json.dumps(result,indent=2)+'\n')
