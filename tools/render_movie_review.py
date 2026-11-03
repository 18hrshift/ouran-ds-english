"""Create watchable reviews and native-pixel before/after contact sheets."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import html
import json
from pathlib import Path
import subprocess
from fractions import Fraction
from PIL import Image,ImageDraw,ImageFont
from movie_subtitles import ROOT,WORK,linux

titles=['Opening','The Beginning of Everything',"Starting Today You're a Host",'Shocking Truth?',
        'Tamaki the Lonely Prince','Black Honey Appears','Forbidden Brotherly Love','Which One Is Hikaru?',
        'Solve It with Cake?','Bored Twins Are Devils...','The First Intruder','The Usa-chan Incident',
        'No-Snacks Declaration','If You Get a Cavity...','Clumsy and Negative','A Surprising Story from the Past',
        'What Is True Strength?','Even So Tamaki Moves Forward','Our World Is Just the Two of Us',
        'Lovely Item: Honey',"Haruhi's Simple Question",'How the Host Club Was Born']


def render(n):
    movie=f'{n:02}'; folder=WORK/movie
    data=json.loads((ROOT/f'subtitles/movies/{movie}.draft.json').read_text(encoding='utf-8'))
    duration=float(Fraction(data['frame_count'],1)/Fraction(data['fps']))
    target=folder/'subtitled-original-audio.mods'
    decoded=folder/'encoded-review.nut'
    if not decoded.exists():
        with (folder/'review-rgb-decode.log').open('w') as log:
            subprocess.run(['wsl','--exec',linux(WORK/'bin/mobipeg-ffmpeg'),'-nostdin','-v','error','-i',linux(target),
                            '-map','0:v:0','-map','0:a:0','-c:v','rawvideo','-pix_fmt','rgb24','-c:a','pcm_s16le',
                            '-f','nut',linux(decoded)],stdout=log,stderr=log,check=True)
    preview=folder/'encoded-subtitle-preview.mp4'
    if not preview.exists():
        with (folder/'review-render.log').open('w') as log:
            subprocess.run(['ffmpeg','-nostdin','-v','error','-i',str(decoded),'-i',str(folder/'japanese.wav'),
                            '-map','0:v:0','-map','1:a:0','-frames:v',str(data['frame_count']),'-t',str(duration),
                            '-c:v','libx264','-preset','fast','-crf','18','-threads','2','-pix_fmt','yuv420p',
                            '-c:a','aac','-b:a','160k','-movflags','+faststart',str(preview)],stdout=log,stderr=log,check=True)
    cue=data['cues'][len(data['cues'])//2]
    frame=(cue['start_frame']+cue['end_frame'])//2
    for name,source in [('original-sample',folder/'decoded.nut'),('subtitle-sample',decoded)]:
        png=folder/f'{name}.png'
        subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-i',str(source),'-map','0:v:0',
                        '-vf',f'select=eq(n\\,{frame})','-frames:v','1','-threads','1','-update','1',str(png)],capture_output=True,check=True)
    return movie,len(data['cues']),duration


if __name__=='__main__':
    rows=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for f in as_completed([pool.submit(render,n) for n in range(1,23)]):
            rows.append(f.result()); print('Review rendered',rows[-1][0],flush=True)
    body=['<!doctype html><meta charset="utf-8"><title>Ouran subtitle review</title>',
          '<style>body{background:#202027;color:#fff;font:16px system-ui;margin:28px}section{display:inline-block;vertical-align:top;width:520px;margin:0 20px 30px 0}video{width:512px;image-rendering:pixelated}p{color:#ccc}</style>',
          '<h1>Ouran movie subtitles</h1><p>All 22 numbered clips. Original Japanese audio. Approved pilot text style. Translation/timing review candidate.</p>']
    for movie,count,duration in sorted(rows):
        body.append(f'<section><h2>{movie} — {html.escape(titles[int(movie)-1])}</h2><video controls preload="none" src="{movie}/encoded-subtitle-preview.mp4"></video><p>{duration:.2f} seconds · {count} cues</p></section>')
    (WORK/'review.html').write_text('\n'.join(body),encoding='utf-8')
    font=ImageFont.truetype(str(ROOT/'art_work/fonts/DejaVuSansCondensed-Bold.ttf'),13)
    audit=ROOT/'audit/2026-10-21-video';audit.mkdir(exist_ok=True)
    for page,start in enumerate((1,9,17),1):
        end=min(start+8,23)
        canvas=Image.new('RGB',(528,(end-start)*220),(30,30,35));draw=ImageDraw.Draw(canvas)
        for row,n in enumerate(range(start,end)):
            y=row*220
            draw.text((6,y+2),f'{n:02}  {titles[n-1]}  | original / subtitled',font=font,fill='white')
            for col,name in enumerate(('original-sample','subtitle-sample')):
                canvas.paste(Image.open(WORK/f'{n:02}/{name}.png'),(col*264,y+24))
        canvas.save(audit/f'all-subtitles-{page}.png')
