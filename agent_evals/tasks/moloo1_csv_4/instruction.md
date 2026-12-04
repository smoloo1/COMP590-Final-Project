# City ride fare totals

`/app/data/rides.csv` contains completed trips from a ride-share service. Compute, for each
`city`, the number of records, the total `fare`, and the mean `fare` for records
whose `trip_date` is between 2026-07-01 and 2026-07-31
inclusive.

Clean the data with these rules:

1. `trip_date` values use the `YYYY-MM-DD` format.
2. `fare` values may contain a leading `$`, thousands separators (`,`), and
   surrounding spaces. Exclude rows where `fare` is empty or `N/A`.
3. `city` values vary in letter case and surrounding whitespace. Trim them and
   compare them case-insensitively; report them in lowercase.
4. Some records appear more than once with the same `trip_id`. Count each
   `trip_id` only once, keeping its first occurrence.

Write the result to `/app/answer.json` in this shape:

```json
{
  "groups": {
    "<city in lowercase>": {"count": 3, "total": 1234.5, "mean": 411.5}
  },
  "top_group": "<city with the largest total>"
}
```

Round `total` and `mean` to two decimal places. Include only groups that have at
least one record after cleaning and filtering.
