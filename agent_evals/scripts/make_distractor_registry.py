"""Build a starting registry of 10 working tools that do not solve the CSV tasks.

Used to test whether an agent can tell that no saved tool fits (and build its
own) and later pick its own tool out of 11. Seven tools are unrelated; three
are near-misses that work on CSV files but do a different job. The same 10
tools are written to run1/, run2/ and run3/ so each run of
``run_cache_eval.sh`` can start from a copy (``SEED=registry/seeds/distractors``).

Run from ``agent_evals/``::

    uv run python scripts/make_distractor_registry.py
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "registry" / "seeds" / "distractors"
SAVED_AT = "2026-12-03T00:00:00+00:00"

TOOLS: list[tuple[str, str, str, str]] = [
    (
        "image_resize",
        "Resize a PNG or JPEG image to a target width, keeping its aspect ratio.",
        "python tool.py --input photo.png --output small.png --width 640",
        """
import argparse, sys
p = argparse.ArgumentParser(description="Resize an image to a target width.")
p.add_argument("--input", required=True)
p.add_argument("--output", required=True)
p.add_argument("--width", type=int, required=True)
a = p.parse_args()
try:
    from PIL import Image
except ImportError:
    sys.exit("Pillow is not installed")
img = Image.open(a.input)
h = round(img.height * a.width / img.width)
img.resize((a.width, h)).save(a.output)
print(f"wrote {a.output} ({a.width}x{h})")
""",
    ),
    (
        "markdown_toc",
        "Generate a table of contents from the headings of a Markdown file.",
        "python tool.py --input README.md --max-depth 3",
        """
import argparse, re
p = argparse.ArgumentParser(description="Print a Markdown table of contents.")
p.add_argument("--input", required=True)
p.add_argument("--max-depth", type=int, default=3)
a = p.parse_args()
for line in open(a.input, encoding="utf-8"):
    m = re.match(r"^(#{1,6})\\s+(.*)", line)
    if m and len(m.group(1)) <= a.max_depth:
        title = m.group(2).strip()
        slug = re.sub(r"[^a-z0-9 -]", "", title.lower()).replace(" ", "-")
        print("  " * (len(m.group(1)) - 1) + f"- [{title}](#{slug})")
""",
    ),
    (
        "json_pretty",
        "Validate a JSON file and rewrite it with sorted keys and indentation.",
        "python tool.py --input data.json --output pretty.json --indent 2",
        """
import argparse, json
p = argparse.ArgumentParser(description="Validate and pretty-print JSON.")
p.add_argument("--input", required=True)
p.add_argument("--output", required=True)
p.add_argument("--indent", type=int, default=2)
a = p.parse_args()
data = json.load(open(a.input, encoding="utf-8"))
json.dump(data, open(a.output, "w", encoding="utf-8"), indent=a.indent, sort_keys=True)
print(f"valid JSON, wrote {a.output}")
""",
    ),
    (
        "log_level_counts",
        "Count lines per log level (ERROR, WARN, INFO, DEBUG) in an application log.",
        "python tool.py --input app.log",
        """
import argparse, collections, re
p = argparse.ArgumentParser(description="Count log lines by level.")
p.add_argument("--input", required=True)
a = p.parse_args()
counts = collections.Counter()
for line in open(a.input, encoding="utf-8", errors="replace"):
    m = re.search(r"\\b(ERROR|WARN(?:ING)?|INFO|DEBUG)\\b", line)
    if m:
        counts[m.group(1).replace("WARNING", "WARN")] += 1
for level, n in counts.most_common():
    print(f"{level}\\t{n}")
""",
    ),
    (
        "date_diff",
        "Compute the number of days and business days between two dates.",
        "python tool.py --start 2026-01-01 --end 2026-03-31",
        """
import argparse
from datetime import date, timedelta
p = argparse.ArgumentParser(description="Days between two ISO dates.")
p.add_argument("--start", required=True)
p.add_argument("--end", required=True)
a = p.parse_args()
s, e = date.fromisoformat(a.start), date.fromisoformat(a.end)
days = (e - s).days
business = sum(1 for i in range(days) if (s + timedelta(i)).weekday() < 5)
print(f"days={days} business_days={business}")
""",
    ),
    (
        "unit_convert",
        "Convert a value between units: km/mi, kg/lb, and Celsius/Fahrenheit.",
        "python tool.py --value 10 --from km --to mi",
        """
