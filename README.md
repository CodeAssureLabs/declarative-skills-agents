# Declarative Skills for AI Agents in Knowledge-Grounded Tool-Use Workflows

Code, configurations and analysis for the paper of the same name (IEEE Access, under review).
The complete simulation records (every trajectory behind every table) are archived separately on
Zenodo: **DOI: 10.5281/zenodo.24547042** (see *Simulation records* below).

The study compares three policies for a tool-using LLM agent on the τ-Knowledge
`banking_knowledge` domain of [τ²-bench](https://github.com/sierra-research/tau2-bench):

| Agent | Code | What it adds to the baseline |
|---|---|---|
| Baseline | `src/agents/baseline_agent.py` | nothing (τ²-bench default agent + prompt caching) |
| DeclarativeAgent | `src/agents/declarative_agent.py`, `src/skills/*-v2.md` | three Markdown skill files in the system prompt |
| ImperativeAgent (v2, evaluated) | `src/agents/imperative_agent_v2.py` | phase machine, phase-specific instructions and tool lists, text-only phases |
| PreconditionGateAgent | `src/agents/precondition_gate_agent.py` | blocks any write before a successful `log_verification` |
| StrictPreconditionGateAgent | `src/agents/strict_gate_agent.py` | the gate plus valid-verification and ownership checks against the DB |
| Ablations and prompt controls | `src/agents/imperative_ablations.py` | one-component-removed ImperativeAgent arms; length placebo; ImperativeAgent with skills |

`imperative_agent_v3.py` (task queue, topological ordering, retry/escalation) is a later design
that was **not** used for any reported result.

## Setup

Requires Python 3.12, [uv](https://docs.astral.sh/uv/), and on macOS `brew install portaudio`
(τ²-bench imports `pyaudio` at start-up).

```bash
make setup     # clones tau2-bench at v1.0.0 (17e07b1), applies patches/, runs uv sync
```

`patches/tau2-bench-17e07b1.patch` makes three changes to τ²-bench: it passes DeepSeek's
`reasoning_content` back to the API on later turns (required by DeepSeek's thinking models), keeps
`raw_data` on messages handed to the user simulator, and adds `sentence-transformers` for the local
embedding retriever. `patches/tau2-bench-new-files/` adds one prompt template. No evaluation code is
changed.

Create `tau2-bench/.env` with the keys for the providers you use: `DEEPSEEK_API_KEY` (the user
simulator in every reported condition), `GEMINI_API_KEY`, `OPENROUTER_API_KEY` (Qwen3.5-Flash),
`ANTHROPIC_API_KEY` (Haiku-4.5).

## Running a condition

```bash
tau2-bench/.venv/bin/python scripts/run_experiment.py --config configs/<config>.yaml --wave-size 1
```

Runs are idempotent with `--auto-resume`. Results land in `tau2-bench/data/simulations/<save_to>/`.
Settings that matter for reproduction: user simulator `deepseek/deepseek-v4-pro` at temperature 0;
agent at the provider's default temperature (configs pass only `max_tokens`, which replaces
τ²-bench's default agent arguments); seed 300; one trial per task; `max_tokens` 4096, except the
DeepSeek-v4-Flash golden block, which uses 16384 (`configs/fill-dsflash-v2.yaml` explains why).

## Reproducing the tables from the simulation records

Download the Zenodo archive and extract it into `tau2-bench/data/simulations/`, then:

```bash
export PYTHONPATH=src
python src/analysis/consistent_sim_tables.py   # main results tables (authoritative run map: MAP)
python src/analysis/emit_tables.py             # LaTeX bodies of the write-accuracy and compliance tables
python src/analysis/revision_stats.py          # interaction estimate, exclusions, gate paired tests, replicates
python src/analysis/revision_runs.py           # replicates, prompt controls, ablations (revision runs)
python src/analysis/retrieval_quality.py       # retrieval recall from logged KB_search calls + replay
python src/analysis/failure_taxonomy.py        # failure classification
python scripts/capfloor_metrics.py             # capability-floor table
PYTHONPATH=src:tau2-bench/src tau2-bench/.venv/bin/python src/analysis/gate_adversarial.py    # deterministic gate tests
PYTHONPATH=src:tau2-bench/src tau2-bench/.venv/bin/python src/analysis/strict_gate_replay.py  # strict gate on logged runs
```

`revision_stats.py` needs `statsmodels`; the gate scripts need the τ²-bench environment. Outputs are
already in `results/`. `MAP` in `src/analysis/consistent_sim_tables.py` is the single source of truth
for which run backs which cell; the older maps in `paired_pass1.py` and `write_accuracy.py`
(`main()`) point at pre-revision runs and are kept only for the user-simulator comparison.

## Which runs back which result

| Result | Run directories |
|---|---|
| Main tables (5 models × 2 retrievals × 3 agents) | the 30 runs in `MAP` (`consistent_sim_tables.py`) |
| Tool-level gate | `gate_golden_clean` + `gate_golden_fill` (golden), `gate_embedding_clean3` (embedding) |
| User-simulator comparison | `qwenflash_*` (gpt-4o-mini simulator), `*_golden_haiku` (Haiku self-play) |
| Capability floor | `screenfull_{lfm25,granite41,gemma412}_ctx32k` |
| Run-to-run replication | `flashds_*` vs `flashds2_*`, `baseline_golden` vs `dspro2_baseline_golden`, `qwen2_*` vs `qwen3_*` |
| Replicates (Section VII-A) | `revgemT_rep{2,3}_*` (Gemini, reasoning effort high via OpenRouter), `revqwen_rep2_*` |
| Prompt controls (Section VII-B) | `revgem_placebo_*`, `revgem_impskills_*`, with references `revgem_rep2_*`, `revgem_imperative_*` (Gemini, reasoning off) |
| ImperativeAgent ablations (Section VIII-A) | `revhaiku_abl_*` (vs. `haikuds_*_golden`), `revgem_abl_*` (vs. `revgem_imperative_golden`, `revgem_rep2_baseline_golden`) |

Runs named `screenfull_*` without `_ctx32k` were made under Ollama's default 4096-token context,
which truncated every prompt; they are kept for transparency and are not reported.

## Citation

See `CITATION.cff` (added on acceptance). Code is MIT-licensed (`LICENSE`); the simulation records on Zenodo are CC BY 4.0.
