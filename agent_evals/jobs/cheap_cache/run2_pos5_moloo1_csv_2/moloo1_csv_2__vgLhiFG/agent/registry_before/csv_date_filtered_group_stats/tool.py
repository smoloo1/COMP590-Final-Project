#!/usr/bin/env python3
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
    parser.add_argument('--group-column', required=True, help='Column used to group records')
    parser.add_argument('--date-column', required=True, help='Date column in YYYY-MM-DD format')
    parser.add_argument('--value-column', required=True, help='Numeric value column to aggregate')
    parser.add_argument('--dedupe-column', required=True, help='Column identifying duplicate records')
    parser.add_argument('--start-date', required=True, help='Inclusive start date (YYYY-MM-DD)')
    parser.add_argument('--end-date', required=True, help='Inclusive end date (YYYY-MM-DD)')
    return parser.parse_args()


def rounded_number(value):
    rounded = value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    # JSON numbers should not carry unnecessary trailing zeroes.
    return float(rounded)


def main():
    args = parse_args()
    start = date.fromisoformat(args.start_date)
    end = date.fromisoformat(args.end_date)
    if start > end:
        raise SystemExit('start-date must be on or before end-date')

    totals = defaultdict(Decimal)
    counts = defaultdict(int)
    seen = set()

    with open(args.input, newline='', encoding='utf-8-sig') as source:
        reader = csv.DictReader(source)
        required = {args.group_column, args.date_column, args.value_column, args.dedupe_column}
        missing = required.difference(reader.fieldnames or [])
        if missing:
            raise SystemExit('Missing CSV column(s): ' + ', '.join(sorted(missing)))

        for row in reader:
            record_id = (row.get(args.dedupe_column) or '').strip()
            if record_id in seen:
                continue
            seen.add(record_id)

            raw_date = (row.get(args.date_column) or '').strip()
            try:
                received = date.fromisoformat(raw_date)
            except ValueError:
                continue
            if not start <= received <= end:
                continue

            raw_value = (row.get(args.value_column) or '').strip()
            if not raw_value or raw_value.casefold() == 'n/a':
                continue
            normalized_value = raw_value.replace('$', '').replace(',', '').strip()
            try:
                amount = Decimal(normalized_value)
            except InvalidOperation:
                continue

            group = (row.get(args.group_column) or '').strip().casefold()
            totals[group] += amount
            counts[group] += 1

    groups = {}
    for group in sorted(counts):
        total = totals[group]
        groups[group] = {
            'count': counts[group],
            'total': rounded_number(total),
            'mean': rounded_number(total / counts[group]),
        }
    top_group = max(groups, key=lambda group: (totals[group], group)) if groups else None
    result = {'groups': groups, 'top_group': top_group}

    with open(args.output, 'w', encoding='utf-8') as destination:
        json.dump(result, destination, indent=2, ensure_ascii=False)
        destination.write('\n')


if __name__ == '__main__':
    main()
