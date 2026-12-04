#!/bin/bash
# Run an agent over a task family one trial at a time, carrying a tool registry
# between the trials of each run. Every run starts from an empty registry, and
# the task order rotates between runs so that every task is not always first.
#
# Usage (from agent_evals/):
#   scripts/run_cache_eval.sh LABEL "task1 task2 ..." [RUNS]
#
# Example:
#   scripts/run_cache_eval.sh cache_csv "moloo1_csv_1 moloo1_csv_2 moloo1_csv_3 moloo1_csv_4 moloo1_csv_5" 3
#
# Environment overrides: AGENT (default sophia_cache), MODEL, ENV_FILE, and
# MAKER_MODEL: the model for the first task of each run (the one that builds the
# tool), with MODEL used for the rest (the tool users). Defaults to MODEL.
# SEED: a directory holding run1/, run2/, ... registries saved by an earlier
# evaluation; run R starts from a copy of SEED/runR instead of an empty registry
# (e.g. SEED=registry/cache_csv to give a cheaper model luna's tools).
# Outputs: jobs/LABEL/runR_posP_TASK/ (one Harbor job per trial) and
#          registry/LABEL/runR/ (the registry as it stood after the run).
set -euo pipefail

LABEL=${1:?label required}
read -r -a TASKS <<< "${2:?space-separated task list required}"
RUNS=${3:-3}
AGENT=${AGENT:-sophia_cache}
MODEL=${MODEL:-openai/gpt-5.6-luna}
ENV_FILE=${ENV_FILE:-../590_agents/.env}
MAKER_MODEL=${MAKER_MODEL:-$MODEL}
N=${#TASKS[@]}

if [ -e "jobs/$LABEL" ] || [ -e "registry/$LABEL" ]; then
    echo "jobs/$LABEL or registry/$LABEL already exists; choose a new label." >&2
    exit 1
fi
export PYTHONPATH=src  # iCloud can hide the editable-install .pth file

for ((run = 0; run < RUNS; run++)); do
    registry="registry/$LABEL/run$((run + 1))"
    mkdir -p "$registry"
    if [ -n "${SEED:-}" ]; then
        seed="$SEED/run$((run + 1))"
        [ -d "$seed" ] || { echo "missing seed registry $seed" >&2; exit 1; }
        cp -R "$seed/." "$registry/"
        echo "--- run $((run + 1)) starts with: $(ls "$registry" | tr '\n' ' ')"
    fi
    start=$(((run * 2) % N))
    for ((pos = 0; pos < N; pos++)); do
        task=${TASKS[$(((start + pos) % N))]}
        name="run$((run + 1))_pos$((pos + 1))_$task"
        model=$MODEL
        [ "$pos" -eq 0 ] && model=$MAKER_MODEL
        echo "=== $name ($model)"
        uv run --locked harbor run --path tasks --include-task-name "$task" \
            --agent eval_adapters.local:LocalCliAgent --env docker \
            --ak agent="$AGENT" --ak package_path=../590_agents \
            --ak env_file="$ENV_FILE" --ak registry_dir="$registry" \
            --model "$model" --n-attempts 1 --n-concurrent 1 \
            --jobs-dir "jobs/$LABEL" --job-name "$name" || echo "!!! $name failed; continuing"
    done
done
echo "Done. Summarize with: uv run python scripts/summarize_jobs.py jobs/$LABEL/*"
