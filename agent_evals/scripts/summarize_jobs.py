"""Summarize Harbor trials for the tool-caching experiment.

Reads every trial under the given job directories and prints one row per trial,
then per-task means and per-run totals. Run from ``agent_evals/``::

    uv run python scripts/summarize_jobs.py jobs/2026-11-30__10-00-00 [more jobs...]
    uv run python scripts/summarize_jobs.py jobs/... --csv results/baseline.csv

Measures:
  success      verifier reward (1 pass, 0 fail)
  in/out       input and output tokens reported by the agent
  agent_s      wall-clock seconds of agent execution (excludes setup and verifier)
  turns        model responses in the trajectory
  hit_cap      the agent stopped at its turn limit instead of finishing
  tools        distinct script files (.py/.sh) the agent wrote, from its shell commands
  inline       commands that ran unsaved code (python -c, python - <<EOF)
  cost         estimated USD at public list prices (PRICES below): uncached input,
               cached input, and output tokens priced separately
"""

import argparse
import csv
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from statistics import mean
from typing import Any

# USD per 1M tokens: (input, cached input, output). OpenAI standard-tier list
# prices from public pricing trackers, checked 2026-12-03; the UNC gateway may
# bill differently, so these estimate cost rather than report it.
PRICES: dict[str, tuple[float, float, float]] = {
    "gpt-5.6-luna": (0.20, 0.02, 1.20),
    "gpt-6-luna": (0.10, 0.01, 0.50),
    # Terra's cached rate is assumed at 10% of input, like the Luna models.
    "gpt-5.6-terra": (2.00, 0.20, 12.00),
}


def cost_usd(model: str, input_tokens: int, cached_tokens: int, output_tokens: int) -> float:
    price = PRICES.get(model.removeprefix("openai/"))
    if price is None:
        return float("nan")
    uncached = input_tokens - cached_tokens
    return (uncached * price[0] + cached_tokens * price[1] + output_tokens * price[2]) / 1e6


SCRIPT_WRITE = re.compile(
    r"""(?:>{1,2}|\btee\s+(?:-a\s+)?|open\(\s*['"])\s*['"]?([\w./-]+\.(?:py|sh))"""
)
INLINE_CODE = re.compile(r"\bpython3?\s+(?:-c\b|-\s*<<)")
CAP_MESSAGE = "too many iterations"


@dataclass
class Trial:
    job: str
    task: str
    agent: str
    model: str
    started: str
    success: float
    input_tokens: int
    output_tokens: int
    agent_seconds: float
    turns: int
    hit_cap: bool
    tools: int
    inline: int
    error: str
    cached_tokens: int = 0
    run: int = 0
    position: int = 0
    registry_at_start: int = 0
    saved: int = 0
    reused: int = 0
    cost: float = 0.0


JOB_NAME = re.compile(r"^run(\d+)_pos(\d+)_")


def seconds(span: dict[str, Any] | None) -> float:
    if not span or not span.get("started_at") or not span.get("finished_at"):
        return 0.0
    start = datetime.fromisoformat(span["started_at"].replace("Z", "+00:00"))
    end = datetime.fromisoformat(span["finished_at"].replace("Z", "+00:00"))
    return (end - start).total_seconds()


def commands(trajectory: dict[str, Any]) -> list[str]:
    found: list[str] = []
    for step in trajectory.get("steps", []):
        for call in step.get("tool_calls") or []:
            command = (call.get("arguments") or {}).get("command")
            if isinstance(command, str):
                found.append(command)
    return found


