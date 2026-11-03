"""Second look at vocals/shouting that the speech detector can omit."""
import json
import wave
from transcribe_movie import WhisperModel,WORK,np


for name in ('medium','small'):
    model=WhisperModel(name,device='cpu',compute_type='int8',cpu_threads=4,download_root=str(WORK/'models'))
    for movie in ('01','12'):
        with wave.open(str(WORK/movie/'asr-16k.wav'),'rb') as f:
            audio=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype(np.float32)/32768
        segments,_=model.transcribe(audio,language='ja',beam_size=5,word_timestamps=True,
                                    vad_filter=False,condition_on_previous_text=False,max_new_tokens=224)
        rows=[dict(start=s.start,end=s.end,text=s.text,avg_logprob=s.avg_logprob,no_speech_prob=s.no_speech_prob,
                   words=[dict(start=w.start,end=w.end,word=w.word,probability=w.probability) for w in s.words]) for s in segments]
        (WORK/movie/f'asr-{name}-no-vad-ja.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(name,movie,len(rows),flush=True)
