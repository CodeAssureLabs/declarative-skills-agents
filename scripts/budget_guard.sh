#!/bin/bash
# Hard budget guard: stops the DeepSeek runs before the balance hits zero.
# The user has capped spend at the current balance and will not top up again.
# Recorded agent_cost/user_cost undercount (failure loops are billed but never
# saved), so we poll the provider's own balance rather than trusting the
# results files.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${ROOT}" || exit 1
set -a; . tau2-bench/.env; set +a
FLOOR="${1:-1.00}"
say() { echo "[$(date '+%H:%M:%S')] $*"; }
say "guard armed, floor=\$${FLOOR}"
alive() { for i in 1 2 3; do pgrep -f "run_experiment\.py" >/dev/null 2>&1 && return 0; sleep 5; done; return 1; }
while alive; do
  b=$(curl -s --max-time 20 https://api.deepseek.com/user/balance \
        -H "Authorization: Bearer ${DEEPSEEK_API_KEY}" 2>/dev/null \
      | sed -n 's/.*"total_balance":"\([0-9.]*\)".*/\1/p')
  if [ -n "$b" ]; then
    stop=$(python3 -c "import sys;print('1' if float(sys.argv[1])<float(sys.argv[2]) else '0')" "$b" "$FLOOR" 2>/dev/null)
    say "balance \$${b}"
    if [ "$stop" = "1" ]; then
      say "FLOOR HIT - stopping runs to preserve the remaining balance"
      pkill -TERM -f "run_experiment\.py"; sleep 10
      pkill -TERM -f "scripts/run\.py";    sleep 10
      pkill -KILL -f "run_experiment\.py" 2>/dev/null
      pkill -KILL -f "scripts/run\.py"    2>/dev/null
      say "stopped at \$${b}"
      exit 0
    fi
  fi
  sleep 120
done
say "runs finished on their own; guard exiting"
