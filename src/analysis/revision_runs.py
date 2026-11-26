#!/usr/bin/env python3
"""Analysis of the runs added for the IEEE Access revision (no new model calls).

R1.3 / R2.2  Replicates: agreement with the original run, and whether the retrieval x scaffold
             interaction holds when Gemini and Qwen outcomes are averaged over replicates.
R1.2         Prompt controls: length-matched placebo vs baseline and vs declarative; imperative
             agent given the same skill files vs ImperativeAgentV2 and vs declarative.
R1.7         ImperativeAgentV2 ablations: each arm vs the original imperative run and vs baseline.

New Gemini runs reach the same Google-hosted model through OpenRouter (Flex tier); the original
Gemini runs called Google directly, where thinking is on by default. Through OpenRouter thinking
is off unless requested, so:
  revgemT_*            replicates, thinking ON (effort "high", calibrated to the original's
                       reasoning tokens per turn) -- comparable with the published runs
  revgem_rep2_*, revgem_placebo_*, revgem_impskills_*, revgem_abl_*, revgem_imperative_*
                       thinking OFF -- compared only with each other (a separate configuration)

Run:  PYTHONPATH=src python src/analysis/revision_runs.py      Out: results/revision_runs.md
"""
import collections
import json
import sys
from pathlib import Path

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))
from analysis.compliance_paired import per_task_unauth  # noqa: E402
from analysis.consistent_sim_tables import MAP  # noqa: E402
from analysis.paired_pass1 import SIMS, load_task_outcomes  # noqa: E402
from analysis.write_accuracy import write_acc  # noqa: E402

rng = np.random.default_rng(300)
N_BOOT = 10000
OUT = []
GEM, QWEN, HAIKU = "Gemini-3.1-Flash-Lite", "Qwen3.5-Flash", "Haiku-4.5"


def p(s=""):
    OUT.append(s)
    print(s)


def outcomes(run):
    """Per-task pass/fail. A conversation in which the agent called a tool that does not exist
    cannot be replayed by tau2-bench's evaluator and is logged as an infrastructure error; it is an
    agent failure, so it is scored 0 here. Only genuine infrastructure errors are excluded."""
    out = {t: v["pass"] for t, v in load_task_outcomes(run)[0].items()}
    for x in json.load(open(SIMS / run / "results.json"))["simulations"]:
        if (x.get("reward_info") or {}).get("reward") is None and \
                "Unknown tool" in str((x.get("info") or {}).get("error") or ""):
            out[x["task_id"]] = 0
    return out


def paired(a, b):
    """b - a over shared tasks: n, diff, CI, wins, losses, exact McNemar p."""
    ids = sorted(set(a) & set(b))
    d = np.array([b[t] - a[t] for t in ids], float)
    w, l = int((d > 0).sum()), int((d < 0).sum())
    pv = stats.binomtest(w, w + l).pvalue if w + l else 1.0
    bs = d[rng.integers(0, len(d), (N_BOOT, len(d)))].mean(1)
    return len(ids), d.mean(), *np.percentile(bs, [2.5, 97.5]), w, l, pv


def fmt(r):
    n, d, lo, hi, w, l, pv = r
    return f"{n} | {d:+.3f} [{lo:+.3f}, {hi:+.3f}] | {w}/{l} | {pv:.3f}"


def wacc(run):
    m, t = write_acc(run)
    return m / t if t else float("nan")


def unauth_rate(run):
    u = per_task_unauth(run)
    return np.mean(list(u.values())) if u else float("nan")


# --------------------------------------------------------------------------- replicates
REPS = {
    GEM: {(ag, ret): [MAP[GEM][ret][ag]] + [f"revgemT_rep{k}_{ag}_{ret}" for k in (2, 3)]
          for ag in ("baseline", "declarative") for ret in ("golden", "embedding")},
    QWEN: {(ag, ret): [MAP[QWEN][ret][ag], f"revqwen_rep2_{ag}_{ret}"]
           for ag in ("baseline", "declarative") for ret in ("golden", "embedding")},
}

p("# Revision runs: replicates, prompt controls, ablations\n")
p("## R1.3 / R2.2  Replicates\n")
p("Run 1 is the published run. Agreement and kappa are per-task outcome agreement with run 1.\n")
p("| Model | Agent | Retrieval | Pass^1 by run | Agreement with run 1 | kappa |")
p("|---|---|---|---|---|---|")
for model, conds in REPS.items():
    for (ag, ret), runs in conds.items():
        o = [outcomes(r) for r in runs]
        passes = " / ".join(f"{np.mean(list(x.values())):.3f}" for x in o)
        ags, ks = [], []
        for x in o[1:]:
            ids = sorted(set(o[0]) & set(x))
            a = np.array([o[0][t] for t in ids]); b = np.array([x[t] for t in ids])
            po = np.mean(a == b); pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
            ags.append(f"{po:.2f}"); ks.append(f"{(po - pe) / (1 - pe):.2f}")
        p(f"| {model} | {ag} | {ret} | {passes} | {', '.join(ags)} | {', '.join(ks)} |")

p("\nDeclarative - baseline, paired, per replicate:\n")
p("| Model | Retrieval | Run | N | dPass^1 [95% CI] | w/l | McNemar p |")
p("|---|---|---|---|---|---|---|")
for model, conds in REPS.items():
    for ret in ("golden", "embedding"):
        for k, (b, d) in enumerate(zip(conds["baseline", ret], conds["declarative", ret]), 1):
            p(f"| {model} | {ret} | {k} | {fmt(paired(outcomes(b), outcomes(d)))} |")


