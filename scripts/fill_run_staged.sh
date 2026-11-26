#!/bin/bash
# Current remaining gap-fill work as of 2026-09-02 20:0x. Used by
# scripts/fill_watchdog.sh to resume after the 22:00-07:30 wifi window.
#
# SUPERSEDED CONFIGS -- do not resurrect:
#   configs/fill-dsflash-golden.yaml   max_tokens 4096; truncates v4-flash's
#                                      reasoning -> empty completions. Replaced
#                                      by fill-dsflash-v2.yaml (16384).
#   configs/fill-haiku-embedding.yaml  baseline+declarative are complete (96/97).
#   configs/qwen-v2-rerun3.yaml        both embedding conditions complete (96/97).
#
# Remaining: the DS-Flash golden block, and haikuds_imperative_embedding, which
# must stay at concurrency 1 (it crashed with SIGSEGV at 4 and SIGABRT at 2 when
# concurrent workers loaded the local MiniLM embedder).
# Both pass --auto-resume, so this is idempotent.

set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${ROOT}/tau2-bench/.venv/bin/python"
LOG_DIR="${ROOT}/logs"
cd "${ROOT}" || exit 1
say() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"; }

say "resuming: dsflash golden (v2, max_tokens 16384) + haiku imperative (concurrency 1)"
"${PY}" scripts/run_experiment.py --config configs/fill-dsflash-v2.yaml \
    --wave-size 1 >> "${LOG_DIR}/fill-dsflash-v2.master.log" 2>&1 &
D=$!
TOKENIZERS_PARALLELISM=false OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  "${PY}" scripts/run_experiment.py --config configs/fill-haiku-imperative-only.yaml \
    --wave-size 1 >> "${LOG_DIR}/fill-haiku-imperative.master.log" 2>&1 &
H=$!
wait $D; say "  dsflash exited ($?)"
wait $H; say "  haiku imperative exited ($?)"

say "STATUS"
PYTHONPATH=src "${PY}" - <<'PY'
import json, os
for t in ['flashds2_baseline_golden','flashds2_declarative_golden','flashds2_imperative_golden','haikuds_imperative_embedding']:
    p='tau2-bench/data/simulations/%s/results.json'%t
    if not os.path.exists(p): print(f"{t:32s} (not created)"); continue
    d=json.load(open(p))
    ev=[s for s in d['simulations'] if (s.get('reward_info') or {}).get('reward') is not None]
    print(f"{t:32s} eval={len(ev):3d}/97  missing={97-len(ev):3d}")
PY
