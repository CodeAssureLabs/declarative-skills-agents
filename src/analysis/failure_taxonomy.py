#!/usr/bin/env python3
"""Failure taxonomy over existing trajectories (reviewer R1#6, supports R1#7).

For every evaluable task with reward 0 in the 30 common-simulator conditions
(MAP in consistent_sim_tables.py), assign deterministic failure labels by
comparing the trajectory with the task's gold actions, using tau2's own
action-matching rule (name equality + argument equality on compare_args, or on
the tool call's keys when compare_args is None):

  loop_or_cap        termination_reason is max_steps / too_many_errors
  verification_fail  gold log_verification never matched
  retrieval_miss     embedding only: no required document ever returned by KB_search
  missing_write      a gold write whose tool (effective name) was never called
  wrong_args         a gold write whose tool was called, but never with matching args
  extra_write        a successful write to a tool the task never requires
  duplicate_write    a required write tool executed successfully more often than the gold
                     asks for (including repeated log_verification)
  residual           none of the above (DB mismatch with all writes matched)

Reward in banking_knowledge is DB-only, so every failure is a DB mismatch;
there is no communication-only failure mode.  A task may carry several labels;
the primary label is the first in the order above.

Also reported, over ALL evaluable tasks:
  write recall     = matched gold writes / gold writes  (this is the quantity
                     the paper calls "write-argument accuracy"; see write_accuracy.py)
  write precision  = successful agent write calls matching a gold action / all
                     successful agent write calls
  all-writes rate  = tasks with every gold write matched
and, for the ImperativeAgent, signatures obtained by deterministically
replaying its phase machine (_determine_phase in imperative_agent_v2.py) over
the logged trajectory.

Run:  PYTHONPATH=src python3 src/analysis/failure_taxonomy.py
Out:  results/failure_taxonomy.md, results/failure_taxonomy.csv
"""
from __future__ import annotations

import ast
import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SIMS = ROOT / "tau2-bench" / "data" / "simulations"
TASKS = ROOT / "tau2-bench" / "data" / "tau2" / "domains" / "banking_knowledge" / "tasks.json"
OUT_MD = ROOT / "results" / "failure_taxonomy.md"
OUT_CSV = ROOT / "results" / "failure_taxonomy.csv"


def _load_map():
    """Read MAP from consistent_sim_tables.py without importing its scipy deps."""
    src = (ROOT / "src" / "analysis" / "consistent_sim_tables.py").read_text()
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "MAP":
            return ast.literal_eval(n.value)
    raise RuntimeError("MAP not found")


def _load_phase_machine():
    src = (ROOT / "src" / "agents" / "imperative_agent_v2.py").read_text()
    vals = {}
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in (
            "IDENTIFICATION_TOOLS", "MAX_PLANNING_RETRIES", "PHASES_V2"
        ):
            vals[n.targets[0].id] = ast.literal_eval(n.value)
    return vals["IDENTIFICATION_TOOLS"], vals["MAX_PLANNING_RETRIES"], vals["PHASES_V2"]


MAP = _load_map()
ID_TOOLS, MAX_PLANNING_RETRIES, PHASES = _load_phase_machine()
AGENTS = ["baseline", "declarative", "imperative"]
ORDER = ["loop_or_cap", "never_reached_action", "verification_fail", "missing_write",
         "wrong_args", "format_mismatch", "extra_write", "duplicate_write", "residual"]
TAGS = ["retrieval_miss", "unauthorized_write", "unneeded_transfer", "over_retry"]
READ_PREFIX = ("get_", "list_", "search_", "check_", "view_", "lookup_", "find_", "KB_search")
NON_WRITE = {"unlock_discoverable_agent_tool", "give_discoverable_user_tool",
             "transfer_to_human_agents", "list_discoverable_agent_tools", "get_current_time",
             "KB_search"}
DOC_RE = re.compile(r"ID:\s*(doc_[A-Za-z0-9_]+)")


# ---------------------------------------------------------------------------
# tau2 matching semantics
# ---------------------------------------------------------------------------
def matches(gold, call):
    if gold["name"] != call["name"]:
        return False
    keys = gold.get("compare_args")
    if keys is None:
        keys = list(call["arguments"].keys())
    if len(keys) == 0:
        return True
    return ({k: v for k, v in call["arguments"].items() if k in keys}
            == {k: v for k, v in gold["arguments"].items() if k in keys})


