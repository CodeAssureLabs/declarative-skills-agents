# Reanalysis for the IEEE Access resubmission

## R3.1  Retrieval x scaffold interaction on Pass^1

Per task: I = (S_emb - B_emb) - (S_gold - B_gold). Tasks shared by all four
conditions per model. Pooled CI resamples tasks (all models' contrasts for a task move together).

### declarative, shared tasks

| Model | N | Golden dPass | Embedding dPass | Interaction | 95% CI |
|---|---|---|---|---|---|
| DeepSeek-v4-Pro | 92 | +0.022 | -0.011 | -0.033 | [-0.163, +0.087] |
| DeepSeek-v4-Flash | 91 | -0.033 | +0.044 | +0.077 | [-0.066, +0.220] |
| Gemini-3.1-Flash-Lite | 96 | +0.000 | +0.052 | +0.052 | [-0.062, +0.167] |
| Haiku-4.5 | 96 | -0.094 | +0.000 | +0.094 | [+0.000, +0.188] |
| Qwen3.5-Flash | 96 | -0.031 | +0.073 | +0.104 | [+0.021, +0.198] |
| **Pooled** | 471 | | | **+0.059** | **[+0.002, +0.119]** (boot P(<=0)=0.023) |

### declarative, excluded=failure

| Model | N | Golden dPass | Embedding dPass | Interaction | 95% CI |
|---|---|---|---|---|---|
| DeepSeek-v4-Pro | 97 | +0.021 | -0.010 | -0.031 | [-0.144, +0.093] |
| DeepSeek-v4-Flash | 97 | -0.041 | +0.041 | +0.082 | [-0.052, +0.216] |
| Gemini-3.1-Flash-Lite | 97 | +0.000 | +0.052 | +0.052 | [-0.062, +0.165] |
| Haiku-4.5 | 97 | -0.093 | +0.000 | +0.093 | [+0.000, +0.186] |
| Qwen3.5-Flash | 97 | -0.031 | +0.072 | +0.103 | [+0.021, +0.196] |
| **Pooled** | 485 | | | **+0.060** | **[+0.004, +0.120]** (boot P(<=0)=0.018) |

### imperative, shared tasks

| Model | N | Golden dPass | Embedding dPass | Interaction | 95% CI |
|---|---|---|---|---|---|
| DeepSeek-v4-Pro | 87 | -0.276 | -0.149 | +0.126 | [-0.011, +0.264] |
| DeepSeek-v4-Flash | 79 | -0.190 | -0.013 | +0.177 | [+0.013, +0.342] |
| Gemini-3.1-Flash-Lite | 95 | -0.137 | +0.011 | +0.147 | [+0.032, +0.263] |
| Haiku-4.5 | 94 | -0.202 | -0.021 | +0.181 | [+0.096, +0.277] |
| Qwen3.5-Flash | 96 | -0.021 | +0.021 | +0.042 | [-0.052, +0.135] |
| **Pooled** | 451 | | | **+0.133** | **[+0.073, +0.199]** (boot P(<=0)=0.000) |

### imperative, excluded=failure

| Model | N | Golden dPass | Embedding dPass | Interaction | 95% CI |
|---|---|---|---|---|---|
| DeepSeek-v4-Pro | 97 | -0.258 | -0.134 | +0.124 | [+0.000, +0.247] |
| DeepSeek-v4-Flash | 97 | -0.186 | -0.010 | +0.175 | [+0.041, +0.320] |
| Gemini-3.1-Flash-Lite | 97 | -0.134 | +0.010 | +0.144 | [+0.031, +0.258] |
| Haiku-4.5 | 97 | -0.196 | -0.021 | +0.175 | [+0.093, +0.268] |
| Qwen3.5-Flash | 97 | -0.021 | +0.021 | +0.041 | [-0.052, +0.134] |
| **Pooled** | 485 | | | **+0.132** | **[+0.072, +0.194]** (boot P(<=0)=0.000) |

### GEE robustness (logit, exchangeable correlation within task, model fixed effects)

- declarative: emb x treat log-odds = +0.447 (SE 0.217), OR = 1.56 [1.02, 2.39], p = 0.0394
- imperative: emb x treat log-odds = +0.554 (SE 0.275), OR = 1.74 [1.01, 2.99], p = 0.0441

## R3.3  Exclusions and failures-as-zero sensitivity

| Model | Retrieval | Agent | Run | Excluded | Reasons |
|---|---|---|---|---|---|
| DeepSeek-v4-Pro | golden | baseline | `baseline_golden` | 4 | {'infrastructure_error': 4} |
| DeepSeek-v4-Pro | golden | declarative | `declarative_v2_golden` | 4 | {'infrastructure_error': 4} |
| DeepSeek-v4-Pro | golden | imperative | `imperative_v2_golden` | 7 | {'infrastructure_error': 7} |
| DeepSeek-v4-Pro | embedding | baseline | `baseline_embedding` | 2 | {'infrastructure_error': 2} |
| DeepSeek-v4-Pro | embedding | declarative | `declarative_v2_embedding` | 2 | {'infrastructure_error': 2} |
| DeepSeek-v4-Pro | embedding | imperative | `imperative_v2_embedding` | 4 | {'infrastructure_error': 4} |
| DeepSeek-v4-Flash | golden | baseline | `flashds2_baseline_golden` | 4 | {'infrastructure_error': 4} |
| DeepSeek-v4-Flash | golden | declarative | `flashds2_declarative_golden` | 6 | {'infrastructure_error': 6} |
| DeepSeek-v4-Flash | golden | imperative | `flashds2_imperative_golden` | 17 | {'infrastructure_error': 17} |
| DeepSeek-v4-Flash | embedding | baseline | `baseline_embedding_flash` | 2 | {'infrastructure_error': 2} |
| DeepSeek-v4-Flash | embedding | declarative | `declarative_v2_embedding_flash` | 2 | {'infrastructure_error': 2} |
| DeepSeek-v4-Flash | embedding | imperative | `imperative_v2_embedding_flash` | 2 | {'infrastructure_error': 2} |
| Gemini-3.1-Flash-Lite | golden | baseline | `baseline_golden_flashlite` | 1 | {'infrastructure_error': 1} |
| Gemini-3.1-Flash-Lite | golden | declarative | `declarative_v2_golden_flashlite` | 1 | {'infrastructure_error': 1} |
| Gemini-3.1-Flash-Lite | golden | imperative | `imperative_v2_golden_flashlite` | 2 | {'infrastructure_error': 2} |
| Gemini-3.1-Flash-Lite | embedding | baseline | `baseline_embedding_flashlite` | 1 | {'infrastructure_error': 1} |
| Gemini-3.1-Flash-Lite | embedding | declarative | `declarative_v2_embedding_flashlite` | 1 | {'infrastructure_error': 1} |
| Gemini-3.1-Flash-Lite | embedding | imperative | `imperative_v2_embedding_flashlite` | 1 | {'infrastructure_error': 1} |
| Haiku-4.5 | golden | baseline | `haikuds_baseline_golden` | 1 | {'infrastructure_error': 1} |
| Haiku-4.5 | golden | declarative | `haikuds_declarative_golden` | 1 | {'infrastructure_error': 1} |
| Haiku-4.5 | golden | imperative | `haikuds_imperative_golden` | 3 | {'infrastructure_error': 3} |
| Haiku-4.5 | embedding | baseline | `haikuds_baseline_embedding` | 1 | {'infrastructure_error': 1} |
| Haiku-4.5 | embedding | declarative | `haikuds_declarative_embedding` | 1 | {'infrastructure_error': 1} |
| Haiku-4.5 | embedding | imperative | `haikuds_imperative_embedding` | 1 | {'infrastructure_error': 1} |
| Qwen3.5-Flash | golden | baseline | `qwen3_baseline_golden` | 1 | {'infrastructure_error': 1} |
| Qwen3.5-Flash | golden | declarative | `qwen3_declarative_golden` | 1 | {'infrastructure_error': 1} |
| Qwen3.5-Flash | golden | imperative | `qwen3_imperative_golden` | 1 | {'infrastructure_error': 1} |
| Qwen3.5-Flash | embedding | baseline | `qwen3_baseline_embedding` | 1 | {'infrastructure_error': 1} |
| Qwen3.5-Flash | embedding | declarative | `qwen3_declarative_embedding` | 1 | {'infrastructure_error': 1} |
| Qwen3.5-Flash | embedding | imperative | `qwen3_imperative_embedding` | 1 | {'infrastructure_error': 1} |

Paired dPass^1 vs baseline: shared tasks (as published) vs excluded scored as failure.

| Model | Retrieval | Agent | N | dPass [95% CI] | McNemar p | N (f=0) | dPass f=0 [95% CI] | p (f=0) |
|---|---|---|---|---|---|---|---|---|
| DeepSeek-v4-Pro | golden | declarative | 92 | +0.022 [-0.065, +0.109] | 0.804 | 97 | +0.021 [-0.062, +0.103] | 0.804 |
| DeepSeek-v4-Pro | golden | imperative | 88 | -0.273 [-0.386, -0.159] | 0.000 | 97 | -0.258 [-0.361, -0.155] | 0.000 |
| DeepSeek-v4-Pro | embedding | declarative | 95 | -0.011 [-0.095, +0.074] | 1.000 | 97 | -0.010 [-0.093, +0.072] | 1.000 |
| DeepSeek-v4-Pro | embedding | imperative | 92 | -0.141 [-0.228, -0.054] | 0.004 | 97 | -0.134 [-0.216, -0.052] | 0.004 |
| DeepSeek-v4-Flash | golden | declarative | 91 | -0.033 [-0.132, +0.066] | 0.664 | 97 | -0.041 [-0.134, +0.052] | 0.523 |
| DeepSeek-v4-Flash | golden | imperative | 80 | -0.188 [-0.300, -0.075] | 0.003 | 97 | -0.186 [-0.278, -0.093] | 0.001 |
| DeepSeek-v4-Flash | embedding | declarative | 95 | +0.042 [-0.042, +0.126] | 0.454 | 97 | +0.041 [-0.041, +0.124] | 0.454 |
| DeepSeek-v4-Flash | embedding | imperative | 94 | -0.011 [-0.096, +0.074] | 1.000 | 97 | -0.010 [-0.093, +0.072] | 1.000 |
| Gemini-3.1-Flash-Lite | golden | declarative | 96 | +0.000 [-0.094, +0.094] | 1.000 | 97 | +0.000 [-0.093, +0.093] | 1.000 |
| Gemini-3.1-Flash-Lite | golden | imperative | 95 | -0.137 [-0.242, -0.032] | 0.019 | 97 | -0.134 [-0.237, -0.031] | 0.019 |
| Gemini-3.1-Flash-Lite | embedding | declarative | 96 | +0.052 [-0.010, +0.125] | 0.227 | 97 | +0.052 [-0.010, +0.113] | 0.227 |
| Gemini-3.1-Flash-Lite | embedding | imperative | 96 | +0.010 [-0.042, +0.062] | 1.000 | 97 | +0.010 [-0.041, +0.062] | 1.000 |
| Haiku-4.5 | golden | declarative | 96 | -0.094 [-0.167, -0.021] | 0.035 | 97 | -0.093 [-0.175, -0.021] | 0.035 |
| Haiku-4.5 | golden | imperative | 94 | -0.202 [-0.287, -0.128] | 0.000 | 97 | -0.196 [-0.278, -0.124] | 0.000 |
| Haiku-4.5 | embedding | declarative | 96 | +0.000 [-0.042, +0.042] | 1.000 | 97 | +0.000 [-0.041, +0.041] | 1.000 |
| Haiku-4.5 | embedding | imperative | 96 | -0.021 [-0.083, +0.042] | 0.754 | 97 | -0.021 [-0.082, +0.041] | 0.754 |
| Qwen3.5-Flash | golden | declarative | 96 | -0.031 [-0.094, +0.031] | 0.549 | 97 | -0.031 [-0.103, +0.031] | 0.549 |
| Qwen3.5-Flash | golden | imperative | 96 | -0.021 [-0.104, +0.062] | 0.804 | 97 | -0.021 [-0.103, +0.062] | 0.804 |
| Qwen3.5-Flash | embedding | declarative | 96 | +0.073 [+0.010, +0.146] | 0.065 | 97 | +0.072 [+0.010, +0.144] | 0.065 |
| Qwen3.5-Flash | embedding | imperative | 96 | +0.021 [-0.031, +0.083] | 0.727 | 97 | +0.021 [-0.031, +0.082] | 0.727 |

## R3.4  Tool-level gate (DeepSeek-v4-Pro)

| Retrieval | Comparison | Metric | N shared | Rates (ref -> gate) | Diff [95% CI] | w/l | McNemar p |
|---|---|---|---|---|---|---|---|
| golden | gate vs baseline | Pass^1 | 93 | 0.462 -> 0.495 | +0.032 [-0.065, +0.129] | 13/10 | 0.678 |
| golden | gate vs baseline | Unauth. write | 93 | 0.043 -> 0.000 | -0.043 [-0.086, -0.011] | 0/4 | 0.125 |
| golden | gate vs imperative | Pass^1 | 89 | 0.202 -> 0.506 | +0.303 [+0.180, +0.427] | 32/5 | 0.000 |
| golden | gate vs imperative | Unauth. write | 89 | 0.045 -> 0.000 | -0.045 [-0.090, -0.011] | 0/4 | 0.125 |
| embedding | gate vs baseline | Pass^1 | 77 | 0.234 -> 0.286 | +0.052 [-0.065, +0.169] | 12/8 | 0.503 |
| embedding | gate vs baseline | Unauth. write | 77 | 0.039 -> 0.000 | -0.039 [-0.091, +0.000] | 0/3 | 0.250 |
| embedding | gate vs imperative | Pass^1 | 78 | 0.077 -> 0.282 | +0.205 [+0.115, +0.295] | 16/0 | 0.000 |
| embedding | gate vs imperative | Unauth. write | 78 | 0.026 -> 0.000 | -0.026 [-0.064, +0.000] | 0/2 | 0.500 |

Note: for Unauth. write, w = tasks where the gate has a leak and ref does not (lower is better).

## R1.3  Replication from duplicate runs already on disk (common simulator)

| Condition | Run A | Run B | N shared | Pass A | Pass B | Per-task agreement | Cohen kappa | discordant |
|---|---|---|---|---|---|---|---|---|
| DS-Flash golden baseline | `flashds_baseline_golden` | `flashds2_baseline_golden` | 82 | 0.549 | 0.573 | 0.85 | 0.70 | 12 |
| DS-Flash golden declarative | `flashds_declarative_golden` | `flashds2_declarative_golden` | 73 | 0.616 | 0.548 | 0.85 | 0.69 | 11 |
| DS-Flash golden imperative | `imperative_v2_golden_flash` | `flashds2_imperative_golden` | 79 | 0.392 | 0.392 | 0.75 | 0.47 | 20 |
| DS-Flash golden imperative | `imperative_v2_golden_flash` | `flashds_imperative_golden` | 44 | 0.500 | 0.523 | 0.70 | 0.41 | 13 |
| DS-Flash golden imperative | `flashds2_imperative_golden` | `flashds_imperative_golden` | 44 | 0.432 | 0.500 | 0.66 | 0.32 | 15 |
| DS-Pro golden baseline | `baseline_golden` | `dspro2_baseline_golden` | 69 | 0.551 | 0.580 | 0.83 | 0.65 | 12 |
| Gemini-FL golden declarative | `declarative_v2_golden_flashlite` | `declarative_v2_golden_flashlite_backup_20260518_1516` | 96 | 0.281 | 0.281 | 0.79 | 0.48 | 20 |
| Qwen golden baseline | `qwen3_baseline_golden` | `qwen2_baseline_golden` | 60 | 0.283 | 0.233 | 0.82 | 0.52 | 11 |
| Qwen golden declarative | `qwen3_declarative_golden` | `qwen2_declarative_golden` | 56 | 0.250 | 0.214 | 0.86 | 0.60 | 8 |

Replicated scaffold effect: dPass^1(declarative - baseline) per replicate pair, golden.

- DS-Flash rep1: N=71 dPass=+0.070 [-0.014, +0.155] w/l=8/3 p=0.227
- DS-Flash rep2: N=91 dPass=-0.033 [-0.132, +0.066] w/l=9/12 p=0.664
- Qwen rep1: N=56 dPass=-0.036 [-0.143, +0.054] w/l=3/5 p=0.727
- Qwen rep2: N=96 dPass=-0.031 [-0.104, +0.031] w/l=4/7 p=0.549

