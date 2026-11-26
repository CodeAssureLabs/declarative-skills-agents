# Retrieval quality reconstructed from logged KB_search traces

Gold documents = each task's `required_documents` (the set golden retrieval injects; mean 9.8 per task). KB = 698 whole documents (content field, no chunking); top_k = 10 per KB_search call (tau2 default, verified: every logged call returned 10 IDs). Recall@k = fraction of the task's gold docs that appeared at rank <= k in *any* of the agent's queries. Only evaluable (rewarded) trajectories are included.

## A. Logged retrieval quality (embedding retrieval, all-MiniLM-L6-v2)

| Model | Agent | N | Searches/task | Recall@1 | Recall@3 | Recall@5 | Recall@10 | Any gold hit | Median first-hit turn |
|---|---|---|---|---|---|---|---|---|---|
| DeepSeek-v4-Pro | baseline | 95 | 10.1 | 0.212 | 0.419 | 0.507 | 0.666 | 0.96 | 2 |
| DeepSeek-v4-Pro | declarative | 95 | 10.9 | 0.261 | 0.462 | 0.571 | 0.703 | 0.97 | 6 |
| DeepSeek-v4-Pro | imperative | 93 | 11.8 | 0.229 | 0.433 | 0.512 | 0.658 | 0.91 | 4 |
| DeepSeek-v4-Flash | baseline | 95 | 10.0 | 0.245 | 0.440 | 0.547 | 0.679 | 0.96 | 2 |
| DeepSeek-v4-Flash | declarative | 95 | 10.8 | 0.249 | 0.452 | 0.560 | 0.704 | 0.97 | 7 |
| DeepSeek-v4-Flash | imperative | 95 | 13.5 | 0.231 | 0.479 | 0.582 | 0.722 | 0.99 | 4 |
| Gemini-3.1-Flash-Lite | baseline | 96 | 3.1 | 0.126 | 0.249 | 0.321 | 0.438 | 0.92 | 2 |
| Gemini-3.1-Flash-Lite | declarative | 96 | 3.6 | 0.136 | 0.264 | 0.340 | 0.470 | 0.92 | 6 |
| Gemini-3.1-Flash-Lite | imperative | 96 | 3.8 | 0.110 | 0.244 | 0.321 | 0.441 | 0.90 | 7 |
| Haiku-4.5 | baseline | 96 | 5.4 | 0.134 | 0.280 | 0.371 | 0.483 | 0.86 | 2 |
| Haiku-4.5 | declarative | 96 | 5.8 | 0.180 | 0.320 | 0.392 | 0.499 | 0.85 | 6 |
| Haiku-4.5 | imperative | 96 | 6.9 | 0.157 | 0.338 | 0.412 | 0.524 | 0.86 | 6 |
| Qwen3.5-Flash | baseline | 96 | 4.6 | 0.137 | 0.296 | 0.377 | 0.520 | 0.94 | 5 |
| Qwen3.5-Flash | declarative | 96 | 6.1 | 0.173 | 0.326 | 0.424 | 0.579 | 0.95 | 6 |
| Qwen3.5-Flash | imperative | 96 | 6.2 | 0.156 | 0.303 | 0.422 | 0.543 | 0.94 | 7 |

## B. Mechanism: does search behaviour / recall explain the interaction?

### B1. Declarative minus baseline, paired on shared tasks

| Model | Agent | N shared | Delta searches/task [95% CI] | Delta recall@10 [95% CI] |
|---|---|---|---|---|
| DeepSeek-v4-Pro | declarative | 95 | +0.80 [-0.22, +1.80] | +0.037 [-0.015, +0.091] |
| DeepSeek-v4-Pro | imperative | 92 | +1.47 [+0.20, +2.70] | -0.008 [-0.074, +0.059] |
| DeepSeek-v4-Flash | declarative | 95 | +0.78 [-0.18, +1.71] | +0.024 [-0.019, +0.064] |
| DeepSeek-v4-Flash | imperative | 94 | +3.47 [+2.11, +4.86] | +0.040 [+0.004, +0.083] |
| Gemini-3.1-Flash-Lite | declarative | 96 | +0.51 [-0.03, +1.07] | +0.032 [-0.025, +0.091] |
| Gemini-3.1-Flash-Lite | imperative | 96 | +0.75 [+0.17, +1.33] | +0.004 [-0.055, +0.058] |
| Haiku-4.5 | declarative | 96 | +0.40 [-0.35, +1.15] | +0.016 [-0.039, +0.070] |
| Haiku-4.5 | imperative | 96 | +1.55 [+0.65, +2.47] | +0.041 [-0.011, +0.095] |
| Qwen3.5-Flash | declarative | 96 | +1.46 [+0.72, +2.25] | +0.059 [+0.007, +0.114] |
| Qwen3.5-Flash | imperative | 96 | +1.58 [+0.84, +2.36] | +0.024 [-0.033, +0.081] |
| *Pooled* | declarative | 478 | +0.79 [+0.41, +1.15] | +0.034 [+0.010, +0.057] |
| *Pooled* | imperative | 474 | +1.76 [+1.30, +2.24] | +0.020 [-0.005, +0.045] |