def eff_name(call):
    a = call.get("arguments") or {}
    if call["name"] == "call_discoverable_agent_tool":
        return a.get("agent_tool_name") or call["name"]
    if call["name"] == "call_discoverable_user_tool":
        return a.get("discoverable_tool_name") or call["name"]
    return call["name"]


def is_write_call(call):
    if call["name"] in NON_WRITE:
        return False
    return not eff_name(call).startswith(READ_PREFIX)


# ---------------------------------------------------------------------------
# trajectory parsing
# ---------------------------------------------------------------------------
def tool_calls_with_status(messages):
    """Every tool call (both requestors) with its error flag and position."""
    results = {}
    for m in messages:
        if m.get("role") == "tool":
            results[m.get("id")] = m
    out = []
    for i, m in enumerate(messages):
        for tc in (m.get("tool_calls") or []):
            r = results.get(tc.get("id")) or {}
            out.append({
                "name": tc["name"], "arguments": tc.get("arguments") or {},
                "requestor": tc.get("requestor") or m.get("role"),
                "error": bool(r.get("error")) or str(r.get("content", "")).startswith("Error"),
                "content": str(r.get("content", "")), "pos": i,
            })
    return out


def retrieved_docs(calls):
    docs = set()
    for c in calls:
        if c["name"] == "KB_search" and not c["error"]:
            docs.update(DOC_RE.findall(c["content"]))
    return docs


def over_retry(calls, k=4):
    run, last = 0, None
    for c in calls:
        if c["requestor"] != "assistant":
            continue
        if c["error"] and c["name"] == last:
            run += 1
        elif c["error"]:
            run, last = 1, c["name"]
        else:
            run, last = 0, None
        if run >= k:
            return True
    return False


# ---------------------------------------------------------------------------
# ImperativeAgent phase replay (mirrors ImperativeAgentV2._determine_phase)
# ---------------------------------------------------------------------------
def replay_phases(messages):
    view = [m for m in messages
            if m.get("role") == "assistant"
            or (m.get("role") == "user" and (m.get("content") or "").strip()
                and not m.get("tool_calls"))
            or (m.get("role") == "tool" and m.get("requestor") == "assistant")]

    def last_tool_ok(st):
        tail = []
        for m in reversed(st):
            if m.get("role") == "tool":
                tail.append(m)
            else:
                break
        return bool(tail) and all(not (t.get("error") or str(t.get("content", "")).startswith("Error"))
                                  for t in tail)

    def last_asst_text(st):
        for m in reversed(st):
            if m.get("role") == "assistant":
                return bool((m.get("content") or "").strip()) and not m.get("tool_calls")
        return False

    def last_tool_name(st):
        for m in reversed(st):
            if m.get("role") == "assistant" and m.get("tool_calls"):
                return m["tool_calls"][0]["name"]
            if m.get("role") == "tool":
                continue
            break
        return None

    phase, retries, trace = "GREETING", 0, []
    for i, m in enumerate(view):
        if m.get("role") != "assistant" or i == 0:
            continue
        st, incoming = view[:i], view[i - 1]
        cur, lt = phase, last_tool_name(st)
        if cur == "GREETING":
            new = "TRIAGE" if last_asst_text(st) else "GREETING"
        elif cur == "TRIAGE":
            if lt in ID_TOOLS:
                new = "VERIFICATION" if last_tool_ok(st) else "TRIAGE"
            elif lt == "KB_search":
                new = "ADVISORY" if last_tool_ok(st) else "TRIAGE"
            elif last_asst_text(st):
                new = "CONFIRMATION"
            else:
                new = "TRIAGE"
        elif cur == "ADVISORY":
            new = "CONFIRMATION" if last_asst_text(st) else "ADVISORY"
        elif cur == "VERIFICATION":
            new = "PLANNING" if (lt == "log_verification" and last_tool_ok(st)) else "VERIFICATION"
        elif cur == "PLANNING":
            if last_asst_text(st):
                new = "EXECUTION"
            elif lt in {"KB_search", "unlock_discoverable_agent_tool", "get_current_time"} and last_tool_ok(st):
                new = "PLANNING"
            elif retries >= MAX_PLANNING_RETRIES:
                new = "EXECUTION"
            else:
                new = "PLANNING"
        elif cur == "EXECUTION":
            new = "CONFIRMATION" if last_asst_text(st) else "EXECUTION"
        elif cur in ("CONFIRMATION", "COMPLETE"):
            new = "TRIAGE" if incoming.get("role") == "user" else "COMPLETE"
        else:
            new = cur
        valve = cur == "PLANNING" and new == "EXECUTION" and not last_asst_text(st)
        if new != phase:
            phase, retries = new, 0
        else:
            retries += 1
        called = [tc["name"] for tc in (m.get("tool_calls") or [])]
        allowed = set(PHASES[phase]["allowed_tools"])
        trace.append({"phase": phase, "called": called, "valve": valve,
                      "consistent": all(c in allowed for c in called)})
    return trace


