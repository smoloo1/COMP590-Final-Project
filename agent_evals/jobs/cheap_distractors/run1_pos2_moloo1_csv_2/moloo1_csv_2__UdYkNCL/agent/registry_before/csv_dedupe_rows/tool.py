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