def load_trial(path: Path) -> Trial:
    result = json.loads((path / "result.json").read_text())
    agent_result = result.get("agent_result") or {}
    rewards = (result.get("verifier_result") or {}).get("rewards") or {}
    model = ((result.get("agent_info") or {}).get("model_info") or {}).get("name", "")

    trajectory_path = path / "agent" / "trajectory.json"
    trajectory: dict[str, Any] = (
        json.loads(trajectory_path.read_text()) if trajectory_path.is_file() else {}
    )
    cmds = commands(trajectory)
    stdout_path = path / "agent" / "stdout.txt"
    stdout = stdout_path.read_text() if stdout_path.is_file() else ""
    exception = result.get("exception_info") or {}
    stats_path = path / "agent" / "cache_stats.json"
    stats: dict[str, Any] = json.loads(stats_path.read_text()) if stats_path.is_file() else {}
    named = JOB_NAME.match(path.parent.name)

    input_tokens = int(agent_result.get("n_input_tokens") or 0)
    cached_tokens = int(agent_result.get("n_cache_tokens") or 0)
    output_tokens = int(agent_result.get("n_output_tokens") or 0)

    return Trial(
        cost=cost_usd(model, input_tokens, cached_tokens, output_tokens),
        cached_tokens=cached_tokens,
        run=int(named.group(1)) if named else 0,
        position=int(named.group(2)) if named else 0,
        registry_at_start=len(stats.get("tools_at_start") or []),
        saved=len(stats.get("tools_saved") or []),
        reused=len(stats.get("tools_run") or []),
        job=path.parent.name,
        task=result.get("task_name", path.name),
        agent=str((agent_result.get("metadata") or {}).get("agent", "")),
        model=model,
        started=result.get("started_at", ""),
        success=float(rewards.get("reward", 0.0)),
        input_tokens=int(agent_result.get("n_input_tokens") or 0),
        output_tokens=int(agent_result.get("n_output_tokens") or 0),
        agent_seconds=round(seconds(result.get("agent_execution")), 1),
        turns=sum(1 for s in trajectory.get("steps", []) if s.get("source") == "agent"),
        hit_cap=CAP_MESSAGE in stdout,
        tools=len({m for c in cmds for m in SCRIPT_WRITE.findall(c)}),
        inline=sum(1 for c in cmds if INLINE_CODE.search(c)),
        error=str(exception.get("exception_type", "")),
    )


def trials(jobs: list[Path]) -> list[Trial]:
    found = [
        load_trial(result.parent) for job in jobs for result in sorted(job.glob("*/result.json"))
    ]
    found.sort(key=lambda t: (t.task, t.started))
    # Without runR_posP job names (e.g. one --n-attempts job), run k is the k-th
    # trial of each task, and position is the start order within that run.
    by_task: dict[str, list[Trial]] = {}
    for t in found:
        by_task.setdefault(t.task, []).append(t)
    for group in by_task.values():
        for k, t in enumerate(group, start=1):
            t.run = t.run or k
    by_run: dict[int, list[Trial]] = {}
    for t in found:
        by_run.setdefault(t.run, []).append(t)
    for group in by_run.values():
        for p, t in enumerate(sorted(group, key=lambda t: t.started), start=1):
            t.position = t.position or p
    return sorted(found, key=lambda t: (t.run, t.position))


def table(rows: list[list[str]]) -> str:
    widths = [max(len(row[i]) for row in rows) for i in range(len(rows[0]))]
    lines = ["  ".join(c.ljust(w) for c, w in zip(row, widths, strict=True)) for row in rows]
    lines.insert(1, "  ".join("-" * w for w in widths))
    return "\n".join(lines)


