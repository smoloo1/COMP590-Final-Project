# Cheapest flight itineraries

`/app/data/flights.txt` lists fares in dollars between airports. For each query in
`/app/data/queries.csv` (columns `from,to`), find the route from `from` to `to`
with the smallest total weight.

Read the network with these rules:

1. Ignore blank lines and lines that start with `#`. On other lines, text after
   `#` is a comment.
2. Each remaining line is a connection written `<airport> - <airport> : <weight>`,
   with any amount of whitespace (including none) around `-` and `:`.
   Airport names contain only letters and digits and are
   case-sensitive. Weights are positive integers. Connections can be used in
   both directions.
3. A connection marked `[closed]` after its weight is unavailable. Ignore it.
4. The same pair of airports may be listed more than once, in either order.
   Use the smallest weight listed for that pair.

Write the result to `/app/answer.json` in this shape, with one entry per query
in the same order as `queries.csv`:

```json
{
  "routes": [
    {"from": "<airport>", "to": "<airport>", "distance": 17, "path": ["<from>", "...", "<to>"]}
  ]
}
```

`distance` is the total weight of the route, and `path` lists every airport on
it, including both ends. If no route exists, use `"distance": null` and
`"path": []`.
