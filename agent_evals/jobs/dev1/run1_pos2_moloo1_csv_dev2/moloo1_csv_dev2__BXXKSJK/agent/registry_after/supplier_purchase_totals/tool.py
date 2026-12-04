import argparse, csv, json
from collections import OrderedDict
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import date


def money(value):
    value = value.strip()
    if not value or value.upper() == 'N/A':
        return None
    value = value.replace('$', '').replace(',', '').strip()
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def rounded_number(value):
    q = value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return int(q) if q == q.to_integral() else float(q)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--output', required=True)
    ap.add_argument('--date-column', required=True)
    ap.add_argument('--amount-column', required=True)
    ap.add_argument('--supplier-column', required=True)
    ap.add_argument('--id-column', required=True)
    ap.add_argument('--start-date', required=True)
    ap.add_argument('--end-date', required=True)
    args = ap.parse_args()

    start, end = date.fromisoformat(args.start_date), date.fromisoformat(args.end_date)
    seen = set()
    groups = OrderedDict()
    with open(args.input, newline='', encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            purchase_id = row[args.id_column]
            if purchase_id in seen:
                continue
            seen.add(purchase_id)
            try:
                d = date.fromisoformat(row[args.date_column].strip())
            except (ValueError, AttributeError):
                continue
            if not (start <= d <= end):
                continue
            amount = money(row[args.amount_column])
            if amount is None:
                continue
            supplier = row[args.supplier_column].strip().lower()
            if supplier not in groups:
                groups[supplier] = [0, Decimal('0')]
            groups[supplier][0] += 1
            groups[supplier][1] += amount

    output_groups = OrderedDict()
    for supplier, (count, total) in groups.items():
        output_groups[supplier] = {
            'count': count,
            'total': rounded_number(total),
            'mean': rounded_number(total / count),
        }
    top = max(groups, key=lambda s: groups[s][1]) if groups else None
    result = {'groups': output_groups, 'top_group': top}
    with open(args.output, 'w', encoding='utf-8') as f:
        json.dump(result, f, indent=2)
        f.write('\n')


if __name__ == '__main__':
    main()
