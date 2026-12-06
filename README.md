# Tool Caching for a Coding Agent

COMP 590H final project (AI Engineering with Foundation Models, Fall 2026).

**Questions.** The project follows one line of inquiry in three steps:

1. Does letting an agent store and reuse the tools it writes, across
   independent sessions, reduce token use without hurting task success?
2. Can a cheaper model reuse tools built by the model you already use?
3. When the tool library also holds tools that don't fit, can the cheaper model
   still tell whether a tool is needed and which one, and what does reading the
   longer list cost?

**Inspiration.** Cai, Wang, Ma, Chen & Zhou, *Large Language Models as Tool
Makers* (ICLR 2024): a strong model makes a reusable tool once, a cheaper model
uses it many times, and a "functional cache" stores the tool rather than the
answer. Assigned survey: Wei et al. (2026), *Agentic Reasoning for Large
Language Models*.

**Target.** At least 25% fewer total tokens per 5-task run than the baseline
(≤ 24,690), with task success unchanged (15/15).

## Results (5 held-out tasks × 3 runs)

| Setup | Success | Tokens / run | Est. cost / run |
| --- | --- | --- | --- |
| `sophia`, gpt-5.6-luna (baseline) | 15/15 | 32,920 | $0.0100 |
| `sophia_cache`, gpt-5.6-luna | 15/15 | 24,450 (−25.7%, target met) | $0.0061 (−39%) |
| gpt-5.6-luna builds the tool, gpt-6-luna reuses it | 15/15 | 30,346 | $0.0044 (−56%) |
| `sophia`, gpt-6-luna alone (reference) | 15/15 | 26,870 | $0.0038 |

- With the cache, the first task of a run costs 31% more (writing a general
  tool) and every later task 38% less. The saved tool was reused on all 12
  later tasks.
- Run-to-run spread is wide (19,639–30,768 tokens per cache run); only 2 of 3
  runs were individually under the target. Traces show why: the same reused
  tool cost 2 turns in one session and 4 in another, when the agent re-read the
  tool's source and re-checked its output.
- gpt-6-luna reused gpt-5.6-luna's tool in 15/15 sessions without failures.
  Its saving shows up in dollars rather than tokens: extra checking turns are
  cheap input, the code-writing they replace was expensive output.
- **Question 3: a library full of tools.** Started with 10 working but non-applicable tools
  (7 unrelated, 3 near-miss CSV tools), gpt-6-luna built its own tool when none
  fit (3/3), then picked its own tool out of 11 on every later task (11/11). It
  never ran or even inspected a distractor. The longer tool list raised tokens
  per run by 41% (32,384 → 45,518) but lowered estimated cost by 18%
  ($0.0034 → $0.0028), because the unchanging list at the start of the prompt
  is served from the gateway's prompt cache (77% of input cached vs. about 40%).
  14/15 passed; the one failure was a network error after the first turn. The
  empty-registry reference has 2 runs (`jobs/cheap_cache`, runs 1–2).
- Costs are estimates at public list prices per 1M tokens (gpt-5.6-luna $0.20
  input / $0.02 cached / $1.20 output; gpt-6-luna $0.10 / $0.01 / $0.50); the
  UNC gateway may bill differently. The "builds / reuses" row combines each
  gpt-5.6-luna session that built a tool (`jobs/cache_csv`, position 1) with the
  four gpt-6-luna sessions that used that tool on the other tasks
  (`jobs/cheap_with_luna_tools`, positions 2–5).

## Repository layout

```
590_agents/      the agents (standalone CLI, no Harbor dependency)
  src/agents590/sophia/          baseline agent: one shell tool, 15-turn cap
  src/agents590/sophia_cache/    same agent + save_tool and a persistent tool registry
agent_evals/     Harbor tasks, adapter, scripts and results
  tasks/moloo1_csv_{1..5}        held-out spreadsheet-analysis tasks (used in results)
  tasks/moloo1_csv_dev, _dev2    development tasks (prompt tuning only)
  tasks/moloo1_graph_*           shortest-path family: built and validated, not yet evaluated
  src/eval_adapters/local.py     Harbor adapter; `registry_dir` carries the registry between trials
  scripts/gen_csv_tasks.py       regenerates the CSV tasks and their reference answers
  scripts/gen_graph_tasks.py     regenerates the graph tasks
  scripts/run_cache_eval.sh      runs one trial at a time, rotated order, fresh registry per run
  scripts/make_distractor_registry.py  builds the 10-tool distractor registry (registry/seeds/)
  scripts/summarize_jobs.py      success, tokens, time, reuse and estimated cost per trial/run
  jobs/                          Harbor output of every run (trajectories included)
  registry/                      the tool registries each run ended with
  results/                       per-trial CSVs and frozen_agent.txt (code hashes at freeze)
```

## How the cache works

1. **Save.** When no listed tool fits, the agent writes a general command-line
   script (every column, path and date is a flag) and calls
   `save_tool(name, description, usage, code)`. The harness keeps it only if
   `python tool.py --help` runs (`sophia_cache/registry.py`).
2. **Carry.** Each Harbor trial runs in a fresh container. The adapter uploads
   the registry folder before the agent starts and downloads it afterwards,
   even if the agent fails, and keeps a before/after copy in the trial's logs.
