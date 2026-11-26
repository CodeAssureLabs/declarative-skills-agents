#!/bin/bash
# Stops the runs cleanly when OpenRouter credit falls below FLOOR (default $0.50).
# Polls the provider's own figure; interrupted conversations are re-run by --auto-resume.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; cd "$ROOT" || exit 1
set -a; . tau2-bench/.env; set +a
FLOOR="${1:-0.50}"
say() { echo "[$(date '+%H:%M:%S')] $*"; }
say "OpenRouter guard armed, floor=\$${FLOOR}"
alive() { for i in 1 2 3; do pgrep -f "run_experiment\.py" >/dev/null 2>&1 && return 0; sleep 5; done; return 1; }
while true; do
  b=$(curl -s --max-time 20 https://openrouter.ai/api/v1/credits -H "Authorization: Bearer ${OPENROUTER_API_KEY}" \
      | python3 -c "import json,sys;d=json.load(sys.stdin)['data'];print('%.4f'%(d['total_credits']-d['total_usage']))" 2>/dev/null)
  if [ -n "$b" ]; then
    if python3 -c "import sys;sys.exit(0 if float(sys.argv[1])<float(sys.argv[2]) else 1)" "$b" "$FLOOR"; then
      say "FLOOR HIT at \$${b} - stopping runs"
      pkill -TERM -f "run_experiment\.py"; sleep 10
      pkill -TERM -f "scripts/run\.py";    sleep 10
      pkill -KILL -f "run_experiment\.py" 2>/dev/null; pkill -KILL -f "scripts/run\.py" 2>/dev/null
      say "stopped"; exit 0
    fi
    [ "$(date +%S)" -lt 60 ] && [ $(( 10#$(date +%M) % 5 )) -eq 0 ] && say "balance \$${b}"
  fi
  sleep 60
done
say "runs finished on their own; guard exiting"
