"""Sophia with a persistent tool registry (functional caching across sessions).

Identical to ``agents590.sophia`` (same model loop, shell tool, turn limit, and
skills catalog) except that it can save reusable command-line tools with
``save_tool`` and sees the tools saved by earlier sessions in its instructions.
The baseline agent is left unchanged so the two can be compared directly.
"""

import json
import os
from pathlib import Path
from typing import Any

from openai.types.responses import FunctionToolParam, ResponseFunctionToolCall

from agents590.atif import ATIFRecorder
from agents590.contracts import RunContext
from agents590.provider import UNCOpenAISettings
from agents590.sophia import BASE_INSTRUCTIONS, MAX_TURNS, SHELL_TOOL, record_response, run_shell
from agents590.sophia.skills import discover_skills, skills_prompt
from agents590.sophia_cache.registry import (
    catalog_prompt,
    discover_tools,
    registry_root,
    save_tool,
)

CACHE_INSTRUCTIONS = (
    "You have a persistent tool registry that is kept between sessions. "
    "Later sessions will receive tasks that are functionally similar to this one "
    "but use different files, column names, and parameters.\n"
    "- Check the registered tools below first. If one fits the task, run it with "
    "the shell instead of writing new code. Inspect only what you need to fill in "
    "its arguments, such as a file's header. Trust a registered tool: check its "
    "output file, and read its source only if the output looks wrong.\n"
    "- If no tool fits, write a reusable Python command-line script: take every "
    "task-specific value (input and output paths, column names, dates, other "
    "parameters) as argparse flags, with nothing task-specific hard-coded. Write it "
    "directly with save_tool (do not write it to a file first), then run it from "
    "its registry location to complete the task.\n"
    "- Name and describe each tool by the general problem it solves, not by this "
    "task's subject (for example `csv_group_totals`, not `supplier_totals`).\n"
    "- If a tool almost fits or has a bug, fix or generalize it and save it again "
    "under the same name."
)

SAVE_TOOL: FunctionToolParam = {
    "type": "function",
    "name": "save_tool",
    "description": (
        "Save a reusable Python command-line tool to the persistent registry. "
        "It must run `python tool.py --help` successfully."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "lowercase_snake_case name"},
            "description": {
                "type": "string",
                "description": "One sentence: what problem the tool solves",
            },
            "usage": {
                "type": "string",
                "description": "Example command line showing every flag",
            },
            "code": {"type": "string", "description": "Complete source of tool.py"},
        },
        "required": ["name", "description", "usage", "code"],
        "additionalProperties": False,
    },
    "strict": True,
}


def write_stats(stats: dict[str, Any]) -> None:
    # Per-session cache statistics, collected next to the trajectory.
    log_dir = os.environ.get("AGENTS590_LOG_DIR")
    if not log_dir:
        return
    path = Path(log_dir)
    path.mkdir(parents=True, exist_ok=True)
    (path / "cache_stats.json").write_text(json.dumps(stats, indent=2) + "\n")


class SophiaCacheAgent:
    """Sophia plus a persistent registry of self-written tools."""

    def provider_settings(self, context: RunContext) -> UNCOpenAISettings:
        return UNCOpenAISettings.from_env(model=context.model)

    def registry(self) -> Path:
        return registry_root()

    async def run(self, instruction: str, context: RunContext) -> str:
        settings = self.provider_settings(context)
        recorder = ATIFRecorder.from_environment(agent=type(self).__name__, model=settings.model)
        recorder.add("user", instruction)
        history: list[Any] = [{"role": "user", "content": instruction}]

        root = self.registry()
        root.mkdir(parents=True, exist_ok=True)
        available = discover_tools(root)
        stats: dict[str, Any] = {
            "tools_at_start": [tool.name for tool in available],
            "tools_run": [],
            "tools_saved": [],
            "save_rejections": 0,
            "finished": False,
        }

        parts = [BASE_INSTRUCTIONS, CACHE_INSTRUCTIONS, catalog_prompt(available)]
        skills = skills_prompt(discover_skills(context.cwd))
        if skills:
            parts.append(skills)
        instructions = "\n\n".join(parts)

        try:
            async with settings.create_async_client() as client:
                for _ in range(MAX_TURNS):
                    response = await client.responses.create(
                        model=settings.model,
                        instructions=instructions,
                        input=history,
                        tools=[SHELL_TOOL, SAVE_TOOL],
                        store=False,
                        background=False,
                    )
                    history.extend(response.output)
                    calls = [
                        item
                        for item in response.output
                        if isinstance(item, ResponseFunctionToolCall)
                    ]
                    record_response(recorder, response, calls, settings.model)
                    if not calls:
                        stats["finished"] = True
                        return response.output_text

                    for call in calls:
                        result = self.call_tool(call, context, root, available, stats)
                        recorder.add_observation(call.call_id, result)
                        history.append(
                            {
                                "type": "function_call_output",
                                "call_id": call.call_id,
                                "output": result,
                            }
                        )
            return "Ummm too many iterations. I couldn't complete the task."
        finally:
            write_stats(stats)

    def call_tool(
        self,
        call: ResponseFunctionToolCall,
        context: RunContext,
        root: Path,
        available: list[Any],
        stats: dict[str, Any],
    ) -> str:
        try:
            arguments = json.loads(call.arguments)
        except json.JSONDecodeError:
            return "Invalid JSON arguments."

        if call.name == "save_tool":
            message = save_tool(
                root,
                str(arguments.get("name", "")),
                str(arguments.get("description", "")),
                str(arguments.get("usage", "")),
                str(arguments.get("code", "")),
            )
            if message.startswith(("Saved", "Updated")):
                stats["tools_saved"].append(arguments.get("name"))
            else:
                stats["save_rejections"] += 1
            return message

        command = str(arguments.get("command", ""))
        # Count a reuse when a command runs a tool that existed before this session.
        for tool in available:
            if f"{tool.name}/tool.py" in command and tool.name not in stats["tools_run"]:
                stats["tools_run"].append(tool.name)
        return run_shell(command, context)
