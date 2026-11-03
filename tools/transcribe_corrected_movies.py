"""Check speech recovered by the deterministic retail SX demux fix."""
import json
import subprocess
import wave
from transcribe_movie import WhisperModel,WORK,np

for name in ('medium','small'):
    model=WhisperModel(name,device='cpu',compute_type='int8',cpu_threads=4,download_root=str(WORK/'models'))
    for movie in ('02','04','12','15','18'):
        folder=WORK/movie
        mono=folder/'asr-16k.wav'
        if not mono.exists():
            subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(folder/'japanese.wav'),'-ar','16000','-ac','1',str(mono)],check=True)
        with wave.open(str(mono),'rb') as f: audio=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(np.float32)/32768
        segments,_=model.transcribe(audio,language='ja',beam_size=5,word_timestamps=True,
                                   vad_filter=movie!='12',condition_on_previous_text=False,max_new_tokens=224)
        rows=[dict(start=s.start,end=s.end,text=s.text,avg_logprob=s.avg_logprob,no_speech_prob=s.no_speech_prob,
                   words=[dict(start=w.start,end=w.end,word=w.word,probability=w.probability) for w in s.words]) for s in segments]
        (folder/f'asr-{name}-corrected-ja.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(name,movie,len(rows),flush=True)
