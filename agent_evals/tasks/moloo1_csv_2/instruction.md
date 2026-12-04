# Department expense totals

`/app/data/expenses.csv` contains employee expense reports. Compute, for each
`department`, the number of records, the total `cost`, and the mean `cost` for records
whose `posted_on` is between 2026-04-01 and 2026-06-30
inclusive.

Clean the data with these rules:

1. `posted_on` values use the `YYYY-MM-DD` format.
2. `cost` values may contain a leading `$`, thousands separators (`,`), and
   surrounding spaces. Exclude rows where `cost` is empty or `N/A`.
3. `department` values vary in letter case and surrounding whitespace. Trim them and
   compare them case-insensitively; report them in lowercase.
4. Some records appear more than once with the same `expense_id`. Count each
   `expense_id` only once, keeping its first occurrence.

Write the result to `/app/answer.json` in this shape:

```json
{
  "groups": {
    "<department in lowercase>": {"count": 3, "total": 1234.5, "mean": 411.5}
  },
  "top_group": "<department with the largest total>"
}
```

Round `total` and `mean` to two decimal places. Include only groups that have at
least one record after cleaning and filtering.
