"""A simple coding agent that executes shell commands."""

import json
import subprocess
from typing import Any, cast

from openai.types.responses import (
    FunctionToolParam,
    Response,
    ResponseFunctionToolCall,
    ResponseUsage,
)

from agents590.atif import ATIFMetrics, ATIFRecorder, ATIFToolCall, JSONValue
from agents590.contracts import RunContext
from agents590.provider import UNCOpenAISettings
from agents590.sophia.skills import discover_skills, skills_prompt

BASE_INSTRUCTIONS = (
    "You are a coding agent. "
    "Use shell commands to complete the task. "
    "Verify that your changes were successful before finishing."
)

SHELL_TOOL: FunctionToolParam = {
    # This is the tool the model can use when it needs to inspect or edit files.
    "type": "function",
    "name": "shell",
    "description": "Execute a shell command in the working directory.",
    "parameters": {
        "type": "object",
        "properties": {"command": {"type": "string"}},
        "required": ["command"],
        "additionalProperties": False,
    },
    "strict": True,
}

# Maximum model responses per run. Raised from 5 to 15 before recording the
# tool-caching baseline so multi-step data tasks are not cut off by the cap.
MAX_TURNS = 15


def run_shell(command: str, context: RunContext) -> str:
    # Run commands from the directory supplied by the CLI instead of the
    # directory where the agent package happens to be installed.
    try:
        result = subprocess.run(
            command,
            shell=True,
            cwd=context.cwd,
            capture_output=True,
            text=True,
            timeout=30,
        )

        return f"Output: {result.stdout}\nErrors: {result.stderr}\nExit code: {result.returncode}"

    except subprocess.TimeoutExpired:
        return "Command timed out after 30 seconds."


def atif_metrics(usage: ResponseUsage | None) -> ATIFMetrics | None:
    # Cached tokens are a subset of input tokens, so they are reported
    # alongside the prompt total rather than subtracted from it.
    if usage is None:
        return None
    return {
        "prompt_tokens": usage.input_tokens,
        "completion_tokens": usage.output_tokens,
        "cached_tokens": usage.input_tokens_details.cached_tokens,
    }


def record_response(
    recorder: ATIFRecorder,
    response: Response,
    calls: list[ResponseFunctionToolCall],
    model: str,
) -> None:
    # One agent step per model response, holding its text, tool calls, and usage.
    tool_calls: list[ATIFToolCall] = []
    for call in calls:
        try:
            arguments: JSONValue = json.loads(call.arguments)
        except json.JSONDecodeError:
            arguments = {"raw_arguments": call.arguments}
        tool_calls.append(
            {"tool_call_id": call.call_id, "function_name": call.name, "arguments": arguments}
        )

    fields: dict[str, JSONValue] = {"model_name": model}
    if tool_calls:
        fields["tool_calls"] = cast(JSONValue, tool_calls)
    metrics = atif_metrics(getattr(response, "usage", None))
    if metrics is not None:
        fields["metrics"] = cast(JSONValue, metrics)

    recorder.add("agent", response.output_text, **fields)
    recorder.update_final_metrics()


class SophiaAgent:
    """A simple coding agent."""

    def provider_settings(self, context: RunContext) -> UNCOpenAISettings:
        # The context can override the default model for each individual run.
        return UNCOpenAISettings.from_env(model=context.model)

    async def run(self, instruction: str, context: RunContext) -> str:
        settings = self.provider_settings(context)
        recorder = ATIFRecorder.from_environment(agent=type(self).__name__, model=settings.model)
        recorder.add("user", instruction)

        # Responses are added to this list so the model can see previous tool
        # calls and their results on the next iteration.
        history: list[Any] = [{"role": "user", "content": instruction}]

        # Skills are discovered once per run; only their names and descriptions
        # are added up front, and the model reads a SKILL.md when it needs one.
        catalog = skills_prompt(discover_skills(context.cwd))
        instructions = f"{BASE_INSTRUCTIONS}\n\n{catalog}" if catalog else BASE_INSTRUCTIONS

        async with settings.create_async_client() as client:
            # A limit keeps a tool-using task from getting stuck in a loop.
            for _ in range(MAX_TURNS):
                response = await client.responses.create(
                    model=settings.model,
                    instructions=instructions,
                    input=history,
                    tools=[SHELL_TOOL],
                    store=False,
                    background=False,
                )

                history.extend(response.output)

                calls = [
                    item for item in response.output if isinstance(item, ResponseFunctionToolCall)
                ]
                record_response(recorder, response, calls, settings.model)

                # No tool calls means the model has produced its final answer.
                if not calls:
                    return response.output_text

                for call in calls:
                    command = json.loads(call.arguments)["command"]
                    result = run_shell(command, context)
                    recorder.add_observation(call.call_id, result)

                    # Send the command result back so the model can decide what
                    # to do next.
                    history.append(
                        {
                            "type": "function_call_output",
                            "call_id": call.call_id,
                            "output": result,
                        }
                    )

        return "Ummm too many iterations. I couldn't complete the task."
