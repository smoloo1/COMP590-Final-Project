"""Generate the graph shortest-path task family for the tool-caching experiment.

Every task asks for the same computation (parse a messy weighted edge list,
drop closed edges, keep the cheapest duplicate, then answer shortest-route
queries) over a different network and query set. Expected answers come from
Dijkstra on the clean graph drawn at generation time, before formatting noise,
closed shortcuts, and costlier duplicates are added, so they do not depend on
the reference solution in ``solve.sh``. Every reachable query has exactly one
shortest path, so paths are compared exactly.

Run from ``agent_evals/``::

    uv run python scripts/gen_graph_tasks.py
"""

import heapq
import json
import random
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "tasks"
Graph = dict[str, dict[str, int]]
COMMENTS = ["# checked 2026-03", "# survey data", "# verify weight", "# legacy"]


@dataclass(frozen=True)
class Spec:
    name: str
    title: str
    file: str
    description: str
    node: str
    prefix: str
    nodes: int
    queries: int
    seed: int


SPECS = [
    Spec(
        "moloo1_graph_dev",
        "Warehouse picking routes",
        "aisles.txt",
        "walking distances between aisle junctions in a warehouse",
        "junction",
        "A",
        26,
        4,
        200,
    ),
    Spec(
        "moloo1_graph_dev2",
        "Drone delivery hops",
        "hops.txt",
        "battery costs between drone charging pads",
        "pad",
        "D",
        30,
        4,
        206,
    ),
    Spec(
        "moloo1_graph_1",
        "Shortest road routes",
        "roads.txt",
        "road distances in miles between towns",
        "town",
        "T",
        40,
        5,
        201,
    ),
    Spec(
        "moloo1_graph_2",
        "Lowest-latency network paths",
        "links.txt",
        "link latencies in milliseconds between routers",
        "router",
        "R",
        50,
        5,
        202,
    ),
    Spec(
        "moloo1_graph_3",
        "Fastest subway trips",
        "subway.txt",
        "travel times in minutes between subway stations",
        "station",
        "S",
        36,
        5,
        203,
    ),
    Spec(
        "moloo1_graph_4",
        "Cheapest flight itineraries",
        "flights.txt",
        "fares in dollars between airports",
        "airport",
        "AP",
        45,
        5,
        204,
    ),
    Spec(
        "moloo1_graph_5",
        "Lowest-cost pipeline routes",
        "pipes.txt",
        "pumping costs between pipeline junctions",
        "junction",
        "J",
        60,
        5,
        205,
    ),
]


def add_edge(graph: Graph, u: str, v: str, weight: int) -> None:
    graph.setdefault(u, {})[v] = weight
    graph.setdefault(v, {})[u] = weight


def dijkstra(graph: Graph, source: str) -> tuple[dict[str, int], dict[str, str], dict[str, int]]:
    """Return distances, predecessors, and the number of shortest paths to each node."""
    dist = {source: 0}
    prev: dict[str, str] = {}
    ways = {source: 1}
    heap = [(0, source)]
    done: set[str] = set()
    while heap:
        d, u = heapq.heappop(heap)
        if u in done:
            continue
        done.add(u)
        for v, w in graph.get(u, {}).items():
            nd = d + w
            if v not in dist or nd < dist[v]:
                dist[v], prev[v], ways[v] = nd, u, ways[u]
                heapq.heappush(heap, (nd, v))
            elif nd == dist[v] and v not in done:
                ways[v] += ways[u]
    return dist, prev, ways


def route(prev: dict[str, str], source: str, target: str) -> list[str]:
    path = [target]
    while path[-1] != source:
        path.append(prev[path[-1]])
    return path[::-1]


def answers(graph: Graph, queries: list[tuple[str, str]]) -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for source, target in queries:
        dist, prev, _ = dijkstra(graph, source)
        found = target in dist
        out.append(
            {
                "from": source,
                "to": target,
                "distance": dist[target] if found else None,
                "path": route(prev, source, target) if found else [],
            }
        )
    return out


def spaces(rng: random.Random) -> str:
    return " " * rng.choice([0, 1, 1, 1, 2, 3])


def edge_line(rng: random.Random, u: str, v: str, weight: int, closed: bool) -> str:
    if rng.random() < 0.5:
        u, v = v, u
    s = lambda: spaces(rng)  # noqa: E731
    text = f"{s()}{u}{s()}-{s()}{v}{s()}:{s()}{weight}"
    if closed:
        text += f"{s()} [closed]"
    if rng.random() < 0.15:
        text += f"  {rng.choice(COMMENTS)}"
    return text


Line = tuple[str, str, int, bool]


