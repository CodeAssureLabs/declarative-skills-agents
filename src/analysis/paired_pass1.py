#!/usr/bin/env python3
"""Paired Pass^1 statistics for the 5-model x 3-agent x 2-retrieval study.

Addresses EAAI Reviewer #4 pt1 and Reviewer #7 pt4: the original paper reported
Pass^1 point estimates with no significance testing or confidence intervals.

For every (model, retrieval) cell this script computes, from the per-task binary
outcomes already logged in results.json:
  - per-condition Pass^1 with Wilson 95% CI
  - paired McNemar exact test (declarative vs baseline, imperative vs baseline)
  - paired bootstrap 95% CI of the Pass^1 difference
  - mean cost/task and mean assistant turns (for the Prop 3 cost discussion)

It also reports task coverage and infrastructure-failure exclusions per condition
so the reviewer asks on run-level variability can be answered directly.

Usage:  python3 src/analysis/paired_pass1.py
Writes: results/paired_pass1.csv, results/paired_pass1.md
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent.parent
SIMS = ROOT / "tau2-bench" / "data" / "simulations"
OUT_CSV = ROOT / "results" / "paired_pass1.csv"
OUT_MD = ROOT / "results" / "paired_pass1.md"

# Canonical dir per (model, retrieval, agent). Clean dirs only — the *_backup
# dirs (Haiku/Flash-Lite contamination, see README) are deliberately excluded.
MODELS = ["DeepSeek-v4-Pro", "DeepSeek-v4-Flash", "Gemini-3.1-Flash-Lite", "Haiku-4.5", "Qwen3.5-Flash"]
MAP = {
    "DeepSeek-v4-Pro": {
        "golden":    {"baseline": "baseline_golden",           "declarative": "declarative_v2_golden",           "imperative": "imperative_v2_golden"},
        "embedding": {"baseline": "baseline_embedding",         "declarative": "declarative_v2_embedding",         "imperative": "imperative_v2_embedding"},
    },
    "DeepSeek-v4-Flash": {
        "golden":    {"baseline": "baseline_golden_flash",      "declarative": "declarative_v2_golden_flash",      "imperative": "imperative_v2_golden_flash"},
        "embedding": {"baseline": "baseline_embedding_flash",   "declarative": "declarative_v2_embedding_flash",   "imperative": "imperative_v2_embedding_flash"},
    },
    "Gemini-3.1-Flash-Lite": {
        "golden":    {"baseline": "baseline_golden_flashlite",  "declarative": "declarative_v2_golden_flashlite",  "imperative": "imperative_v2_golden_flashlite"},
        "embedding": {"baseline": "baseline_embedding_flashlite","declarative": "declarative_v2_embedding_flashlite","imperative": "imperative_v2_embedding_flashlite"},
    },
    "Haiku-4.5": {
        "golden":    {"baseline": "baseline_golden_haiku",      "declarative": "declarative_v2_golden_haiku",      "imperative": "imperative_v2_golden_haiku"},
        "embedding": {"baseline": "baseline_embedding_haiku",   "declarative": "declarative_v2_embedding_haiku",   "imperative": "imperative_v2_embedding_haiku"},
    },
    # Qwen3.5-Flash via DashScope (co-author runs, 2026-08-05). Baseline + declarative
    # are standard v2 implementations and match the other models. The imperative Qwen
    # runs use imperative_v3 (not v2), so they are intentionally excluded from tables.
    "Qwen3.5-Flash": {
        "golden":    {"baseline": "qwenflash_baseline_golden",    "declarative": "qwenflash_declarative_golden",    "imperative": None},
        "embedding": {"baseline": "qwenflash_baseline_embedding", "declarative": "qwenflash_declarative_embedding", "imperative": None},
    },
}


def load_task_outcomes(dirname):
    """Return {task_id: {'pass': 0/1, 'cost': float, 'turns': int}} plus counts.

    Excludes sims whose reward is None (infrastructure failure -> not evaluable).
    """
    f = SIMS / dirname / "results.json"
    if not f.exists():
        return {}, 0, 0
    data = json.load(open(f))
    out, excluded = {}, 0
    for s in data.get("simulations", []):
        ri = s.get("reward_info") or {}
        reward = ri.get("reward")
        if reward is None:
            excluded += 1
            continue
        tid = s.get("task_id")
        turns = sum(1 for m in s.get("messages", []) if m.get("role") == "assistant")
        out[tid] = {
            "pass": 1 if round(float(reward)) == 1 else 0,
            "cost": float(s.get("agent_cost") or 0.0),
            "turns": turns,
        }
    return out, len(out), excluded


def wilson_ci(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = (z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / denom
    return (center - half, center + half)


def mcnemar_exact(base, comp):
    """Paired exact McNemar on aligned task ids. comp vs base.

    b = comp wins (comp=1, base=0); c = base wins (comp=0, base=1).
    Returns (n_pairs, b, c, diff, two_sided_p).
    """
    ids = sorted(set(base) & set(comp))
    b = c = 0
    for t in ids:
        pb, pc = base[t]["pass"], comp[t]["pass"]
        if pc == 1 and pb == 0:
            b += 1
        elif pc == 0 and pb == 1:
            c += 1
    disc = b + c
    p = stats.binomtest(b, disc, 0.5).pvalue if disc > 0 else 1.0
    diff = (sum(comp[t]["pass"] for t in ids) - sum(base[t]["pass"] for t in ids)) / len(ids) if ids else float("nan")
    return len(ids), b, c, diff, p


def bootstrap_diff_ci(base, comp, n_boot=10000, seed=300):
    ids = sorted(set(base) & set(comp))
    if not ids:
        return (float("nan"), float("nan"))
    d = np.array([comp[t]["pass"] - base[t]["pass"] for t in ids], dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n_boot, len(d)))
    boots = d[idx].mean(axis=1)
    return (float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5)))


def stars(p):
    return "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else "n.s."


def main():
    csv_rows = [("model", "retrieval", "agent", "n", "excluded", "pass1", "ci_lo", "ci_hi",
                 "mean_cost", "mean_turns", "vs_baseline_diff", "mcnemar_b", "mcnemar_c",
                 "mcnemar_p", "boot_lo", "boot_hi")]
    md = ["# Paired Pass^1 statistics (reconstructed from logs)\n",
          "Wilson 95% CIs on each Pass^1; paired McNemar exact test and paired bootstrap",
          "95% CI of the difference vs. the baseline agent, within each (model, retrieval) cell.\n"]

    for model in MODELS:
        md.append(f"\n## {model}\n")
        for retr in ["golden", "embedding"]:
            cell = MAP[model][retr]
            loaded = {}
            for agent in ["baseline", "declarative", "imperative"]:
                dirn = cell.get(agent)
                if not dirn:
                    continue
                outc, n, exc = load_task_outcomes(dirn)
                if n == 0:
                    continue
                loaded[agent] = (outc, n, exc)
            if not loaded:
                md.append(f"\n**{retr}** — no data on disk.\n")
                continue
            md.append(f"\n**{retr} retrieval**\n")
            md.append("| agent | N | excl | Pass^1 | 95% CI | cost/task | turns | Δ vs base | McNemar (b/c) | p | boot 95% CI |")
            md.append("|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|")
            base = loaded.get("baseline", (None,))[0]
            for agent in ["baseline", "declarative", "imperative"]:
                if agent not in loaded:
                    continue
                outc, n, exc = loaded[agent]
                k = sum(v["pass"] for v in outc.values())
                p1 = k / n
                lo, hi = wilson_ci(k, n)
                mc = np.mean([v["cost"] for v in outc.values()])
                mt = np.mean([v["turns"] for v in outc.values()])
                if agent != "baseline" and base is not None:
                    npairs, b, c, diff, pv = mcnemar_exact(base, outc)
                    blo, bhi = bootstrap_diff_ci(base, outc)
                    dstr = f"{diff:+.3f}"
                    mcstr = f"{b}/{c}"
                    pstr = f"{pv:.3f} {stars(pv)}"
                    bstr = f"[{blo:+.3f}, {bhi:+.3f}]"
                else:
                    diff = b = c = pv = blo = bhi = float("nan")
                    dstr = mcstr = pstr = bstr = "—"
                md.append(f"| {agent} | {n} | {exc} | {p1:.3f} | [{lo:.3f}, {hi:.3f}] | ${mc:.4f} | {mt:.1f} | {dstr} | {mcstr} | {pstr} | {bstr} |")
                csv_rows.append((model, retr, agent, n, exc, f"{p1:.4f}", f"{lo:.4f}", f"{hi:.4f}",
                                 f"{mc:.5f}", f"{mt:.2f}", f"{diff:.4f}" if not math.isnan(diff) else "",
                                 b if not (isinstance(b, float) and math.isnan(b)) else "",
                                 c if not (isinstance(c, float) and math.isnan(c)) else "",
                                 f"{pv:.4f}" if not (isinstance(pv, float) and math.isnan(pv)) else "",
                                 f"{blo:.4f}" if not math.isnan(blo) else "",
                                 f"{bhi:.4f}" if not math.isnan(bhi) else ""))

    OUT_CSV.parent.mkdir(exist_ok=True)
    with open(OUT_CSV, "w") as fh:
        for r in csv_rows:
            fh.write(",".join(str(x) for x in r) + "\n")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(md) + "\n")
    print("\n".join(md))
    print(f"\nWrote {OUT_CSV}\nWrote {OUT_MD}")


if __name__ == "__main__":
    main()
