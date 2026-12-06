import argparse, collections, re
STOP = set("the a an and or of to in is it for on that with as was are be this by".split())
p = argparse.ArgumentParser(description="Top word frequencies in a text file.")
p.add_argument("--input", required=True)
p.add_argument("--top", type=int, default=20)
a = p.parse_args()
words = re.findall(r"[a-z']+", open(a.input, encoding="utf-8").read().lower())
for w, n in collections.Counter(w for w in words if w not in STOP).most_common(a.top):
    print(f"{w}\t{n}")
