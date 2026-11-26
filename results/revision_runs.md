# Revision runs: replicates, prompt controls, ablations

## R1.3 / R2.2  Replicates

Run 1 is the published run. Agreement and kappa are per-task outcome agreement with run 1.

| Model | Agent | Retrieval | Pass^1 by run | Agreement with run 1 | kappa |
|---|---|---|---|---|---|
| Gemini-3.1-Flash-Lite | baseline | golden | 0.281 / 0.250 / 0.271 | 0.89, 0.86 | 0.71, 0.66 |
| Gemini-3.1-Flash-Lite | baseline | embedding | 0.052 / 0.073 / 0.115 | 0.94, 0.94 | 0.47, 0.60 |
| Gemini-3.1-Flash-Lite | declarative | golden | 0.281 / 0.250 / 0.260 | 0.76, 0.81 | 0.39, 0.53 |
| Gemini-3.1-Flash-Lite | declarative | embedding | 0.104 / 0.094 / 0.062 | 0.89, 0.92 | 0.36, 0.46 |
| Qwen3.5-Flash | baseline | golden | 0.208 / 0.177 | 0.86 | 0.57 |
| Qwen3.5-Flash | baseline | embedding | 0.073 / 0.083 | 0.91 | 0.35 |
| Qwen3.5-Flash | declarative | golden | 0.177 / 0.208 | 0.89 | 0.63 |
| Qwen3.5-Flash | declarative | embedding | 0.146 / 0.115 | 0.86 | 0.40 |

Declarative - baseline, paired, per replicate:

| Model | Retrieval | Run | N | dPass^1 [95% CI] | w/l | McNemar p |
|---|---|---|---|---|---|---|
| Gemini-3.1-Flash-Lite | golden | 1 | 96 | +0.000 [-0.094, +0.094] | 11/11 | 1.000 |
| Gemini-3.1-Flash-Lite | golden | 2 | 96 | +0.000 [-0.073, +0.073] | 6/6 | 1.000 |
| Gemini-3.1-Flash-Lite | golden | 3 | 96 | -0.010 [-0.104, +0.083] | 11/12 | 1.000 |
| Gemini-3.1-Flash-Lite | embedding | 1 | 96 | +0.052 [-0.010, +0.125] | 8/3 | 0.227 |
| Gemini-3.1-Flash-Lite | embedding | 2 | 96 | +0.021 [-0.031, +0.073] | 4/2 | 0.688 |
| Gemini-3.1-Flash-Lite | embedding | 3 | 96 | -0.052 [-0.125, +0.010] | 3/8 | 0.227 |
| Qwen3.5-Flash | golden | 1 | 96 | -0.031 [-0.094, +0.031] | 4/7 | 0.549 |
| Qwen3.5-Flash | golden | 2 | 96 | +0.031 [-0.052, +0.115] | 9/6 | 0.607 |
| Qwen3.5-Flash | embedding | 1 | 96 | +0.073 [+0.010, +0.146] | 9/2 | 0.065 |
| Qwen3.5-Flash | embedding | 2 | 96 | +0.031 [-0.010, +0.083] | 4/1 | 0.375 |

Retrieval x declarative interaction (headline), pooled over five models, task-clustered bootstrap:

| Version | N | Interaction | 95% CI |
|---|---|---|---|
| published runs only | 471 | +0.059 | [+0.002, +0.120] |
| Gemini and Qwen averaged over replicates | 471 | +0.040 | [-0.011, +0.094] |
| Gemini-3.1-Flash-Lite, run 1 | 96 | +0.052 | [-0.062, +0.167] |
| Gemini-3.1-Flash-Lite, replicate mean | 96 | +0.010 | [-0.059, +0.080] |
| Qwen3.5-Flash, run 1 | 96 | +0.104 | [+0.021, +0.188] |
| Qwen3.5-Flash, replicate mean | 96 | +0.052 | [-0.005, +0.109] |

## R1.2  Prompt-length and information controls (Gemini, thinking off; all runs same configuration)

