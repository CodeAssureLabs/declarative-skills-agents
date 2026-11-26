#!/usr/bin/env python3
"""Retrieval quality reconstructed from the logged KB_search traces.

Every embedding-retrieval run stores, in results.json, each KB_search query the
agent issued and the ranked list of document IDs the retriever returned (top_k=10,
the tau2 PipelineSpec default; whole documents, `content` field only, no chunking).
The task's gold documents are its `required_documents` -- exactly the set that
golden retrieval places in the system prompt (banking_knowledge/retrieval.py).

Part A (logged): per run x task -- #searches, gold recall over everything
retrieved (and at rank <= 1/3/5 per query), first gold hit turn, any-hit.
Part B (mechanism): does the declarative-vs-baseline paired Pass^1 difference
concentrate in low-recall tasks? Do declarative agents search differently?
Part C (offline counterfactual): replay the logged baseline queries (fixed search
procedure) through other retrievers over the same KB; gold recall@k.

No LLM API calls. Run: PYTHONPATH=src python3 src/analysis/retrieval_quality.py
"""
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))
from analysis.consistent_sim_tables import MAP  # noqa: E402
from analysis.paired_pass1 import SIMS, load_task_outcomes  # noqa: E402

DOMAIN = ROOT / "tau2-bench/data/tau2/domains/banking_knowledge"
OUT_MD = ROOT / "results/retrieval_quality.md"
OUT_CSV = ROOT / "results/retrieval_quality.csv"
ID_RE = re.compile(r"^\s*ID: (\S+)", re.M)
AGENTS = ["baseline", "declarative", "imperative"]
rng = np.random.default_rng(0)


def load_kb():
    docs = {}
    for f in (DOMAIN / "documents").glob("*.json"):
        d = json.load(open(f))
        docs[d["id"]] = d
    title2id = {d["title"]: i for i, d in docs.items()}
    gold = {}
    for t in json.load(open(DOMAIN / "tasks.json")):
        gold[t["id"]] = {r if r in docs else title2id[r] for r in t["required_documents"]}
    return docs, gold


def parse_run(tag, gold):
    """{task_id: {'n_search', 'queries', 'recall', 'r@1','r@3','r@5', 'any', 'first_hit_turn'}}"""
    data = json.load(open(SIMS / tag / "results.json"))
    out = {}
    for s in data["simulations"]:
        if (s.get("reward_info") or {}).get("reward") is None:
            continue
        tid, g = s["task_id"], gold[s["task_id"]]
        pending, queries, hits = {}, [], {1: set(), 3: set(), 5: set(), 10: set()}
        first_hit, a_turn = None, 0
        for m in s["messages"]:
            if m.get("role") == "assistant":
                a_turn += 1
                for tc in m.get("tool_calls") or []:
                    if tc["name"] == "KB_search":
                        pending[tc["id"]] = (tc["arguments"].get("query", ""), a_turn)
            elif m.get("role") == "tool" and m.get("id") in pending:
                q, turn = pending.pop(m["id"])
                ids = ID_RE.findall(m.get("content") or "")
                queries.append((q, ids))
                for k in hits:
                    hits[k] |= set(ids[:k]) & g
                if first_hit is None and set(ids) & g:
                    first_hit = turn
        n = len(g)
        out[tid] = {
            "n_search": len(queries), "queries": queries,
            "r@1": len(hits[1]) / n, "r@3": len(hits[3]) / n, "r@5": len(hits[5]) / n,
            "recall": len(hits[10]) / n, "any": int(bool(hits[10])),
            "first_hit_turn": first_hit,
        }
    return out


def boot_ci(x, B=5000):
    x = np.asarray(x, float)
    if len(x) == 0:
        return (np.nan, np.nan)
    bs = [rng.choice(x, len(x)).mean() for _ in range(B)]
    return tuple(np.percentile(bs, [2.5, 97.5]))


