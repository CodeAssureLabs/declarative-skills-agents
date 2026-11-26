#!/usr/bin/env python3
"""Write the run configs for the IEEE Access revision (lean plan, 22 runs).

Every run uses the common user simulator (deepseek-v4-pro, temperature 0), seed 300, one trial,
max_tokens 4096 -- the settings of the original runs. Gemini is reached through OpenRouter's
Google AI Studio endpoint (Flex tier, no fallback to other providers) instead of Google's API
directly; the replicate runs measure whether that changes anything.

  configs/rev-gemini.yaml  16 runs: 2 replicates x {baseline, declarative} x {golden, embedding},
                           length placebo and imperative+skills x {golden, embedding},
                           4 ImperativeAgent ablations (golden)
  configs/rev-qwen.yaml     4 runs: 1 replicate x {baseline, declarative} x {golden, embedding}
  configs/rev-haiku.yaml    2 runs: 2 ImperativeAgent ablations (golden)
  configs/smoke-rev-*.yaml  the same conditions on 3 tasks, saved under smoke_*
"""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
GOLD, EMB = "golden_retrieval", "deepseek_embeddings"  # deepseek_embeddings = local all-MiniLM-L6-v2
SMOKE_TASKS = ["task_001", "task_010", "task_089"]

COMMON = dict(domain="banking_knowledge", user_llm="deepseek/deepseek-v4-pro",
              num_trials=1, max_concurrency=2, seed=300)
MODELS = {
    "gemini": dict(agent_llm="openrouter/google/gemini-3.1-flash-lite",
                   agent_llm_args=dict(max_tokens=4096, extra_body=dict(
                       provider=dict(order=["google-ai-studio/flex"], allow_fallbacks=False),
                       usage=dict(include=True)))),
    "qwen": dict(agent_llm="openrouter/qwen/qwen3.5-flash-02-23", agent_llm_args=dict(max_tokens=4096)),
    "haiku": dict(agent_llm="anthropic/claude-haiku-4-5-20251001", agent_llm_args=dict(max_tokens=4096)),
}


def reps(prefix, n_reps):
    out = {}
    for r in range(2, 2 + n_reps):
        for ag, agent in (("baseline", "baseline_agent"), ("declarative", "declarative_agent_v2")):
            for ret, rc in (("golden", GOLD), ("embedding", EMB)):
                out[f"{prefix}_rep{r}_{ag}_{ret}"] = dict(agent=agent, retrieval_config=rc)
    return out


def ablations(prefix, arms):
    return {f"{prefix}_abl_{a}_golden": dict(agent=f"imperative_v2_{a}", retrieval_config=GOLD) for a in arms}


PLANS = {
    "gemini": {**reps("revgem", 2),
               **{f"revgem_{n}_{ret}": dict(agent=a, retrieval_config=rc)
                  for n, a in (("placebo", "baseline_length_placebo"), ("impskills", "imperative_v2_with_skills"))
                  for ret, rc in (("golden", GOLD), ("embedding", EMB))},
               **ablations("revgem", ["no_tool_restriction", "no_text_forcing",
                                      "no_verification_phase", "no_planning_phase"])},
    "qwen": reps("revqwen", 1),
    "haiku": ablations("revhaiku", ["no_tool_restriction", "no_verification_phase"]),
}


def gemini_thinking(effort):
    m = {k: (dict(v) if isinstance(v, dict) else v) for k, v in MODELS["gemini"].items()}
    args = dict(m["agent_llm_args"]); eb = dict(args["extra_body"])
    eb["reasoning"] = dict(effort=effort)  # OpenRouter leaves Gemini thinking OFF unless asked
    args["extra_body"] = eb; m["agent_llm_args"] = args
    return m


THINK_EFFORT = "high"  # set from the calibration smoke test (see README of the revision)


def extra_configs():
    """Gemini fix (2026-11-26): the first 16 OpenRouter runs had thinking off; the published
    direct-API runs had it on. Replicates are re-run with thinking on; the thinking-off controls
    and ablations get a thinking-off ImperativeAgentV2 reference run."""
    imp_ref = {f"revgem_imperative_{ret}": dict(agent="imperative_agent_v2", retrieval_config=rc)
               for ret, rc in (("golden", GOLD), ("embedding", EMB))}
    out = {"rev-gemini-imperative-ref": ({**COMMON, **MODELS["gemini"]}, imp_ref),
           "rev-gemini-think": ({**COMMON, **gemini_thinking(THINK_EFFORT)}, reps("revgemT", 2))}
    for eff in ("medium", "high"):
        out[f"smoke-gemini-think-{eff}"] = (
            {**COMMON, **gemini_thinking(eff), "task_ids": SMOKE_TASKS + ["task_020", "task_045"]},
            {f"smoke_gemT_{eff}_baseline_golden": dict(agent="baseline_agent", retrieval_config=GOLD)})
    for name, (cfg, conds) in out.items():
        (ROOT / f"configs/{name}.yaml").write_text(yaml.safe_dump({**cfg, "conditions": conds}, sort_keys=False))
        print(f"{name}.yaml: {len(conds)} runs")


def main():
    extra_configs()
    total = 0
    for model, conds in PLANS.items():
        cfg = {**COMMON, **MODELS[model], "conditions": conds}
        (ROOT / f"configs/rev-{model}.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
        smoke = {**cfg, "task_ids": SMOKE_TASKS,
                 "conditions": {f"smoke_{k}": v for k, v in conds.items()}}
        (ROOT / f"configs/smoke-rev-{model}.yaml").write_text(yaml.safe_dump(smoke, sort_keys=False))
        total += len(conds)
        print(f"rev-{model}.yaml: {len(conds)} runs")
    print("total", total)


if __name__ == "__main__":
    main()
