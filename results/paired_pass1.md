# Paired Pass^1 statistics (reconstructed from logs)

Wilson 95% CIs on each Pass^1; paired McNemar exact test and paired bootstrap
95% CI of the difference vs. the baseline agent, within each (model, retrieval) cell.


## DeepSeek-v4-Pro


**golden retrieval**

| agent | N | excl | Pass^1 | 95% CI | cost/task | turns | Δ vs base | McNemar (b/c) | p | boot 95% CI |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| baseline | 93 | 4 | 0.462 | [0.365, 0.563] | $0.0091 | 15.7 | — | — | — | — |
| declarative | 93 | 4 | 0.484 | [0.385, 0.584] | $0.0118 | 16.7 | +0.022 | 9/7 | 0.804 n.s. | [-0.065, +0.109] |
| imperative | 90 | 7 | 0.200 | [0.130, 0.294] | $0.0155 | 16.4 | -0.273 | 4/28 | 0.000 *** | [-0.386, -0.159] |

**embedding retrieval**

| agent | N | excl | Pass^1 | 95% CI | cost/task | turns | Δ vs base | McNemar (b/c) | p | boot 95% CI |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| baseline | 95 | 2 | 0.211 | [0.141, 0.303] | $0.0215 | 21.6 | — | — | — | — |
| declarative | 95 | 2 | 0.200 | [0.132, 0.291] | $0.0232 | 22.3 | -0.011 | 8/9 | 1.000 n.s. | [-0.095, +0.074] |
| imperative | 93 | 4 | 0.075 | [0.037, 0.147] | $0.0721 | 23.7 | -0.141 | 3/16 | 0.004 ** | [-0.228, -0.054] |

## DeepSeek-v4-Flash


**golden retrieval**

| agent | N | excl | Pass^1 | 95% CI | cost/task | turns | Δ vs base | McNemar (b/c) | p | boot 95% CI |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| baseline | 95 | 2 | 0.379 | [0.288, 0.479] | $0.0032 | 17.7 | — | — | — | — |
| declarative | 93 | 4 | 0.387 | [0.294, 0.489] | $0.0036 | 19.7 | +0.000 | 9/9 | 1.000 n.s. | [-0.086, +0.086] |
| imperative | 93 | 4 | 0.344 | [0.255, 0.445] | $0.0053 | 19.0 | -0.043 | 8/12 | 0.503 n.s. | [-0.140, +0.054] |

**embedding retrieval**

| agent | N | excl | Pass^1 | 95% CI | cost/task | turns | Δ vs base | McNemar (b/c) | p | boot 95% CI |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| baseline | 95 | 2 | 0.147 | [0.090, 0.232] | $0.0061 | 25.4 | — | — | — | — |
| declarative | 95 | 2 | 0.189 | [0.123, 0.280] | $0.0064 | 25.7 | +0.042 | 10/6 | 0.454 n.s. | [-0.042, +0.126] |
| imperative | 95 | 2 | 0.137 | [0.082, 0.220] | $0.0221 | 30.6 | -0.011 | 8/9 | 1.000 n.s. | [-0.096, +0.074] |

## Gemini-3.1-Flash-Lite


**golden retrieval**

| agent | N | excl | Pass^1 | 95% CI | cost/task | turns | Δ vs base | McNemar (b/c) | p | boot 95% CI |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| baseline | 96 | 1 | 0.281 | [0.201, 0.378] | $0.0000 | 15.7 | — | — | — | — |
| declarative | 96 | 1 | 0.281 | [0.201, 0.378] | $0.0000 | 15.9 | +0.000 | 11/11 | 1.000 n.s. | [-0.094, +0.094] |
| imperative | 95 | 2 | 0.147 | [0.090, 0.232] | $0.0000 | 14.7 | -0.137 | 7/20 | 0.019 * | [-0.242, -0.032] |

**embedding retrieval**

| agent | N | excl | Pass^1 | 95% CI | cost/task | turns | Δ vs base | McNemar (b/c) | p | boot 95% CI |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| baseline | 96 | 1 | 0.052 | [0.022, 0.116] | $0.0000 | 18.4 | — | — | — | — |
| declarative | 96 | 1 | 0.104 | [0.058, 0.181] | $0.0000 | 18.7 | +0.052 | 8/3 | 0.227 n.s. | [-0.010, +0.125] |
| imperative | 96 | 1 | 0.062 | [0.029, 0.130] | $0.0000 | 18.8 | +0.010 | 4/3 | 1.000 n.s. | [-0.042, +0.062] |

## Haiku-4.5


**golden retrieval**

| agent | N | excl | Pass^1 | 95% CI | cost/task | turns | Δ vs base | McNemar (b/c) | p | boot 95% CI |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| baseline | 95 | 2 | 0.126 | [0.074, 0.208] | $0.0644 | 16.8 | — | — | — | — |
| declarative | 95 | 2 | 0.179 | [0.115, 0.268] | $0.0755 | 15.7 | +0.053 | 11/6 | 0.332 n.s. | [-0.032, +0.137] |
| imperative | 90 | 7 | 0.056 | [0.024, 0.124] | $0.0895 | 12.7 | -0.078 | 1/8 | 0.039 * | [-0.144, -0.022] |

**embedding retrieval**

| agent | N | excl | Pass^1 | 95% CI | cost/task | turns | Δ vs base | McNemar (b/c) | p | boot 95% CI |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| baseline | 95 | 2 | 0.084 | [0.043, 0.157] | $0.1612 | 17.9 | — | — | — | — |
| declarative | 95 | 2 | 0.032 | [0.011, 0.089] | $0.1717 | 19.8 | -0.053 | 1/6 | 0.125 n.s. | [-0.105, +0.000] |
| imperative | 95 | 2 | 0.021 | [0.006, 0.074] | $0.3905 | 17.7 | -0.063 | 0/6 | 0.031 * | [-0.116, -0.021] |

## Qwen3.5-Flash


**golden retrieval**

| agent | N | excl | Pass^1 | 95% CI | cost/task | turns | Δ vs base | McNemar (b/c) | p | boot 95% CI |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| baseline | 97 | 0 | 0.082 | [0.042, 0.154] | $0.0200 | 16.1 | — | — | — | — |
| declarative | 97 | 0 | 0.103 | [0.057, 0.179] | $0.0305 | 18.5 | +0.021 | 5/3 | 0.727 n.s. | [-0.031, +0.072] |

**embedding retrieval**

| agent | N | excl | Pass^1 | 95% CI | cost/task | turns | Δ vs base | McNemar (b/c) | p | boot 95% CI |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
| baseline | 97 | 0 | 0.041 | [0.016, 0.101] | $0.0484 | 21.7 | — | — | — | — |
| declarative | 97 | 0 | 0.010 | [0.002, 0.056] | $0.0656 | 24.8 | -0.031 | 1/4 | 0.375 n.s. | [-0.082, +0.010] |
