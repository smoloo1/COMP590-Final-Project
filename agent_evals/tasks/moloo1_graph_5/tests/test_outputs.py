"""Compare /app/answer.json with the expected shortest routes."""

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
