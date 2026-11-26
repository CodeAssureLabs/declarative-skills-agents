#!/usr/bin/env python3
"""Reanalysis for the IEEE Access resubmission (Access-2026-47789). No new runs.

R3.1  Retrieval x scaffold interaction on Pass^1, estimated on tasks shared by all
      four conditions per model, pooled with a task-clustered bootstrap, plus a
      logistic GEE (exchangeable within task) as a robustness check.
R3.3  Exclusion counts and reasons per condition; every paired estimate recomputed
      with excluded tasks scored as failures.
R3.4  Tool-level gate vs baseline: paired McNemar + bootstrap CI on Pass^1 and on
      unauthorized writes, golden (clean + fill) and embedding (clean3).
R1.3  Run-to-run replication from duplicate runs already on disk (same simulator).

Run:  PYTHONPATH=src python src/analysis/revision_stats.py   (needs numpy, scipy,
      pandas, statsmodels).  Output: results/revision_stats.md
"""
import collections
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))
from analysis.consistent_sim_tables import MAP  # noqa: E402
from analysis.compliance_paired import per_task_unauth  # noqa: E402
from analysis.paired_pass1 import SIMS  # noqa: E402

N_BOOT = 10000
rng = np.random.default_rng(300)
OUT = []


def p(line=""):
    OUT.append(line)
    print(line)


def load(run, fail_as_zero=False):
    """{task_id: 0/1}. Infra errors dropped, or scored 0 if fail_as_zero."""
    sims = []
    for r in run if isinstance(run, (list, tuple)) else [run]:
        sims += json.load(open(SIMS / r / "results.json"))["simulations"]
    out = {}
    for s in sims:
        rew = (s.get("reward_info") or {}).get("reward")
        tid = s["task_id"]
        if rew is None:
            if fail_as_zero:
                out.setdefault(tid, 0)
            continue
        out[tid] = 1 if round(float(rew)) == 1 else 0  # later evaluable sim wins
    return out


def exclusions(run):
    sims = json.load(open(SIMS / run / "results.json"))["simulations"]
    c = collections.Counter()
    for s in sims:
        if (s.get("reward_info") or {}).get("reward") is None:
            c[s.get("termination_reason") or "none"] += 1
    return c


def mcnemar(a, b):
    ids = sorted(set(a) & set(b))
    w = sum(1 for t in ids if b[t] and not a[t])
    l = sum(1 for t in ids if a[t] and not b[t])
    pv = stats.binomtest(w, w + l).pvalue if w + l else 1.0
    return ids, w, l, pv


def boot_mean(x):
    x = np.asarray(x, float)
    idx = rng.integers(0, len(x), (N_BOOT, len(x)))
    return np.percentile(x[idx].mean(1), [2.5, 97.5])


def paired(a, b):
    ids, w, l, pv = mcnemar(a, b)
    d = [b[t] - a[t] for t in ids]
    lo, hi = boot_mean(d)
    return len(ids), np.mean(d), lo, hi, w, l, pv


# ---------------------------------------------------------------------------
p("# Reanalysis for the IEEE Access resubmission\n")

