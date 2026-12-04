import asyncio
import json
import subprocess
from pathlib import Path

import pytest
from openai.types.responses import (
    Response,
    ResponseFunctionToolCall,
    ResponseOutputItem,
    ResponseOutputMessage,
    ResponseOutputText,
    ResponseUsage,
)
from openai.types.responses.response_usage import InputTokensDetails, OutputTokensDetails

from agents590.contracts import RunContext
from agents590.sophia import SophiaAgent, run_shell


def test_run_shell_uses_context_working_directory(tmp_path: Path) -> None:
    result = run_shell("pwd", RunContext(cwd=tmp_path))

    assert result == f"Output: {tmp_path}\n\nErrors: \nExit code: 0"


def test_run_shell_reports_timeout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class TimedOutProcess:
        def __call__(self, *args: object, **kwargs: object) -> None:
            raise subprocess.TimeoutExpired("sleep 1", 30)

    monkeypatch.setattr("agents590.sophia.subprocess.run", TimedOutProcess())
    assert run_shell("sleep 1", RunContext(cwd=tmp_path)) == "Command timed out after 30 seconds."


class _Response:
    output = []
    output_text = "completed"


class _Responses:
    async def create(self, **kwargs: object) -> _Response:
        return _Response()


class _Client:
    responses = _Responses()

    async def __aenter__(self) -> "_Client":
        return self

    async def __aexit__(self, *args: object) -> None:
        return None


class _Settings:
    model = "test-model"

    def create_async_client(self) -> _Client:
        return _Client()


def test_run_returns_model_text_when_no_tools_are_requested(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = _Settings()
    monkeypatch.setattr(SophiaAgent, "provider_settings", lambda self, context: settings)

    result = asyncio.run(SophiaAgent().run("finish this", RunContext(cwd=tmp_path)))

    assert result == "completed"


class _ToolThenAnswerResponses:
    """First asks for a shell command, then answers with usage on both turns."""

    def __init__(self) -> None:
        self.turn = 0

    async def create(self, **kwargs: object) -> Response:
        self.turn += 1
        usage = ResponseUsage(
            input_tokens=10 * self.turn,
            input_tokens_details=InputTokensDetails(cached_tokens=self.turn, cache_write_tokens=0),
            output_tokens=2,
            output_tokens_details=OutputTokensDetails(reasoning_tokens=0),
            total_tokens=10 * self.turn + 2,
        )
        output: list[ResponseOutputItem] = (
            [
                ResponseFunctionToolCall(
                    type="function_call",
                    call_id="call-1",
                    name="shell",
                    arguments='{"command": "echo hi"}',
                )
            ]
            if self.turn == 1
            else [
                ResponseOutputMessage(
                    id="msg-1",
                    type="message",
                    role="assistant",
                    status="completed",
                    content=[ResponseOutputText(type="output_text", text="done", annotations=[])],
                )
            ]
        )
        return Response(
            id=f"resp-{self.turn}",
            created_at=0,
            model="test-model",
            object="response",
            output=output,
            parallel_tool_calls=True,
            tool_choice="auto",
            tools=[],
            usage=usage,
        )


class _ToolClient(_Client):
    def __init__(self) -> None:
        self.responses = _ToolThenAnswerResponses()  # type: ignore[assignment]


class _ToolSettings(_Settings):
    def create_async_client(self) -> _Client:
        return _ToolClient()


def test_run_writes_atif_trajectory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    trajectory = tmp_path / "trajectory.json"
    monkeypatch.setenv("AGENTS590_ATIF_PATH", str(trajectory))
    settings = _ToolSettings()
    monkeypatch.setattr(SophiaAgent, "provider_settings", lambda self, context: settings)

    result = asyncio.run(SophiaAgent().run("say hi", RunContext(cwd=tmp_path)))

    assert result == "done"
    document = json.loads(trajectory.read_text())
    user, tool_step, answer = document["steps"]
    assert user == {**user, "source": "user", "message": "say hi"}
    assert tool_step["tool_calls"] == [
        {"tool_call_id": "call-1", "function_name": "shell", "arguments": {"command": "echo hi"}}
    ]
    assert tool_step["observation"]["results"][0]["source_call_id"] == "call-1"
    assert "hi" in tool_step["observation"]["results"][0]["content"]
    assert answer["message"] == "done"
    assert document["final_metrics"] == {
        "total_prompt_tokens": 30,
        "total_completion_tokens": 4,
        "total_cached_tokens": 3,
        "total_steps": 3,
    }
