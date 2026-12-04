#!/usr/bin/env python3
import argparse
import csv
import json
import re
from collections import OrderedDict
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, help='Input CSV path')
    parser.add_argument('--output', required=True, help='Output JSON path')
    parser.add_argument('--group-column', required=True, help='Column to group by')
    parser.add_argument('--value-column', required=True, help='Numeric column to summarize')
    parser.add_argument('--date-column', required=True, help='Date column used for filtering (YYYY-MM-DD)')
    parser.add_argument('--start-date', required=True, help='Inclusive start date (YYYY-MM-DD)')
    parser.add_argument('--end-date', required=True, help='Inclusive end date (YYYY-MM-DD)')
    parser.add_argument('--dedupe-column', required=True, help='Column whose first occurrence is retained')
    parser.add_argument('--normalize-group-case', choices=['none', 'lower', 'upper'], default='none')
    parser.add_argument('--currency-clean', action='store_true', help='Remove dollar signs and commas from values')
    parser.add_argument('--missing-values', nargs='*', default=[''], help='Value tokens to exclude (case-insensitive)')
    parser.add_argument('--top-group', action='store_true', help='Include the group with the largest total')
    parser.add_argument('--precision', type=int, default=2, help='Decimal places for total and mean')
    return parser.parse_args()


def main():
    args = parse_args()
    start = date.fromisoformat(args.start_date)
    end = date.fromisoformat(args.end_date)
    if start > end:
        raise SystemExit('--start-date must not be after --end-date')
    if args.precision < 0:
        raise SystemExit('--precision must be nonnegative')
    missing = {token.strip().casefold() for token in args.missing_values}
    groups = OrderedDict()
    seen = set()

    with open(args.input, 'r', newline='', encoding='utf-8-sig') as source:
        reader = csv.DictReader(source)
        needed = {args.group_column, args.value_column, args.date_column, args.dedupe_column}
        absent = needed - set(reader.fieldnames or [])
        if absent:
            raise SystemExit('Missing CSV columns: ' + ', '.join(sorted(absent)))
        for row in reader:
            key = row.get(args.dedupe_column, '')
            # A repeated identifier is discarded even if its first row is later filtered out.
            if key in seen:
                continue
            seen.add(key)

            raw_value = (row.get(args.value_column) or '').strip()
            if raw_value.casefold() in missing:
                continue
            if args.currency_clean:
                raw_value = raw_value.replace('$', '').replace(',', '').strip()
            try:
                value = Decimal(raw_value)
            except InvalidOperation:
                continue
            if not value.is_finite():
                continue

            try:
                row_date = date.fromisoformat((row.get(args.date_column) or '').strip())
            except ValueError:
                continue
            if not start <= row_date <= end:
                continue

            group = (row.get(args.group_column) or '').strip()
            if args.normalize_group_case == 'lower':
                group = group.lower()
            elif args.normalize_group_case == 'upper':
                group = group.upper()
            if not group:
                continue
            if group not in groups:
                groups[group] = {'count': 0, 'sum': Decimal('0')}
            groups[group]['count'] += 1
            groups[group]['sum'] += value

    quantum = Decimal('1').scaleb(-args.precision)
    result_groups = {}
    for name, data in groups.items():
        total = data['sum'].quantize(quantum, rounding=ROUND_HALF_UP)
        mean = (data['sum'] / data['count']).quantize(quantum, rounding=ROUND_HALF_UP)
        result_groups[name] = {
            'count': data['count'],
            'total': float(total),
            'mean': float(mean),
        }

    result = {'groups': result_groups}
    if args.top_group:
        if groups:
            # Stable lexical tie-break makes the output deterministic.
            result['top_group'] = min(groups, key=lambda name: (-groups[name]['sum'], name))
        else:
            result['top_group'] = None

    with open(args.output, 'w', encoding='utf-8') as target:
        json.dump(result, target, indent=2, ensure_ascii=False)
        target.write('\n')


if __name__ == '__main__':
    main()
