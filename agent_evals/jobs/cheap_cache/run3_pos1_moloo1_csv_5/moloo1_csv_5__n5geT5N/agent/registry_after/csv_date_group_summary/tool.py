#!/usr/bin/env python3
import argparse
import csv
import json
from collections import defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, help='Input CSV path')
    parser.add_argument('--output', required=True, help='Output JSON path')
    parser.add_argument('--date-column', required=True)
    parser.add_argument('--group-column', required=True)
    parser.add_argument('--value-column', required=True)
    parser.add_argument('--dedupe-column', required=True)
    parser.add_argument('--start-date', required=True, help='Inclusive YYYY-MM-DD')
    parser.add_argument('--end-date', required=True, help='Inclusive YYYY-MM-DD')
    parser.add_argument('--missing-values', nargs='*', default=['', 'N/A'],
                        help='Case-insensitive values excluded from numeric aggregation')
    parser.add_argument('--encoding', default='utf-8-sig')
    return parser.parse_args()


def date_value(value):
    value = (value or '').strip()
    parsed = datetime.strptime(value, '%Y-%m-%d').date()
    if parsed.isoformat() != value:
        raise ValueError('date is not in YYYY-MM-DD format')
    return parsed


def main():
    args = parse_args()
    start, end = date_value(args.start_date), date_value(args.end_date)
    if end < start:
        raise ValueError('end date precedes start date')

    missing = {v.strip().casefold() for v in args.missing_values}
    totals = defaultdict(Decimal)
    counts = defaultdict(int)
    seen = set()

    with open(args.input, 'r', encoding=args.encoding, newline='') as source:
        reader = csv.DictReader(source)
        required = [args.date_column, args.group_column, args.value_column, args.dedupe_column]
        absent = [name for name in required if name not in (reader.fieldnames or [])]
        if absent:
            raise ValueError('Missing CSV columns: ' + ', '.join(absent))
        for row in reader:
            raw_id = (row.get(args.dedupe_column) or '').strip()
            if raw_id:
                if raw_id in seen:
                    continue
                # Mark before filtering: the first source occurrence is authoritative.
                seen.add(raw_id)

            raw_price = (row.get(args.value_column) or '').strip()
            if raw_price.casefold() in missing:
                continue
            cleaned = raw_price.replace('$', '').replace(',', '').strip()
            try:
                price = Decimal(cleaned)
            except InvalidOperation:
                continue
            if not price.is_finite():
                continue

            try:
                ordered = date_value(row.get(args.date_column))
            except (ValueError, TypeError):
                continue
            if not start <= ordered <= end:
                continue

            category = (row.get(args.group_column) or '').strip().lower()
            counts[category] += 1
            totals[category] += price

    quant = Decimal('0.01')
    groups = {}
    for category in sorted(counts):
        total = totals[category].quantize(quant, rounding=ROUND_HALF_UP)
        mean = (totals[category] / counts[category]).quantize(quant, rounding=ROUND_HALF_UP)
        groups[category] = {
            'count': counts[category],
            'total': float(total),
            'mean': float(mean),
        }

    top_group = None
    if groups:
        top_group = min(groups, key=lambda category: (-totals[category], category))
    result = {'groups': groups, 'top_group': top_group}
    with open(args.output, 'w', encoding='utf-8') as target:
        json.dump(result, target, indent=2, ensure_ascii=False)
        target.write('\n')


if __name__ == '__main__':
    main()