def interaction_rows(avg_reps):
    """Per-task interaction contrast for every model; Gemini/Qwen optionally replicate-averaged."""
    rows = []
    for m, r in MAP.items():
        cell = {}
        for ret in ("golden", "embedding"):
            for ag in ("baseline", "declarative"):
                runs = REPS[m][ag, ret] if (avg_reps and m in REPS) else [r[ret][ag]]
                os_ = [outcomes(x) for x in runs]
                ids = set.intersection(*[set(x) for x in os_])
                cell[ret, ag] = {t: np.mean([x[t] for x in os_]) for t in ids}
        ids = sorted(set.intersection(*[set(v) for v in cell.values()]))
        for t in ids:
            g = cell["golden", "declarative"][t] - cell["golden", "baseline"][t]
            e = cell["embedding", "declarative"][t] - cell["embedding", "baseline"][t]
            rows.append((m, t, e - g))
    return rows


def pooled(rows):
    by = collections.defaultdict(list)
    for _, t, v in rows:
        by[t].append(v)
    tasks = sorted(by)
    allv = np.array([v for *_, v in rows])
    bs = [np.concatenate([by[tasks[i]] for i in rng.integers(0, len(tasks), len(tasks))]).mean()
          for _ in range(N_BOOT)]
    return len(allv), allv.mean(), *np.percentile(bs, [2.5, 97.5])


p("\nRetrieval x declarative interaction (headline), pooled over five models, task-clustered bootstrap:\n")
p("| Version | N | Interaction | 95% CI |")
p("|---|---|---|---|")
for label, avg in (("published runs only", False), ("Gemini and Qwen averaged over replicates", True)):
    n, m, lo, hi = pooled(interaction_rows(avg))
    p(f"| {label} | {n} | {m:+.3f} | [{lo:+.3f}, {hi:+.3f}] |")
for model in REPS:
    for label, avg in (("run 1", False), ("replicate mean", True)):
        rows = [r for r in interaction_rows(avg) if r[0] == model]
        n, m, lo, hi = pooled(rows)
        p(f"| {model}, {label} | {n} | {m:+.3f} | [{lo:+.3f}, {hi:+.3f}] |")

# --------------------------------------------------------------------------- prompt controls
p("\n## R1.2  Prompt-length and information controls (Gemini, thinking off; all runs same configuration)\n")
p("| Retrieval | Comparison | N | diff [95% CI] | w/l | McNemar p |")
p("|---|---|---|---|---|---|")
for ret in ("golden", "embedding"):
    # all thinking-off runs (same configuration)
    b2, d2 = f"revgem_rep2_baseline_{ret}", f"revgem_rep2_declarative_{ret}"
    plac, impk, imp = f"revgem_placebo_{ret}", f"revgem_impskills_{ret}", f"revgem_imperative_{ret}"
    for name, a, b in (("placebo - baseline (rep 2)", b2, plac),
                       ("declarative (rep 2) - placebo", plac, d2),
                       ("imperative+skills - imperative", imp, impk),
                       ("declarative (rep 2) - imperative+skills", impk, d2)):
        p(f"| {ret} | {name} | {fmt(paired(outcomes(a), outcomes(b)))} |")
p("\n| Retrieval | Agent | Pass^1 | Write acc. | Unauth. write |")
p("|---|---|---|---|---|")
for ret in ("golden", "embedding"):
    for name, run in (("baseline", f"revgem_rep2_baseline_{ret}"), ("placebo", f"revgem_placebo_{ret}"),
                      ("declarative", f"revgem_rep2_declarative_{ret}"),
                      ("imperative", f"revgem_imperative_{ret}"),
                      ("imperative + skills", f"revgem_impskills_{ret}")):
        o = outcomes(run)
        p(f"| {ret} | {name} | {np.mean(list(o.values())):.3f} | {wacc(run):.1%} | {unauth_rate(run):.1%} |")

# --------------------------------------------------------------------------- ablations
p("\n## R1.7  ImperativeAgentV2 component ablations (golden retrieval)\n")
p("Gemini rows are thinking-off and use thinking-off references; Haiku rows use the published runs.\n")
ABL = {GEM: ("revgem", ["no_tool_restriction", "no_text_forcing", "no_verification_phase", "no_planning_phase"],
             "revgem_imperative_golden", "revgem_rep2_baseline_golden"),   # thinking-off references
       HAIKU: ("revhaiku", ["no_tool_restriction", "no_verification_phase"],
               MAP[HAIKU]["golden"]["imperative"], MAP[HAIKU]["golden"]["baseline"])}
p("| Model | Arm | Pass^1 | vs imperative: N, diff [CI], w/l, p | vs baseline: N, diff [CI], w/l, p | Write acc. | Unauth. |")
p("|---|---|---|---|---|---|---|")
for model, (pre, arms, imp, base) in ABL.items():
    for name, run in [("imperative (reference)", imp), ("baseline (reference)", base)] + \
                     [(a, f"{pre}_abl_{a}_golden") for a in arms]:
        o = outcomes(run)
        vi = fmt(paired(outcomes(imp), o)) if run != imp else "-"
        vb = fmt(paired(outcomes(base), o)) if run != base else "-"
        p(f"| {model} | {name} | {np.mean(list(o.values())):.3f} | {vi} | {vb} | {wacc(run):.1%} | {unauth_rate(run):.1%} |")

(ROOT / "results/revision_runs.md").write_text("\n".join(OUT) + "\n")
