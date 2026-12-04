"""Generate the CSV-analysis task family for the tool-caching experiment.

Every task asks for the same computation (clean a messy CSV, deduplicate by id,
filter by date, then aggregate a value column per group) over a different file,
schema, and date range. The expected answer is computed from the clean values
drawn at generation time, before any formatting noise is applied, so it does
not depend on the reference solution in ``solve.sh``.

Run from ``agent_evals/``::

    uv run python scripts/gen_csv_tasks.py
"""

import csv
import json
import random
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "tasks"
CENT = Decimal("0.01")
NOTES = [
    "",
    "",
    "",
    "rush",
    "follow up, per email",
    "approved by manager",
    "split, see ticket",
    "n/a",
]


@dataclass(frozen=True)
class Spec:
    name: str
    title: str
    file: str
    description: str
    id_col: str
    id_prefix: str
    date_col: str
    group_col: str
    value_col: str
    extra_col: str
    extra_values: tuple[str, ...]
    groups: tuple[str, ...]
    start: date
    end: date
    rows: int
    seed: int


SPECS = [
    Spec(
        "moloo1_csv_dev",
        "Supplier purchase totals",
        "purchases.csv",
        "purchase records exported from an accounting system",
        "purchase_id",
        "P",
        "purchase_date",
        "supplier",
        "amount",
        "buyer",
        ("kim", "lee", "patel", "garcia"),
        ("acme", "globex", "initech", "umbrella"),
        date(2026, 2, 1),
        date(2026, 2, 28),
        220,
        100,
    ),
    Spec(
        "moloo1_csv_dev2",
        "Store refund totals",
        "refunds.csv",
        "refunds issued by a retail chain",
        "refund_id",
        "RF",
        "refund_date",
        "store",
        "refund_amount",
        "reason",
        ("damaged", "late", "wrong item", "changed mind"),
        ("downtown", "airport", "mall", "outlet", "campus"),
        date(2026, 5, 1),
        date(2026, 5, 31),
        240,
        106,
    ),
    Spec(
        "moloo1_csv_1",
        "Regional sales totals",
        "sales.csv",
        "sales orders exported from a point-of-sale system",
        "order_id",
        "SO-",
        "order_date",
        "region",
        "revenue",
        "sales_rep",
        ("avery", "jordan", "morgan", "riley", "quinn"),
        ("north", "south", "east", "west", "central"),
        date(2026, 1, 1),
        date(2026, 3, 31),
        320,
        101,
    ),
    Spec(
        "moloo1_csv_2",
        "Department expense totals",
        "expenses.csv",
        "employee expense reports",
        "expense_id",
        "EXP",
        "posted_on",
        "department",
        "cost",
        "employee",
        ("e101", "e204", "e318", "e422", "e537", "e640"),
        ("engineering", "marketing", "sales", "support", "finance", "legal"),
        date(2026, 4, 1),
        date(2026, 6, 30),
        360,
        102,
    ),
    Spec(
        "moloo1_csv_3",
        "Campaign donation totals",
        "donations.csv",
        "donations received by a nonprofit",
        "gift_id",
        "G",
        "received",
        "campaign",
        "gift_amount",
        "channel",
        ("online", "mail", "event", "phone"),
        ("spring drive", "alumni fund", "scholarship", "library"),
        date(2025, 9, 1),
        date(2025, 12, 31),
        300,
        103,
    ),
    Spec(
        "moloo1_csv_4",
        "City ride fare totals",
        "rides.csv",
        "completed trips from a ride-share service",
        "trip_id",
        "T",
        "trip_date",
        "city",
        "fare",
        "vehicle",
        ("sedan", "suv", "van", "compact"),
        ("chapel hill", "durham", "raleigh", "cary"),
        date(2026, 7, 1),
        date(2026, 7, 31),
        280,
        104,
    ),
    Spec(
        "moloo1_csv_5",
        "Product category order totals",
        "orders.csv",
        "order lines from an online store",
        "line_id",
        "L",
        "ordered",
        "category",
        "price",
        "warehouse",
        ("rdu1", "rdu2", "clt1"),
        ("books", "electronics", "garden", "toys", "grocery", "apparel"),
        date(2026, 10, 1),
        date(2026, 11, 15),
        400,
        105,
    ),
]


