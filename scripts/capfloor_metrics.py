#!/usr/bin/env python3
"""Recompute the capability-floor profile for each model.

Run from the project root:  tau2-bench/.venv/bin/python scripts/capfloor_metrics.py

Two metric families, deliberately computed from different sources:

* From results.json  -- Pass^1, writes/task, verify rate, over the runs that
  produced an evaluable trajectory.
* From the run .log  -- the FIRST-PASS infrastructure failure rate. This cannot
  come from results.json: `--auto-resume` strips infrastructure_error entries
  and retries them, so the file progressively forgets which tasks failed. The
  log is append-only and keeps the record. `Infra` is the share of the 97 tasks
  that failed to yield an evaluable trajectory on a clean pass, matching the
  draft's definition, and is NOT deflated by later retries.

Write tools are identified via tau2's own ToolType.WRITE marker, not a name
heuristic.
"""
import json, os, re, sys, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tau2-bench", "src"))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.chdir(os.path.join(ROOT, "tau2-bench"))

from tau2.metrics.break_down_metrics import get_write_tools  # noqa: E402

DOMAIN = "banking_knowledge"
SIM = os.path.join(ROOT, "tau2-bench", "data", "simulations")
LOGS = os.path.join(ROOT, "logs")

# run tag -> (label, log file, earliest valid timestamp)
# The cutoff excludes periods where the environment, not the model, was broken
# (the 2026-08-28 DeepSeek "Insufficient Balance" outage wiped whole passes).
# Viable reference models. Recomputed here with the SAME method as the local
# models rather than quoted from the old draft: this method reproduces the
# draft's Pass^1 and Verify exactly, but its writes/task runs ~0.22 lower
# (the draft's exact write definition could not be reproduced -- possibly it
# also counted a user-side write tool). Recomputing every row with one
# definition keeps the table internally consistent.
VIABLE = [
    ("baseline_golden",           "DeepSeek-v4-Pro"),
    ("baseline_golden_flash",     "DeepSeek-v4-Flash"),
    ("baseline_golden_flashlite", "Gemini-3.1-FL"),
    ("baseline_golden_haiku",     "Haiku-4.5"),
]

MODELS = [
    ("screenfull_lfm25_ctx32k",    "LFM-2.5",     "screenfull_lfm25_ctx32k.log",    "2026-08-27 13:37"),
    ("screenfull_granite41_ctx32k","Granite-4.1", "screenfull_granite41_ctx32k.log","2026-08-28 18:54"),
    ("screenfull_gemma412_ctx32k", "Gemma-4",     "screenfull_gemma412_ctx32k.log", "2026-08-29 00:00"),
]

ENV_FAILURES = ("DeepseekException", "AuthenticationError", "OpenAI", "APIConnectionError")

def classify(msg):
    if "AssistantMessage must have either content or tool_calls" in msg:
        return "empty completion"
    if "Unknown tool" in msg:
        return "hallucinated tool"
    if any(k in msg for k in ENV_FAILURES):
        return "environment"
    return "other"

def log_failures(logfile, since):
    """Distinct tasks that exhausted their retries, plus a cause breakdown."""
    if not logfile:
        return set(), collections.Counter(), set()
    path = os.path.join(LOGS, logfile)
    if not os.path.isfile(path):
        return set(), collections.Counter(), collections.Counter()
    tasks, causes, model_tasks = set(), collections.Counter(), set()
    pat = re.compile(r"Task (task_\d+) failed after \d+ attempts: (.*)")
    with open(path, errors="ignore") as fh:
        for line in fh:
            if line[:16] < since:
                continue
            m = pat.search(line)
            if not m:
                continue
            task, msg = m.group(1), m.group(2)
            cause = classify(msg)
            tasks.add(task)
            causes[cause] += 1
            if cause not in ("environment",):
                model_tasks.add(task)
    return tasks, causes, model_tasks

def profile(tag, label, logfile, since, write_tools):
    p = os.path.join(SIM, tag, "results.json")
    row = {"model": label, "N": 0, "pass1": float("nan"),
           "writes": float("nan"), "verify": float("nan")}
    ntasks = 97
    if os.path.exists(p):
        d = json.load(open(p))
        sims = d.get("simulations", [])
        ntasks = len(d.get("tasks", [])) or 97
        ev = [s for s in sims if s.get("termination_reason") != "infrastructure_error"]
        rw = [(s.get("reward_info") or {}).get("reward") for s in ev]
        rw = [r for r in rw if r is not None]
        nwrite = nverify = 0
        for s in ev:
            saw_verify = False
            for m in (s.get("messages") or []):
                for tc in (m.get("tool_calls") or []):
                    name = tc.get("name") or ""
                    if name in write_tools:
                        nwrite += 1
                    if name == "log_verification":
                        saw_verify = True
            nverify += saw_verify
        row.update(N=len(rw),
                   pass1=(sum(rw) / len(rw)) if rw else float("nan"),
                   writes=(nwrite / len(ev)) if ev else float("nan"),
                   verify=(nverify / len(ev)) if ev else float("nan"))
    failed, causes, model_failed = log_failures(logfile, since)
    row["infra"] = len(failed) / ntasks if ntasks else float("nan")
    row["infra_model"] = len(model_failed) / ntasks if ntasks else float("nan")
    row["causes"] = causes
    row["ntasks"] = ntasks
    return row

def main():
    agent_write, _ = get_write_tools(DOMAIN)
    print(f"write tools ({len(agent_write)}): {sorted(agent_write)}\n")
    rows = [profile(t, l, lg, s, agent_write) for t, l, lg, s in MODELS]
    vrows = [profile(t, l, "", "9999", agent_write) for t, l in VIABLE]
    hdr = f"{'Model':<14}{'N':>4}{'Pass^1':>9}{'W/task':>9}{'Verify':>9}{'Infra':>8}{'Infra(model)':>14}"
    print(hdr); print("-" * len(hdr))
    for r in rows:
        f = lambda v, p=3: ("%.*f" % (p, v)) if v == v else "--"
        print(f"{r['model']:<14}{r['N']:>4}{f(r['pass1']):>9}{f(r['writes'],2):>9}"
              f"{f(r['verify']*100 if r['verify']==r['verify'] else float('nan'),0):>8}%"
              f"{f(r['infra']*100,0):>7}%{f(r['infra_model']*100,0):>13}%")
    print()
    print("  -- viable models (same method, for reference) --")
    for r in vrows:
        f = lambda v, p=3: ("%.*f" % (p, v)) if v == v else "--"
        print(f"{r['model']:<14}{r['N']:>4}{f(r['pass1']):>9}{f(r['writes'],2):>9}"
              f"{f(r['verify']*100 if r['verify']==r['verify'] else float('nan'),0):>8}%"
              f"{'--':>8}{'--':>14}")
    print("\nFailure causes (occurrences, clean period only):")
    for r in rows:
        if r["causes"]:
            print(f"  {r['model']:<14}", dict(r["causes"]))
    print("\nInfra       = share of the task set with no evaluable trajectory (first pass)")
    print("Infra(model)= same, excluding environment faults (API balance/auth/network)")

if __name__ == "__main__":
    main()
