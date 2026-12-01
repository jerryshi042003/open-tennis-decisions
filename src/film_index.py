"""Match independently aligned broadcast frames to position-book observations."""
import argparse
import csv
import gzip
import json
import re
from collections import defaultdict
from pathlib import Path

from common import DATA, dump, gz_writer


def build(xref, data):
    with gzip.open(data / 'position-book.csv.gz', 'rt') as stream:
        wanted = {(r['match'], int(r['point']), int(r['shot'])) for r in csv.DictReader(stream)}
    sources = json.loads((data / 'video-matches.json').read_text())
    by_match = defaultdict(dict)
    seen = set()
    rows = []
    with gzip.open(xref, 'rt') as stream:
        for row in csv.DictReader(stream):
            match, point, shot = key = row['match_id'], int(row['point']), int(row['shot'])
            if key not in wanted:
                continue
            source = sources[row['video_match']]
            video = row['video_id']
            if not source['unique_video'] or source['source'] != video or not re.fullmatch(r'[\w-]{11}', video):
                raise ValueError(f'Unverified video identity for {key}')
            if key in seen:
                raise ValueError(f'Duplicate contact {key}')
            seen.add(key)
            frame, fps = int(row['frame']), float(row['fps'])
            start, end = map(int, row['clip'].rsplit('_', 2)[1:])
            if not start <= frame <= end or fps <= 0:
                raise ValueError(f'Invalid frame for {key}')
            seconds = round(frame / fps, 3)
            entry = by_match[match]
            if entry.setdefault('video', video) != video:
                raise ValueError(f'More than one recording for {match}')
            entry.setdefault('contacts', {})[f'{point}.{shot}'] = seconds
            rows.append(dict(match=match, point=point, shot=shot, video=video, clip=row['clip'],
                             frame=frame, fps=fps, seconds=seconds))
    rows.sort(key=lambda r: (r['match'], r['point'], r['shot']))
    with gz_writer(data / 'film-index.csv.gz', ['match','point','shot','video','clip','frame','fps','seconds']) as writer:
        writer.writerows(rows)
    dump(data / 'film-index.json', dict(sorted(by_match.items())))
    print(f'{len(rows)} contacts in {len({(r["match"], r["point"]) for r in rows})} points across {len(by_match)} matches')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('xref', type=Path)
    parser.add_argument('--data', type=Path, default=DATA)
    args = parser.parse_args()
    build(args.xref, args.data)
