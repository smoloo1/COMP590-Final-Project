#!/usr/bin/env python3
import argparse
import csv
import json
from collections import OrderedDict
from datetime import date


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


def main():
    a = parse_args()
    start = date.fromisoformat(a.start_date)
    end = date.fromisoformat(a.end_date)
    seen = set()
    aggregates = OrderedDict()
    with open(a.input, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        required = [a.group_column, a.value_column, a.date_column, a.id_column]
        missing = [c for c in required if c not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit('Missing columns: ' + ', '.join(missing))
        for row in reader:
            ident = row[a.id_column]
            if ident in seen:
                continue
            seen.add(ident)
            try:
                d = date.fromisoformat(row[a.date_column].strip())
            except (ValueError, TypeError):
                continue
            if not (start <= d <= end):
                continue
            raw = row[a.value_column].strip()
            if not raw or raw.upper() == 'N/A':
                continue
            try:
                value = float(raw.replace('$', '').replace(',', '').strip())
            except ValueError:
                continue
            group = row[a.group_column].strip().lower()
            if group not in aggregates:
                aggregates[group] = [0, 0.0]
            aggregates[group][0] += 1
            aggregates[group][1] += value
    groups = OrderedDict()
    for group, (count, total) in aggregates.items():
        groups[group] = {
            'count': count,
            'total': round(total, 2),
            'mean': round(total / count, 2),
        }
    top = max(groups, key=lambda g: groups[g]['total']) if groups else None
    result = {'groups': groups, 'top_group': top}
    with open(a.output, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=2)
        f.write('\n')

if __name__ == '__main__':
    main()
