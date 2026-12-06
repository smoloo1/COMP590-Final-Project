import argparse
import csv
import json
from collections import OrderedDict
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def main():
    parser = argparse.ArgumentParser(description="Filter CSV rows by date and write grouped counts, totals, and means as JSON.")
    parser.add_argument("--input", required=True, help="Input CSV path")
    parser.add_argument("--output", required=True, help="Output JSON path")
    parser.add_argument("--date-column", required=True, help="Column containing dates")
    parser.add_argument("--start-date", required=True, help="Inclusive start date")
    parser.add_argument("--end-date", required=True, help="Inclusive end date")
    parser.add_argument("--date-format", required=True, help="strptime format for input and range dates")
    parser.add_argument("--value-column", required=True, help="Numeric column to aggregate")
    parser.add_argument("--group-column", required=True, help="Column used for grouping")
    parser.add_argument("--dedupe-column", required=True, help="Column whose first occurrence is retained")
    parser.add_argument("--strip-prefix", default="$", help="Optional leading prefix to remove from numeric values (default: $)")
    args = parser.parse_args()

    start = datetime.strptime(args.start_date, args.date_format).date()
    end = datetime.strptime(args.end_date, args.date_format).date()
    if end < start:
        parser.error("--end-date must be on or after --start-date")

    groups = OrderedDict()
    seen = set()
    with open(args.input, "r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        required = {args.date_column, args.value_column, args.group_column, args.dedupe_column}
        missing = required - set(reader.fieldnames or [])
        if missing:
            parser.error("Missing CSV column(s): " + ", ".join(sorted(missing)))
        for row in reader:
            identity = (row.get(args.dedupe_column) or "").strip()
            if identity in seen:
                continue
            seen.add(identity)

            date_text = (row.get(args.date_column) or "").strip()
            try:
                trip_date = datetime.strptime(date_text, args.date_format).date()
            except ValueError:
                continue
            if not start <= trip_date <= end:
                continue

            raw_value = (row.get(args.value_column) or "").strip()
            if not raw_value or raw_value.upper() == "N/A":
                continue
            if args.strip_prefix and raw_value.startswith(args.strip_prefix):
                raw_value = raw_value[len(args.strip_prefix):].strip()
            raw_value = raw_value.replace(",", "").strip()
            try:
                value = Decimal(raw_value)
            except InvalidOperation:
                continue
            if not value.is_finite():
                continue

            group = (row.get(args.group_column) or "").strip().lower()
            if group not in groups:
                groups[group] = {"count": 0, "sum": Decimal("0")}
            groups[group]["count"] += 1
            groups[group]["sum"] += value

    result_groups = OrderedDict()
    for group, item in groups.items():
        total = item["sum"]
        mean = total / item["count"]
        result_groups[group] = {
            "count": item["count"],
            "total": float(total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
            "mean": float(mean.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)),
        }

    top_group = max(groups, key=lambda name: groups[name]["sum"]) if groups else None
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump({"groups": result_groups, "top_group": top_group}, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(json.dumps({"groups": result_groups, "top_group": top_group}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