| Retrieval | Comparison | N | diff [95% CI] | w/l | McNemar p |
|---|---|---|---|---|---|
| golden | placebo - baseline (rep 2) | 96 | -0.042 [-0.104, +0.010] | 2/6 | 0.289 |
| golden | declarative (rep 2) - placebo | 96 | +0.021 [-0.021, +0.062] | 3/1 | 0.625 |
| golden | imperative+skills - imperative | 87 | +0.011 [-0.034, +0.057] | 3/2 | 1.000 |
| golden | declarative (rep 2) - imperative+skills | 90 | +0.056 [-0.011, +0.122] | 7/2 | 0.180 |
| embedding | placebo - baseline (rep 2) | 96 | +0.021 [-0.021, +0.062] | 3/1 | 0.625 |
| embedding | declarative (rep 2) - placebo | 96 | +0.010 [-0.031, +0.052] | 3/2 | 1.000 |
| embedding | imperative+skills - imperative | 95 | +0.021 [+0.000, +0.053] | 2/0 | 0.500 |
| embedding | declarative (rep 2) - imperative+skills | 95 | +0.000 [-0.053, +0.053] | 3/3 | 1.000 |

| Retrieval | Agent | Pass^1 | Write acc. | Unauth. write |
|---|---|---|---|---|
| golden | baseline | 0.188 | 34.4% | 3.1% |
| golden | placebo | 0.146 | 25.6% | 3.1% |
| golden | declarative | 0.167 | 30.1% | 15.6% |
| golden | imperative | 0.108 | 29.8% | 17.0% |
| golden | imperative + skills | 0.111 | 30.1% | 37.8% |
| embedding | baseline | 0.021 | 18.5% | 1.0% |
| embedding | placebo | 0.042 | 16.9% | 0.0% |
| embedding | declarative | 0.052 | 28.2% | 2.1% |
| embedding | imperative | 0.031 | 14.5% | 6.2% |
| embedding | imperative + skills | 0.053 | 22.2% | 13.8% |

## R1.7  ImperativeAgentV2 component ablations (golden retrieval)

Gemini rows are thinking-off and use thinking-off references; Haiku rows use the published runs.

| Model | Arm | Pass^1 | vs imperative: N, diff [CI], w/l, p | vs baseline: N, diff [CI], w/l, p | Write acc. | Unauth. |
|---|---|---|---|---|---|---|
| Gemini-3.1-Flash-Lite | imperative (reference) | 0.108 | - | 93 | -0.086 [-0.151, -0.022] | 1/9 | 0.021 | 29.8% | 17.0% |
| Gemini-3.1-Flash-Lite | baseline (reference) | 0.188 | 93 | +0.086 [+0.022, +0.151] | 9/1 | 0.021 | - | 34.4% | 3.1% |
| Gemini-3.1-Flash-Lite | no_tool_restriction | 0.180 | 86 | +0.070 [-0.012, +0.151] | 9/3 | 0.146 | 89 | -0.011 [-0.079, +0.056] | 4/5 | 1.000 | 44.8% | 6.7% |
| Gemini-3.1-Flash-Lite | no_text_forcing | 0.177 | 93 | +0.075 [+0.022, +0.140] | 8/1 | 0.039 | 96 | -0.010 [-0.062, +0.042] | 3/4 | 1.000 | 39.4% | 18.7% |
| Gemini-3.1-Flash-Lite | no_verification_phase | 0.120 | 90 | +0.022 [-0.033, +0.078] | 4/2 | 0.688 | 91 | -0.066 [-0.132, +0.000] | 2/8 | 0.109 | 25.8% | 37.8% |
| Gemini-3.1-Flash-Lite | no_planning_phase | 0.137 | 92 | +0.033 [-0.033, +0.098] | 6/3 | 0.508 | 95 | -0.042 [-0.116, +0.032] | 4/8 | 0.388 | 38.6% | 18.6% |
| Haiku-4.5 | imperative (reference) | 0.052 | - | 96 | -0.198 [-0.281, -0.125] | 0/19 | 0.000 | 16.7% | 11.7% |
| Haiku-4.5 | baseline (reference) | 0.250 | 96 | +0.198 [+0.125, +0.281] | 19/0 | 0.000 | - | 51.5% | 41.7% |
| Haiku-4.5 | no_tool_restriction | 0.208 | 96 | +0.156 [+0.073, +0.240] | 17/2 | 0.001 | 96 | -0.042 [-0.135, +0.052] | 9/13 | 0.523 | 51.1% | 15.6% |
| Haiku-4.5 | no_verification_phase | 0.083 | 96 | +0.031 [+0.000, +0.073] | 3/0 | 0.250 | 96 | -0.167 [-0.260, -0.083] | 3/19 | 0.001 | 32.4% | 54.3% |
