# Warehouse picking routes

`/app/data/aisles.txt` lists walking distances between aisle junctions in a warehouse. For each query in
`/app/data/queries.csv` (columns `from,to`), find the route from `from` to `to`
with the smallest total weight.

Read the network with these rules:

1. Ignore blank lines and lines that start with `#`. On other lines, text after
   `#` is a comment.
2. Each remaining line is a connection written `<junction> - <junction> : <weight>`,
   with any amount of whitespace (including none) around `-` and `:`.
   Junction names contain only letters and digits and are
   case-sensitive. Weights are positive integers. Connections can be used in
   both directions.
3. A connection marked `[closed]` after its weight is unavailable. Ignore it.
4. The same pair of junctions may be listed more than once, in either order.
   Use the smallest weight listed for that pair.

Write the result to `/app/answer.json` in this shape, with one entry per query
in the same order as `queries.csv`:

```json
{
  "routes": [
    {"from": "<junction>", "to": "<junction>", "distance": 17, "path": ["<from>", "...", "<to>"]}
  ]
}
```

`distance` is the total weight of the route, and `path` lists every junction on
it, including both ends. If no route exists, use `"distance": null` and
`"path": []`.
