# Supplier purchase totals

`/app/data/purchases.csv` contains purchase records exported from an accounting system. Compute, for each
`supplier`, the number of records, the total `amount`, and the mean `amount` for records
whose `purchase_date` is between 2026-02-01 and 2026-02-28
inclusive.

Clean the data with these rules:

1. `purchase_date` values use the `YYYY-MM-DD` format.
2. `amount` values may contain a leading `$`, thousands separators (`,`), and
   surrounding spaces. Exclude rows where `amount` is empty or `N/A`.
3. `supplier` values vary in letter case and surrounding whitespace. Trim them and
   compare them case-insensitively; report them in lowercase.
4. Some records appear more than once with the same `purchase_id`. Count each
   `purchase_id` only once, keeping its first occurrence.

Write the result to `/app/answer.json` in this shape:

```json
{
  "groups": {
    "<supplier in lowercase>": {"count": 3, "total": 1234.5, "mean": 411.5}
  },
  "top_group": "<supplier with the largest total>"
}
```

Round `total` and `mean` to two decimal places. Include only groups that have at
least one record after cleaning and filtering.