# R3.1 -----------------------------------------------------------------------
p("## R3.1  Retrieval x scaffold interaction on Pass^1\n")
p("Per task: I = (S_emb - B_emb) - (S_gold - B_gold). Tasks shared by all four")
p("conditions per model. Pooled CI resamples tasks (all models' contrasts for a task move together).\n")
long_rows = []
for sc in ["declarative", "imperative"]:
    for f0 in [False, True]:
        tag = "excluded=failure" if f0 else "shared tasks"
        p(f"### {sc}, {tag}\n")
        p("| Model | N | Golden dPass | Embedding dPass | Interaction | 95% CI |")
        p("|---|---|---|---|---|---|")
        rows = []
        for m, r in MAP.items():
            o = {(ret, ag): load(r[ret][ag], f0) for ret in r for ag in ("baseline", sc)}
            ids = sorted(set.intersection(*[set(v) for v in o.values()]))
            g = [o["golden", sc][t] - o["golden", "baseline"][t] for t in ids]
            e = [o["embedding", sc][t] - o["embedding", "baseline"][t] for t in ids]
            inter = np.array(e, float) - np.array(g, float)
            lo, hi = boot_mean(inter)
            p(f"| {m} | {len(ids)} | {np.mean(g):+.3f} | {np.mean(e):+.3f} | {inter.mean():+.3f} | [{lo:+.3f}, {hi:+.3f}] |")
            rows += [(m, t, v) for t, v in zip(ids, inter)]
            if not f0:
                for t in ids:
                    for ret in ("golden", "embedding"):
                        for ag in ("baseline", sc):
                            long_rows.append(dict(scaffold=sc, model=m, task=t, emb=int(ret == "embedding"),
                                                  treat=int(ag == sc), y=o[ret, ag][t]))
        tasks = sorted({t for _, t, _ in rows})
        by = collections.defaultdict(list)
        for _, t, v in rows:
            by[t].append(v)
        allv = np.array([v for *_, v in rows], float)
        bs = []
        for _ in range(N_BOOT):
            s = rng.integers(0, len(tasks), len(tasks))
            bs.append(np.concatenate([by[tasks[i]] for i in s]).mean())
        lo, hi = np.percentile(bs, [2.5, 97.5])
        frac = np.mean(np.array(bs) <= 0)
        p(f"| **Pooled** | {len(allv)} | | | **{allv.mean():+.3f}** | **[{lo:+.3f}, {hi:+.3f}]** (boot P(<=0)={frac:.3f}) |\n")

# GEE robustness
try:
    import statsmodels.api as sm
    import statsmodels.formula.api as smf
    p("### GEE robustness (logit, exchangeable correlation within task, model fixed effects)\n")
    df = pd.DataFrame(long_rows)
    for sc in ["declarative", "imperative"]:
        d = df[df.scaffold == sc]
        res = smf.gee("y ~ C(model) + emb * treat", groups="task", data=d,
                      family=sm.families.Binomial(),
                      cov_struct=sm.cov_struct.Exchangeable()).fit()
        b, se, pv = res.params["emb:treat"], res.bse["emb:treat"], res.pvalues["emb:treat"]
        p(f"- {sc}: emb x treat log-odds = {b:+.3f} (SE {se:.3f}), OR = {np.exp(b):.2f} "
          f"[{np.exp(b - 1.96 * se):.2f}, {np.exp(b + 1.96 * se):.2f}], p = {pv:.4f}")
    p("")
except ImportError:
    p("(statsmodels not installed: GEE skipped)\n")

# R3.3 -----------------------------------------------------------------------
p("## R3.3  Exclusions and failures-as-zero sensitivity\n")
p("| Model | Retrieval | Agent | Run | Excluded | Reasons |")
p("|---|---|---|---|---|---|")
for m, r in MAP.items():
    for ret, ags in r.items():
        for ag, run in ags.items():
            c = exclusions(run)
            p(f"| {m} | {ret} | {ag} | `{run}` | {sum(c.values())} | {dict(c) or '-'} |")
p("")
p("Paired dPass^1 vs baseline: shared tasks (as published) vs excluded scored as failure.\n")
p("| Model | Retrieval | Agent | N | dPass [95% CI] | McNemar p | N (f=0) | dPass f=0 [95% CI] | p (f=0) |")
p("|---|---|---|---|---|---|---|---|---|")
for m, r in MAP.items():
    for ret, ags in r.items():
        for sc in ("declarative", "imperative"):
            a = paired(load(ags["baseline"]), load(ags[sc]))
            b = paired(load(ags["baseline"], True), load(ags[sc], True))
            p(f"| {m} | {ret} | {sc} | {a[0]} | {a[1]:+.3f} [{a[2]:+.3f}, {a[3]:+.3f}] | {a[6]:.3f} "
              f"| {b[0]} | {b[1]:+.3f} [{b[2]:+.3f}, {b[3]:+.3f}] | {b[6]:.3f} |")
p("")

# R3.4 -----------------------------------------------------------------------
p("## R3.4  Tool-level gate (DeepSeek-v4-Pro)\n")
GATE = {
    "golden": (["gate_golden_clean", "gate_golden_fill"], "baseline_golden", "imperative_v2_golden"),
    "embedding": (["gate_embedding_clean3"], "baseline_embedding", "imperative_v2_embedding"),
}