# ---------------------------------------------------------------------------
# per-sim classification
# ---------------------------------------------------------------------------
TASKDEF = {t["id"]: t for t in json.load(open(TASKS))}


def is_effective_write(name):
    """A state-changing tool, by effective name.  tau2 types tools by *base* name, so
    every call_discoverable_agent_tool is typed 'write' even when it wraps a read
    such as get_bank_account_transactions_9173; this undoes that."""
    return name not in NON_WRITE and name != "log_verification" and not name.startswith(READ_PREFIX)


def inner_args(call):
    a = call.get("arguments") or {}
    if call["name"] in ("call_discoverable_agent_tool", "call_discoverable_user_tool"):
        a = a.get("arguments", {})
    if isinstance(a, str):
        try:
            a = json.loads(a) if a.strip() else {}
        except json.JSONDecodeError:
            return a
    return a


def semantically_equal(gold, call):
    """Same effective tool and same argument values after JSON parsing, i.e. the
    mismatch (if any) is serialisation or invocation path, not content."""
    if eff_name(gold) != eff_name(call):
        return False
    g, c = inner_args(gold), inner_args(call)
    if not isinstance(g, dict) or not isinstance(c, dict):
        return g == c
    keys = gold.get("compare_args") or list(g)
    if gold["name"].startswith("call_discoverable"):
        keys = list(g)
    norm = lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v
    return all(norm(c.get(k)) == norm(g.get(k)) for k in keys) and set(c) <= set(g) | set(keys)


def gold_split(sim):
    task = TASKDEF[sim["task_id"]]
    gold = task["evaluation_criteria"]["actions"]
    ri = sim["reward_info"]
    match_by_id = {c["action"]["action_id"]: c["action_match"] for c in ri.get("action_checks") or []}
    eff = [g for g in gold if g["requestor"] in ("assistant", "user") and is_effective_write(eff_name(g))
           and g["action_id"] in match_by_id]
    ver = [g for g in gold if g["name"] == "log_verification" and g["action_id"] in match_by_id]
    return gold, eff, ver, match_by_id


def classify(sim, retrieval):
    task = TASKDEF[sim["task_id"]]
    gold, eff, ver, match_by_id = gold_split(sim)
    calls = tool_calls_with_status(sim["messages"])
    ok_calls = [c for c in calls if not c["error"]]
    ok_writes = [c for c in ok_calls if is_effective_write(eff_name(c))]

    labels, detail = set(), {}
    if sim.get("termination_reason") in ("max_steps", "too_many_errors"):
        labels.add("loop_or_cap")
    if eff and not ok_writes:
        labels.add("never_reached_action")
    if any(not match_by_id[g["action_id"]] for g in ver):
        labels.add("verification_fail")
    # unmatched required writes: missing instance vs wrong content vs format-only
    by_name = defaultdict(list)
    for g in eff:
        by_name[eff_name(g)].append(g)
    for en, gs in by_name.items():
        unmatched = [g for g in gs if not match_by_id[g["action_id"]]]
        if not unmatched:
            continue
        attempts = [c for c in calls if eff_name(c) == en]
        distinct = {json.dumps(inner_args(c), sort_keys=True, default=str) for c in attempts}
        n_missing = min(len(unmatched), max(0, len(gs) - len(distinct)))
        rest = unmatched[n_missing:] if n_missing else unmatched
        if n_missing:
            labels.add("missing_write")
        for g in rest:
            if any(semantically_equal(g, c) for c in attempts):
                labels.add("format_mismatch")
            else:
                labels.add("wrong_args")
        for g in unmatched:
            detail.setdefault("unmatched", []).append(f"{g['requestor'][0]}:{en}")
    gold_names = {eff_name(g) for g in eff}
    extra = [c for c in ok_writes if eff_name(c) not in gold_names]
    if extra:
        labels.add("extra_write")
        detail["extra"] = sorted({eff_name(c) for c in extra})
    gold_count = Counter(eff_name(g) for g in eff)
    done = Counter(eff_name(c) for c in ok_writes if eff_name(c) in gold_names)
    rep = sorted(n for n in gold_count if done[n] > gold_count[n])
    if rep:
        labels.add("duplicate_write")
        detail["repeat"] = rep
    if not labels & set(ORDER):
        labels.add("residual")
    primary = next(l for l in ORDER if l in labels)

    # contributing tags (outside the precedence order)
    recall = None
    if retrieval == "embedding":
        req = set(task.get("required_documents") or [])
        got = retrieved_docs(calls)
        recall = len(req & got) / len(req) if req else None
        if req and not (req & got):
            labels.add("retrieval_miss")
    for c in calls:
        if c["requestor"] != "assistant" or c["error"]:
            continue
        if c["name"] == "log_verification":
            break
        if is_effective_write(eff_name(c)):
            labels.add("unauthorized_write")
            break
    transfer = (any(c["name"] == "transfer_to_human_agents" and not c["error"] for c in calls)
                and not any(g["name"] == "transfer_to_human_agents" for g in gold))
    if transfer:
        labels.add("unneeded_transfer")
    if over_retry(calls):
        labels.add("over_retry")
    return {"labels": labels, "primary": primary, "detail": detail, "recall": recall,
            "transfer": transfer, "over_retry": "over_retry" in labels}


