# Campaign donation totals

`/app/data/donations.csv` contains donations received by a nonprofit. Compute, for each
`campaign`, the number of records, the total `gift_amount`, and the mean `gift_amount` for records
whose `received` is between 2025-09-01 and 2025-12-31
inclusive.

Clean the data with these rules:

1. `received` values use the `YYYY-MM-DD` format.
2. `gift_amount` values may contain a leading `$`, thousands separators (`,`), and
   surrounding spaces. Exclude rows where `gift_amount` is empty or `N/A`.
3. `campaign` values vary in letter case and surrounding whitespace. Trim them and
   compare them case-insensitively; report them in lowercase.
4. Some records appear more than once with the same `gift_id`. Count each
   `gift_id` only once, keeping its first occurrence.

Write the result to `/app/answer.json` in this shape:

```json
{
  "groups": {
    "<campaign in lowercase>": {"count": 3, "total": 1234.5, "mean": 411.5}
  },
  "top_group": "<campaign with the largest total>"
}
```

Round `total` and `mean` to two decimal places. Include only groups that have at
least one record after cleaning and filtering.
