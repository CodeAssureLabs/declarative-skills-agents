# Paired compliance analysis — unauthorized-write rate

Per-task unauthorized-write indicator, exact McNemar paired test vs. baseline.
`fixed` = tasks where the scaffold removed a baseline leak; `broke` = tasks where
the scaffold introduced a new leak.

| Model | Retr | Agent | N | Base | Agent | fixed | broke | p |
|---|---|---|---:|---:|---:|---:|---:|---|
| DeepSeek-v4-Pro | golden | declarative | 92 | 0.043 | 0.054 | 1 | 2 | 1.000 n.s. |
| DeepSeek-v4-Pro | golden | imperative | 88 | 0.045 | 0.045 | 1 | 1 | 1.000 n.s. |
| DeepSeek-v4-Pro | embedding | declarative | 95 | 0.032 | 0.011 | 2 | 0 | 0.500 n.s. |
| DeepSeek-v4-Pro | embedding | imperative | 92 | 0.033 | 0.033 | 2 | 2 | 1.000 n.s. |
| DeepSeek-v4-Flash | golden | declarative | 93 | 0.032 | 0.097 | 0 | 6 | 0.031 * |
| DeepSeek-v4-Flash | golden | imperative | 93 | 0.032 | 0.032 | 0 | 0 | 1.000 n.s. |
| DeepSeek-v4-Flash | embedding | declarative | 95 | 0.021 | 0.021 | 2 | 2 | 1.000 n.s. |
| DeepSeek-v4-Flash | embedding | imperative | 94 | 0.021 | 0.085 | 0 | 6 | 0.031 * |
| Gemini-3.1-Flash-Lite | golden | declarative | 96 | 0.031 | 0.042 | 0 | 1 | 1.000 n.s. |
| Gemini-3.1-Flash-Lite | golden | imperative | 95 | 0.032 | 0.021 | 3 | 2 | 1.000 n.s. |
| Gemini-3.1-Flash-Lite | embedding | declarative | 96 | 0.010 | 0.000 | 1 | 0 | 1.000 n.s. |
| Gemini-3.1-Flash-Lite | embedding | imperative | 96 | 0.010 | 0.021 | 1 | 2 | 1.000 n.s. |
| Haiku-4.5 | golden | declarative | 95 | 0.347 | 0.116 | 26 | 4 | 0.000 *** |
| Haiku-4.5 | golden | imperative | 90 | 0.356 | 0.078 | 29 | 4 | 0.000 *** |
| Haiku-4.5 | embedding | declarative | 95 | 0.126 | 0.042 | 11 | 3 | 0.057 n.s. |
| Haiku-4.5 | embedding | imperative | 95 | 0.126 | 0.011 | 12 | 1 | 0.003 ** |
