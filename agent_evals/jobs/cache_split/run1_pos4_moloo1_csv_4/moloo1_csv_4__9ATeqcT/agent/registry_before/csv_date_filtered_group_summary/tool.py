#!/usr/bin/env python3
"""Create a date-filtered grouped numeric summary from a CSV."""
import argparse
import csv
import json
from collections import OrderedDict
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', required=True, help='Input CSV path')
    p.add_argument('--output', required=True, help='Output JSON path')
    p.add_argument('--id-column', required=True, help='Unique-record ID column; first occurrence is retained')
    p.add_argument('--date-column', required=True, help='Date column in YYYY-MM-DD format')
    p.add_argument('--start-date', required=True, help='Inclusive start date (YYYY-MM-DD)')
    p.add_argument('--end-date', required=True, help='Inclusive end date (YYYY-MM-DD)')
    p.add_argument('--value-column', required=True, help='Numeric amount column')
    p.add_argument('--group-column', required=True, help='Category column to trim and lowercase')
    p.add_argument('--currency-symbol', default='$', help='Leading currency symbol to remove (default: $)')
    p.add_argument('--null-values', default='N/A', help='Comma-separated case-insensitive null tokens (default: N/A)')
    return p.parse_args()


def main():
    a = parse_args()
    try:
        start = datetime.strptime(a.start_date, '%Y-%m-%d').date()
        end = datetime.strptime(a.end_date, '%Y-%m-%d').date()
    except ValueError as e:
        raise SystemExit(f'Invalid boundary date: {e}')
    if start > end:
        raise SystemExit('--start-date must not be after --end-date')
    nulls = {x.strip().casefold() for x in a.null_values.split(',')}
    required = {a.id_column, a.date_column, a.value_column, a.group_column}
    totals = OrderedDict()
    seen_ids = set()
    with open(a.input, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            missing = required - set(reader.fieldnames or [])
            raise SystemExit('Missing CSV columns: ' + ', '.join(sorted(missing)))
        for row in reader:
            record_id = row.get(a.id_column, '')
            # Deduplication is performed before filtering so "first occurrence" is literal.
            if record_id in seen_ids:
                continue
            seen_ids.add(record_id)
            raw_date = (row.get(a.date_column) or '').strip()
            try:
                date = datetime.strptime(raw_date, '%Y-%m-%d').date()
            except ValueError:
                continue
            if not start <= date <= end:
                continue
            raw_value = (row.get(a.value_column) or '').strip()
            if not raw_value or raw_value.casefold() in nulls:
                continue
            if a.currency_symbol and raw_value.startswith(a.currency_symbol):
                raw_value = raw_value[len(a.currency_symbol):].strip()
            try:
                value = Decimal(raw_value.replace(',', ''))
            except InvalidOperation:
                continue
            group = (row.get(a.group_column) or '').strip().lower()
            if not group:
                continue
            if group not in totals:
                totals[group] = [0, Decimal('0')]
            totals[group][0] += 1
            totals[group][1] += value
    q = Decimal('0.01')
    groups = {}
    for group, (count, total) in totals.items():
        rounded_total = total.quantize(q, rounding=ROUND_HALF_UP)
        mean = (total / count).quantize(q, rounding=ROUND_HALF_UP)
        groups[group] = {'count': count, 'total': float(rounded_total), 'mean': float(mean)}
    top = max(totals, key=lambda k: totals[k][1]) if totals else None
    with open(a.output, 'w', encoding='utf-8') as f:
        json.dump({'groups': groups, 'top_group': top}, f, indent=2, ensure_ascii=False)
        f.write('\n')

if __name__ == '__main__':
    main()