def misread(lines: list[Line], keep_closed: bool, duplicate: str) -> Graph:
    """Build the graph a solver with one rule wrong would see."""
    graph: Graph = {}
    for u, v, w, closed in lines:
        if closed and not keep_closed:
            continue
        old = graph.get(u, {}).get(v)
        if old is not None:
            w = {"first": old, "last": w, "max": max(old, w), "min": min(old, w)}[duplicate]
        add_edge(graph, u, v, w)
    return graph


def every_rule_matters(lines: list[Line], queries: list[tuple[str, str]], graph: Graph) -> bool:
    expected = answers(graph, queries)
    if answers(misread(lines, False, "min"), queries) != expected:
        raise AssertionError("parsing the listed lines correctly must give the expected answer")
    mistakes = [(True, "min"), (False, "first"), (False, "last"), (False, "max")]
    return all(answers(misread(lines, *m), queries) != expected for m in mistakes)


def build(spec: Spec) -> tuple[list[str], list[tuple[str, str]], Graph]:
    # Retry with derived seeds until skipping any rule changes at least one answer.
    for attempt in range(100):
        result = build_once(spec, spec.seed + 1000 * attempt)
        if result is not None:
            return result
    raise ValueError(f"{spec.name}: no seed made every rule matter")


def build_once(spec: Spec, seed: int) -> tuple[list[str], list[tuple[str, str]], Graph] | None:
    rng = random.Random(seed)
    names = [f"{spec.prefix}{i:02d}" for i in range(1, spec.nodes + 4)]
    rng.shuffle(names)
    main, island = names[: spec.nodes], names[spec.nodes :]

    graph: Graph = {}
    for i in range(1, len(main)):  # a random spanning tree keeps the main part connected
        add_edge(graph, main[i], main[rng.randrange(i)], rng.randint(4, 20))
    while sum(len(n) for n in graph.values()) // 2 < int(spec.nodes * 1.6):
        u, v = rng.sample(main, 2)
        if v not in graph.get(u, {}):
            add_edge(graph, u, v, rng.randint(4, 20))
    add_edge(graph, island[0], island[1], rng.randint(4, 20))  # unreachable component
    add_edge(graph, island[1], island[2], rng.randint(4, 20))

    lines: list[Line] = [(u, v, w, False) for u in graph for v, w in graph[u].items() if u < v]
    pairs = [(u, v) for u, v, _, _ in lines]
    for u, v in rng.sample(pairs, k=spec.nodes // 3):  # costlier duplicates
        lines.append((u, v, graph[u][v] + rng.randint(1, 10), False))
    closed = 0
    while closed < spec.nodes // 4:  # cheap shortcuts that must be ignored
        u, v = rng.sample(main, 2)
        if v not in graph[u]:
            lines.append((u, v, rng.randint(1, 3), True))
            closed += 1
    rng.shuffle(lines)

    queries: list[tuple[str, str]] = []
    while len(queries) < spec.queries - 1:
        source, target = rng.sample(main, 2)
        _, prev, ways = dijkstra(graph, source)
        if ways[target] == 1 and len(route(prev, source, target)) >= 4:
            if (source, target) not in queries:
                queries.append((source, target))
    queries.insert(rng.randrange(len(queries) + 1), (rng.choice(main), island[2]))
    if not every_rule_matters(lines, queries, graph):
        return None

    text = [f"# {spec.description}", "# format: node - node : weight", ""]
    for u, v, w, is_closed in lines:
        text.append(edge_line(rng, u, v, w, is_closed))
        if rng.random() < 0.05:
            text.append(rng.choice(["", rng.choice(COMMENTS)]))
    return text, queries, graph


def instruction(spec: Spec) -> str:
    node = spec.node
    return f"""# {spec.title}

`/app/data/{spec.file}` lists {spec.description}. For each query in
`/app/data/queries.csv` (columns `from,to`), find the route from `from` to `to`
with the smallest total weight.

Read the network with these rules:

1. Ignore blank lines and lines that start with `#`. On other lines, text after
   `#` is a comment.
2. Each remaining line is a connection written `<{node}> - <{node}> : <weight>`,
   with any amount of whitespace (including none) around `-` and `:`.
   {node.capitalize()} names contain only letters and digits and are
   case-sensitive. Weights are positive integers. Connections can be used in
   both directions.
3. A connection marked `[closed]` after its weight is unavailable. Ignore it.
4. The same pair of {node}s may be listed more than once, in either order.
   Use the smallest weight listed for that pair.

Write the result to `/app/answer.json` in this shape, with one entry per query
in the same order as `queries.csv`:

```json
{{
  "routes": [
    {{"from": "<{node}>", "to": "<{node}>", "distance": 17, "path": ["<from>", "...", "<to>"]}}
  ]
}}
```

`distance` is the total weight of the route, and `path` lists every {node} on
it, including both ends. If no route exists, use `"distance": null` and
`"path": []`.
"""


SOLVE = """#!/bin/bash
set -euo pipefail

python - <<'PY'
import csv
import heapq
import json
import re

NODE = r"([A-Za-z0-9]+)"
EDGE = re.compile(rf"^\\s*{{NODE}}\\s*-\\s*{{NODE}}\\s*:\\s*(\\d+)\\s*(\\[closed\\])?\\s*$")
graph = {{}}
with open("/app/data/{file}") as handle:
    for line in handle:
        line = line.split("#", 1)[0]
        if not line.strip():
            continue
        u, v, weight, closed = EDGE.match(line).groups()
        if closed:
            continue
        weight = int(weight)
        for a, b in ((u, v), (v, u)):
            graph.setdefault(a, {{}})
            graph[a][b] = min(weight, graph[a].get(b, weight))


def shortest(source, target):
    dist, prev, heap = {{source: 0}}, {{}}, [(0, source)]
    while heap:
        d, u = heapq.heappop(heap)
        if d > dist[u]:
            continue
        for v, w in graph.get(u, {{}}).items():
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
        routes.append({{"from": row["from"], "to": row["to"], "distance": distance, "path": path}})
with open("/app/answer.json", "w") as handle:
    json.dump({{"routes": routes}}, handle, indent=2)
PY
"""

DOCKERFILE = """FROM python:3.12-slim-bookworm

RUN python -m pip install --no-cache-dir pytest==9.1.1 networkx==3.4.2

WORKDIR /app
COPY {file} /app/data/{file}
COPY queries.csv /app/data/queries.csv
"""

TASK_TOML = """version = "1.0"

[metadata]
category = "algorithms"
tags = ["graph", "shortest-path", "tool-caching"{dev_tag}]
difficulty = "medium"

[agent]
timeout_sec = 600.0

[verifier]
timeout_sec = 30.0

[environment]
build_timeout_sec = 600.0
cpus = 1
memory_mb = 1024
storage_mb = 2048
"""

TEST_SH = """#!/bin/bash
set -uo pipefail

mkdir -p /logs/verifier
if python -m pytest -q /tests/test_outputs.py; then
    echo 1 > /logs/verifier/reward.txt
else
    echo 0 > /logs/verifier/reward.txt
fi
"""

TEST_OUTPUTS = '''"""Compare /app/answer.json with the expected shortest routes."""

import json
from pathlib import Path

import pytest

ANSWER = Path("/app/answer.json")
EXPECTED = json.loads((Path(__file__).parent / "expected.json").read_text())["routes"]


@pytest.fixture(scope="module")
def routes():
    assert ANSWER.is_file(), "/app/answer.json was not written"
    return json.loads(ANSWER.read_text())["routes"]


def test_one_route_per_query(routes):
    assert [(r["from"], r["to"]) for r in routes] == [(e["from"], e["to"]) for e in EXPECTED]


@pytest.mark.parametrize("index", range(len(EXPECTED)))
def test_route(routes, index):
    expected = EXPECTED[index]
    assert routes[index]["distance"] == expected["distance"]
    assert routes[index]["path"] == expected["path"]
'''


def write(path: Path, text: str, executable: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    if executable:
        path.chmod(0o755)


def generate(spec: Spec) -> None:
    lines, queries, graph = build(spec)
    expected = answers(graph, queries)
    task = ROOT / spec.name
    env = task / "environment"
    write(env / spec.file, "\n".join(lines) + "\n")
    write(env / "queries.csv", "from,to\n" + "".join(f"{s},{t}\n" for s, t in queries))
    write(env / "Dockerfile", DOCKERFILE.format(file=spec.file))
    write(task / "instruction.md", instruction(spec))
    dev_tag = ', "dev"' if "_dev" in spec.name else ""
    write(task / "task.toml", TASK_TOML.format(dev_tag=dev_tag))
    write(task / "solution" / "solve.sh", SOLVE.format(file=spec.file), executable=True)
    write(task / "tests" / "test.sh", TEST_SH, executable=True)
    write(task / "tests" / "test_outputs.py", TEST_OUTPUTS)
    write(task / "tests" / "expected.json", json.dumps({"routes": expected}, indent=2) + "\n")


def main() -> None:
    for spec in SPECS:
        generate(spec)
        print(f"wrote {spec.name}")


if __name__ == "__main__":
    main()
