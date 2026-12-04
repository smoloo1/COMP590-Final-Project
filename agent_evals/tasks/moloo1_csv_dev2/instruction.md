# Store refund totals

`/app/data/refunds.csv` contains refunds issued by a retail chain. Compute, for each
`store`, the number of records, the total `refund_amount`, and the mean `refund_amount` for records
whose `refund_date` is between 2026-05-01 and 2026-05-31
inclusive.

Clean the data with these rules:

1. `refund_date` values use the `YYYY-MM-DD` format.
2. `refund_amount` values may contain a leading `$`, thousands separators (`,`), and
   surrounding spaces. Exclude rows where `refund_amount` is empty or `N/A`.
3. `store` values vary in letter case and surrounding whitespace. Trim them and
   compare them case-insensitively; report them in lowercase.
4. Some records appear more than once with the same `refund_id`. Count each
   `refund_id` only once, keeping its first occurrence.

Write the result to `/app/answer.json` in this shape:

```json
{
  "groups": {
    "<store in lowercase>": {"count": 3, "total": 1234.5, "mean": 411.5}
  },
  "top_group": "<store with the largest total>"
}
```

Round `total` and `mean` to two decimal places. Include only groups that have at
least one record after cleaning and filtering.
