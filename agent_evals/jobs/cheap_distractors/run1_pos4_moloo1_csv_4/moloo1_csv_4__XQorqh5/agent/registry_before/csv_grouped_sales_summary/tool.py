#!/usr/bin/env python3
"""Aggregate cleaned CSV values by category over an inclusive date range."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, help='Input CSV path')
    parser.add_argument('--output', required=True, help='Output JSON path')
    parser.add_argument('--group-column', required=True, help='Category column to group by')
    parser.add_argument('--value-column', required=True, help='Numeric column to aggregate')
    parser.add_argument('--date-column', required=True, help='Date column used for filtering (YYYY-MM-DD)')
    parser.add_argument('--id-column', required=True, help='Identifier column used for first-occurrence deduplication')
    parser.add_argument('--start', required=True, help='Inclusive start date, YYYY-MM-DD')
    parser.add_argument('--end', required=True, help='Inclusive end date, YYYY-MM-DD')
    return parser.parse_args()


def money(raw):
    cleaned = raw.strip()
    if not cleaned or cleaned.casefold() == 'n/a':
        return None
    cleaned = cleaned.replace('$', '').replace(',', '').strip()
    if not cleaned:
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def rounded(value):
    return float(value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def main():
    args = parse_args()
    start, end = date.fromisoformat(args.start), date.fromisoformat(args.end)
    if end < start:
        raise SystemExit('--end must not be earlier than --start')

    totals = defaultdict(Decimal)
    counts = defaultdict(int)
    seen = set()
    with open(args.input, newline='', encoding='utf-8-sig') as source:
        reader = csv.DictReader(source)
        required = [args.group_column, args.value_column, args.date_column, args.id_column]
        missing = [name for name in required if name not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit('Missing CSV column(s): ' + ', '.join(missing))
        for row in reader:
            identifier = row.get(args.id_column, '')
            if identifier in seen:
                continue
            seen.add(identifier)

            try:
                order_date = date.fromisoformat(row.get(args.date_column, '').strip())
            except (ValueError, AttributeError):
                continue
            if not start <= order_date <= end:
                continue
            value = money(row.get(args.value_column, '') or '')
            if value is None:
                continue
            group = (row.get(args.group_column, '') or '').strip().lower()
            if not group:
                continue
            counts[group] += 1
            totals[group] += value

    groups = {}
    for group in counts:
        groups[group] = {
            'count': counts[group],
            'total': rounded(totals[group]),
            'mean': rounded(totals[group] / counts[group]),
        }
    top_group = max(totals, key=totals.get) if totals else None
    with open(args.output, 'w', encoding='utf-8') as target:
        json.dump({'groups': groups, 'top_group': top_group}, target, indent=2)
        target.write('\n')


if __name__ == '__main__':
    main()
