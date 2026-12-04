#!/bin/bash
set -euo pipefail

python - <<'PY'
import csv
import json
from decimal import ROUND_HALF_UP, Decimal

seen = set()
totals = {}
counts = {}
with open("/app/data/expenses.csv", newline="") as handle:
    for row in csv.DictReader(handle):
        if row["expense_id"] in seen:
            continue
        seen.add(row["expense_id"])
        if not "2026-04-01" <= row["posted_on"].strip() <= "2026-06-30":
            continue
        raw = row["cost"].strip().replace("$", "").replace(",", "")
        if raw in ("", "N/A"):
            continue
        group = row["department"].strip().lower()
        totals[group] = totals.get(group, Decimal(0)) + Decimal(raw)
        counts[group] = counts.get(group, 0) + 1

cent = Decimal("0.01")
money = lambda value: float(value.quantize(cent, rounding=ROUND_HALF_UP))
answer = {
    "groups": {
        group: {
            "count": counts[group],
            "total": money(total),
            "mean": money(total / counts[group]),
        }
        for group, total in sorted(totals.items())
    },
    "top_group": max(totals, key=lambda group: totals[group]),
}
with open("/app/answer.json", "w") as handle:
    json.dump(answer, handle, indent=2)
PY
