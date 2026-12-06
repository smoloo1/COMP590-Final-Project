import argparse, csv, json
p = argparse.ArgumentParser(description="Convert CSV rows to a JSON array.")
p.add_argument("--input", required=True)
p.add_argument("--output", required=True)
a = p.parse_args()
rows = list(csv.DictReader(open(a.input, newline="")))
json.dump(rows, open(a.output, "w"), indent=2)
print(f"wrote {len(rows)} rows to {a.output}")
