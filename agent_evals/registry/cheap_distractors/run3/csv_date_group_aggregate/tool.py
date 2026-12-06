#!/usr/bin/env python3
import argparse
import csv
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, help='Input CSV path')
    parser.add_argument('--output', required=True, help='Output JSON path')
    parser.add_argument('--group-column', required=True, help='Column to group by')
    parser.add_argument('--date-column', required=True, help='Date column in YYYY-MM-DD format')
    parser.add_argument('--id-column', required=True, help='Column used to keep only the first record per ID')
    parser.add_argument('--value-column', required=True, help='Numeric column to clean and aggregate')
    parser.add_argument('--start', required=True, help='Inclusive start date, YYYY-MM-DD')
    parser.add_argument('--end', required=True, help='Inclusive end date, YYYY-MM-DD')
    args = parser.parse_args()

    start = date.fromisoformat(args.start)
    end = date.fromisoformat(args.end)
    if end < start:
        parser.error('--end must not precede --start')

    seen_ids = set()
    grouped = defaultdict(list)
    required = {args.group_column, args.date_column, args.id_column, args.value_column}
    with open(args.input, newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream)
        missing = required - set(reader.fieldnames or [])
        if missing:
            parser.error('CSV is missing columns: ' + ', '.join(sorted(missing)))
        for row in reader:
            record_id = (row.get(args.id_column) or '').strip()
            if record_id in seen_ids:
                continue
            # Mark every first occurrence as seen, even if it is later filtered out.
            seen_ids.add(record_id)

            raw_date = (row.get(args.date_column) or '').strip()
            try:
                ordered = date.fromisoformat(raw_date)
            except ValueError:
                continue
            if not start <= ordered <= end:
                continue

            raw_value = (row.get(args.value_column) or '').strip()
            if not raw_value or raw_value.casefold() == 'n/a':
                continue
            cleaned_value = raw_value.replace('$', '').replace(',', '').strip()
            try:
                value = Decimal(cleaned_value)
            except InvalidOperation:
                continue
            if not value.is_finite():
                continue

            group = (row.get(args.group_column) or '').strip().lower()
            if not group:
                continue
            grouped[group].append(value)

    output_groups = {}
    totals = {}
    for group in sorted(grouped):
        values = grouped[group]
        total = sum(values, Decimal('0'))
        mean = total / len(values)
        total_rounded = total.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        mean_rounded = mean.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        output_groups[group] = {
            'count': len(values),
            'total': float(total_rounded),
            'mean': float(mean_rounded),
        }
        totals[group] = total

    top_group = max(totals, key=lambda group: (totals[group], group)) if totals else None
    result = {'groups': output_groups, 'top_group': top_group}
    with open(args.output, 'w', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
        stream.write('\n')

    print(json.dumps({'groups': len(output_groups), 'top_group': top_group}, ensure_ascii=False))


if __name__ == '__main__':
    main()
