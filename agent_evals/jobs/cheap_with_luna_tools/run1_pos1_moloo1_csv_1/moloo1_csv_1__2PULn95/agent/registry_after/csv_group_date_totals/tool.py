#!/usr/bin/env python3
import argparse
import csv
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--group-column', required=True)
    p.add_argument('--value-column', required=True)
    p.add_argument('--date-column', required=True)
    p.add_argument('--id-column', required=True)
    p.add_argument('--start-date', required=True)
    p.add_argument('--end-date', required=True)
    return p.parse_args()


def money(value):
    text = value.strip()
    if not text or text.upper() == 'N/A':
        return None
    if text.startswith('$'):
        text = text[1:].strip()
    text = text.replace(',', '')
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def two_places(value):
    return float(value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def main():
    a = parse_args()
    start = date.fromisoformat(a.start_date)
    end = date.fromisoformat(a.end_date)
    seen = set()
    totals = defaultdict(lambda: [0, Decimal('0')])
    with open(a.input, newline='', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            ident = row.get(a.id_column, '')
            if ident in seen:
                continue
            seen.add(ident)
            try:
                when = date.fromisoformat(row.get(a.date_column, '').strip())
            except (ValueError, AttributeError):
                continue
            if not (start <= when <= end):
                continue
            value = money(row.get(a.value_column, ''))
            if value is None:
                continue
            group = row.get(a.group_column, '').strip().lower()
            if not group:
                continue
            totals[group][0] += 1
            totals[group][1] += value
    groups = {}
    for group, (count, total) in totals.items():
        groups[group] = {'count': count, 'total': two_places(total),
                         'mean': two_places(total / count)}
    top = max(groups, key=lambda g: groups[g]['total']) if groups else None
    result = {'groups': groups, 'top_group': top}
    with open(a.output, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
        f.write('\n')


if __name__ == '__main__':
    main()
