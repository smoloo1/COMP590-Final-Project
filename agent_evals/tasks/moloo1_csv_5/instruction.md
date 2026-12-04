# Product category order totals

`/app/data/orders.csv` contains order lines from an online store. Compute, for each
`category`, the number of records, the total `price`, and the mean `price` for records
whose `ordered` is between 2026-10-01 and 2026-11-15
inclusive.

Clean the data with these rules:

1. `ordered` values use the `YYYY-MM-DD` format.
2. `price` values may contain a leading `$`, thousands separators (`,`), and
   surrounding spaces. Exclude rows where `price` is empty or `N/A`.
3. `category` values vary in letter case and surrounding whitespace. Trim them and
   compare them case-insensitively; report them in lowercase.
4. Some records appear more than once with the same `line_id`. Count each
   `line_id` only once, keeping its first occurrence.

Write the result to `/app/answer.json` in this shape:

```json
{
  "groups": {
    "<category in lowercase>": {"count": 3, "total": 1234.5, "mean": 411.5}
  },
  "top_group": "<category with the largest total>"
}
```

Round `total` and `mean` to two decimal places. Include only groups that have at
least one record after cleaning and filtering.
