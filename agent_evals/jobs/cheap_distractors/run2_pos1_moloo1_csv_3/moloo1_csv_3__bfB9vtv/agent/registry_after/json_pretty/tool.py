import argparse, json
p = argparse.ArgumentParser(description="Validate and pretty-print JSON.")
p.add_argument("--input", required=True)
p.add_argument("--output", required=True)
p.add_argument("--indent", type=int, default=2)
a = p.parse_args()
data = json.load(open(a.input, encoding="utf-8"))
json.dump(data, open(a.output, "w", encoding="utf-8"), indent=a.indent, sort_keys=True)
print(f"valid JSON, wrote {a.output}")
