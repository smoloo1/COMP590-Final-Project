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
