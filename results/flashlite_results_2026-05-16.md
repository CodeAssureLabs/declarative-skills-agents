# Gemini-3.1-Flash-Lite results — banking_knowledge

_Generated: 2026-05-16T11:32:12_

Agent LLM: `gemini/gemini-3.1-flash-lite` (paid tier). User simulator: `deepseek/deepseek-v4-pro`. Seed: 300, 97 tasks.

## Retry status

A retry attempt was made today to top up the embedding conditions (which were dominated by infrastructure errors in the previous run).
All retry attempts failed with `litellm.RateLimitError: GeminiException - 429 Your prepayment credits are depleted.`
The Gemini API account has zero credit remaining; no further Flash-Lite calls can be issued until billing is restored.
Below are the currently-available results from prior runs.

## Current results

| Agent | Retrieval | Total sims | Evaluated (N) | Infra errors | Pass^1 | DB Match | Cost/Conv |
|-------|-----------|-----------:|--------------:|-------------:|-------:|---------:|----------:|
| Baseline | Golden | 97 | 96 | 1 | 0.281 | 31.2% | $0.0026 |
| Baseline | Embedding | 97 | 15 | 82 | 0.133 | 33.3% | $0.0018 |
| Declarative | Golden | 97 | 96 | 1 | 0.281 | 29.2% | $0.0025 |
| Declarative | Embedding | 97 | 0 | 97 | n/a | n/a | n/a |
| Imperative | Golden | 97 | 95 | 2 | 0.147 | 18.9% | $0.0024 |
| Imperative | Embedding | 97 | 1 | 96 | 0.000 | 0.0% | $0.0003 |

## Notes per condition

- **Golden retrieval** rows are nearly complete (1–2 task_102/task_086 missing as transient LiteLLM auth errors — these are not Flash-Lite-specific).
- **baseline_embedding_flashlite** has only N=15/97 usable trials; the remaining 82 hit infrastructure errors during the original 4M-TPM-throttled run.
- **declarative_v2_embedding_flashlite** has N=0/97 usable trials (all hit infra errors).
- **imperative_v2_embedding_flashlite** has N=1/97 usable trials.
- The latex caveat in `tab:scaling-embedding` ("Flash-Lite embedding is omitted: TPM cap makes embedding-augmented prompts infeasible") remains accurate. Today's retry was billing-blocked, not TPM-throttled.

## Resolution required

To complete the missing tasks, top up the Gemini API account at https://ai.studio/projects then re-run with concurrency 1:

```
cd tau2-bench && uv run python ../scripts/run_experiment.py \
  --config ../configs/embed-retry-flashlite-c1.yaml --wave-size 1
```

`--auto-resume` (set in `run_experiment.py`) will skip the already-successful trials and only re-execute the 279 infra-error trials.