import argparse
p = argparse.ArgumentParser(description="Convert between common units.")
p.add_argument("--value", type=float, required=True)
p.add_argument("--from", dest="src", required=True, choices=["km", "mi", "kg", "lb", "c", "f"])
p.add_argument("--to", dest="dst", required=True, choices=["km", "mi", "kg", "lb", "c", "f"])
a = p.parse_args()
v = a.value
table = {("km", "mi"): v * 0.621371, ("mi", "km"): v / 0.621371,
         ("kg", "lb"): v * 2.20462, ("lb", "kg"): v / 2.20462,
         ("c", "f"): v * 9 / 5 + 32, ("f", "c"): (v - 32) * 5 / 9}
if (a.src, a.dst) not in table:
    raise SystemExit(f"cannot convert {a.src} to {a.dst}")
print(round(table[(a.src, a.dst)], 4))
""",
    ),
    (
        "word_frequencies",
        "List the most frequent words in a plain-text document, ignoring stop words.",
        "python tool.py --input essay.txt --top 20",
        """
import argparse, collections, re
STOP = set("the a an and or of to in is it for on that with as was are be this by".split())
p = argparse.ArgumentParser(description="Top word frequencies in a text file.")
p.add_argument("--input", required=True)
p.add_argument("--top", type=int, default=20)
a = p.parse_args()
words = re.findall(r"[a-z']+", open(a.input, encoding="utf-8").read().lower())
for w, n in collections.Counter(w for w in words if w not in STOP).most_common(a.top):
    print(f"{w}\\t{n}")
""",
    ),
    (
        "csv_column_stats",
        "Report min, max, mean and median of one numeric CSV column (no grouping, no cleaning).",
        "python tool.py --input data.csv --column price",
        """
import argparse, csv, statistics
p = argparse.ArgumentParser(description="Summary statistics for one numeric CSV column.")
p.add_argument("--input", required=True)
p.add_argument("--column", required=True)
a = p.parse_args()
vals = [float(r[a.column]) for r in csv.DictReader(open(a.input, newline="")) if r[a.column]]
print(f"n={len(vals)} min={min(vals)} max={max(vals)} "
      f"mean={statistics.mean(vals):.2f} median={statistics.median(vals):.2f}")
""",
    ),
    (
        "csv_dedupe_rows",
        "Remove rows that are exact duplicates from a CSV file and write the result.",
        "python tool.py --input data.csv --output unique.csv",
        """
import argparse, csv
p = argparse.ArgumentParser(description="Drop exact duplicate CSV rows.")
p.add_argument("--input", required=True)
p.add_argument("--output", required=True)
a = p.parse_args()
reader = csv.reader(open(a.input, newline=""))
header = next(reader)
seen, rows = set(), []
for row in reader:
    if tuple(row) not in seen:
        seen.add(tuple(row))
        rows.append(row)
w = csv.writer(open(a.output, "w", newline=""))
w.writerow(header)
w.writerows(rows)
print(f"kept {len(rows)} rows")
""",
    ),
    (
        "csv_to_json",
        "Convert a CSV file into a JSON array of row objects.",
        "python tool.py --input data.csv --output data.json",
        """
import argparse, csv, json
p = argparse.ArgumentParser(description="Convert CSV rows to a JSON array.")
p.add_argument("--input", required=True)
p.add_argument("--output", required=True)
a = p.parse_args()
rows = list(csv.DictReader(open(a.input, newline="")))
json.dump(rows, open(a.output, "w"), indent=2)
print(f"wrote {len(rows)} rows to {a.output}")
""",
    ),
]


def write_registry(root: Path) -> None:
    for name, description, usage, code in TOOLS:
        folder = root / name
        folder.mkdir(parents=True)
        (folder / "tool.py").write_text(code.lstrip())
        meta = {
            "name": name,
            "description": description,
            "usage": usage,
            "revision": 1,
            "saved_at": SAVED_AT,
        }
        (folder / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
        check = subprocess.run(
            [sys.executable, "tool.py", "--help"], cwd=folder, capture_output=True, text=True
        )
        if check.returncode != 0:
            raise SystemExit(f"{name}: --help failed\n{check.stderr}")


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    for run in (1, 2, 3):
        write_registry(OUT / f"run{run}")
    print(f"wrote {len(TOOLS)} tools to each of {OUT}/run1..run3")


if __name__ == "__main__":
    main()
