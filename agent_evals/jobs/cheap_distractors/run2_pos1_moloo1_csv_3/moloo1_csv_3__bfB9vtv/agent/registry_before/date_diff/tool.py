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
