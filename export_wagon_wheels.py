"""Save one JPG per match, batsman, and delivery type, combining all bowlers.

Examples:
    python export_wagon_wheels.py --limit 10
    python export_wagon_wheels.py --csv cricket_data.csv --output wagon_wheels

Existing images are skipped unless --overwrite is supplied. Empty spreadsheet
rows are ignored; missing shot coordinates are counted in each image.
Groups with more than four missing/invalid coordinate pairs are not saved.
--limit selects complete match/batsman/type groups, so the entire CSV is always scanned.
Delivery type uses len/var, falling back to variation plus length when absent.
The radius and shot magnitude use raw CSV units, not assumed meters.
"""

import argparse
import csv
import hashlib
from pathlib import Path
import re

import matplotlib
matplotlib.use('Agg')  # Render headlessly without opening a window.
from app import create_wagon_wheel, shot_coordinates


def positive_int(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError('must be a positive integer')
    return number


def delivery_type(row):
    """Normalize the CSV delivery label, with a fallback for missing len/var."""
    normalize = lambda value: ' '.join((value or '').casefold().split())
    label = normalize(row.get('len/var'))
    if label:
        return label
    variation = normalize(row.get('variation'))
    length = normalize(row.get('length'))
    if variation == 'stock' and length:
        variation = ''
    return ' '.join(part for part in (variation, length) if part) or 'unknown delivery type'


def collect_deliveries(source, limit=None):
    """Combine all bowlers and innings within each match/batsman/delivery-type group."""
    reader = csv.DictReader(source)
    required = {'fixtureId', 'batsman', 'shot_angle', 'shot_magnitude'}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError('CSV missing required columns: ' +
                         ', '.join(sorted(required - set(reader.fieldnames or []))))
    if not {'len/var', 'variation', 'length'}.intersection(reader.fieldnames or []):
        raise ValueError('CSV must contain len/var, variation, or length')
    groups = {}
    empty = 0
    fields = required | {'team1', 'team2', 'battingTeam', 'bowlingTeam', 'bowler',
                         'matchDate', 'runs_scored', 'runs', 'batsman', 'inns',
                         'len/var', 'variation', 'length'}
    for row_number, row in enumerate(reader, start=1):
        if None in row:
            raise ValueError(f'CSV record {row_number} has more values than columns')
        if not any(value and value.strip() for value in row.values()):
            empty += 1
            continue
        # The cleaned CSV marks unavailable values explicitly; keep fallbacks
        # and missing-coordinate handling equivalent to the original blanks.
        row = {field: ('' if (value or '').strip().casefold() in
                       {'unknown', 'not applicable', 'n/a', 'null', 'nan', '-'}
                       else value) for field, value in row.items()}
        key = ((row.get('fixtureId') or '').strip(),
               (row.get('batsman') or '').strip(), delivery_type(row))
        if not all(key):
            raise ValueError(f'CSV record {row_number} is missing match ID or batsman')
        if key not in groups:
            if limit is not None and len(groups) >= limit:
                continue
            groups[key] = []
        delivery = {field: row.get(field) for field in fields}
        delivery['delivery_type'] = key[2]
        groups[key].append(delivery)
    return groups, empty


def delivery_filename(key):
    label = '_'.join(re.sub(r'[^A-Za-z0-9_-]+', '_', part)[:60] for part in key)
    digest = hashlib.sha256(repr(key).encode()).hexdigest()[:12]
    return f'match_batsman_delivery_{label}_{digest}.jpg'


def main():
    base = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--csv', type=Path, default=base / 'cricket_data.csv')
    parser.add_argument('--output', type=Path, default=base / 'wagon_wheels_batsman')
    parser.add_argument('--limit', type=positive_int, help='Export only this many complete match/batsman/delivery-type groups')
    parser.add_argument('--dpi', type=positive_int, default=100)
    parser.add_argument('--boundary-radius', type=positive_int, default=150)
    parser.add_argument('--overwrite', action='store_true')
    args = parser.parse_args()
    saved = skipped = rejected = 0
    with args.csv.open(newline='', encoding='utf-8-sig') as source:
        try:
            groups, empty = collect_deliveries(source, args.limit)
        except ValueError as error:
            parser.error(str(error))
    print(f'Loaded {len(groups):,} match/batsman/delivery-type groups; rendering...', flush=True)
    args.output.mkdir(parents=True, exist_ok=True)
    for processed, (key, rows) in enumerate(groups.items(), start=1):
        destination = args.output / delivery_filename(key)
        invalid_count = sum(shot_coordinates(row) is None for row in rows)
        if invalid_count > 4:
            rejected += 1
        elif destination.exists() and not args.overwrite:
            skipped += 1
        else:
            fig = create_wagon_wheel(rows, boundary_radius=args.boundary_radius)
            temporary = destination.with_suffix('.tmp')
            try:
                fig.savefig(temporary, format='jpg', dpi=args.dpi, facecolor='white')
                temporary.replace(destination)
                saved += 1
            finally:
                fig.clear()
                temporary.unlink(missing_ok=True)
        if processed % 100 == 0:
            print(f'Processed {processed:,}: saved {saved:,}, existing {skipped:,}, '
                  f'over invalid-coordinate limit {rejected:,}', flush=True)
    print(f'Done: saved {saved:,}, existing {skipped:,}, '
          f'over invalid-coordinate limit {rejected:,}, empty rows ignored {empty:,}.')
    print(f'Images: {args.output.resolve()}')


if __name__ == '__main__':
    main()
