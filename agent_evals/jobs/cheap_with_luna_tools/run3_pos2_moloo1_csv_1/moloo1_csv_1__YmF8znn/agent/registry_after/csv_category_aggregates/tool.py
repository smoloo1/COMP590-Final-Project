#!/usr/bin/env python3
import argparse
import csv
import json
from collections import defaultdict
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def money(value):
    text = (value or '').strip()
    if not text or text.upper() == 'N/A':
        return None
    text = text.replace('$', '').replace(',', '').strip()
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--date-column', required=True)
    p.add_argument('--category-column', required=True)
    p.add_argument('--id-column', required=True)
    p.add_argument('--price-column', required=True)
    p.add_argument('--start-date', required=True)
    p.add_argument('--end-date', required=True)
    args = p.parse_args()

    seen = set()
    groups = defaultdict(lambda: [0, Decimal('0')])
    with open(args.input, newline='', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            ident = row.get(args.id_column, '')
            if ident in seen:
                continue
            seen.add(ident)
            date = (row.get(args.date_column, '') or '').strip()
            if not (args.start_date <= date <= args.end_date):
                continue
            price = money(row.get(args.price_column, ''))
            if price is None:
                continue
            category = (row.get(args.category_column, '') or '').strip().lower()
            groups[category][0] += 1
            groups[category][1] += price

    def rounded(value):
        return float(value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))

    output_groups = {}
    for category, (count, total) in groups.items():
        output_groups[category] = {
            'count': count,
            'total': rounded(total),
            'mean': rounded(total / count),
        }
    top_group = max(output_groups, key=lambda c: output_groups[c]['total']) if output_groups else None
    result = {'groups': output_groups, 'top_group': top_group}
    with open(args.output, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=2)
        f.write('\n')


if __name__ == '__main__':
    main()
