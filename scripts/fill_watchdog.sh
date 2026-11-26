#!/bin/bash
# Watchdog for the 2026-08-31 ragged-design gap fill.
#
# Context: the wifi on this machine is off 22:00 -> 07:30. An unattended run
# would spend those 9.5h emitting fast-fail `infrastructure_error` sims, which
# bloat results.json and consume the retry budget for no benefit (this is the
# same hazard scripts/qwen_resume.sh guards against).
#
# Behaviour:
#   1. Until STOP_HHMM: leave the running jobs alone.
#   2. At STOP_HHMM: SIGTERM the run_experiment.py parents. Their handler
#      terminates children cleanly. Per-simulation checkpoints are already on
#      disk, so nothing completed is lost; in-flight sims are simply absent and
#      are re-run on resume.
#   3. From RESUME_HHMM: wait for the network, archive the logs, then relaunch
#      all three jobs. Every job already passes --auto-resume, which keeps
#      evaluated sims and retries infra-error ones, so relaunching is
#      idempotent: a condition that already finished resumes to 0 remaining
#      and exits immediately.
#
# Launch detached:  nohup scripts/fill_watchdog.sh > logs/fill_watchdog.log 2>&1 &

set -uo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${ROOT}/tau2-bench/.venv/bin/python"
LOG_DIR="${ROOT}/logs"
STOP_HHMM="2150"      # 10 min before the 22:00 cutoff
RESUME_HHMM="0735"    # 5 min after the 07:30 restore

cd "${ROOT}" || exit 1
mkdir -p "${LOG_DIR}/archive"

say() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"; }

jobs_alive() { pgrep -f "run_experiment\.py" >/dev/null 2>&1; }

launch_all() {
  # Staged, to stay under DeepSeek's balance-scaled concurrency limit.
  nohup "${ROOT}/scripts/fill_run_staged.sh" >> "${LOG_DIR}/fill_staged.log" 2>&1 &
  say "  relaunched staged fill (pid $!)"
}

say "watchdog start (stop=${STOP_HHMM}, resume=${RESUME_HHMM})"

# ---- Phase 1: run until the stop time, exiting early if everything finishes.
while true; do
  now=$(date +%H%M)
  if ! jobs_alive; then
    say "all jobs exited on their own before the cutoff - nothing to stop"
    say "watchdog done"
    exit 0
  fi
  # 10#  forces base-10 so a leading zero (e.g. 0930) is not read as octal.
  if [ "$((10#$now))" -ge "$((10#$STOP_HHMM))" ] && [ "$((10#$now))" -lt 2359 ]; then
    say "cutoff reached with jobs still running - stopping cleanly"
    pkill -TERM -f "run_experiment\.py"
    sleep 20
    pkill -TERM -f "scripts/run\.py" 2>/dev/null
    sleep 10
    pkill -KILL -f "run_experiment\.py" 2>/dev/null
    pkill -KILL -f "scripts/run\.py" 2>/dev/null
    say "stopped; will resume after ${RESUME_HHMM}"
    break
  fi
  sleep 60
done

# ---- Phase 2: wait for the resume window.
while true; do
  now=$(date +%H%M)
  if [ "$((10#$now))" -ge "$((10#$RESUME_HHMM))" ] && [ "$((10#$now))" -lt 1200 ]; then
    break
  fi
  sleep 120
done
say "resume window reached - waiting for network"

# ---- Phase 3: wait for connectivity (all three providers are needed).
tries=0
until curl -sI --max-time 10 https://api.deepseek.com >/dev/null 2>&1; do
  tries=$((tries + 1))
  if [ "${tries}" -gt 180 ]; then   # 3h of 60s polls
    say "network still down after 3h - giving up; rerun scripts/fill_watchdog.sh"
    exit 1
  fi
  sleep 60
done
say "network up after ${tries} poll(s)"

# ---- Phase 4: archive logs so the relaunch does not truncate the evidence.
stamp=$(date +%Y%m%d_%H%M)
for f in "${LOG_DIR}"/flashds_*.log "${LOG_DIR}"/haikuds_*_embedding.log \
         "${LOG_DIR}"/qwen3_declarative_embedding.log "${LOG_DIR}"/qwen3_imperative_embedding.log; do
  [ -f "$f" ] && cp "$f" "${LOG_DIR}/archive/$(basename "$f" .log).${stamp}.log"
done
say "archived logs to ${LOG_DIR}/archive (stamp ${stamp})"

launch_all
say "watchdog done - jobs relaunched; check logs/fill-*.master.log"
