"""Compile hand-translated, timed movie captions into auditable JSON and ASS."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import textwrap

from PIL import ImageFont
from movie_subtitles import ROOT, WORK, export


def main():
    rows = {}
    timing_path=ROOT/'subtitles/movies/timing-corrections.json'
    timing=json.loads(timing_path.read_text()) if timing_path.exists() else {}
    def corrected_time(movie,seconds):
        if movie not in timing: return seconds
        spans=timing[movie]['matches']
        for s in spans:
            if s['old_start'] <= seconds <= s['old_start']+s['duration']:
                return seconds+s['new_start']-s['old_start']
        before=[s for s in spans if s['old_start']+s['duration']<seconds]
        after=[s for s in spans if s['old_start']>seconds]
        if before and after:
            a,b=before[-1],after[0]
            left=a['old_start']+a['duration']; right=b['old_start']
            ratio=(seconds-left)/(right-left)
            return (a['new_start']+a['duration'])*(1-ratio)+b['new_start']*ratio
        nearest=before[-1] if before else after[0]
        return seconds+nearest['new_start']-nearest['old_start']
    font = ImageFont.truetype(str(ROOT/'art_work/fonts/DejaVuSansCondensed-Bold.ttf'),12)
    for line in (ROOT/'subtitles/movies/english-cues.tsv').read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        movie,start,end,english = line.split('|',3)
        already_corrected=start.startswith('@')
        start,end = float(start.lstrip('@')),float(end.lstrip('@'))
        source = ROOT/f'Game Files/data/movie/{movie}.mods'
        header = source.read_bytes()[:52]
        count,_,_,fps_fixed = struct.unpack_from('<4I',header,8)
        fps = Fraction(fps_fixed,2**24)
        asr_name='asr-medium-corrected-ja.json' if already_corrected else ('asr-medium-no-vad-ja.json' if movie in ('01','12') else 'asr-medium-ja.json')
        asr_path=WORK/movie/asr_name
        asr = json.loads(asr_path.read_text(encoding='utf-8'))
        words = [w for s in asr for w in s['words'] if start <= (w['start']+w['end'])/2 < end]
        japanese = ''.join(w['word'] for w in words)
        text = english.replace(r'\n','\n')
        for part in text.splitlines():
            if font.getlength(part) > 238:
                raise ValueError(f'{movie} {start}: line too wide ({font.getlength(part):.1f}): {part}')
        cue_start=start if already_corrected else corrected_time(movie,start)
        cue_end=end if already_corrected else corrected_time(movie,end)
        cue = dict(start_frame=round(cue_start*fps),end_frame=min(count,round(cue_end*fps)),speaker='',
                   japanese=japanese,english=text,source='medium ASR words within timed interval; consult both ASR files')
        if movie in timing: cue['timing_source']='corrected extraction ASR' if already_corrected else 'PCM-aligned to corrected extraction; see timing-corrections.json'
        if movie not in rows:
            rows[movie] = dict(movie=movie,status='translated; timing draft; pilot subtitle style approved',
                               fps=str(fps),frame_count=count,source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                               provenance='English translated from local Japanese ASR with contextual correction; not a human listening review.',cues=[])
        rows[movie]['cues'].append(cue)
    for movie,data in rows.items():
        path = ROOT/f'subtitles/movies/{movie}.draft.json'
        if path.exists():  # On-screen captions come from add_onscreen_captions.py.
            data['captions'] = json.loads(path.read_text(encoding='utf-8')).get('captions', [])
        path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        export(path)
        (WORK/movie/'preview.ass').write_bytes(path.with_suffix('.ass').read_bytes())
    print(f'Compiled {sum(len(d["cues"]) for d in rows.values())} cues in {len(rows)} movies')


if __name__ == '__main__':
    main()
