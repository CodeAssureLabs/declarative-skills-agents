#!/usr/bin/env python3
"""Write-argument accuracy per condition (Table `tab:actions`).

Fraction of gold write-type action-checks whose arguments matched (action_match),
aggregated over all evaluable sims in a condition. Matches the co-author's
condition-summary definition and reproduces the paper's DeepSeek-Pro numbers
(e.g. baseline golden 412/571 = 72.2%).

Usage: PYTHONPATH=src python3 -m analysis.write_accuracy
"""
from __future__ import annotations
import json
from pathlib import Path

SIMS = Path(__file__).resolve().parents[2] / "tau2-bench" / "data" / "simulations"

CELLS = {
    "DeepSeek-v4-Pro":   ("baseline_golden", "declarative_v2_golden", "imperative_v2_golden",
                          "baseline_embedding", "declarative_v2_embedding", "imperative_v2_embedding"),
    "DeepSeek-v4-Flash": ("baseline_golden_flash", "declarative_v2_golden_flash", "imperative_v2_golden_flash",
                          "baseline_embedding_flash", "declarative_v2_embedding_flash", "imperative_v2_embedding_flash"),
    "Gemini-3.1-FL":     ("baseline_golden_flashlite", "declarative_v2_golden_flashlite", "imperative_v2_golden_flashlite",
                          "baseline_embedding_flashlite", "declarative_v2_embedding_flashlite", "imperative_v2_embedding_flashlite"),
    "Haiku-4.5":         ("baseline_golden_haiku", "declarative_v2_golden_haiku", "imperative_v2_golden_haiku",
                          "baseline_embedding_haiku", "declarative_v2_embedding_haiku", "imperative_v2_embedding_haiku"),
    "Qwen3.5-Flash":     ("qwenflash_baseline_golden", "qwenflash_declarative_golden", None,
                          "qwenflash_baseline_embedding", "qwenflash_declarative_embedding", None),
}


def write_acc(cond):
    if cond is None:
        return None
    f = SIMS / cond / "results.json"
    if not f.exists():
        return None
    match = tot = 0
    for s in json.load(open(f))["simulations"]:
        ri = s.get("reward_info")
        if ri is None or ri.get("reward") is None:
            continue
        for a in (ri.get("action_checks") or []):
            if a.get("tool_type") == "write":
                tot += 1
                match += 1 if a.get("action_match") else 0
    return (match, tot)


def main():
    print(f"{'Model':16} {'Retr':4} {'Baseline':>10} {'Declarative':>12} {'Imperative':>12}")
    d_gt_b = d_tot = i_lt_b = i_tot = 0
    for m, (bg, dg, ig, be, de, ie) in CELLS.items():
        for retr, (b, d, i) in [("gold", (bg, dg, ig)), ("emb", (be, de, ie))]:
            rb, rd, ri = write_acc(b), write_acc(d), write_acc(i)
            fb = rb[0] / rb[1] if rb and rb[1] else float("nan")
            fd = rd[0] / rd[1] if rd and rd[1] else float("nan")
            fi = ri[0] / ri[1] if ri and ri[1] else float("nan")
            print(f"{m:16} {retr:4} {fb:>9.1%} {fd:>11.1%} {fi:>11.1%}" if ri else
                  f"{m:16} {retr:4} {fb:>9.1%} {fd:>11.1%} {'--':>11}")
            if rd and rb:
                d_tot += 1
                d_gt_b += 1 if fd > fb else 0
            if ri and rb:
                i_tot += 1
                i_lt_b += 1 if fi < fb else 0
    print(f"\nDeclarative > baseline in {d_gt_b}/{d_tot} cells; Imperative < baseline in {i_lt_b}/{i_tot} cells.")


if __name__ == "__main__":
    main()
