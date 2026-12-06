import argparse, re
p = argparse.ArgumentParser(description="Print a Markdown table of contents.")
p.add_argument("--input", required=True)
p.add_argument("--max-depth", type=int, default=3)
a = p.parse_args()
for line in open(a.input, encoding="utf-8"):
    m = re.match(r"^(#{1,6})\s+(.*)", line)
    if m and len(m.group(1)) <= a.max_depth:
        title = m.group(2).strip()
        slug = re.sub(r"[^a-z0-9 -]", "", title.lower()).replace(" ", "-")
        print("  " * (len(m.group(1)) - 1) + f"- [{title}](#{slug})")
