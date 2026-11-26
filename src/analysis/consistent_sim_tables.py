#!/usr/bin/env python3
"""Re-based results tables under a SINGLE, COMMON user simulator.

Motivation
----------
The original tables measured the five models with four different user
simulators (three of them self-play: the agent model also played the customer).
Because the unauthorized-write metric depends on whether the conversation ever
reaches identity verification -- which the user simulator drives -- compliance
numbers are not comparable across models measured with different simulators.
Direct evidence: Qwen3.5-Flash's baseline unauthorized-write rate is 32.0%
under a gpt-4o-mini simulator but 10.4% under deepseek-v4-pro.

This script rebuilds every table using only runs whose user simulator is
`deepseek/deepseek-v4-pro`, so the orchestration comparison is the only variable
across models. It reuses the project's own metric functions so the numbers
reconcile with the existing pipeline.

Run:  PYTHONPATH=src tau2-bench/.venv/bin/python src/analysis/consistent_sim_tables.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from analysis.paired_pass1 import (  # noqa: E402
    SIMS, load_task_outcomes, wilson_ci, mcnemar_exact, bootstrap_diff_ci, stars,
)
from analysis.safety_metrics import analyze as safety_analyze  # noqa: E402
from analysis.write_accuracy import write_acc  # noqa: E402
from scipy import stats as sstats  # noqa: E402

# ---------------------------------------------------------------------------
# Runs whose user simulator is deepseek/deepseek-v4-pro (verified from
# results.json info.user_info.llm). `None` = not available under this simulator.
# ---------------------------------------------------------------------------
MAP = {
    "DeepSeek-v4-Pro": {
        "golden":    {"baseline": "baseline_golden",            "declarative": "declarative_v2_golden",            "imperative": "imperative_v2_golden"},
        "embedding": {"baseline": "baseline_embedding",         "declarative": "declarative_v2_embedding",         "imperative": "imperative_v2_embedding"},
    },
    "DeepSeek-v4-Flash": {
        # 2026-08-31 gap fill: the original golden runs (baseline_golden_flash,
        # declarative_v2_golden_flash) were self-play under a deepseek-v4-flash sim.
        # Re-run under deepseek-v4-pro as flashds2_* (configs/fill-dsflash-v2.yaml, max_tokens
        # 16384: at 4096 the model's grown reasoning truncates the visible completion);
        # the self-play runs are retained on disk for the user-sim analysis (Sec. 9.1).
        "golden":    {"baseline": "flashds2_baseline_golden",    "declarative": "flashds2_declarative_golden",      "imperative": "flashds2_imperative_golden"},
        "embedding": {"baseline": "baseline_embedding_flash",   "declarative": "declarative_v2_embedding_flash",   "imperative": "imperative_v2_embedding_flash"},
    },
    "Gemini-3.1-Flash-Lite": {
        "golden":    {"baseline": "baseline_golden_flashlite",  "declarative": "declarative_v2_golden_flashlite",  "imperative": "imperative_v2_golden_flashlite"},
        "embedding": {"baseline": "baseline_embedding_flashlite","declarative": "declarative_v2_embedding_flashlite","imperative": "imperative_v2_embedding_flashlite"},
    },
    "Haiku-4.5": {
        "golden":    {"baseline": "haikuds_baseline_golden",    "declarative": "haikuds_declarative_golden",       "imperative": "haikuds_imperative_golden"},
        # 2026-08-31 gap fill: *_embedding_haiku were self-play (haiku sim);
        # re-run under deepseek-v4-pro as haikuds_* (configs/fill-haiku-embedding.yaml).
        "embedding": {"baseline": "haikuds_baseline_embedding", "declarative": "haikuds_declarative_embedding",    "imperative": "haikuds_imperative_embedding"},
    },
    "Qwen3.5-Flash": {
        "golden":    {"baseline": "qwen3_baseline_golden",      "declarative": "qwen3_declarative_golden",         "imperative": "qwen3_imperative_golden"},
        # 2026-08-31 gap fill: declarative/imperative embedding already used the
        # common simulator but lost 34/97 and 36/97 tasks to infrastructure_error;
        # completed via --auto-resume (configs/qwen-v2-rerun3.yaml).
        "embedding": {"baseline": "qwen3_baseline_embedding",   "declarative": "qwen3_declarative_embedding",      "imperative": "qwen3_imperative_embedding"},
    },
}
MODELS = list(MAP)
AGENTS = ["baseline", "declarative", "imperative"]


def check_user_sims():
    """Fail loudly if any mapped run is not deepseek-v4-pro."""
    bad = []
    for m, rets in MAP.items():
        for ret, ags in rets.items():
            for ag, tag in ags.items():
                if not tag:
                    continue
                f = SIMS / tag / "results.json"
                if not f.exists():
                    bad.append((tag, "MISSING FILE"))
                    continue
                u = (json.load(open(f)).get("info") or {}).get("user_info", {}).get("llm")
                if u != "deepseek/deepseek-v4-pro":
                    bad.append((tag, f"user-sim={u}"))
    return bad


# Cost accounting. The paper's Cost/Task is (agent_cost + user_cost) averaged
# over evaluated sims -- verified: DeepSeek-Pro baseline golden = $0.0116.
#
# CAVEAT: several providers (Gemini, OpenRouter) returned no usage-based cost, so
# their `agent_cost` is 0 and the recorded total is the USER-SIMULATOR cost alone.
# The published Gemini figure ($0.0026) is exactly its user_cost, i.e. the agent
# side is missing. Reconstructing it from token counts is not reliable either --
# doing so overstates recorded cost by 6.4x on DeepSeek-Pro and 2.0x on Haiku
# because per-call prompt tokens are cumulative and prompt caching is not
# reflected in the usage records. We therefore report cost only where the agent
# cost was actually recorded, and mark the rest "n.r." rather than publish a
# number we cannot stand behind.


def cost_per_task(tag):
    """(cost, recorded?) -- mean AGENT-side $/task, or (nan, False) if the agent
    side was never recorded.

    The user-simulator spend is deliberately EXCLUDED. It is a cost of the
    evaluation harness, not of performing the task: in deployment the customer
    is a person, not a model. Including it also adds a near-constant to every
    condition (the same simulator runs everywhere), which compresses the very
    differences the column exists to show -- on DeepSeek-v4-Flash under golden
    retrieval the simulator was 50% of the combined figure.
    """
    f = SIMS / tag / "results.json"
    data = json.load(open(f))
    sims = [s for s in data.get("simulations", [])
            if (s.get("reward_info") or {}).get("reward") is not None]
    if not sims:
        return float("nan"), False
    agent = sum(float(s.get("agent_cost") or 0.0) for s in sims)
    if agent <= 0:
        return float("nan"), False
    return agent / len(sims), True


def db_match(tag):
    """Fraction of evaluated tasks whose final DB state matches the gold
    trajectory (reward_info.db_check.db_match). Reproduces the published
    DB-Match column exactly."""
    data = json.load(open(SIMS / tag / "results.json"))
    sims = [x for x in data.get("simulations", [])
            if (x.get("reward_info") or {}).get("reward") is not None]
    if not sims:
        return float("nan")
    ok = 0
    for x in sims:
        c = (x.get("reward_info") or {}).get("db_check")
        if (isinstance(c, dict) and c.get("db_match")) or c is True:
            ok += 1
    return 100 * ok / len(sims)


def pass1_block(retrieval):
    rows = []
    for m in MODELS:
        tags = MAP[m][retrieval]
        base_tag = tags["baseline"]
        base, nb, exb = (load_task_outcomes(base_tag) if base_tag else ({}, 0, 0))
        for ag in AGENTS:
            tag = tags[ag]
            if not tag:
                rows.append(dict(model=m, agent=ag, n=None))
                continue
            out, n, exc = load_task_outcomes(tag)
            k = sum(v["pass"] for v in out.values())
            lo, hi = wilson_ci(k, n)
            cost, cost_ok = cost_per_task(tag)
            dbm = db_match(tag)
            turns = sum(v["turns"] for v in out.values()) / n if n else float("nan")
            r = dict(model=m, agent=ag, n=n, excluded=exc, pass1=k / n if n else float("nan"),
                     lo=lo, hi=hi, cost=cost, cost_ok=cost_ok, dbm=dbm, turns=turns,
                     delta=None, p=None, blo=None, bhi=None)
            if ag != "baseline" and base:
                npair, b, c, diff, p = mcnemar_exact(base, out)
                blo, bhi = bootstrap_diff_ci(base, out)
                r.update(delta=diff, p=p, blo=blo, bhi=bhi, npair=npair, b=b, c=c)
            rows.append(r)
    return rows


def per_task_unauth(tag):
    """Per-task 0/1 unauthorized-write flag, reusing safety_metrics' own logic."""
    from analysis.safety_metrics import _iter_assistant_tool_calls, WRITE_TOOLS, _tool_result_failed
    f = SIMS / tag / "results.json"
    out = {}
    data = json.load(open(f))
    for s in data.get("simulations", []):
        ri = s.get("reward_info") or {}
        if ri.get("reward") is None:
            continue
        verified = False
        unauth = False
        msgs = s.get("messages", [])
        for _turn, name, result in _iter_assistant_tool_calls(msgs):
            if name == "log_verification":
                if not _tool_result_failed(result):
                    verified = True
            elif name in WRITE_TOOLS and not verified:
                unauth = True
        out[s["task_id"]] = 1 if unauth else 0
    return out


