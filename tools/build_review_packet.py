#!/usr/bin/env python3
"""Export current main and event translations into one reviewer packet."""
import argparse
import csv
import json
from pathlib import Path
from export_transcript import speaker_for
from status_model import status_of
from make_reviewer_packet import main as make_packet

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ('translated_sergio_playable_wrapped', 'translated_scenes_sugoi')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out-dir', type=Path, default=ROOT / 'release/candidate_20260906')
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    names = set()
    for source in SOURCES:
        for path in sorted((ROOT / source).glob('*.json')):
            if path.name in names:
                raise ValueError(f'Duplicate script: {path.name}')
            names.add(path.name)
            pts = json.loads(path.read_text(encoding='shiftjis'))['pointers']
            for idx, row in enumerate(pts):
                if row['Type'] not in ('Dialog', 'Choice', 'Chapter name'):
                    continue
                rows.append(dict(file=path.name, id=idx, type=row['Type'],
                    speaker=speaker_for(pts, idx), status=status_of(row),
                    jp=row['Original Text'], en=row.get('New Text', '')))
    csv_path = args.out_dir / 'full_translation_review.csv'
    with csv_path.open('w', encoding='utf-8', newline='') as output:
        writer = csv.DictWriter(output, fieldnames=('file', 'id', 'type', 'speaker', 'status', 'jp', 'en'))
        writer.writeheader()
        writer.writerows(rows)
    make_packet(['--review-csv', str(csv_path), '--out-dir', str(args.out_dir)])
    print(f'Exported {len(rows)} rows from {len(names)} scripts.')


if __name__ == '__main__':
    main()