3. **List.** A new session's system prompt gets only each tool's name,
   description and usage line (about 600 characters), never the code.
4. **Reuse.** The model decides whether a listed tool fits and runs it with the
   new file's columns; only the output comes back into context.

## Tasks and scoring

Each task is a spreadsheet-analysis job: clean a messy CSV (inconsistent names,
`$`/comma-formatted numbers, `N/A` values, duplicate IDs, out-of-range dates)
and write per-group count, total and mean plus the top group to
`/app/answer.json`. The five held-out tasks (sales, expenses, donations, rides,
orders) are the same job on different data. Skipping any cleaning rule gives a
wrong answer. Reference answers are computed from the clean data before noise is
added. A pytest verifier scores pass (1) or fail (0): group names and counts
exact, totals and means within ±0.01, top group exact. Every task's reference
solution scores 1 and a no-op agent scores 0.

## Settings

- Model: `gpt-5.6-luna` via the UNC Azure gateway (cheaper-model follow-up:
  `gpt-6-luna`), default sampling.
- Agent: one shell tool, 30 s per command, at most 15 model turns per task.
  The cap was raised from 5 before the baseline was recorded.
- Harbor: 600 s per task, fresh Docker container per trial, trials one at a
  time. Cache runs rotate the task order (run 1 starts at task 1, run 2 at
  task 3, run 3 at task 5) and start from an empty registry.
- The `sophia_cache` prompt was tuned on the two dev tasks only (runs `dev1`,
  `dev2`), then frozen; `results/frozen_agent.txt` records the code hashes.

## Running it

Requirements: [uv](https://docs.astral.sh/uv/), Docker, and a UNC Azure key.

```sh
cd 590_agents && uv sync --locked && cp .env.example .env   # add your key and model
cd ../agent_evals && uv sync --locked

# Validate tasks (no API calls)
make oracle   TASKS='moloo1_csv_*'     # expect 1.0
make baseline TASKS='moloo1_csv_*'     # expect 0.0

# Baseline agent, 5 tasks x 3 runs
make agent AGENT=sophia TASKS='moloo1_csv_[1-5]' MODEL=openai/gpt-5.6-luna \
  ENV_FILE=../590_agents/.env ARGS='--n-attempts 3 --n-concurrent 1'

# Cache agent: 3 runs, fresh registry each, rotated order
scripts/run_cache_eval.sh cache_csv "moloo1_csv_1 moloo1_csv_2 moloo1_csv_3 moloo1_csv_4 moloo1_csv_5" 3

# Cheaper model reusing the saved gpt-5.6-luna tools
SEED=registry/cache_csv MODEL=openai/gpt-6-luna \
  scripts/run_cache_eval.sh cheap_with_luna_tools "moloo1_csv_1 moloo1_csv_2 moloo1_csv_3 moloo1_csv_4 moloo1_csv_5" 3

# Summaries
uv run python scripts/summarize_jobs.py jobs/cache_csv/* --csv results/cache_csv.csv
```

On macOS with the project inside an iCloud-synced folder, prefix commands with
`PYTHONPATH=src` if imports of `eval_adapters` or `agents590` fail (iCloud hides
the virtual environment's `.pth` files).

## Runs in `jobs/`

| Folder | What it is | In the results? |
| --- | --- | --- |
| `2026-11-29__21-04-06` | baseline `sophia`, gpt-5.6-luna, 15 trials | yes |
| `cache_csv` | `sophia_cache`, gpt-5.6-luna, 15 trials | yes |
| `cheap_with_luna_tools` | `sophia_cache`, gpt-6-luna, registry seeded with `cache_csv` tools | yes |
| `cheap_alone` | `sophia`, gpt-6-luna | reference only |
| `cheap_distractors` | `sophia_cache`, gpt-6-luna, registry seeded with 10 non-applicable tools | yes (question 3) |
| `dev1`, `dev2` | dev-task runs used to tune the prompt before freezing | no (development) |
| `2026-11-29__20-43-50`, `__20-44-39` | CSV task oracle / no-op validation | validation |
| `2026-12-03__11-16-29`, `__11-17-13` | graph task oracle / no-op validation | validation |
| `cache_split` | exploratory run with gpt-5.6-terra as tool maker; one trial hit a network error | no: out of scope (more expensive model) |
| `cheap_cache` | gpt-6-luna making its own tools; stopped partway | runs 1–2 only, as the reference for `cheap_distractors` |

## Limitations and next steps

- The tool list doesn't scale as built: every saved tool's description is
  re-sent on every turn (10 tools already added 41% more tokens). It was
  cheaper only because the gateway cached the unchanged list; saving a new tool
  changes the list and misses the cache, caches expire, and hundreds of tools
  would crowd the context and make choosing harder. Searching the registry for
  a few relevant tools, instead of listing all of them, is the likely fix.
- One task family, designed to repeat: close to the best case for caching.
- Tool choice was tested only against clearly described, non-applicable tools.
  Several *applicable* tools (e.g. the CSV and graph families sharing one
  registry) or vaguely described tools would be a harder test.
- Three runs per condition with a wide spread; costs are list-price estimates.
- The tool check only runs `--help`; LATM verifies tools on held-out examples.
- More reuses per tool: a gpt-5.6-luna tool pays for itself after about 10
  gpt-6-luna reuses; these runs had 4 per tool.
