"""Add translated on-screen Japanese captions to the movie subtitle files.

Reads subtitles/movies/onscreen-captions.tsv, stores the captions in each
movie's NN.draft.json under "captions" (frames at the movie's own rate),
re-exports NN.draft.ass and refreshes work/video_subtitles/NN/preview.ass.
Dialogue cues are untouched. Captions render at the top in the Caption style.

    python tools/add_onscreen_captions.py
"""
from fractions import Fraction
import json

from PIL import ImageFont

from movie_subtitles import ROOT, WORK, export

TSV = ROOT / 'subtitles/movies/onscreen-captions.tsv'
MAX_WIDTH = 238  # Same limit as the dialogue cues at 256 px.


def main():
    font = ImageFont.truetype(str(ROOT / 'art_work/fonts/DejaVuSansCondensed-Bold.ttf'), 12)
    captions = {}
    for line in TSV.read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        movie, start, end, japanese, english, *position = line.split('|', 5)
        position = (position or ['top'])[0].strip() or 'top'
        if position not in ('top', 'bottom'):
            raise ValueError(f'{movie} {start}: position must be top or bottom')
        text = english.replace(r'\n', '\n')
        for part in text.splitlines():
            if font.getlength(part) > MAX_WIDTH:
                raise ValueError(f'{movie} {start}: caption too wide ({font.getlength(part):.1f}): {part}')
        captions.setdefault(movie, []).append((float(start), float(end), japanese, text, position))
    for movie in sorted(captions):
        path = ROOT / f'subtitles/movies/{movie}.draft.json'
        data = json.loads(path.read_text(encoding='utf-8'))
        fps = Fraction(data['fps'])
        data['captions'] = [dict(start_frame=round(Fraction(str(a)) * fps),
                                 end_frame=min(data['frame_count'], round(Fraction(str(b)) * fps)),
                                 japanese=japanese, english=english, position=position,
                                 source='on-screen text in the original animation')
                            for a, b, japanese, english, position in sorted(captions[movie])]
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        export(path)
        (WORK / movie / 'preview.ass').write_bytes(path.with_suffix('.ass').read_bytes())
    print(f'Added {sum(len(c) for c in captions.values())} captions to {len(captions)} movies: {", ".join(sorted(captions))}')


if __name__ == '__main__':
    main()