### B2. Declarative-vs-baseline Pass^1 difference (embedding) stratified by the *baseline* run's recall@10 on that task

Stratifying on the baseline's recall avoids conditioning on a post-treatment variable of the scaffolded run. Strata are terciles of baseline recall pooled over models.

Tercile cut points: 0.47, 0.67.

| Agent | Baseline recall stratum | N (model x task) | Scaffold Pass^1 | Baseline Pass^1 | Delta [95% CI] |
|---|---|---|---|---|---|
| declarative | low | 160 | 0.125 | 0.062 | +0.062 [+0.012, +0.119] |
| declarative | mid | 159 | 0.151 | 0.107 | +0.044 [-0.006, +0.094] |
| declarative | high | 159 | 0.145 | 0.157 | -0.013 [-0.075, +0.044] |
| imperative | low | 160 | 0.050 | 0.062 | -0.013 [-0.062, +0.037] |
| imperative | mid | 156 | 0.109 | 0.109 | +0.000 [-0.058, +0.058] |
| imperative | high | 158 | 0.089 | 0.158 | -0.070 [-0.133, -0.013] |

OLS slope of the paired outcome difference (scaffold - baseline, in {-1,0,1}) on baseline recall@10:

- declarative: slope -0.127 [-0.263, +0.008] (N=478); a negative slope means the scaffold helps more where the baseline's retrieval was poor.
- imperative: slope -0.133 [-0.265, -0.003] (N=474); a negative slope means the scaffold helps more where the baseline's retrieval was poor.

### B3. Pass^1 conditional on retrieval success (descriptive, pooled over models)

| Agent | Recall@10 = 1 | 0 < Recall@10 < 1 | Recall@10 = 0 |
|---|---|---|---|
| baseline | 0.348 (n=46) | 0.086 (n=397) | 0.057 (n=35) |
| declarative | 0.355 (n=62) | 0.112 (n=383) | 0.061 (n=33) |
| imperative | 0.257 (n=70) | 0.054 (n=368) | 0.026 (n=38) |

## C. Offline counterfactual: same logged queries, different retrievers

3018 distinct queries from the five baseline embedding runs; each query is scored against the gold set of the task(s) it was issued in. Per-query recall@k = fraction of that task's gold docs in the top k; task-level recall@k = union over the task's queries (as in Part A, averaged over model x task).

| Retriever | Per-query R@1 | R@3 | R@5 | R@10 | Task-level R@5 | Task-level R@10 | Any-hit@10 |
|---|---|---|---|---|---|---|---|
| all-MiniLM-L6-v2 | 0.032 | 0.073 | 0.103 | 0.159 | 0.424 | 0.557 | 0.927 |
| bm25 | 0.039 | 0.085 | 0.120 | 0.183 | 0.415 | 0.531 | 0.931 |
| BAAI/bge-small-en-v1.5 | 0.041 | 0.087 | 0.116 | 0.174 | 0.447 | 0.557 | 0.929 |
| intfloat/e5-base-v2 | 0.042 | 0.091 | 0.125 | 0.188 | 0.458 | 0.575 | 0.931 |
| BAAI/bge-base-en-v1.5 | 0.040 | 0.089 | 0.121 | 0.179 | 0.446 | 0.560 | 0.929 |

Sanity check: the replayed all-MiniLM-L6-v2 top-10 set matches the logged top-10 set for 100.0% of queries.

