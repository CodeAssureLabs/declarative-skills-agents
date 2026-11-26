#!/bin/bash
# Re-run the capability-floor screen for all three local models with a
# CORRECTED Ollama context window, resilient to overnight network loss.
#
# WHY THIS EXISTS: the Aug 24-27 runs (screenfull_lfm25, screenfull_granite41,
# screenfull_gemma412) all ran against Ollama's default -c 4096. With
# max_tokens=4096 that left ~2051 usable prompt tokens, so every agent turn was
# silently truncated (median prompt 5491 -> 2051, keep=5). The domain policy and
# tool definitions never reached the model. Those Pass1/writes-per-task numbers
# measure truncation, not capability, and must not be published.
#
# HOW THE CONTEXT IS SET: per-request `num_ctx` in --agent-llm-args, NOT the
# OLLAMA_CONTEXT_LENGTH env var. On macOS the Ollama.app GUI owns and respawns
# `ollama serve`, so a server started with env vars is replaced by the app's own
# process, which carries only OLLAMA_MODELS/OLLAMA_NO_CLOUD -- the env var is
# silently ignored. Verified: litellm forwards num_ctx into the Ollama request
# `options`, and llama-server reloads at the requested -c.
#
# OVERNIGHT NETWORK LOSS: the wifi is off overnight. The agent is local (Ollama)
# but the user-sim is deepseek-v4-pro over the network, so every task started
# during the gap dies as an infrastructure_error. Two defences:
#   1. --auto-resume: tau2's checkpoint logic excludes INFRASTRUCTURE_ERROR sims
#      from done_runs and strips them from the file so they are retried, while
#      genuinely-evaluated sims are kept (runner/checkpoint.py:142-155).
#   2. A wait-for-network gate plus a resume loop, so the script parks instead of
#      burning tasks, then picks up where it left off when the wifi returns.
# Completion is judged by counting evaluated sims, NOT by results.json existing
# -- that file is created at the START of a run, so an existence check would
# silently skip a half-finished model.
#
# RUN WINDOW: nothing runs after 21:00; work resumes at 07:30. A curfew hit kills
# run.py mid-batch, which is safe -- an interrupted task is simply absent from the
# checkpoint and is re-run on resume, and --auto-resume keeps everything already
# evaluated. The `continue` after a curfew does not consume an attempt slot.
#
# Everything else (seed 300, max_steps 60, max_errors 10, banking_knowledge,
# baseline_agent, deepseek-v4-pro user-sim, golden_retrieval) is unchanged from
# the original runs so the new rows stay comparable to each other.

set -uo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOG_DIR="${PROJECT_ROOT}/logs"
SIM_DIR="${PROJECT_ROOT}/tau2-bench/data/simulations"
UV_BIN="$(command -v uv)"
SUFFIX="ctx32k"

CTX=32768
MAXTOK=2048
NET_PROBE="https://api.deepseek.com"
NET_POLL=300          # 5 min between network checks
WIN_START=450         # 07:30 in minutes-since-midnight
WIN_STOP=1320         # 22:00 -- hard curfew, nothing runs after this
WIN_POLL=300          # 5 min between window checks
NET_MAX_WAIT=172800   # give up after 48h with no network
MAX_ATTEMPTS=40       # resume attempts per model
MAX_STALLS=2          # consecutive low-progress attempts before moving on
MIN_PROGRESS=3        # tasks an attempt must recover to count as progress
MAX_WIPEOUTS=3        # whole-task-set failures tolerated per model

mkdir -p "${LOG_DIR}"
MASTER="${LOG_DIR}/capfloor_${SUFFIX}.master.log"
say() { echo "[$(date '+%F %T')] $*" | tee -a "${MASTER}"; }

loaded_ctx () {
  ps -ax -o command= | grep -a "llama-server" | grep -v grep | \
    grep -o -- "-c [0-9]*" | head -1 | awk '{print $2}'
}

# Prints "<evaluated> <expected> <infra>" for a run's results.json.
status_of () {
  /usr/bin/python3 - "$1" <<'PY'
import json, os, sys
p = sys.argv[1]
if not os.path.exists(p):
    print("0 0 0"); raise SystemExit
try:
    d = json.load(open(p))
except Exception:
    print("0 0 0"); raise SystemExit
sims = d.get("simulations", [])
ntasks = len(d.get("tasks", []))
trials = (d.get("info") or {}).get("num_trials", 1) or 1
infra = sum(1 for x in sims if x.get("termination_reason") == "infrastructure_error")
print(len(sims) - infra, ntasks * trials, infra)
PY
}

# --- user-sim health -------------------------------------------------------
# A reachable api.deepseek.com is NOT proof the user-sim works: an empty account
# answers HEAD fine but returns {"message":"Insufficient Balance"} on every
# completion, which shreds the whole task set into infrastructure_errors. So
# probe with a real (tiny) completion.
usersim_ok () {
  ( cd "${PROJECT_ROOT}/tau2-bench" 2>/dev/null && \
    "${PROJECT_ROOT}/tau2-bench/.venv/bin/python" - <<'PYEOF' 2>/dev/null
from dotenv import load_dotenv; load_dotenv('.env', override=True)
import litellm, sys
try:
    litellm.completion(model='deepseek/deepseek-v4-pro',
                       messages=[{'role':'user','content':'ok'}], max_tokens=5)
    print('USERSIM_OK')
except Exception as e:
    print('USERSIM_FAIL', type(e).__name__, str(e)[:160]); sys.exit(1)
PYEOF
  ) 2>/dev/null | grep -q USERSIM_OK
}

