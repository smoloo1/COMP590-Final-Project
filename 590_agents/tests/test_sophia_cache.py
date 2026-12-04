import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from openai.types.responses import ResponseFunctionToolCall

from agents590.contracts import RunContext
from agents590.sophia_cache import SophiaCacheAgent
from agents590.sophia_cache.registry import catalog_prompt, discover_tools, save_tool

GOOD_TOOL = """import argparse
parser = argparse.ArgumentParser()
parser.add_argument("--file")
args = parser.parse_args()
print(args.file)
"""


def test_save_and_discover_tool(tmp_path: Path) -> None:
    message = save_tool(
        tmp_path, "csv_totals", "Sum a column.", "python tool.py --file x", GOOD_TOOL
    )

    assert message.startswith("Saved")
    [tool] = discover_tools(tmp_path)
    assert tool.name == "csv_totals"
    assert tool.path == (tmp_path / "csv_totals" / "tool.py").resolve()
    assert "<name>csv_totals</name>" in catalog_prompt([tool])


def test_saving_again_updates_revision(tmp_path: Path) -> None:
    save_tool(tmp_path, "csv_totals", "Sum a column.", "python tool.py", GOOD_TOOL)
    message = save_tool(tmp_path, "csv_totals", "Sum columns.", "python tool.py", GOOD_TOOL)

    assert message.startswith("Updated")
    meta = json.loads((tmp_path / "csv_totals" / "meta.json").read_text())
    assert meta["revision"] == 2
    assert meta["description"] == "Sum columns."


@pytest.mark.parametrize(
    "name,code,reason",
    [
        ("Bad Name", GOOD_TOOL, "snake_case"),
        ("broken_tool", "raise SystemExit(3)\n", "--help` failed"),
        ("syntax_error", "def (\n", "--help` failed"),
    ],
)
def test_rejects_invalid_tools(tmp_path: Path, name: str, code: str, reason: str) -> None:
    message = save_tool(tmp_path, name, "desc", "usage", code)

    assert message.startswith("Not saved") and reason in message
    assert discover_tools(tmp_path) == []
    assert not any(tmp_path.glob(".staging-*"))


def test_empty_registry_prompt() -> None:
    assert catalog_prompt([]) == "The tool registry is currently empty."


class _Response:
    def __init__(self, output: list[Any], text: str = "") -> None:
        self.output = output
        self.output_text = text
        self.usage = None


class _Responses:
    def __init__(self, responses: list[_Response]) -> None:
        self.responses = responses
        self.requests: list[dict[str, Any]] = []  # recorded request keyword arguments

    async def create(self, **kwargs: object) -> _Response:
        self.requests.append(kwargs)
        return self.responses.pop(0)


class _Client:
    def __init__(self, responses: _Responses) -> None:
        self.responses = responses

    async def __aenter__(self) -> "_Client":
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


class _Settings:
    model = "test-model"

    def __init__(self, client: _Client) -> None:
        self.client = client

    def create_async_client(self) -> _Client:
        return self.client


def call(call_id: str, name: str, arguments: dict[str, str]) -> ResponseFunctionToolCall:
    return ResponseFunctionToolCall(
        type="function_call", call_id=call_id, name=name, arguments=json.dumps(arguments)
    )


def run_agent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, responses: list[_Response]
) -> tuple[_Responses, dict[str, Any]]:
    registry = tmp_path / "registry"
    logs = tmp_path / "logs"
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    monkeypatch.setenv("AGENTS590_TOOL_REGISTRY", str(registry))
    monkeypatch.setenv("AGENTS590_LOG_DIR", str(logs))
    monkeypatch.delenv("AGENTS590_ATIF_PATH", raising=False)
    fake = _Responses(responses)
    agent = SophiaCacheAgent()
    monkeypatch.setattr(agent, "provider_settings", lambda context: _Settings(_Client(fake)))
    asyncio.run(agent.run("task", RunContext(cwd=work)))
    return fake, json.loads((logs / "cache_stats.json").read_text())


def test_first_session_saves_and_second_reuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    args = {"name": "echo_file", "description": "Echo.", "usage": "python t.py", "code": GOOD_TOOL}
    first, stats = run_agent(
        tmp_path,
        monkeypatch,
        [_Response([call("c1", "save_tool", args)]), _Response([], "done")],
    )
    assert stats["tools_saved"] == ["echo_file"]
    assert "currently empty" in first.requests[0]["instructions"]
    assert {tool["name"] for tool in first.requests[0]["tools"]} == {"shell", "save_tool"}

    tool_path = tmp_path / "registry" / "echo_file" / "tool.py"
    command = {"command": f"python3 {tool_path} --file a.csv"}
    second, stats = run_agent(
        tmp_path,
        monkeypatch,
        [_Response([call("c2", "shell", command)]), _Response([], "done")],
    )
    assert stats["tools_at_start"] == ["echo_file"]
    assert stats["tools_run"] == ["echo_file"]
    assert stats["finished"] is True
    assert "<name>echo_file</name>" in second.requests[0]["instructions"]
    assert "a.csv" in second.requests[1]["input"][-1]["output"]
