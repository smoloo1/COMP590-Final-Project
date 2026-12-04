#!/usr/bin/env python3
import argparse
import csv
import json
from collections import OrderedDict
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def money(text):
    s = text.strip()
    if not s or s.upper() == 'N/A':
        return None
    if s.startswith('$'):
        s = s[1:].strip()
    s = s.replace(',', '')
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def rounded_number(value):
    q = value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    # Convert through string so JSON contains ordinary numeric values, not Decimal.
    return float(q)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--group-column', required=True)
    p.add_argument('--amount-column', required=True)
    p.add_argument('--date-column', required=True)
    p.add_argument('--id-column', required=True)
    p.add_argument('--start-date', required=True)
    p.add_argument('--end-date', required=True)
    args = p.parse_args()

    start = date.fromisoformat(args.start_date)
    end = date.fromisoformat(args.end_date)
    seen = set()
    aggregates = OrderedDict()
    with open(args.input, newline='', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            record_id = row.get(args.id_column, '')
            if record_id in seen:
                continue
            seen.add(record_id)
            try:
                received = date.fromisoformat(row[args.date_column].strip())
            except (KeyError, ValueError, TypeError):
                continue
            if not (start <= received <= end):
                continue
            amount = money(row.get(args.amount_column, ''))
            if amount is None:
                continue
            group = row.get(args.group_column, '').strip().lower()
            if group not in aggregates:
                aggregates[group] = [0, Decimal('0')]
            aggregates[group][0] += 1
            aggregates[group][1] += amount

    groups = OrderedDict()
    for group, (count, total) in aggregates.items():
        groups[group] = {
            'count': count,
            'total': rounded_number(total),
            'mean': rounded_number(total / count),
        }
    top_group = max(aggregates, key=lambda key: aggregates[key][1]) if aggregates else None
    result = {'groups': groups, 'top_group': top_group}
    with open(args.output, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=2)
        f.write('\n')


if __name__ == '__main__':
    main()