def main():
    docs, gold = load_kb()
    md, rows = [], []
    md.append("# Retrieval quality reconstructed from logged KB_search traces\n")
    md.append("Gold documents = each task's `required_documents` (the set golden retrieval injects; "
              f"mean {np.mean([len(v) for v in gold.values()]):.1f} per task). KB = {len(docs)} whole "
              "documents (content field, no chunking); top_k = 10 per KB_search call (tau2 default, "
              "verified: every logged call returned 10 IDs). Recall@k = fraction of the task's gold docs "
              "that appeared at rank <= k in *any* of the agent's queries. Only evaluable (rewarded) "
              "trajectories are included.\n")

    # ---------------- Part A ----------------
    parsed = {}
    md.append("## A. Logged retrieval quality (embedding retrieval, all-MiniLM-L6-v2)\n")
    md.append("| Model | Agent | N | Searches/task | Recall@1 | Recall@3 | Recall@5 | Recall@10 | Any gold hit | Median first-hit turn |")
    md.append("|---|---|---|---|---|---|---|---|---|---|")
    for model, rets in MAP.items():
        for ag in AGENTS:
            p = parse_run(rets["embedding"][ag], gold)
            parsed[(model, ag)] = p
            v = list(p.values())
            fh = [x["first_hit_turn"] for x in v if x["first_hit_turn"] is not None]
            r = dict(model=model, agent=ag, n=len(v),
                     searches=np.mean([x["n_search"] for x in v]),
                     r1=np.mean([x["r@1"] for x in v]), r3=np.mean([x["r@3"] for x in v]),
                     r5=np.mean([x["r@5"] for x in v]), r10=np.mean([x["recall"] for x in v]),
                     any=np.mean([x["any"] for x in v]),
                     first_hit=float(np.median(fh)) if fh else float("nan"))
            rows.append(r)
            md.append(f"| {model} | {ag} | {r['n']} | {r['searches']:.1f} | {r['r1']:.3f} | {r['r3']:.3f} | "
                      f"{r['r5']:.3f} | {r['r10']:.3f} | {r['any']:.2f} | {r['first_hit']:.0f} |")
    md.append("")

    # ---------------- Part B ----------------
    md.append("## B. Mechanism: does search behaviour / recall explain the interaction?\n")
    md.append("### B1. Declarative minus baseline, paired on shared tasks\n")
    md.append("| Model | Agent | N shared | Delta searches/task [95% CI] | Delta recall@10 [95% CI] |")
    md.append("|---|---|---|---|---|")
    pooled = {"declarative": ([], []), "imperative": ([], [])}
    for model in MAP:
        for ag in ("declarative", "imperative"):
            b, s = parsed[(model, "baseline")], parsed[(model, ag)]
            sh = sorted(set(b) & set(s))
            ds = [s[t]["n_search"] - b[t]["n_search"] for t in sh]
            dr = [s[t]["recall"] - b[t]["recall"] for t in sh]
            pooled[ag][0].extend(ds); pooled[ag][1].extend(dr)
            lo, hi = boot_ci(ds); lo2, hi2 = boot_ci(dr)
            md.append(f"| {model} | {ag} | {len(sh)} | {np.mean(ds):+.2f} [{lo:+.2f}, {hi:+.2f}] | "
                      f"{np.mean(dr):+.3f} [{lo2:+.3f}, {hi2:+.3f}] |")
    for ag, (ds, dr) in pooled.items():
        lo, hi = boot_ci(ds); lo2, hi2 = boot_ci(dr)
        md.append(f"| *Pooled* | {ag} | {len(ds)} | {np.mean(ds):+.2f} [{lo:+.2f}, {hi:+.2f}] | "
                  f"{np.mean(dr):+.3f} [{lo2:+.3f}, {hi2:+.3f}] |")
    md.append("")

    md.append("### B2. Declarative-vs-baseline Pass^1 difference (embedding) stratified by the "
              "*baseline* run's recall@10 on that task\n")
    md.append("Stratifying on the baseline's recall avoids conditioning on a post-treatment variable "
              "of the scaffolded run. Strata are terciles of baseline recall pooled over models.\n")
    allb = [parsed[(m, "baseline")][t]["recall"] for m in MAP for t in parsed[(m, "baseline")]]
    cuts = np.quantile(allb, [1 / 3, 2 / 3])
    md.append(f"Tercile cut points: {cuts[0]:.2f}, {cuts[1]:.2f}.\n")
    md.append("| Agent | Baseline recall stratum | N (model x task) | Scaffold Pass^1 | Baseline Pass^1 | Delta [95% CI] |")
    md.append("|---|---|---|---|---|---|")
    reg = {}
    for ag in ("declarative", "imperative"):
        strata = defaultdict(list)
        xs, ys = [], []
        for model, rets in MAP.items():
            ob = load_task_outcomes(rets["embedding"]["baseline"])[0]
            os_ = load_task_outcomes(rets["embedding"][ag])[0]
            b = parsed[(model, "baseline")]
            for t in set(ob) & set(os_) & set(b):
                rec = b[t]["recall"]
                st = "low" if rec <= cuts[0] else ("mid" if rec <= cuts[1] else "high")
                strata[st].append((os_[t]["pass"], ob[t]["pass"]))
                xs.append(rec); ys.append(os_[t]["pass"] - ob[t]["pass"])
        for st in ("low", "mid", "high"):
            v = np.array(strata[st], float)
            if len(v) == 0:
                continue
            d = v[:, 0] - v[:, 1]
            lo, hi = boot_ci(d)
            md.append(f"| {ag} | {st} | {len(v)} | {v[:,0].mean():.3f} | {v[:,1].mean():.3f} | "
                      f"{d.mean():+.3f} [{lo:+.3f}, {hi:+.3f}] |")
        xs, ys = np.array(xs), np.array(ys)
        slope = np.polyfit(xs, ys, 1)[0]
        bs = []
        for _ in range(5000):
            i = rng.integers(0, len(xs), len(xs))
            bs.append(np.polyfit(xs[i], ys[i], 1)[0])
        reg[ag] = (slope, *np.percentile(bs, [2.5, 97.5]), len(xs))
    md.append("")
    md.append("OLS slope of the paired outcome difference (scaffold - baseline, in {-1,0,1}) on baseline recall@10:\n")
    for ag, (s, lo, hi, n) in reg.items():
        md.append(f"- {ag}: slope {s:+.3f} [{lo:+.3f}, {hi:+.3f}] (N={n}); a negative slope means the "
                  "scaffold helps more where the baseline's retrieval was poor.")
    md.append("")

    # Pass^1 conditional on whether gold was ever retrieved (descriptive)
    md.append("### B3. Pass^1 conditional on retrieval success (descriptive, pooled over models)\n")
    md.append("| Agent | Recall@10 = 1 | 0 < Recall@10 < 1 | Recall@10 = 0 |")
    md.append("|---|---|---|---|")
    for ag in AGENTS:
        g = defaultdict(list)
        for model, rets in MAP.items():
            o = load_task_outcomes(rets["embedding"][ag])[0]
            for t, x in parsed[(model, ag)].items():
                if t in o:
                    k = "full" if x["recall"] == 1 else ("none" if x["recall"] == 0 else "partial")
                    g[k].append(o[t]["pass"])
        md.append(f"| {ag} | " + " | ".join(
            f"{np.mean(g[k]):.3f} (n={len(g[k])})" if g[k] else "--" for k in ("full", "partial", "none")) + " |")
    md.append("")

    # ---------------- Part C ----------------
    md.append("## C. Offline counterfactual: same logged queries, different retrievers\n")
    queries = defaultdict(set)  # query -> tasks it was issued for (baseline embedding runs)
    logged_rank = {}
    for model in MAP:
        for t, x in parsed[(model, "baseline")].items():
            for q, ids in x["queries"]:
                queries[q].add(t)
                logged_rank.setdefault(q, ids)
    qlist = sorted(queries)
    doc_ids = sorted(docs)
    texts = [docs[i]["content"] for i in doc_ids]
    md.append(f"{len(qlist)} distinct queries from the five baseline embedding runs; each query is scored "
              "against the gold set of the task(s) it was issued in. Per-query recall@k = fraction of "
              "that task's gold docs in the top k; task-level recall@k = union over the task's queries "
              "(as in Part A, averaged over model x task).\n")

    def rank_with(name):
        if name == "bm25":
            from rank_bm25 import BM25Okapi
            tok = lambda s: re.findall(r"\w+", s.lower())
            bm = BM25Okapi([tok(t) for t in texts])
            return [list(np.argsort(-bm.get_scores(tok(q)))[:10]) for q in qlist]
        from sentence_transformers import SentenceTransformer
        m = SentenceTransformer(name)
        qp, dp = "", ""
        if "e5" in name:
            qp, dp = "query: ", "passage: "
        if "bge" in name:
            qp = "Represent this sentence for searching relevant passages: "
        D = m.encode([dp + t for t in texts], normalize_embeddings=True, batch_size=32, show_progress_bar=False)
        Q = m.encode([qp + q for q in qlist], normalize_embeddings=True, batch_size=64, show_progress_bar=False)
        S = Q @ D.T
        return [list(np.argsort(-S[i])[:10]) for i in range(len(qlist))]

    retrievers = ["all-MiniLM-L6-v2", "bm25", "BAAI/bge-small-en-v1.5", "intfloat/e5-base-v2",
                  "BAAI/bge-base-en-v1.5"]
    md.append("| Retriever | Per-query R@1 | R@3 | R@5 | R@10 | Task-level R@5 | Task-level R@10 | Any-hit@10 |")
    md.append("|---|---|---|---|---|---|---|---|")
    sanity = None
    for name in retrievers:
        try:
            ranks = rank_with(name)
        except Exception as e:  # noqa: BLE001
            md.append(f"| {name} | failed: {type(e).__name__} | | | | | | |")
            continue
        ranked_ids = {q: [doc_ids[j] for j in r] for q, r in zip(qlist, ranks)}
        if name == "all-MiniLM-L6-v2":
            sanity = np.mean([set(ranked_ids[q]) == set(logged_rank[q]) for q in qlist])
        pq = {k: [] for k in (1, 3, 5, 10)}
        for q in qlist:
            for t in queries[q]:
                g = gold[t]
                for k in pq:
                    pq[k].append(len(set(ranked_ids[q][:k]) & g) / len(g))
        tl5, tl10, anyh = [], [], []
        for model in MAP:
            for t, x in parsed[(model, "baseline")].items():
                g = gold[t]
                u5 = set().union(*[set(ranked_ids[q][:5]) for q, _ in x["queries"]]) if x["queries"] else set()
                u10 = set().union(*[set(ranked_ids[q][:10]) for q, _ in x["queries"]]) if x["queries"] else set()
                tl5.append(len(u5 & g) / len(g)); tl10.append(len(u10 & g) / len(g)); anyh.append(int(bool(u10 & g)))
        md.append(f"| {name} | {np.mean(pq[1]):.3f} | {np.mean(pq[3]):.3f} | {np.mean(pq[5]):.3f} | "
                  f"{np.mean(pq[10]):.3f} | {np.mean(tl5):.3f} | {np.mean(tl10):.3f} | {np.mean(anyh):.3f} |")
        rows.append(dict(model="replay", agent=name, n=len(qlist), r1=np.mean(pq[1]), r3=np.mean(pq[3]),
                         r5=np.mean(pq[5]), r10=np.mean(pq[10]), any=np.mean(anyh)))
    md.append("")
    if sanity is not None:
        md.append(f"Sanity check: the replayed all-MiniLM-L6-v2 top-10 set matches the logged top-10 set "
                  f"for {sanity:.1%} of queries.\n")

    OUT_MD.write_text("\n".join(md) + "\n")
    keys = sorted({k for r in rows for k in r})
    with open(OUT_CSV, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print("\n".join(md))


if __name__ == "__main__":
    main()
