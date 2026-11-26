#!/usr/bin/env python3
"""Build the length-matched placebo block for BaselineLengthPlacebo (Reviewer 1, point 2).

Draws knowledge-base documents that (a) no task lists in required_documents and (b) contain
no procedural language or tool names, in a fixed random order (seed 300), until the block
reaches the character length of the DeclarativeAgent's skill block. Matching characters
matches length under any tokenizer to within a few percent.

Run:  PYTHONPATH=src:tau2-bench/src tau2-bench/.venv/bin/python scripts/build_placebo.py
"""
import glob
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOM = ROOT / "tau2-bench/data/tau2/domains/banking_knowledge"
OUT = ROOT / "src/skills/placebo/placebo-reference.md"
PROCEDURAL = re.compile(r"_\d{4}\b|\bsteps?\b|procedure|must|verif|log_|tool|eligib|require", re.I)


def skill_block_chars():
    from agents.declarative_agent import DeclarativeAgent
    a = DeclarativeAgent.__new__(DeclarativeAgent)
    a.skills_dir, a.skills_pattern = ROOT / "src/skills", "*-v2.md"
    return len(a._load_skills())


def main():
    required = set()
    for f in glob.glob(str(DOM / "tasks/task_*.json")):
        required |= set(json.load(open(f)).get("required_documents") or [])
    docs = [json.load(open(f)) for f in sorted(glob.glob(str(DOM / "documents/*.json")))]
    pool = [d for d in docs if d["id"] not in required
            and not PROCEDURAL.search(d["content"] + d.get("title", ""))]
    random.Random(300).shuffle(pool)
    target, parts, n = skill_block_chars(), [], 0
    sep = "\n\n---\n\n"
    for d in pool:
        part = f"## REFERENCE: {d.get('title', d['id'])}\n\n{d['content'].strip()}"
        if n + len(part) + len(sep) > target:
            continue
        parts.append(part)
        n += len(part) + len(sep)
    text = sep.join(parts)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
    print(f"target {target} chars, placebo {len(text)} chars ({len(parts)} documents) -> {OUT}")
    print("documents:", ", ".join(d for d in [p.split('\n')[0][14:] for p in parts]))


if __name__ == "__main__":
    main()