def write_stats(sim):
    """(tau2 'write' checks, matched; effective-write checks, matched; agent-side
    effective writes, those matching gold; all effective writes matched)."""
    ri = sim["reward_info"]
    checks = [c for c in ri.get("action_checks") or [] if c.get("tool_type") == "write"]
    tw, tm = len(checks), sum(1 for c in checks if c["action_match"])
    gold, eff, ver, mb = gold_split(sim)
    ew, em = len(eff), sum(1 for g in eff if mb[g["action_id"]])
    calls = [c for c in tool_calls_with_status(sim["messages"])
             if not c["error"] and c["requestor"] == "assistant" and is_effective_write(eff_name(c))]
    aw, am = len(calls), sum(1 for c in calls if any(matches(g, c) for g in gold))
    return tw, tm, ew, em, aw, am, ew == em


def load(tag):
    d = json.load(open(SIMS / tag / "results.json"))
    return {s["task_id"]: s for s in d["simulations"]
            if (s.get("reward_info") or {}).get("reward") is not None}


# ---------------------------------------------------------------------------
def main():
    rows, agg = [], defaultdict(Counter)
    wstats = defaultdict(lambda: [0] * 8)  # tw tm ew em aw am allmatched ntasks
    sims = {}
    for model, rets in MAP.items():
        for ret, ags in rets.items():
            for ag in AGENTS:
                sims[(model, ret, ag)] = load(ags[ag])

    for (model, ret, ag), S in sims.items():
        for tid, s in S.items():
            tw, tm, ew, em, aw, am, allm = write_stats(s)
            w = wstats[(model, ret, ag)]
            for i, v in enumerate((tw, tm, ew, em, aw, am, int(allm), 1)):
                w[i] += v
            if round(float(s["reward_info"]["reward"])) == 1:
                continue
            c = classify(s, ret)
            agg[(model, ret, ag)][c["primary"]] += 1
            agg[(model, ret, ag)]["_n_fail"] += 1
            for l in c["labels"]:
                agg[(model, ret, ag)]["any:" + l] += 1
            rows.append({
                "model": model, "retrieval": ret, "agent": ag, "task_id": tid,
                "termination": s.get("termination_reason"), "primary": c["primary"],
                "labels": "|".join(sorted(c["labels"])),
                "unmatched": ";".join(c["detail"].get("unmatched", [])),
                "extra": ";".join(c["detail"].get("extra", [])),
                "repeat": ";".join(c["detail"].get("repeat", [])),
                "doc_recall": "" if c["recall"] is None else f"{c['recall']:.2f}",
                "unneeded_transfer": int(c["transfer"]), "over_retry": int(c["over_retry"]),
                "gold_eff_writes": ew, "matched_eff_writes": em, "agent_writes": aw, "agent_writes_gold": am,
            })

    # declarative-vs-baseline: tasks where declarative matched more gold writes but still failed
    improved_but_failed = Counter()
    transition = Counter()
    for model, rets in MAP.items():
        for ret in rets:
            B, D = sims[(model, ret, "baseline")], sims[(model, ret, "declarative")]
            for tid in set(B) & set(D):
                pb = round(float(B[tid]["reward_info"]["reward"])) == 1
                pd = round(float(D[tid]["reward_info"]["reward"])) == 1
                bgm, dgm = write_stats(B[tid])[3], write_stats(D[tid])[3]
                if dgm > bgm:
                    transition["more_writes_matched"] += 1
                    if pd and not pb:
                        transition["more_writes_matched->now_pass"] += 1
                    elif not pd:
                        transition["more_writes_matched->still_fail"] += 1
                        c = classify(D[tid], ret)
                        improved_but_failed[c["primary"]] += 1
                        for l in c["labels"]:
                            improved_but_failed["any:" + l] += 1
                    else:
                        transition["more_writes_matched->both_pass"] += 1
                elif dgm < bgm:
                    transition["fewer_writes_matched"] += 1

    # imperative phase replay
    imp = Counter()
    for model, rets in MAP.items():
        for ret in rets:
            B, I = sims[(model, ret, "baseline")], sims[(model, ret, "imperative")]
            for tid, s in I.items():
                tr = replay_phases(s["messages"])
                res = {m.get("id"): m for m in s["messages"] if m.get("role") == "tool"}
                it = iter(tr)
                for i, m in enumerate(s["messages"]):
                    if m.get("role") != "assistant" or i == 0:
                        continue
                    t = next(it)
                    allowed = set(PHASES[t["phase"]]["allowed_tools"])
                    for tc in m.get("tool_calls") or []:
                        r = res.get(tc.get("id")) or {}
                        err = bool(r.get("error")) or str(r.get("content", "")).startswith("Error")
                        side = "on" if tc["name"] in allowed else "off"
                        imp[side + "_calls"] += 1
                        imp[side + "_err"] += err
                imp["tasks"] += 1
                imp["turns"] += len(tr)
                imp["consistent_turns"] += sum(t["consistent"] for t in tr)
                imp["valve_tasks"] += any(t["valve"] for t in tr)
                imp["forced_text_turns"] += sum(PHASES[t["phase"]]["expect"] == "text" for t in tr)
                gold = TASKDEF[tid]["evaluation_criteria"]["actions"]
                needs_exec = any(g["requestor"] == "assistant" and g["name"] not in
                                 ("log_verification", "transfer_to_human_agents") for g in gold)
                reached = any(t["phase"] == "EXECUTION" for t in tr)
                failed = round(float(s["reward_info"]["reward"])) != 1
                if needs_exec:
                    imp["needs_exec"] += 1
                    imp["needs_exec_never_reached"] += not reached
                    if failed and tid in B and round(float(B[tid]["reward_info"]["reward"])) == 1:
                        imp["lost_vs_base_needs_exec"] += 1
                        imp["lost_vs_base_never_reached_exec"] += not reached
                adv = [t["phase"] for t in tr]
                if "ADVISORY" in adv and "VERIFICATION" not in adv and needs_exec:
                    imp["advisory_trap"] += 1
                if failed:
                    imp["failed"] += 1
                    c = classify(s, ret)
                    imp["failed_over_retry"] += c["over_retry"]
                    if tid in B and round(float(B[tid]["reward_info"]["reward"])) == 1:
                        imp["lost_vs_base"] += 1
                        imp["lost:" + c["primary"]] += 1

    # ------------------------------------------------------------------ output
    OUT_CSV.parent.mkdir(exist_ok=True)
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    L = ["# Failure taxonomy (common deepseek-v4-pro simulator, 30 conditions)", "",
         "Generated by `src/analysis/failure_taxonomy.py`. Primary label by precedence: "
         + " > ".join(ORDER) + ". Reward is DB-only in banking_knowledge, so there is no "
         "communication-only failure.", ""]

    def pct(a, b):
        return f"{100*a/b:.0f}%" if b else "--"

    L += ["## 1. Primary failure label, pooled over models", "",
          "| Retrieval | Agent | Failed | " + " | ".join(ORDER) + " |",
          "|---|---|---:|" + "---:|" * len(ORDER)]
    for ret in ("golden", "embedding"):
        for ag in AGENTS:
            tot = Counter()
            for model in MAP:
                tot.update(agg[(model, ret, ag)])
            n = tot["_n_fail"]
            L.append(f"| {ret} | {ag} | {n} | " + " | ".join(f"{tot[l]} ({pct(tot[l], n)})" for l in ORDER) + " |")
    L += ["", "Unmatched gold writes by requestor (a: agent executes the write; u: the user executes it with a "
          "tool the agent hands over, so a wrong u-write usually means the agent recommended the wrong product):", "",
          "| Retrieval | Agent | agent-side unmatched | user-side unmatched |", "|---|---|---:|---:|"]
    for ret in ("golden", "embedding"):
        for ag in AGENTS:
            us = [u for r in rows if r["retrieval"] == ret and r["agent"] == ag
                  for u in r["unmatched"].split(";") if u]
            L.append(f"| {ret} | {ag} | {sum(u.startswith('a:') for u in us)} | {sum(u.startswith('u:') for u in us)} |")
    L += ["", "## 2. Any-label prevalence among failures (multi-label), pooled", "",
          "| Retrieval | Agent | " + " | ".join(ORDER[:-1] + TAGS) + " |",
          "|---|---|" + "---:|" * (len(ORDER) + 2)]
    for ret in ("golden", "embedding"):
        for ag in AGENTS:
            tot = Counter()
            for model in MAP:
                tot.update(agg[(model, ret, ag)])
            n = tot["_n_fail"]
            L.append(f"| {ret} | {ag} | " + " | ".join(
                pct(tot["any:" + l], n) for l in ORDER[:-1] + TAGS) + " |")

    L += ["", "## 3. Primary label per model x retrieval x agent", "",
          "| Model | Retr. | Agent | Failed | " + " | ".join(ORDER) + " |",
          "|---|---|---|---:|" + "---:|" * len(ORDER)]
    for model in MAP:
        for ret in ("golden", "embedding"):
            for ag in AGENTS:
                a = agg[(model, ret, ag)]
                L.append(f"| {model} | {ret} | {ag} | {a['_n_fail']} | " + " | ".join(str(a[l]) for l in ORDER) + " |")

    L += ["", "## 4. Write recall vs precision vs completeness (all evaluable tasks)", "",
          "tau2 recall = matched / all gold checks of tau2 tool_type 'write' (= the paper's \"write-argument "
          "accuracy\"; because tau2 types tools by base name this includes discoverable *reads* and "
          "log_verification). Eff. recall = the same over state-changing gold writes only. Precision = successful "
          "agent-side state-changing calls that match a gold action / all such calls. All-writes = tasks with every "
          "state-changing gold write matched; last column = Pass^1 among those tasks.", "",
          "| Model | Retr. | Agent | tau2 recall | Eff. recall | Precision | All-writes | Pass^1 | Pass among all-writes |",
          "|---|---|---|---:|---:|---:|---:|---:|---:|"]
    for model in MAP:
        for ret in ("golden", "embedding"):
            for ag in AGENTS:
                tw, tm, ew, em, aw, am, allm, n = wstats[(model, ret, ag)]
                S = sims[(model, ret, ag)]
                npass = sum(round(float(s["reward_info"]["reward"])) == 1 for s in S.values())
                pass_all = sum(1 for s in S.values() if write_stats(s)[6]
                               and round(float(s["reward_info"]["reward"])) == 1)
                L.append(f"| {model} | {ret} | {ag} | {pct(tm, tw)} | {pct(em, ew)} | {pct(am, aw)} | {pct(allm, n)} | "
                         f"{npass/n:.3f} | {pct(pass_all, allm)} |")

    L += ["", "## 5. Declarative vs baseline on the same task: does matching more gold writes convert to a pass?", ""]
    for k in ("more_writes_matched", "more_writes_matched->now_pass", "more_writes_matched->still_fail",
              "more_writes_matched->both_pass", "fewer_writes_matched"):
        L.append(f"- {k}: {transition[k]}")
    n = transition["more_writes_matched->still_fail"]
    L += ["", f"Primary label of the {n} tasks where declarative matched more gold writes than baseline but still failed:", ""]
    for l in ORDER:
        L.append(f"- {l}: {improved_but_failed[l]} ({pct(improved_but_failed[l], n)}); "
                 f"any-label {improved_but_failed['any:' + l]} ({pct(improved_but_failed['any:' + l], n)})")

    L += ["", "## 6. ImperativeAgent phase-machine replay (all 10 imperative conditions)", "",
          "The phase is not logged, so it is reconstructed by replaying the deterministic transition "
          "function over each trajectory. Per-phase restriction is implemented by omitting tool *schemas* "
          "from the request; the providers still return, and tau2 still executes, calls to tools that were "
          "not offered. Such off-phase calls are therefore observable, and because the model lacks their "
          "schema they should fail more often, which is a check on the replay:",
          f"- Off-phase tool calls: {imp['off_calls']}/{imp['off_calls'] + imp['on_calls']} "
          f"({pct(imp['off_calls'], imp['off_calls'] + imp['on_calls'])}); error rate off-phase "
          f"{pct(imp['off_err'], imp['off_calls'])} vs on-phase {pct(imp['on_err'], imp['on_calls'])}",
          f"- Turns in a text-forced phase (GREETING/CONFIRMATION/COMPLETE): {pct(imp['forced_text_turns'], imp['turns'])}",
          f"- Tasks needing an agent-side execution write: {imp['needs_exec']}; never reached EXECUTION: "
          f"{imp['needs_exec_never_reached']} ({pct(imp['needs_exec_never_reached'], imp['needs_exec'])})",
          f"- 'Advisory trap' (entered ADVISORY via KB_search, never reached VERIFICATION, task needs a write): {imp['advisory_trap']}",
          f"- Tasks that hit the PLANNING safety valve: {imp['valve_tasks']} ({pct(imp['valve_tasks'], imp['tasks'])})",
          f"- Imperative failures with over-retry (>=4 consecutive failed calls of one tool): "
          f"{imp['failed_over_retry']}/{imp['failed']}",
          f"- Tasks the baseline passes but the imperative agent fails: {imp['lost_vs_base']}; of those needing an "
          f"execution write, never reached EXECUTION: {imp['lost_vs_base_never_reached_exec']}/{imp['lost_vs_base_needs_exec']}",
          "", "Primary label of imperative failures on tasks the baseline passed:", ""]
    for l in ORDER:
        L.append(f"- {l}: {imp['lost:' + l]}")
    # verification failures: never verified vs. verified with a mismatching record
    vf = Counter()
    for r in rows:
        if "verification_fail" not in r["labels"].split("|"):
            continue
        s = sims[(r["model"], r["retrieval"], r["agent"])][r["task_id"]]
        calls = tool_calls_with_status(s["messages"])
        lv = [c for c in calls if c["name"] == "log_verification" and not c["error"]]
        ag = r["agent"]
        vf[(ag, "n")] += 1
        if not lv:
            vf[(ag, "never_logged")] += 1
            continue
        g = next(x for x in TASKDEF[r["task_id"]]["evaluation_criteria"]["actions"]
                 if x["name"] == "log_verification")
        c = lv[0]
        if any(c["arguments"].get(k) != g["arguments"].get(k) for k in g["arguments"] if k != "time_verified"):
            vf[(ag, "identity_field_mismatch")] += 1
        elif any(x["name"] == "get_current_time" and x["pos"] < c["pos"] for x in calls):
            vf[(ag, "timestamp_mismatch_after_clock")] += 1
        else:
            vf[(ag, "timestamp_without_clock")] += 1
    L += ["", "## 7. Anatomy of verification failures (pooled over models and retrieval)", "",
          "`timestamp_without_clock`: log_verification called with every identity field correct but a "
          "`time_verified` the agent invented, without first calling get_current_time. Note that the "
          "ImperativeAgent's VERIFICATION phase offers only log_verification, so get_current_time is not "
          "in its schema set at the moment it must timestamp the record.", "",
          "| Agent | Verification failures | never logged | timestamp without clock | timestamp after clock | identity field mismatch |",
          "|---|---:|---:|---:|---:|---:|"]
    for ag in AGENTS:
        n = vf[(ag, "n")]
        L.append(f"| {ag} | {n} | " + " | ".join(
            f"{vf[(ag, k)]} ({pct(vf[(ag, k)], n)})" for k in
            ("never_logged", "timestamp_without_clock", "timestamp_mismatch_after_clock", "identity_field_mismatch")) + " |")
    L += ["", "Note on `residual`: every gold action (including all state-changing writes) is matched, with no "
          "unrequested or surplus writes, yet the final DB differs from gold. Action matching cannot identify the cause; candidates are "
          "call order (e.g. freeze/dispute/close on the same card) and side effects of calls that returned errors."]
    OUT_MD.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
