"""Clean the source CSV without dropping incomplete delivery records.

Retains the first original as cricket_data.original.csv. Unknown means the
source did not provide a value; Not applicable is used only for missing
dismissal fields when is_wicket is 0. Neither marker is a numeric zero.
"""

import csv
from collections import Counter
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil


def clean_row(row, changes):
    cleaned = {}
    for field, original in row.items():
        value = ' '.join((original or '').split())
        if value != original:
            changes['whitespace_normalized_cells'] += 1
        if value.casefold() in {'', '-', 'nan', 'null', 'n/a', 'unknown'}:
            value = 'Unknown'
            if field in {'dismissalType', 'dismissedPlayer'} and row['is_wicket'].strip() == '0':
                value = 'Not applicable'
            changes[f'missing_marked:{field}'] += 1
        elif field == 'matchDate':
            # The source uses US month/day/year, e.g. 11/21/2018.
            if '/' in value:
                value = datetime.strptime(value, '%m/%d/%Y').date().isoformat()
                changes['dates_standardized'] += 1
        elif field == 'len/var':
            value = value.casefold()
            # These prefixes have identical variation/length fields in source.
            if row['variation'].strip().casefold() == 'stock':
                for prefix in ('stock ball ', 'stock '):
                    if value.startswith(prefix):
                        value = value[len(prefix):]
                        break
            elif row['variation'].strip().casefold() == 'slower' and value.startswith('slower ball '):
                value = 'slower ' + value[len('slower ball '):]
            if value != original.strip():
                changes['delivery_labels_standardized'] += 1
        cleaned[field] = value
    return cleaned


def main():
    source = Path(__file__).resolve().with_name('cricket_data.csv')
    backup = source.with_name('cricket_data.original.csv')
    temporary = source.with_suffix('.cleaning.tmp')
    report_path = source.with_name('cricket_data_cleaning_report.json')
    changes = Counter()
    entries = set()
    expected = hashlib.sha256()
    with source.open(newline='', encoding='utf-8-sig') as stream, temporary.open('w', newline='', encoding='utf-8') as out:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames
        writer = csv.DictWriter(out, fieldnames=columns, lineterminator='\n')
        writer.writeheader()
        for number, row in enumerate(reader, start=2):
            changes['input_rows'] += 1
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f'Malformed CSV at record {number}')
            if not any(value.strip() for value in row.values()):
                changes['empty_rows_removed'] += 1
                continue
            if row['entry'] in entries:
                raise ValueError(f'Duplicate entry ID at record {number}; manual review required')
            entries.add(row['entry'])
            cleaned = clean_row(row, changes)
            writer.writerow(cleaned)
            expected.update(json.dumps(cleaned, ensure_ascii=False).encode())
            changes['output_rows'] += 1

    actual = hashlib.sha256()
    verified_rows = 0
    with temporary.open(newline='', encoding='utf-8') as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == columns
        for row in reader:
            assert None not in row and all(value and value.strip() for value in row.values())
            actual.update(json.dumps(row, ensure_ascii=False).encode())
            verified_rows += 1
    assert verified_rows == changes['output_rows'] and expected.digest() == actual.digest()
    if not backup.exists():
        shutil.copy2(source, backup)
    temporary.replace(source)
    report = {
        'counts': dict(changes),
        'missing_value_policy': 'Unknown = unavailable in source; Not applicable = absent dismissal field on a non-wicket delivery.',
        'retained_incomplete_deliveries': True,
        'source_backup': backup.name,
        'validation': 'All columns retained, all nonempty records retained, entry IDs unique, no empty cells, written values verified by SHA-256.',
    }
    report_path.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