def messy_group(rng: random.Random, group: str) -> str:
    cased = rng.choice([group, group.upper(), group.title(), group.capitalize()])
    return " " * rng.choice([0, 0, 0, 1, 2]) + cased + " " * rng.choice([0, 0, 1, 3])


def messy_value(rng: random.Random, value: Decimal) -> str:
    plain = f"{value:.2f}"
    comma = f"{value:,.2f}"
    trimmed = plain.rstrip("0").rstrip(".") if "." in plain else plain
    text = rng.choice([plain, plain, f"${plain}", f"${comma}", comma, trimmed])
    return " " * rng.choice([0, 0, 1]) + text + " " * rng.choice([0, 0, 2])


def money(value: Decimal) -> float:
    return float(value.quantize(CENT, rounding=ROUND_HALF_UP))


def build(spec: Spec) -> tuple[list[dict[str, str]], dict[str, object]]:
    rng = random.Random(spec.seed)
    window_start = spec.start - timedelta(days=45)
    span = (spec.end - spec.start).days + 90
    rows: list[dict[str, str]] = []
    totals: dict[str, Decimal] = {}
    counts: dict[str, int] = {}

    for i in range(spec.rows):
        day = window_start + timedelta(days=rng.randint(0, span))
        group = rng.choice(spec.groups)
        value = Decimal(rng.randint(500, 250_000)) / 100
        missing = rng.random() < 0.06
        rows.append(
            {
                spec.id_col: f"{spec.id_prefix}{10_000 + i}",
                spec.date_col: day.isoformat(),
                spec.group_col: messy_group(rng, group),
                spec.value_col: rng.choice(["", "N/A"]) if missing else messy_value(rng, value),
                spec.extra_col: rng.choice(spec.extra_values),
                "notes": rng.choice(NOTES),
            }
        )
        if not missing and spec.start <= day <= spec.end:
            totals[group] = totals.get(group, Decimal(0)) + value
            counts[group] = counts.get(group, 0) + 1

    # Exact duplicate rows, each placed after its original.
    for original in rng.sample(rows, k=spec.rows // 15):
        position = rows.index(original)
        rows.insert(rng.randint(position + 1, len(rows)), dict(original))

    ranked = sorted(totals.items(), key=lambda item: item[1], reverse=True)
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        raise ValueError(f"{spec.name}: tied top group; change the seed")
    expected: dict[str, object] = {
        "groups": {
            group: {
                "count": counts[group],
                "total": money(total),
                "mean": money(total / counts[group]),
            }
            for group, total in sorted(totals.items())
        },
        "top_group": ranked[0][0],
    }
    return rows, expected


def instruction(spec: Spec) -> str:
    g, v = spec.group_col, spec.value_col
    return f"""# {spec.title}

`/app/data/{spec.file}` contains {spec.description}. Compute, for each
`{g}`, the number of records, the total `{v}`, and the mean `{v}` for records
whose `{spec.date_col}` is between {spec.start.isoformat()} and {spec.end.isoformat()}
inclusive.

Clean the data with these rules:

1. `{spec.date_col}` values use the `YYYY-MM-DD` format.
2. `{v}` values may contain a leading `$`, thousands separators (`,`), and
   surrounding spaces. Exclude rows where `{v}` is empty or `N/A`.
3. `{g}` values vary in letter case and surrounding whitespace. Trim them and
   compare them case-insensitively; report them in lowercase.
4. Some records appear more than once with the same `{spec.id_col}`. Count each
   `{spec.id_col}` only once, keeping its first occurrence.

Write the result to `/app/answer.json` in this shape:

```json
{{
  "groups": {{
    "<{g} in lowercase>": {{"count": 3, "total": 1234.5, "mean": 411.5}}
  }},
  "top_group": "<{g} with the largest total>"
}}
```

Round `total` and `mean` to two decimal places. Include only groups that have at
least one record after cleaning and filtering.
"""


SOLVE = """#!/bin/bash
set -euo pipefail

python - <<'PY'
import csv
import json
from decimal import ROUND_HALF_UP, Decimal

seen = set()
totals = {{}}
counts = {{}}
with open("/app/data/{file}", newline="") as handle:
    for row in csv.DictReader(handle):
        if row["{id_col}"] in seen:
            continue
        seen.add(row["{id_col}"])
        if not "{start}" <= row["{date_col}"].strip() <= "{end}":
            continue
        raw = row["{value_col}"].strip().replace("$", "").replace(",", "")
        if raw in ("", "N/A"):
            continue
        group = row["{group_col}"].strip().lower()
        totals[group] = totals.get(group, Decimal(0)) + Decimal(raw)
        counts[group] = counts.get(group, 0) + 1

cent = Decimal("0.01")
money = lambda value: float(value.quantize(cent, rounding=ROUND_HALF_UP))
answer = {{
    "groups": {{
        group: {{
            "count": counts[group],
            "total": money(total),
            "mean": money(total / counts[group]),
        }}
        for group, total in sorted(totals.items())
    }},
    "top_group": max(totals, key=lambda group: totals[group]),
}}
with open("/app/answer.json", "w") as handle:
    json.dump(answer, handle, indent=2)
PY
"""

DOCKERFILE = """FROM python:3.12-slim-bookworm

RUN python -m pip install --no-cache-dir pytest==9.1.1 pandas==2.2.3

WORKDIR /app
COPY {file} /app/data/{file}
"""

TASK_TOML = """version = "1.0"

[metadata]
category = "data-analysis"
tags = ["csv", "aggregation", "tool-caching"{dev_tag}]
difficulty = "medium"

[agent]
timeout_sec = 600.0

[verifier]
timeout_sec = 30.0

[environment]
build_timeout_sec = 600.0
cpus = 1
memory_mb = 1024
storage_mb = 2048
"""

TEST_SH = """#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
if python -m pytest -q /tests/test_outputs.py; then
    echo 1 > /logs/verifier/reward.txt
else
    echo 0 > /logs/verifier/reward.txt
fi
"""

TEST_OUTPUTS = '''"""Compare /app/answer.json with the expected per-group aggregates."""

import json
from pathlib import Path

import pytest

ANSWER = Path("/app/answer.json")
EXPECTED = json.loads((Path(__file__).parent / "expected.json").read_text())
TOLERANCE = 0.01


@pytest.fixture(scope="module")
def answer():
    assert ANSWER.is_file(), "/app/answer.json was not written"
    return json.loads(ANSWER.read_text())


def test_group_names(answer):
    assert sorted(answer["groups"]) == sorted(EXPECTED["groups"])


@pytest.mark.parametrize("group", sorted(EXPECTED["groups"]))
def test_group_values(answer, group):
    actual = answer["groups"][group]
    expected = EXPECTED["groups"][group]
    assert actual["count"] == expected["count"]
    assert actual["total"] == pytest.approx(expected["total"], abs=TOLERANCE)
    assert actual["mean"] == pytest.approx(expected["mean"], abs=TOLERANCE)


def test_top_group(answer):
    assert answer["top_group"] == EXPECTED["top_group"]
'''


def write(path: Path, text: str, executable: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    if executable:
        path.chmod(0o755)


def generate(spec: Spec) -> None:
    rows, expected = build(spec)
    task = ROOT / spec.name
    columns = [spec.id_col, spec.date_col, spec.group_col, spec.value_col]
    columns += [spec.extra_col, "notes"]
    random.Random(spec.seed + 1).shuffle(columns)

    data = task / "environment" / spec.file
    data.parent.mkdir(parents=True, exist_ok=True)
    with data.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

    write(task / "instruction.md", instruction(spec))
    write(task / "environment" / "Dockerfile", DOCKERFILE.format(file=spec.file))
    dev_tag = ', "dev"' if "_dev" in spec.name else ""
    write(task / "task.toml", TASK_TOML.format(dev_tag=dev_tag))
    solve = SOLVE.format(
        file=spec.file,
        id_col=spec.id_col,
        date_col=spec.date_col,
        group_col=spec.group_col,
        value_col=spec.value_col,
        start=spec.start.isoformat(),
        end=spec.end.isoformat(),
    )
    write(task / "solution" / "solve.sh", solve, executable=True)
    write(task / "tests" / "test.sh", TEST_SH, executable=True)
    write(task / "tests" / "test_outputs.py", TEST_OUTPUTS)
    write(task / "tests" / "expected.json", json.dumps(expected, indent=2) + "\n")


def main() -> None:
    for spec in SPECS:
        generate(spec)
        print(f"wrote {spec.name}")


if __name__ == "__main__":
    main()
