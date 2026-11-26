# `imperative_v2_embedding_flashlite` — results

_Generated: 2026-05-18T08:56:07_

Condition replays the v2 ImperativeAgent on the $\tau$-Banking `banking_knowledge`
domain with embedding (`all-MiniLM-L6-v2` via the local `deepseek_embeddings`
variant) retrieval. Agent LLM: `gemini/gemini-3.1-flash-lite` (paid tier);
user simulator: `deepseek/deepseek-v4-pro`; seed 300; 1 trial; concurrency 1.

## Headline

| Metric | Value |
|---|---|
| Total simulations attempted | 97 |
| Infrastructure errors (excluded) | 1 |
| Evaluable (N) | **96** |
| Pass$^1$ | **0.062** |
| DB match | **9.4%** |
| Mean agent turns | 27.5 |
| Mean input tokens / sim | 344,519 |
| Mean output tokens / sim | 10,437 |
| Mean tool calls / sim | 12.7 |
| Mean cost / conv (USD)¹ | \$0.0386 |

¹ Computed from per-message token usage at published Gemini 2.5 Flash-Lite paid-tier
rates (\$0.10/M input, \$0.40/M output, non-cached). Gemini implicit context
caching makes this an upper bound; cached input would lower the figure by up to
75%.

## Reward distribution (N=96)

| Reward bucket | Count | Share |
|---|---:|---:|
| Reward = 1.0 (full pass) | 6 | 6.2% |
| 0 < reward < 1 (partial) | 0 | 0.0% |
| Reward = 0 (full fail) | 90 | 93.8% |

## Termination reasons (evaluable only)

| Reason | Count |
|---|---:|
| `user_stop` | 95 |
| `too_many_errors` | 1 |


## Comparison with prior `flashlite_results_2026-05-16.md`

| | Pre-credit-top-up | Now |
|---|---:|---:|
| Evaluable (N) | 1 | **96** |
| Pass$^1$ | 0.000 | **0.062** |
| DB match | 0.0% | **9.4%** |

The earlier row collapsed to N=1 because the Gemini paid-tier account ran out
of prepayment credit mid-retry. With credit restored and concurrency=1, the
remaining 91 tasks were re-executed cleanly (1 transient infrastructure error
during this round, the rest evaluable).

## Re-running

```
cd tau2-bench && uv run python ../scripts/run_experiment.py \
    --config ../configs/embed-retry-flashlite-c1.yaml \
    --conditions imperative_v2_embedding_flashlite \
    --wave-size 1
```

`--auto-resume` is baked into `scripts/run_experiment.py`; already-evaluable
sims will be skipped, only infrastructure-error rows will be retried.
