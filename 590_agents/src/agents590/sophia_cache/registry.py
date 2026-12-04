"""A persistent registry of agent-written command-line tools.

Inspired by the functional cache in Cai et al. (2024), "Large Language Models
as Tool Makers": a tool written for one task is saved with a short description
so later, independent sessions can run it instead of writing the code again.

Each tool is a folder holding ``tool.py`` (a script that takes every
task-specific value as a command-line flag) and ``meta.json``. Only names,
descriptions, and usage lines go into the prompt, the same progressive
disclosure the skills catalog uses.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import cast
from xml.sax.saxutils import escape

REGISTRY_ENV = "AGENTS590_TOOL_REGISTRY"
NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,47}$")
HELP_TIMEOUT_SECONDS = 15


@dataclass(frozen=True)
class CachedTool:
    name: str
    description: str
    usage: str
    path: Path


def registry_root() -> Path:
    configured = os.environ.get(REGISTRY_ENV)
    return Path(configured) if configured else Path.home() / ".agents590" / "tools"


def discover_tools(root: Path) -> list[CachedTool]:
    tools: list[CachedTool] = []
    if not root.is_dir():
        return tools
    for meta_path in sorted(root.glob("*/meta.json")):
        script = meta_path.parent / "tool.py"
        try:
            loaded: object = json.loads(meta_path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if not script.is_file() or not isinstance(loaded, dict):
            continue
        meta = cast(dict[str, object], loaded)
        tools.append(
            CachedTool(
                name=str(meta.get("name", meta_path.parent.name)),
                description=str(meta.get("description", "")),
                usage=str(meta.get("usage", "")),
                path=script.resolve(),
            )
        )
    return tools


def catalog_prompt(tools: list[CachedTool]) -> str:
    if not tools:
        return "The tool registry is currently empty."
    entries = "\n".join(
        "  <tool>\n"
        f"    <name>{escape(tool.name)}</name>\n"
        f"    <description>{escape(tool.description)}</description>\n"
        f"    <usage>{escape(tool.usage)}</usage>\n"
        f"    <location>{escape(str(tool.path))}</location>\n"
        "  </tool>"
        for tool in tools
    )
    return f"Tools saved by earlier sessions:\n<registered_tools>\n{entries}\n</registered_tools>"


def python_command() -> str:
    # Validate with the interpreter the agent's shell commands will use.
    return shutil.which("python3") or shutil.which("python") or sys.executable


def save_tool(root: Path, name: str, description: str, usage: str, code: str) -> str:
    """Validate and store a tool, returning a message for the model."""
    if not NAME_PATTERN.match(name):
        return "Not saved: name must be lowercase snake_case, 2-48 characters."
    if not description.strip() or not usage.strip():
        return "Not saved: description and usage are required."

    folder = root / name
    staging = root / f".staging-{name}"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    (staging / "tool.py").write_text(code)
    try:
        check = subprocess.run(
            [python_command(), "tool.py", "--help"],
            cwd=staging,
            capture_output=True,
            text=True,
            timeout=HELP_TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        shutil.rmtree(staging, ignore_errors=True)
        return "Not saved: `python tool.py --help` timed out."
    if check.returncode != 0:
        shutil.rmtree(staging, ignore_errors=True)
        return f"Not saved: `python tool.py --help` failed.\n{check.stderr[-1500:]}"

    previous = folder / "meta.json"
    revision = 1
    if previous.is_file():
        try:
            revision = int(json.loads(previous.read_text()).get("revision", 0)) + 1
        except (OSError, json.JSONDecodeError, ValueError):
            revision = 1
    meta = {
        "name": name,
        "description": description.strip(),
        "usage": usage.strip(),
        "revision": revision,
        "saved_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    (staging / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    shutil.rmtree(folder, ignore_errors=True)
    staging.rename(folder)
    verb = "Updated" if revision > 1 else "Saved"
    return f"{verb} tool `{name}` at {(folder / 'tool.py').resolve()}"