wait_for_usersim () {
  local waited=0
  usersim_ok && return 0
  say "user-sim (deepseek) unusable -- parking (check balance / API key)"
  while ! usersim_ok; do
    sleep "${NET_POLL}"
    waited=$(( waited + NET_POLL ))
    if [ "${waited}" -ge "${NET_MAX_WAIT}" ]; then
      say "FATAL: user-sim unusable for ${waited}s -- giving up"
      return 1
    fi
  done
  say "user-sim usable again after ${waited}s"
  return 0
}

# --- run window: 07:30-22:00 only -------------------------------------------
in_window () {
  local now=$(( 10#$(date +%H) * 60 + 10#$(date +%M) ))
  [ "${now}" -ge "${WIN_START}" ] && [ "${now}" -lt "${WIN_STOP}" ]
}

wait_for_window () {
  in_window && return 0
  say "outside run window (07:30-22:00) -- parking until 07:30"
  while ! in_window; do sleep "${WIN_POLL}"; done
  say "run window open -- resuming"
  return 0
}

# Run a command, killing it if the 21:00 curfew arrives. Returns 99 on curfew.
run_with_curfew () {
  "$@" &
  local pid=$!
  while kill -0 "${pid}" 2>/dev/null; do
    if ! in_window; then
      say "CURFEW 22:00 -- stopping run.py (pid ${pid})"
      pkill -P "${pid}" 2>/dev/null
      kill "${pid}" 2>/dev/null
      sleep 15
      pkill -f "run.py run.*screenfull_" 2>/dev/null
      kill -9 "${pid}" 2>/dev/null
      wait "${pid}" 2>/dev/null
      return 99
    fi
    sleep 30
  done
  wait "${pid}" 2>/dev/null
  return $?
}

wait_for_network () {
  local waited=0
  curl -sI --max-time 10 "${NET_PROBE}" >/dev/null 2>&1 && return 0
  say "network unreachable (${NET_PROBE}) -- parking until it returns"
  while ! curl -sI --max-time 10 "${NET_PROBE}" >/dev/null 2>&1; do
    sleep "${NET_POLL}"
    waited=$(( waited + NET_POLL ))
    if [ "${waited}" -ge "${NET_MAX_WAIT}" ]; then
      say "FATAL: no network for ${waited}s -- giving up"
      return 1
    fi
  done
  say "network back after ${waited}s"
  return 0
}

say "=== capability-floor re-run start (num_ctx=${CTX}, max_tokens=${MAXTOK}) ==="

# --- 1. stop any in-flight screen -------------------------------------------
if pgrep -f "run.py run.*screenfull_" >/dev/null 2>&1; then
  say "stopping in-flight screen run(s)"
  pkill -f "run.py run.*screenfull_"
  sleep 5
fi

# --- 2. Ollama reachability (the GUI app owns the server; do not restart it) --
for i in $(seq 1 30); do
  curl -s -m 5 http://localhost:11434/api/tags >/dev/null 2>&1 && break
  sleep 2
done
if ! curl -s -m 5 http://localhost:11434/api/tags >/dev/null 2>&1; then
  say "FATAL: Ollama not reachable on :11434 (is Ollama.app running?)"; exit 1
fi
say "Ollama reachable"

# --- 3. preflight: prove num_ctx actually reaches llama-server ---------------
say "preflight: loading gemma4:12b with num_ctx=${CTX}"
curl -s -m 600 http://localhost:11434/api/generate \
    -d "{\"model\":\"gemma4:12b\",\"prompt\":\"hi\",\"stream\":false,\"keep_alive\":\"30m\",\"options\":{\"num_ctx\":${CTX}}}" \
    >/dev/null 2>&1
sleep 8
LC=$(loaded_ctx)
say "llama-server loaded with -c ${LC:-<unknown>}"
if [ -z "${LC}" ] || [ "${LC}" -lt "${CTX}" ]; then
  say "FATAL: context is ${LC:-unset}, expected >= ${CTX}. Aborting so we do not"
  say "       burn another multi-day run on truncated prompts."
  exit 1
fi
say "preflight: checking user-sim (deepseek) balance"
if ! usersim_ok; then
  say "FATAL: user-sim unusable -- almost certainly an empty DeepSeek balance or"
  say "       a bad key. Aborting BEFORE shredding 97 tasks into infra errors."
  exit 1
fi
say "preflight OK (context + user-sim)"

# --- 4. run the three models sequentially, resuming through network gaps -----
cd "${PROJECT_ROOT}/tau2-bench" || { say "FATAL: cannot cd to tau2-bench"; exit 1; }

run_model () {
  local model="$1" tag="$2"
  local out="screenfull_${tag}_${SUFFIX}"
  local log="${LOG_DIR}/${out}.log"
  local res="${SIM_DIR}/${out}/results.json"
  local marker="${SIM_DIR}/${out}/.capfloor_done"
  local attempt=1
  local last_done=-1
  local stalls=0
  local wipeouts=0

  # An explicit done-marker lets a model be declared finished even when some
  # tasks are permanently unrecoverable (e.g. granite emitting empty
  # completions on ~half the set, or the two tasks whose evaluation needs an
  # OPENAI_API_KEY that is not configured). Without it the retry loop grinds
  # for days at ~0.5 recovered tasks per 2h attempt and later models never run.
  if [ -f "${marker}" ]; then
    read -r done_n exp_n infra_n <<<"$(status_of "${res}")"
    say "${tag}: SKIP -- marked done at ${done_n}/${exp_n:-?} evaluated"
    return 0
  fi

  while [ "${attempt}" -le "${MAX_ATTEMPTS}" ]; do
    read -r done_n exp_n infra_n <<<"$(status_of "${res}")"
    if [ "${exp_n}" -gt 0 ] && [ "${done_n}" -ge "${exp_n}" ]; then
      say "${tag}: COMPLETE (${done_n}/${exp_n} evaluated)"
      return 0
    fi

    wait_for_window
    wait_for_network || return 1
    wait_for_usersim || return 1

    say "--- ${tag}: attempt ${attempt} (at ${done_n}/${exp_n:-?}, ${infra_n} infra) -> ${out}"
    run_with_curfew "${UV_BIN}" run python ../scripts/run.py run \
        --domain banking_knowledge \
        --agent baseline_agent \
        --agent-llm "ollama_chat/${model}" \
        --agent-llm-args "{\"max_tokens\":${MAXTOK},\"num_ctx\":${CTX},\"api_base\":\"http://localhost:11434\",\"keep_alive\":\"30m\"}" \
        --user-llm deepseek/deepseek-v4-pro \
        --retrieval-config golden_retrieval \
        --num-trials 1 \
        --max-concurrency 1 \
        --seed 300 \
        --max-steps 60 \
        --max-steps-seconds 600 \
        --auto-resume \
        --save-to "${out}" \
        >> "${log}" 2>&1
    local rc=$?
    if [ "${rc}" -eq 99 ]; then
      read -r done_n exp_n infra_n <<<"$(status_of "${res}")"
      say "--- ${tag}: paused by curfew at ${done_n}/${exp_n:-?} evaluated"
      continue
    fi

    read -r done_n exp_n infra_n <<<"$(status_of "${res}")"
    say "--- ${tag}: attempt ${attempt} exited rc=${rc}; ${done_n}/${exp_n:-?} evaluated, ${infra_n} infra, -c was $(loaded_ctx)"

    if [ "${exp_n}" -gt 0 ] && [ "${done_n}" -ge "${exp_n}" ]; then
      say "${tag}: COMPLETE"
      return 0
    fi

    # Wipeout: the ENTIRE task set failed. That is an environment problem (dead
    # user-sim, no Ollama), not a model that cannot do the task -- so park and
    # retry rather than writing the model off the way stall detection would.
    if [ "${exp_n}" -gt 0 ] && [ "${done_n}" -eq 0 ] && [ "${infra_n}" -ge "${exp_n}" ]; then
      wipeouts=$(( wipeouts + 1 ))
      say "${tag}: WIPEOUT ${wipeouts}/${MAX_WIPEOUTS} (${infra_n}/${exp_n} infra) -- environment failure, not model failure"
      if [ "${wipeouts}" -ge "${MAX_WIPEOUTS}" ]; then
        say "${tag}: FATAL -- ${MAX_WIPEOUTS} consecutive wipeouts, stopping so the cause can be fixed"
        return 1
      fi
      wait_for_usersim || return 1
      continue
    fi

    # Stall detection: some tasks fail deterministically (e.g. a task whose
    # evaluation needs OPENAI_API_KEY, which is not configured here). Retrying
    # those forever would block the remaining models, so give up after
    # MAX_STALLS consecutive attempts that add no new evaluations.
    if [ "${done_n}" -lt $(( last_done + MIN_PROGRESS )) ]; then
      stalls=$(( stalls + 1 ))
      say "${tag}: no progress (stall ${stalls}/${MAX_STALLS}) at ${done_n}/${exp_n:-?}"
      if [ "${stalls}" -ge "${MAX_STALLS}" ]; then
        say "${tag}: STALLED at ${done_n}/${exp_n:-?} -- ${infra_n} task(s) unrecoverable, moving on"
        return 0
      fi
    else
      stalls=0
    fi
    last_done="${done_n}"

    attempt=$(( attempt + 1 ))
    sleep 30
  done

  say "${tag}: gave up after ${MAX_ATTEMPTS} attempts"
  return 1
}

run_model "lfm2.5:latest" "lfm25"
run_model "granite4.1:8b" "granite41"
run_model "gemma4:12b"    "gemma412"

say "=== all three complete ==="
