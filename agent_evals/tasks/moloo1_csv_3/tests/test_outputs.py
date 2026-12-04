"""Compare /app/answer.json with the expected per-group aggregates."""

import json
from pathlib import Path

import pytest

ANSWER = Path("/app/answer.json")
EXPECTED = json.loads((Path(__file__).parent / "expected.json").read_text())
TOLERANCE = 0.01


@pytest.fixture(scope="module")
def answer():
    assert ANSWER.is_file(), "/app/answer.json was not written"
    return json.loads(ANSWER.read_text())


def test_group_names(answer):
    assert sorted(answer["groups"]) == sorted(EXPECTED["groups"])


@pytest.mark.parametrize("group", sorted(EXPECTED["groups"]))
def test_group_values(answer, group):
    actual = answer["groups"][group]
    expected = EXPECTED["groups"][group]
    assert actual["count"] == expected["count"]
    assert actual["total"] == pytest.approx(expected["total"], abs=TOLERANCE)
    assert actual["mean"] == pytest.approx(expected["mean"], abs=TOLERANCE)


def test_top_group(answer):
    assert answer["top_group"] == EXPECTED["top_group"]