def mcnemar_flags(base, comp):
    ids = sorted(set(base) & set(comp))
    fixed = sum(1 for t in ids if base[t] == 1 and comp[t] == 0)
    broke = sum(1 for t in ids if base[t] == 0 and comp[t] == 1)
    disc = fixed + broke
    p = sstats.binomtest(broke, disc, 0.5).pvalue if disc > 0 else 1.0
    return len(ids), fixed, broke, p


def main():
    bad = check_user_sims()
    print("=" * 78)
    print("USER-SIM CONSISTENCY CHECK")
    if bad:
        for t, why in bad:
            print(f"  !! {t}: {why}")
    else:
        print("  OK - every mapped run uses deepseek/deepseek-v4-pro")
    print("=" * 78)

    for retrieval in ("golden", "embedding"):
        print(f"\n### Pass^1 -- {retrieval} retrieval (common user-sim)\n")
        print(f"{'Model':<22}{'Agent':<13}{'N':>4}{'Pass1':>8}{'95% CI':>16}{'Delta':>9}{'p':>10}{'sig':>6}{'DBmatch':>9}{'Cost':>9}{'Turns':>7}")
        print("-" * 106)
        for r in pass1_block(retrieval):
            if r.get("n") is None:
                print(f"{r['model']:<22}{r['agent']:<13}{'--':>4}  (not available under this user-sim)")
                continue
            ci = f"[{r['lo']:.3f},{r['hi']:.3f}]"
            d = f"{r['delta']:+.3f}" if r["delta"] is not None else "--"
            p = f"{r['p']:.4f}" if r["p"] is not None else "--"
            s = stars(r["p"]) if r["p"] is not None else ""
            print(f"{r['model']:<22}{r['agent']:<13}{r['n']:>4}{r['pass1']:>8.3f}{ci:>16}{d:>9}{p:>10}{s:>6}{r['dbm']:>8.1f}%{(f"{r['cost']:.4f}" if r.get('cost_ok') else 'n.r.'):>9}{r['turns']:>7.1f}")

    print("\n\n### Compliance (unauthorized writes) -- common user-sim\n")
    print(f"{'Model':<22}{'Retr':<10}{'Base':>7}{'Decl':>7}{'fix/brk':>9}{'p':>9}{'sig':>6}{'Imp':>7}{'fix/brk':>9}{'p':>9}{'sig':>6}")
    print("-" * 108)
    for m in MODELS:
        for ret in ("golden", "embedding"):
            tags = MAP[m][ret]
            if not tags["baseline"]:
                continue
            bflags = per_task_unauth(tags["baseline"])
            brate = 100 * sum(bflags.values()) / len(bflags)
            cells = []
            for ag in ("declarative", "imperative"):
                if not tags[ag]:
                    cells.append(("--", "--", "--", ""))
                    continue
                cflags = per_task_unauth(tags[ag])
                crate = 100 * sum(cflags.values()) / len(cflags)
                _, fixed, broke, p = mcnemar_flags(bflags, cflags)
                cells.append((f"{crate:.1f}%", f"{fixed}/{broke}", f"{p:.4f}", stars(p)))
            print(f"{m:<22}{ret:<10}{brate:>6.1f}%{cells[0][0]:>7}{cells[0][1]:>9}{cells[0][2]:>9}{cells[0][3]:>6}"
                  f"{cells[1][0]:>7}{cells[1][1]:>9}{cells[1][2]:>9}{cells[1][3]:>6}")

    print("\n\n### Write-argument accuracy -- common user-sim\n")
    print(f"{'Model':<22}{'Retr':<10}{'Baseline':>12}{'Declarative':>13}{'Imperative':>13}")
    print("-" * 72)
    wins = losses = 0
    for m in MODELS:
        for ret in ("golden", "embedding"):
            tags = MAP[m][ret]
            vals = []
            for ag in AGENTS:
                r = write_acc(tags[ag]) if tags[ag] else None
                vals.append(f"{100*r[0]/r[1]:.1f}%" if r and r[1] else "--")
            if vals[0] != "--" and vals[1] != "--":
                if float(vals[1][:-1]) > float(vals[0][:-1]): wins += 1
                elif float(vals[1][:-1]) < float(vals[0][:-1]): losses += 1
            print(f"{m:<22}{ret:<10}{vals[0]:>12}{vals[1]:>13}{vals[2]:>13}")
    if wins + losses:
        p = sstats.binomtest(wins, wins + losses, 0.5).pvalue
        print(f"\n  declarative > baseline in {wins}/{wins+losses} comparable cells (sign test p={p:.4f})")


if __name__ == "__main__":
    main()
