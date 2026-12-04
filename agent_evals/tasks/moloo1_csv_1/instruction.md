# Regional sales totals

`/app/data/sales.csv` contains sales orders exported from a point-of-sale system. Compute, for each
`region`, the number of records, the total `revenue`, and the mean `revenue` for records
whose `order_date` is between 2026-01-01 and 2026-03-31
inclusive.

Clean the data with these rules:

1. `order_date` values use the `YYYY-MM-DD` format.
2. `revenue` values may contain a leading `$`, thousands separators (`,`), and
   surrounding spaces. Exclude rows where `revenue` is empty or `N/A`.
3. `region` values vary in letter case and surrounding whitespace. Trim them and
   compare them case-insensitively; report them in lowercase.
4. Some records appear more than once with the same `order_id`. Count each
   `order_id` only once, keeping its first occurrence.

Write the result to `/app/answer.json` in this shape:

```json
{
  "groups": {
    "<region in lowercase>": {"count": 3, "total": 1234.5, "mean": 411.5}
  },
  "top_group": "<region with the largest total>"
}
```

Round `total` and `mean` to two decimal places. Include only groups that have at
least one record after cleaning and filtering.
