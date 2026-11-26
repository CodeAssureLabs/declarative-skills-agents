#!/usr/bin/env python3
"""Offline checks of the revision agents (no LLM calls).

1. Equivalence: _ConfigurableImperativeV2 (the base of every ablation) must make exactly the
   same controller decisions as the evaluated ImperativeAgentV2 -- phase, offered tools,
   tool_choice and full system prompt at every turn -- when replayed over logged trajectories.
2. Ablation effect: on the same replayed histories, how often each ablation's controller
   decision differs from v2's, so each arm is shown to change the component it targets.
3. Prompt content: system-prompt sizes of baseline, placebo, declarative and imperative+skills.

Run:  PYTHONPATH=src:tau2-bench/src tau2-bench/.venv/bin/python src/analysis/verify_ablation_agents.py
"""
import collections
import sys
from pathlib import Path

from loguru import logger

logger.remove()
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

import tiktoken  # noqa: E402
from tau2.data_model.message import AssistantMessage, MultiToolMessage, ToolMessage  # noqa: E402
from tau2.data_model.simulation import Results  # noqa: E402
from tau2.domains.banking_knowledge.environment import get_environment  # noqa: E402

import agents.imperative_ablations as abl  # noqa: E402
import agents.imperative_agent_v2 as v2mod  # noqa: E402
from agents.baseline_agent import BaselineAgent  # noqa: E402
from agents.declarative_agent import DeclarativeAgent  # noqa: E402
from agents.imperative_agent_v2 import ImperativeAgentV2  # noqa: E402

RUNS = [ROOT / f"tau2-bench/data/simulations/{r}/results.json"
        for r in ("imperative_v2_golden_flashlite", "imperative_v2_golden")]  # Gemini-FL, DS-Pro


def replay(cls, sim, env):
    """Feed a logged trajectory through `cls`; return the controller decision at each turn."""
    logged = [m for m in sim.messages if isinstance(m, AssistantMessage)]
    it = iter(logged)
    decisions = []

    def fake_generate(model, messages, tools=None, tool_choice=None, **kw):
        decisions.append((None, tuple(sorted(t.name for t in tools)) if tools else None,
                          tool_choice, messages[0].content))
        return next(it).model_copy()

    v2mod.generate = abl.generate = fake_generate
    agent = cls(tools=env.get_tools(), domain_policy=env.get_policy(), llm="replay")
    state = agent.get_init_state()
    since = []
    for m in sim.messages:
        if not isinstance(m, AssistantMessage):
            since.append(m)
            continue
        # What the agent received before this turn: the user's last message, or the results
        # of its own previous tool calls (user-side tool exchanges are not routed to the agent).
        if since and since[-1].role == "user" and not isinstance(since[-1], ToolMessage):
            inp = since[-1]
        else:
            tms = [x for x in since if isinstance(x, ToolMessage) and x.requestor == "assistant"]
            if not tms:
                since = []
                continue
            inp = tms[0] if len(tms) == 1 else MultiToolMessage(role="tool", tool_messages=tms)
        since = []
        try:
            _, state = agent.generate_next_message(inp, state)
        except StopIteration:
            break
        decisions[-1] = (state.phase,) + decisions[-1][1:]
        state.messages[-1] = m  # keep the history identical to the log
    return decisions


def main():
    env = get_environment(retrieval_variant="bm25")
    sims = [s for r in RUNS for s in Results.load(r).simulations]
    out = ["# Offline verification of the revision agents\n"]

    ref = {s.id: replay(ImperativeAgentV2, s, env) for s in sims}
    conf = {s.id: replay(abl._ConfigurableImperativeV2, s, env) for s in sims}
    turns = sum(len(v) for v in ref.values())
    same = sum(a == b for s in sims for a, b in zip(ref[s.id], conf[s.id]))
    out.append(f"## 1. Equivalence with ImperativeAgentV2\n\n{len(sims)} logged trajectories (two runs), {turns} "
               f"agent turns: identical controller decisions (phase, offered tools, tool_choice, "
               f"system prompt) on **{same}/{turns}** turns.\n")

    out.append("## 2. What each ablation changes (same replayed histories)\n")
    out.append("| Arm | Turns | Phase differs | Offered tools differ | tool_choice differs | Phases visited |")
    out.append("|---|---|---|---|---|---|")
    for name in ["ImperativeNoToolRestriction", "ImperativeNoTextForcing",
                 "ImperativeNoVerificationPhase", "ImperativeNoPlanningPhase"]:
        res = {s.id: replay(getattr(abl, name), s, env) for s in sims}
        c = collections.Counter()
        phases = collections.Counter()
        for s in sims:
            for a, b in zip(ref[s.id], res[s.id]):
                c["n"] += 1
                c["phase"] += a[0] != b[0]
                c["tools"] += a[1] != b[1]
                c["choice"] += a[2] != b[2]
                phases[b[0]] += 1
        out.append(f"| {name} | {c['n']} | {c['phase']} | {c['tools']} | {c['choice']} | "
                   f"{', '.join(sorted(phases))} |")
    ref_phases = sorted({d[0] for v in ref.values() for d in v})
    out.append(f"\nv2 visits: {', '.join(ref_phases)}\n")

    enc = tiktoken.get_encoding("cl100k_base")
    pol, tools = env.get_policy(), env.get_tools()
    sizes = {
        "baseline": BaselineAgent(tools=tools, domain_policy=pol, llm="x").system_prompt,
        "baseline + placebo": abl.BaselineLengthPlacebo(tools=tools, domain_policy=pol, llm="x").system_prompt,
        "declarative": DeclarativeAgent(tools=tools, domain_policy=pol, llm="x", skills_pattern="*-v2.md").system_prompt,
        "imperative v2 (standing prompt)": ImperativeAgentV2(tools=tools, domain_policy=pol, llm="x").base_system_prompt,
        "imperative + skills (standing prompt)": abl.ImperativeWithSkills(tools=tools, domain_policy=pol, llm="x").base_system_prompt,
    }
    base = len(enc.encode(sizes["baseline"]))
    out.append("## 3. System-prompt size (cl100k tokens, bm25 policy)\n")
    out.append("| Agent | Tokens | Added vs baseline |")
    out.append("|---|---|---|")
    for k, v in sizes.items():
        n = len(enc.encode(v))
        out.append(f"| {k} | {n} | {n - base:+d} |")

    text = "\n".join(out) + "\n"
    (ROOT / "results/verify_ablation_agents.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
