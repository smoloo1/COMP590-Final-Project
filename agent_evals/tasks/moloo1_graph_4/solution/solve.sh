#!/bin/bash
set -euo pipefail

python - <<'PY'
import csv
import heapq
import json
import re

NODE = r"([A-Za-z0-9]+)"
EDGE = re.compile(rf"^\s*{NODE}\s*-\s*{NODE}\s*:\s*(\d+)\s*(\[closed\])?\s*$")
graph = {}
with open("/app/data/flights.txt") as handle:
    for line in handle:
        line = line.split("#", 1)[0]
        if not line.strip():
            continue
        u, v, weight, closed = EDGE.match(line).groups()
        if closed:
            continue
        weight = int(weight)
        for a, b in ((u, v), (v, u)):
            graph.setdefault(a, {})
            graph[a][b] = min(weight, graph[a].get(b, weight))


def shortest(source, target):
    dist, prev, heap = {source: 0}, {}, [(0, source)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        for v, w in graph.get(u, {}).items():
            if v not in dist or d + w < dist[v]:
                dist[v], prev[v] = d + w, u
                heapq.heappush(heap, (d + w, v))
    if target not in dist:
        return None, []
    path = [target]
    while path[-1] != source:
        path.append(prev[path[-1]])
    return dist[target], path[::-1]


routes = []
with open("/app/data/queries.csv", newline="") as handle:
    for row in csv.DictReader(handle):
        distance, path = shortest(row["from"], row["to"])
        routes.append({"from": row["from"], "to": row["to"], "distance": distance, "path": path})
with open("/app/answer.json", "w") as handle:
    json.dump({"routes": routes}, handle, indent=2)
PY
