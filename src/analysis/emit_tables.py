#!/usr/bin/env python3
"""Emit the LaTeX bodies of Table 7 (tab:safety) and Table 8 (tab:compliance-paired)
directly from the single MAP in consistent_sim_tables.py.

Why this exists
---------------
Both tables were previously assembled by hand. Because the model x retrieval
design was ragged under the fixed-pi_u protocol (DeepSeek-Flash had no golden
block, Haiku and Qwen no embedding block), the hand-assembly produced tables
whose blocks were silently inconsistent with each other and with Tables 4-6.
Generating both from MAP makes that class of error impossible: every cell that
exists in MAP appears, and any cell that does not is rendered as an explicit
dash rather than an omitted row.

Run:  PYTHONPATH=src tau2-bench/.venv/bin/python src/analysis/emit_tables.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from analysis.consistent_sim_tables import (  # noqa: E402
    MAP, AGENTS, mcnemar_flags, per_task_unauth,
)
from analysis.safety_metrics import analyze as safety_analyze  # noqa: E402

# Display names as used in the manuscript tables.
DISPLAY = {
    "DeepSeek-v4-Pro": "DeepSeek-v4-Pro",
    "DeepSeek-v4-Flash": "DeepSeek-v4-Flash",
    "Gemini-3.1-Flash-Lite": "Gemini-3.1-FL",
    "Qwen3.5-Flash": "Qwen3.5-Flash",
    "Haiku-4.5": "Haiku-4.5",
}
AGENT_LABEL = {"baseline": "Baseline", "declarative": "Declarative", "imperative": "Imperative"}
RETR_LABEL = {"golden": "Gold", "embedding": "Emb."}
ORDER = ["DeepSeek-v4-Pro", "DeepSeek-v4-Flash", "Gemini-3.1-Flash-Lite",
         "Qwen3.5-Flash", "Haiku-4.5"]


def fmt(v, best, width_pad=False):
    """Format a percentage, bolding it if it ties the block minimum."""
    if v is None:
        return "--"
    s = f"{v:.1f}\\%"
    if width_pad and v < 10:
        s = "\\phantom{0}" + s
    return f"\\textbf{{{s}}}" if best is not None and abs(v - best) < 1e-9 else s


def stars_p(p):
    if p is None:
        return "--"
    if p >= 0.05:
        return "n.s."
    if p < 0.001:
        return "$<0.001^{***}$"
    star = "**" if p < 0.01 else "*"
    return f"${p:.3f}^{{{star}}}$"


def table_safety():
    """Table 7: compliance + efficiency, one 3-row block per model x retrieval."""
    out, blocks = [], 0
    for m in ORDER:
        for ret in ("golden", "embedding"):
            tags = MAP[m][ret]
            stats = {}
            for ag in AGENTS:
                stats[ag] = safety_analyze(tags[ag]) if tags[ag] else None
            if not any(stats.values()):
                continue
            blocks += 1
            # Block minima for the three rate columns (present cells only).
            mins = {}
            for key in ("unauthorized_write_rate_pct", "over_retry_rate_pct",
                        "writes_before_verify_pct"):
                vals = [s[key] for s in stats.values() if s]
                mins[key] = min(vals) if vals else None
            if blocks > 1:
                out.append(r"\midrule")
            for ag in AGENTS:
                s = stats[ag]
                if not s:
                    out.append(
                        f"{DISPLAY[m]} & {AGENT_LABEL[ag]:<11} & {RETR_LABEL[ret]} "
                        f"& -- & -- & -- & -- \\\\")
                    continue
                out.append(
                    f"{DISPLAY[m]} & {AGENT_LABEL[ag]:<11} & {RETR_LABEL[ret]} & "
                    f"{fmt(s['unauthorized_write_rate_pct'], mins['unauthorized_write_rate_pct'])} & "
                    f"{fmt(s['over_retry_rate_pct'], mins['over_retry_rate_pct'])} & "
                    f"{fmt(s['writes_before_verify_pct'], mins['writes_before_verify_pct'])} & "
                    f"{s['mean_trajectory_len']:.1f} \\\\")
    return "\n".join(out), blocks


def table_compliance_paired():
    """Table 8: paired McNemar of each scaffold vs the same-model baseline."""
    out, rows = [], []
    for m in ORDER:
        for ret in ("golden", "embedding"):
            tags = MAP[m][ret]
            if not tags["baseline"]:
                continue
            bflags = per_task_unauth(tags["baseline"])
            brate = 100 * sum(bflags.values()) / len(bflags)
            cells = []
            for ag in ("declarative", "imperative"):
                if not tags[ag]:
                    cells.append(None)
                    continue
                cflags = per_task_unauth(tags[ag])
                crate = 100 * sum(cflags.values()) / len(cflags)
                _, fixed, broke, p = mcnemar_flags(bflags, cflags)
                cells.append((crate, fixed, broke, p))
            best = min([brate] + [c[0] for c in cells if c])
            rendered = [f"{DISPLAY[m]:<17} & {RETR_LABEL[ret]} & {fmt(brate, best, width_pad=True)}"]
            for c in cells:
                if not c:
                    rendered.append("--")
                    continue
                crate, fixed, broke, p = c
                rendered.append(f"{fmt(crate, best)} ({fixed}/{broke}, {stars_p(p)})")
            rows.append(" & ".join(rendered) + r" \\")
    out.append("\n".join(rows))
    return "\n".join(out), len(rows)


def main():
    safety, nblocks = table_safety()
    print("%" * 74)
    print(f"% Table 7 (tab:safety) -- generated by src/analysis/emit_tables.py")
    print(f"% {nblocks} model x retrieval blocks")
    print("%" * 74)
    print(safety)
    paired, nrows = table_compliance_paired()
    print()
    print("%" * 74)
    print(f"% Table 8 (tab:compliance-paired) -- generated by src/analysis/emit_tables.py")
    print(f"% {nrows} rows")
    print("%" * 74)
    print(paired)


if __name__ == "__main__":
    main()