def report(found: list[Trial]) -> str:
    header = ["run", "pos", "task", "ok", "in", "cached", "out", "total", "agent_s", "turns"]
    header += ["cap", "tools", "inline", "reg", "saved", "reused", "error"]
    per_trial = [header] + [
        [str(t.run), str(t.position), t.task, f"{t.success:g}", str(t.input_tokens),
         str(t.cached_tokens), str(t.output_tokens), str(t.input_tokens + t.output_tokens),
         f"{t.agent_seconds:.1f}", str(t.turns), "Y" if t.hit_cap else "",
         str(t.tools), str(t.inline), str(t.registry_at_start), str(t.saved),
         str(t.reused), t.error]
        for t in found
    ]  # fmt: skip

    by_position: dict[int, list[Trial]] = {}
    for t in found:
        by_position.setdefault(t.position, []).append(t)
    per_position = [["pos", "trials", "success", "mean total", "min", "max", "reused"]]
    for position, ts in sorted(by_position.items()):
        totals_here = [t.input_tokens + t.output_tokens for t in ts]
        per_position.append(
            [str(position), str(len(ts)), f"{sum(t.success for t in ts):g}/{len(ts)}",
             f"{mean(totals_here):.0f}", str(min(totals_here)), str(max(totals_here)),
             f"{sum(t.reused > 0 for t in ts)}/{len(ts)}"]
        )  # fmt: skip

    by_task: dict[str, list[Trial]] = {}
    for t in found:
        by_task.setdefault(t.task, []).append(t)
    per_task = [["task", "runs", "success", "mean in", "mean out", "mean agent_s", "mean tools"]]
    for task, ts in by_task.items():
        per_task.append(
            [task, str(len(ts)), f"{sum(t.success for t in ts):g}/{len(ts)}",
             f"{mean(t.input_tokens for t in ts):.0f}", f"{mean(t.output_tokens for t in ts):.0f}",
             f"{mean(t.agent_seconds for t in ts):.1f}", f"{mean(t.tools for t in ts):.1f}"]
        )  # fmt: skip

    by_run: dict[int, list[Trial]] = {}
    for t in found:
        by_run.setdefault(t.run, []).append(t)
    per_run = [
        ["run", "tasks", "success", "total in", "cached", "total out", "total tokens"]
        + ["mean agent_s", "tools", "saved", "reused", "cost $"]
    ]
    for run, ts in sorted(by_run.items()):
        per_run.append(
            [str(run), str(len(ts)), f"{sum(t.success for t in ts):g}/{len(ts)}",
             str(sum(t.input_tokens for t in ts)), str(sum(t.cached_tokens for t in ts)),
             str(sum(t.output_tokens for t in ts)),
             str(sum(t.input_tokens + t.output_tokens for t in ts)),
             f"{mean(t.agent_seconds for t in ts):.1f}", str(sum(t.tools for t in ts)),
             str(sum(t.saved for t in ts)), str(sum(t.reused for t in ts)),
             f"{sum(t.cost for t in ts):.5f}"]
        )  # fmt: skip
    run_totals = [sum(t.input_tokens + t.output_tokens for t in ts) for ts in by_run.values()]
    run_costs = [sum(t.cost for t in ts) for ts in by_run.values()]

    totals = [t.input_tokens + t.output_tokens for t in found]
    models = sorted({t.model for t in found})
    agents = sorted({t.agent for t in found})
    summary = (
        f"agent(s): {', '.join(agents)}   model(s): {', '.join(models)}\n"
        f"trials: {len(found)}   success: {sum(t.success for t in found):g}/{len(found)}   "
        f"hit turn cap: {sum(t.hit_cap for t in found)}   "
        f"errors: {sum(bool(t.error) for t in found)}\n"
        f"mean tokens/trial: {mean(totals):.0f}   mean agent time/trial: "
        f"{mean(t.agent_seconds for t in found):.1f}s\n"
        f"mean total tokens/run: {mean(run_totals):.0f} "
        f"(range {min(run_totals)}-{max(run_totals)}, {len(run_totals)} runs)\n"
        f"mean est. cost/run: ${mean(run_costs):.5f} "
        f"(range ${min(run_costs):.5f}-${max(run_costs):.5f}; public list prices)"
    )
    return "\n\n".join(
        [summary, "Per trial", table(per_trial), "Per task", table(per_task),
         "By position within run", table(per_position), "Per run", table(per_run)]
    )  # fmt: skip


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").strip().split("\n")[0])
    parser.add_argument("jobs", nargs="+", type=Path, help="Harbor job directories")
    parser.add_argument("--csv", type=Path, help="also write one row per trial to this CSV")
    args = parser.parse_args()

    found = trials(args.jobs)
    if not found:
        raise SystemExit("no trials found")
    print(report(found))
    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        with args.csv.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(asdict(found[0])))
            writer.writeheader()
            writer.writerows(asdict(t) for t in found)


if __name__ == "__main__":
    main()
