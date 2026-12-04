#!/usr/bin/env python3
import argparse
import csv
import json
from collections import OrderedDict
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def money(value):
    text = (value or '').strip()
    if not text or text.upper() == 'N/A':
        return None
    text = text.replace('$', '').replace(',', '').strip()
    if not text or text.upper() == 'N/A':
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def rounded_number(value):
    result = value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    # Convert to int where appropriate, otherwise float for ordinary JSON numbers.
    if result == result.to_integral_value():
        return int(result)
    return float(result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--date-column', required=True)
    parser.add_argument('--amount-column', required=True)
    parser.add_argument('--group-column', required=True)
    parser.add_argument('--id-column', required=True)
    parser.add_argument('--start-date', required=True)
    parser.add_argument('--end-date', required=True)
    args = parser.parse_args()

    start = date.fromisoformat(args.start_date)
    end = date.fromisoformat(args.end_date)
    seen = set()
    groups = OrderedDict()
    with open(args.input, newline='', encoding='utf-8-sig') as source:
        for row in csv.DictReader(source):
            record_id = row.get(args.id_column, '')
            if record_id in seen:
                continue
            seen.add(record_id)
            try:
                purchase_day = date.fromisoformat((row.get(args.date_column) or '').strip())
            except ValueError:
                continue
            if not (start <= purchase_day <= end):
                continue
            amount = money(row.get(args.amount_column))
            if amount is None:
                continue
            group = (row.get(args.group_column) or '').strip().lower()
            if group not in groups:
                groups[group] = {'count': 0, 'total': Decimal('0')}
            groups[group]['count'] += 1
            groups[group]['total'] += amount

    output_groups = OrderedDict()
    for group, data in groups.items():
        output_groups[group] = {
            'count': data['count'],
            'total': rounded_number(data['total']),
            'mean': rounded_number(data['total'] / data['count']),
        }
    top_group = max(groups, key=lambda name: groups[name]['total']) if groups else None
    result = {'groups': output_groups, 'top_group': top_group}
    with open(args.output, 'w', encoding='utf-8') as target:
        json.dump(result, target, indent=2)
        target.write('\n')


if __name__ == '__main__':
    main()