def unauth(runs):
    out = {}
    for r in runs if isinstance(runs, list) else [runs]:
        out.update(per_task_unauth(r))
    return out


p("| Retrieval | Comparison | Metric | N shared | Rates (ref -> gate) | Diff [95% CI] | w/l | McNemar p |")
p("|---|---|---|---|---|---|---|---|")
for ret, (g, base, imp) in GATE.items():
    for refname, ref in (("baseline", base), ("imperative", imp)):
        for metric, fn in (("Pass^1", load), ("Unauth. write", unauth)):
            A, B = fn(ref), fn(g)
            n, d, lo, hi, w, l, pv = paired(A, B)
            ids = sorted(set(A) & set(B))
            ra, rb = np.mean([A[t] for t in ids]), np.mean([B[t] for t in ids])
            p(f"| {ret} | gate vs {refname} | {metric} | {n} | {ra:.3f} -> {rb:.3f} | {d:+.3f} [{lo:+.3f}, {hi:+.3f}] | {w}/{l} | {pv:.3f} |")
p("")
p("Note: for Unauth. write, w = tasks where the gate has a leak and ref does not (lower is better).\n")

# R1.3 -----------------------------------------------------------------------
p("## R1.3  Replication from duplicate runs already on disk (common simulator)\n")
REPS = {
    "DS-Flash golden baseline": ["flashds_baseline_golden", "flashds2_baseline_golden"],
    "DS-Flash golden declarative": ["flashds_declarative_golden", "flashds2_declarative_golden"],
    "DS-Flash golden imperative": ["imperative_v2_golden_flash", "flashds2_imperative_golden", "flashds_imperative_golden"],
    "DS-Pro golden baseline": ["baseline_golden", "dspro2_baseline_golden"],
    "Gemini-FL golden declarative": ["declarative_v2_golden_flashlite", "declarative_v2_golden_flashlite_backup_20260518_1516"],
    "Qwen golden baseline": ["qwen3_baseline_golden", "qwen2_baseline_golden"],
    "Qwen golden declarative": ["qwen3_declarative_golden", "qwen2_declarative_golden"],
}
p("| Condition | Run A | Run B | N shared | Pass A | Pass B | Per-task agreement | Cohen kappa | discordant |")
p("|---|---|---|---|---|---|---|---|---|")
for name, runs in REPS.items():
    for i in range(len(runs)):
        for j in range(i + 1, len(runs)):
            A, B = load(runs[i]), load(runs[j])
            ids = sorted(set(A) & set(B))
            a = np.array([A[t] for t in ids]); b = np.array([B[t] for t in ids])
            po = np.mean(a == b); pe = a.mean() * b.mean() + (1 - a.mean()) * (1 - b.mean())
            k = (po - pe) / (1 - pe) if pe < 1 else 1
            p(f"| {name} | `{runs[i]}` | `{runs[j]}` | {len(ids)} | {a.mean():.3f} | {b.mean():.3f} | {po:.2f} | {k:.2f} | {int((a != b).sum())} |")
p("")
p("Replicated scaffold effect: dPass^1(declarative - baseline) per replicate pair, golden.\n")
for name, (b1, d1), (b2, d2) in [
    ("DS-Flash", ("flashds_baseline_golden", "flashds_declarative_golden"),
     ("flashds2_baseline_golden", "flashds2_declarative_golden")),
    ("Qwen", ("qwen2_baseline_golden", "qwen2_declarative_golden"),
     ("qwen3_baseline_golden", "qwen3_declarative_golden")),
]:
    for lab, (bb, dd) in (("rep1", (b1, d1)), ("rep2", (b2, d2))):
        n, d, lo, hi, w, l, pv = paired(load(bb), load(dd))
        p(f"- {name} {lab}: N={n} dPass={d:+.3f} [{lo:+.3f}, {hi:+.3f}] w/l={w}/{l} p={pv:.3f}")
p("")

(ROOT / "results" / "revision_stats.md").write_text("\n".join(OUT) + "\n")
