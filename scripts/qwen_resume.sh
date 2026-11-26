#!/bin/bash
# Auto-resume the qwen-local experiment.
# Invoked by ~/Library/LaunchAgents/com.qwen.resume.plist at 07:30 daily.
# Safe to run when an experiment is already in flight or when network is down.
# This file is operational glue and is intentionally NOT part of the
# reproducibility set pushed to the repo.

set -uo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOG_DIR="${PROJECT_ROOT}/logs"
MASTER_LOG="${LOG_DIR}/qwen_resume.master.log"
RUN_LOG="${LOG_DIR}/qwen_resume_$(date +%Y%m%d_%H%M).log"
UV_BIN="$(command -v uv)"

mkdir -p "${LOG_DIR}"
echo "[$(date)] qwen_resume.sh start (run log -> ${RUN_LOG})" >> "${MASTER_LOG}"

# Net check — if api.deepseek.com is unreachable, exit cleanly so we don't
# burn an hour generating fast-fail infrastructure_error sims.
if ! curl -sI --max-time 8 https://api.deepseek.com >/dev/null 2>&1; then
  echo "[$(date)] api.deepseek.com unreachable, deferring to next 07:30" >> "${MASTER_LOG}"
  exit 0
fi
echo "[$(date)] network OK" >> "${MASTER_LOG}"

# If an experiment is still alive, leave it alone (no clash on checkpoints).
if pgrep -f "run_experiment.py.*qwen-local" >/dev/null 2>&1; then
  echo "[$(date)] run_experiment.py already running; nothing to do" >> "${MASTER_LOG}"
  exit 0
fi

# Also catch a stale run.py if the parent wrapper died but a child is alive.
if pgrep -f "scripts/run.py.*qwen" >/dev/null 2>&1; then
  echo "[$(date)] scripts/run.py with qwen flag still alive; nothing to do" >> "${MASTER_LOG}"
  exit 0
fi

# Kick off a fresh run; --auto-resume keeps already-evaluated sims and
# retries the infra-error ones.
cd "${PROJECT_ROOT}/tau2-bench" || {
  echo "[$(date)] cannot cd to tau2-bench" >> "${MASTER_LOG}"
  exit 1
}

echo "[$(date)] launching run_experiment.py" >> "${MASTER_LOG}"
exec "${UV_BIN}" run python ../scripts/run_experiment.py \
    --config ../configs/qwen-local.yaml --wave-size 1 \
    >> "${RUN_LOG}" 2>&1
