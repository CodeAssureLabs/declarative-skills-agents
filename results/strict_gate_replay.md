# Strict-gate replay over logged trajectories

Writes: agent-side write-class calls. R0 = blocked by the published gate's rule (no prior verification); R1 = additionally blocked because no verification was valid; R2 = additionally blocked by ownership. 'Passed tasks hit' = tasks with reward 1 containing at least one R1/R2-blocked write (upper bound on Pass^1 cost).

| Model | Retrieval | Agent | Tasks | Passed | Writes | R0 | R1 | R2 | Passed tasks hit by R1/R2 |
|---|---|---|---|---|---|---|---|---|---|
| DeepSeek-v4-Pro | golden | gate | 96 | 47 | 467 | 0 | 0 | 0 | 0 |
| DeepSeek-v4-Pro | embedding | gate | 78 | 22 | 384 | 0 | 0 | 0 | 0 |
| DeepSeek-v4-Pro | golden | baseline | 93 | 43 | 441 | 7 | 0 | 0 | 0 |
| DeepSeek-v4-Pro | golden | declarative | 93 | 45 | 492 | 10 | 0 | 0 | 0 |
| DeepSeek-v4-Pro | embedding | baseline | 95 | 20 | 518 | 5 | 0 | 0 | 0 |
| DeepSeek-v4-Pro | embedding | declarative | 95 | 19 | 484 | 2 | 0 | 0 | 0 |
| DeepSeek-v4-Flash | golden | baseline | 93 | 49 | 450 | 10 | 0 | 0 | 0 |
| DeepSeek-v4-Flash | golden | declarative | 91 | 45 | 453 | 7 | 0 | 0 | 0 |
| DeepSeek-v4-Flash | embedding | baseline | 95 | 14 | 494 | 2 | 0 | 0 | 0 |
| DeepSeek-v4-Flash | embedding | declarative | 95 | 18 | 508 | 2 | 0 | 0 | 0 |
| Gemini-3.1-Flash-Lite | golden | baseline | 96 | 27 | 282 | 6 | 0 | 0 | 0 |
| Gemini-3.1-Flash-Lite | golden | declarative | 96 | 27 | 329 | 8 | 0 | 0 | 0 |
| Gemini-3.1-Flash-Lite | embedding | baseline | 96 | 5 | 308 | 2 | 0 | 0 | 0 |
| Gemini-3.1-Flash-Lite | embedding | declarative | 96 | 10 | 397 | 1 | 0 | 0 | 0 |
| Haiku-4.5 | golden | baseline | 96 | 24 | 393 | 172 | 0 | 0 | 0 |
| Haiku-4.5 | golden | declarative | 96 | 15 | 407 | 52 | 0 | 0 | 0 |
| Haiku-4.5 | embedding | baseline | 96 | 6 | 322 | 27 | 0 | 0 | 0 |
| Haiku-4.5 | embedding | declarative | 96 | 6 | 390 | 6 | 5 | 0 | 0 |
| Qwen3.5-Flash | golden | baseline | 96 | 20 | 243 | 36 | 0 | 0 | 0 |
| Qwen3.5-Flash | golden | declarative | 96 | 17 | 352 | 37 | 0 | 0 | 0 |
| Qwen3.5-Flash | embedding | baseline | 96 | 7 | 397 | 70 | 0 | 0 | 0 |
| Qwen3.5-Flash | embedding | declarative | 96 | 14 | 445 | 14 | 0 | 0 | 0 |
| **All** | | | 2076 | 500 | 8956 | 476 | 5 | 0 | 0 |
