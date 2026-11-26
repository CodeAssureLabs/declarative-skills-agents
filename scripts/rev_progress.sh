#!/usr/bin/env bash
# Progress of the revision runs: done/97, infra errors, spend.
cd "$(dirname "$0")/.."
set -a; source tau2-bench/.env; set +a
for f in logs/rev{gem,gemT,qwen,haiku}_*.log; do
  [ -f "$f" ] || continue
  n=$(basename "$f" .log)
  st=$(grep -E "Status:" "$f" | tail -1 | grep -oE "[0-9]+/[0-9]+ complete" )
  inf=$(grep -c "infrastructure_error" "$f")
  printf "%-48s %-14s infra-mentions %s\n" "$n" "${st:-?}" "$inf"
done
curl -s https://api.deepseek.com/user/balance -H "Authorization: Bearer $DEEPSEEK_API_KEY" | python3 -c "import json,sys;print('DeepSeek balance',json.load(sys.stdin)['balance_infos'][0]['total_balance'])"
curl -s https://openrouter.ai/api/v1/credits -H "Authorization: Bearer $OPENROUTER_API_KEY" | python3 -c "import json,sys;d=json.load(sys.stdin)['data'];print('OpenRouter remaining %.2f (used today since 35.42 baseline: %.2f)'%(d['total_credits']-d['total_usage'],d['total_usage']-35.42))"
