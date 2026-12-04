"""Verify the ATIF recorder writes valid trajectories without touching a model."""

import json
from pathlib import Path

import pytest

from agents590.atif import ATIFRecorder


def test_from_environment_uses_configured_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "out" / "trajectory.json"
    monkeypatch.setenv("AGENTS590_ATIF_PATH", str(target))
    recorder = ATIFRecorder.from_environment(agent="Sophia", model="gpt-test")
    assert recorder.path == target


def test_disabled_recorder_writes_nothing(tmp_path: Path) -> None:
    recorder = ATIFRecorder(None, agent="Sophia", model="gpt-test")
    recorder.add("user", "hello")
    assert recorder.document["steps"][0]["message"] == "hello"
    assert list(tmp_path.iterdir()) == []


def test_steps_observations_and_final_metrics(tmp_path: Path) -> None:
    path = tmp_path / "trajectory.json"
    recorder = ATIFRecorder(path, agent="Sophia", model="gpt-test")
    recorder.add("user", "list files")
    recorder.add(
        "agent",
        "",
        model_name="gpt-test",
        tool_calls=[{"tool_call_id": "c1", "function_name": "sh", "arguments": {"cmd": "ls"}}],
        metrics={"prompt_tokens": 10, "completion_tokens": 3, "cached_tokens": 2},
    )
    recorder.add_observation("c1", "a.txt\n")
    recorder.add(
        "agent",
        "done",
        metrics={"prompt_tokens": 20, "completion_tokens": 5, "cached_tokens": 0},
    )
    recorder.update_final_metrics()

    written = json.loads(path.read_text())
    assert written["schema_version"] == "ATIF-v1.8"
    assert [step["step_id"] for step in written["steps"]] == [1, 2, 3]
    assert written["steps"][1]["observation"]["results"] == [
        {"source_call_id": "c1", "content": "a.txt\n"}
    ]
    assert written["final_metrics"] == {
        "total_prompt_tokens": 30,
        "total_completion_tokens": 8,
        "total_cached_tokens": 2,
        "total_steps": 3,
    }
    assert not path.with_suffix(".tmp").exists()
