# Offline verification of the revision agents

## 1. Equivalence with ImperativeAgentV2

194 logged trajectories (two runs), 2685 agent turns: identical controller decisions (phase, offered tools, tool_choice, system prompt) on **2685/2685** turns.

## 2. What each ablation changes (same replayed histories)

| Arm | Turns | Phase differs | Offered tools differ | tool_choice differs | Phases visited |
|---|---|---|---|---|---|
| ImperativeNoToolRestriction | 2685 | 0 | 1124 | 0 | COMPLETE, CONFIRMATION, EXECUTION, GREETING, PLANNING, TRIAGE, VERIFICATION |
| ImperativeNoTextForcing | 2685 | 0 | 367 | 1191 | COMPLETE, CONFIRMATION, EXECUTION, GREETING, PLANNING, TRIAGE, VERIFICATION |
| ImperativeNoVerificationPhase | 2685 | 91 | 88 | 37 | COMPLETE, CONFIRMATION, EXECUTION, GREETING, PLANNING, TRIAGE |
| ImperativeNoPlanningPhase | 2685 | 27 | 24 | 16 | COMPLETE, CONFIRMATION, EXECUTION, GREETING, TRIAGE, VERIFICATION |

v2 visits: COMPLETE, CONFIRMATION, EXECUTION, GREETING, PLANNING, TRIAGE, VERIFICATION

## 3. System-prompt size (cl100k tokens, bm25 policy)

| Agent | Tokens | Added vs baseline |
|---|---|---|
| baseline | 1250 | +0 |
| baseline + placebo | 5117 | +3867 |
| declarative | 5160 | +3910 |
| imperative v2 (standing prompt) | 1250 | +0 |
| imperative + skills (standing prompt) | 5160 | +3910 |
