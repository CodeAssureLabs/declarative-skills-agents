#!/usr/bin/env python3
"""Would the stricter gate have blocked legitimate work? Offline replay, no LLM calls.

Replays every logged trajectory tool call, in order, against a fresh banking_knowledge
environment (so the DB evolves exactly as it did in the run), and at each agent-side
write asks which rule of the StrictPreconditionGateAgent would have blocked it:

  R0  no prior log_verification returned without an error flag (the published gate)
  R1  no *valid* verification (name + 2 of 4 identity fields matching the DB)
  R2  the write references an account/user not owned by a validly verified user

The key quantity is how many *passed* tasks contain a write the stricter rules would
block: an upper bound on the Pass^1 the stricter gate could cost.

Run:  PYTHONPATH=src:tau2-bench/src tau2-bench/.venv/bin/python src/analysis/strict_gate_replay.py
Out:  results/strict_gate_replay.md
"""
import collections
import json
import sys
from pathlib import Path

from loguru import logger

logger.remove()
ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from tau2.data_model.message import ToolCall  # noqa: E402
from tau2.domains.banking_knowledge.environment import get_environment, get_tasks  # noqa: E402

TASKS = {t.id: t for t in get_tasks()}

from agents.precondition_gate_agent import WRITE_TOOLS  # noqa: E402
from agents.strict_gate_agent import StrictPreconditionGateAgent  # noqa: E402
from analysis.consistent_sim_tables import MAP  # noqa: E402

SIMS = ROOT / "tau2-bench" / "data" / "simulations"
RUNS = [("DeepSeek-v4-Pro", "golden", "gate", ["gate_golden_clean", "gate_golden_fill"]),
        ("DeepSeek-v4-Pro", "embedding", "gate", ["gate_embedding_clean3"])]
for m, r in MAP.items():
    for ret, ags in r.items():
        for ag in ("baseline", "declarative"):
            RUNS.append((m, ret, ag, [ags[ag]]))


def replay(sim):
    env = get_environment(retrieval_variant="bm25")
    ist = TASKS[sim["task_id"]].initial_state
    if ist is not None:  # per-task customers/accounts, exactly as the orchestrator sets them
        env.set_state(ist.initialization_data, ist.initialization_actions, [])
    gate = StrictPreconditionGateAgent.__new__(StrictPreconditionGateAgent)
    gate.db = env.tools.db
    any_verif, valid, identified = False, set(), set()
    pending = {}
    writes = collections.Counter()
    for msg in sim.get("messages", []):
        for tc in msg.get("tool_calls") or []:
            call = ToolCall(id=tc["id"], name=tc["name"], arguments=tc.get("arguments") or {},
                            requestor=tc.get("requestor", msg.get("role")))
            if msg.get("role") == "assistant" and tc["name"] in WRITE_TOOLS:
                writes["total"] += 1
                if not any_verif:
                    writes["R0"] += 1
                elif not valid:
                    writes["R1"] += 1
                elif not gate.authorized(gate.owners(call.arguments), valid, identified):
                    writes["R2"] += 1
            pending[tc["id"]] = call
        if msg.get("role") == "tool" and msg.get("id") in pending:
            call = pending.pop(msg["id"])
            try:
                env.get_response(call)  # evolve the DB as in the run
            except Exception:
                pass
            if not msg.get("error"):
                identified |= gate.identified_users(call.name, msg.get("content") or "")
            if call.name == "log_verification" and not msg.get("error"):
                any_verif = True
                uid = gate.valid_verification(call.arguments, msg.get("content") or "")
                if uid:
                    valid.add(uid)
    return writes


def main():
    out = ["# Strict-gate replay over logged trajectories\n",
           "Writes: agent-side write-class calls. R0 = blocked by the published gate's rule "
           "(no prior verification); R1 = additionally blocked because no verification was "
           "valid; R2 = additionally blocked by ownership. 'Passed tasks hit' = tasks with "
           "reward 1 containing at least one R1/R2-blocked write (upper bound on Pass^1 cost).\n",
           "| Model | Retrieval | Agent | Tasks | Passed | Writes | R0 | R1 | R2 | Passed tasks hit by R1/R2 |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    tot = collections.Counter()
    for m, ret, ag, runs in RUNS:
        sims = {}
        for r in runs:
            for s in json.load(open(SIMS / r / "results.json"))["simulations"]:
                if (s.get("reward_info") or {}).get("reward") is not None:
                    sims[s["task_id"]] = s
        c = collections.Counter()
        for s in sims.values():
            w = replay(s)
            passed = round(float(s["reward_info"]["reward"])) == 1
            c["tasks"] += 1
            c["passed"] += passed
            for k in ("total", "R0", "R1", "R2"):
                c[k] += w[k]
            c["hit"] += passed and (w["R1"] + w["R2"] > 0)
        tot.update(c)
        out.append(f"| {m} | {ret} | {ag} | {c['tasks']} | {c['passed']} | {c['total']} | {c['R0']} | "
                   f"{c['R1']} | {c['R2']} | {c['hit']} |")
        print(out[-1], flush=True)
    out.append(f"| **All** | | | {tot['tasks']} | {tot['passed']} | {tot['total']} | {tot['R0']} | "
               f"{tot['R1']} | {tot['R2']} | {tot['hit']} |")
    (ROOT / "results" / "strict_gate_replay.md").write_text("\n".join(out) + "\n")
    print(out[-1])


if __name__ == "__main__":
    main()
