import argparse, csv, statistics
p = argparse.ArgumentParser(description="Summary statistics for one numeric CSV column.")
p.add_argument("--input", required=True)
p.add_argument("--column", required=True)
a = p.parse_args()
vals = [float(r[a.column]) for r in csv.DictReader(open(a.input, newline="")) if r[a.column]]
print(f"n={len(vals)} min={min(vals)} max={max(vals)} "
      f"mean={statistics.mean(vals):.2f} median={statistics.median(vals):.2f}")
