#!/usr/bin/env python3
"""Group cleaned currency values in a date-bounded CSV dataset."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', required=True, help='Input CSV path')
    p.add_argument('--output', required=True, help='Output JSON path')
    p.add_argument('--id-column', required=True, help='Column used for first-occurrence deduplication')
    p.add_argument('--date-column', required=True, help='ISO YYYY-MM-DD date column')
    p.add_argument('--amount-column', required=True, help='Currency amount column')
    p.add_argument('--group-column', required=True, help='Grouping text column')
    p.add_argument('--start-date', required=True, help='Inclusive ISO start date')
    p.add_argument('--end-date', required=True, help='Inclusive ISO end date')
    return p.parse_args()


def main():
    a = parse_args()
    try:
        start = datetime.strptime(a.start_date, '%Y-%m-%d').date()
        end = datetime.strptime(a.end_date, '%Y-%m-%d').date()
    except ValueError as e:
        raise SystemExit(f'Invalid range date: {e}')
    if start > end:
        raise SystemExit('start-date must not be after end-date')

    totals = defaultdict(Decimal)
    counts = defaultdict(int)
    seen = set()
    with open(a.input, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        needed = [a.id_column, a.date_column, a.amount_column, a.group_column]
        missing = [x for x in needed if x not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit('Missing columns: ' + ', '.join(missing))
        for row in reader:
            # Deduplicate before validation/filtering: retained row is the file's first ID occurrence.
            ident = row[a.id_column]
            if ident in seen:
                continue
            seen.add(ident)
            try:
                dt = datetime.strptime(row[a.date_column].strip(), '%Y-%m-%d').date()
            except (ValueError, AttributeError):
                continue
            if not start <= dt <= end:
                continue
            raw = (row[a.amount_column] or '').strip()
            if not raw or raw.upper() == 'N/A':
                continue
            try:
                amount = Decimal(raw.replace('$', '').replace(',', '').strip())
            except (InvalidOperation, AttributeError):
                continue
            group = (row[a.group_column] or '').strip().lower()
            counts[group] += 1
            totals[group] += amount

    cents = Decimal('0.01')
    groups = {}
    for group in sorted(counts):
        total = totals[group].quantize(cents, rounding=ROUND_HALF_UP)
        mean = (totals[group] / counts[group]).quantize(cents, rounding=ROUND_HALF_UP)
        groups[group] = {'count': counts[group], 'total': float(total), 'mean': float(mean)}
    # max preserves sorted insertion order for exact ties, yielding lexicographically smallest group.
    top = max(groups, key=lambda g: totals[g]) if groups else None
    with open(a.output, 'w', encoding='utf-8') as f:
        json.dump({'groups': groups, 'top_group': top}, f, indent=2, ensure_ascii=False)
        f.write('\n')

if __name__ == '__main__':
    main()
