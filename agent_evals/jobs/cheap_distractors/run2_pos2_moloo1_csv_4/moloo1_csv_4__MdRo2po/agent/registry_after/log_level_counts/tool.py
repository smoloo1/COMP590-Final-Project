import argparse, collections, re
p = argparse.ArgumentParser(description="Count log lines by level.")
p.add_argument("--input", required=True)
a = p.parse_args()
counts = collections.Counter()
for line in open(a.input, encoding="utf-8", errors="replace"):
    m = re.search(r"\b(ERROR|WARN(?:ING)?|INFO|DEBUG)\b", line)
    if m:
        counts[m.group(1).replace("WARNING", "WARN")] += 1
for level, n in counts.most_common():
    print(f"{level}\t{n}")
