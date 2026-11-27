"""Day 6: retrieval evaluation on data/eval/test_questions.json (SRS FR-E2).

Metrics over the answerable questions, for K = 1, 3, 5:
- P@K   share of the top-K chunks that are hits
- R@K   share of the question's relevant pages found in the top K (a page counts once)
- Hit@K 1 if at least one of the top-K chunks is a hit (also called success@K)
- MRR   mean of 1/rank of the first hit within the top 10 (0 if none)
A chunk is a hit if its doc_id is in relevant_doc_ids and its page is in relevant_pages[doc_id]
(exact page = primary; page ±1 reported as well, SRS section 7).
For unanswerable questions the top-1 score is recorded (input for the refusal threshold, Day 10).

Usage (from the project root):
    python -m src.retrieval.evaluate                      # TF-IDF, no filters
    python -m src.retrieval.evaluate --filters            # pass each question's category/jurisdiction
    python -m src.retrieval.evaluate --show-failures      # list questions without a hit in the top 5
Writes data/eval/results_<mode>[_filtered].json
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

from src.ingestion.registry import ROOT
from src.retrieval.corpus import CATEGORIES, JURISDICTIONS

EVAL = ROOT / "data" / "eval" / "test_questions.json"
KS = (1, 3, 5)
DEPTH = 10            # ranking depth retrieved per question (MRR@10)
METRIC_NAMES = [f"{m}@{k}" for m in ("P", "R", "Hit") for k in KS] + ["MRR"]


def load_questions(path: Path = EVAL) -> list[dict]:
    qs = json.loads(path.read_text(encoding="utf-8"))
    for q in qs:
        if q.get("answerable") and not q.get("relevant_pages"):
            raise ValueError(f"{q['qid']} is answerable but has no relevant_pages")
    return qs


def get_retriever(mode: str):
    if mode == "tfidf":
        from src.retrieval.tfidf import TfidfRetriever
        return TfidfRetriever()
    if mode == "embedding":
        from src.retrieval.embed import EmbeddingRetriever  # in-memory .npy search (ChromaDB: Day 9-10)
        return EmbeddingRetriever()
    if mode == "chroma":
        from src.retrieval.vector_store import ChromaRetriever  # same vectors, served by ChromaDB
        return ChromaRetriever()
    raise ValueError(f"unknown mode {mode!r}")


def is_hit(r: dict, relevant: dict[str, list[int]], tol: int) -> bool:
    pages = relevant.get(r["doc_id"], [])
    return any(abs(r["page"] - p) <= tol for p in pages)


def score_question(results: list[dict], relevant: dict[str, list[int]], tol: int) -> dict:
    rel_pages = {(d, p) for d, ps in relevant.items() for p in ps}
    hits = [is_hit(r, relevant, tol) for r in results]
    out = {}
    for k in KS:
        top = results[:k]
        found = {(d, p) for (d, p) in rel_pages
                 if any(r["doc_id"] == d and abs(r["page"] - p) <= tol for r in top)}
        out[f"P@{k}"] = sum(hits[:k]) / k
        out[f"R@{k}"] = len(found) / len(rel_pages)
        out[f"Hit@{k}"] = float(any(hits[:k]))
    first = next((i + 1 for i, h in enumerate(hits) if h), None)
    out["MRR"] = 1 / first if first else 0.0
    out["first_hit_rank"] = first
    return out


def mean(xs: list[float]) -> float:
    return round(sum(xs) / len(xs), 3) if xs else 0.0


def evaluate_retriever(retriever, questions: list[dict], use_filters: bool = False,
                       label: str = "") -> tuple[dict, list[dict]]:
    """Run every question through `retriever.search` and compute the metrics. Returns (summary, per_q).

    `top1_score` uses a result's `gate_score` when present (hybrid: the embedding similarity), else `score`.
    """
    per_q, latencies = [], []
    for q in questions:
        jur = q.get("jurisdiction") if use_filters and q.get("jurisdiction") in JURISDICTIONS else None
        cat = q.get("category") if use_filters and q.get("category") in CATEGORIES else None
        t = time.perf_counter()
        results = retriever.search(q["question"], k=DEPTH, jurisdiction=jur, category=cat)
        latencies.append(1000 * (time.perf_counter() - t))
        top1 = results[0].get("gate_score", results[0]["score"]) if results else 0.0
        rec = {"qid": q["qid"], "question": q["question"], "category": q.get("category"),
               "answerable": q["answerable"], "top1_score": top1,
               "top5": [{"doc_id": r["doc_id"], "page": r["page"], "section": r["section"], "score": r["score"]}
                        for r in results[:5]]}
        if q["answerable"]:
            rec["relevant_pages"] = q["relevant_pages"]
            rec["exact"] = score_question(results, q["relevant_pages"], tol=0)
            rec["pm1"] = score_question(results, q["relevant_pages"], tol=1)
        per_q.append(rec)

    ans = [r for r in per_q if r["answerable"]]
    metrics = {tol: {m: mean([r[tol][m] for r in ans]) for m in METRIC_NAMES} for tol in ("exact", "pm1")}
    by_cat = {}
    for cat in sorted({r["category"] for r in ans}):
        rs = [r for r in ans if r["category"] == cat]
        by_cat[cat] = {"n": len(rs), "Hit@5": mean([r["exact"]["Hit@5"] for r in rs]),
                       "MRR": mean([r["exact"]["MRR"] for r in rs])}
    unans = [r["top1_score"] for r in per_q if not r["answerable"]]
    ans_top1 = [r["top1_score"] for r in ans]
    ayush2_share = mean([sum(t["doc_id"] == "AYUSH-002" for t in r["top5"]) / max(len(r["top5"]), 1)
                         for r in ans if r["category"] != "ayush_regulatory"])

    summary = {
        "mode": label, "filters": use_filters, "n_questions": len(per_q), "n_answerable": len(ans),
        "n_chunks": len(retriever.chunks),
        "median_query_ms": round(statistics.median(latencies), 1),
        "hit_rule": "doc_id in relevant_doc_ids and page in relevant_pages[doc_id]; exact = same page, pm1 = page ±1",
        "metrics": metrics, "by_category_exact": by_cat,
        "top1_score": {"answerable_median": round(statistics.median(ans_top1), 3),
                       "answerable_min": round(min(ans_top1), 3),
                       "unanswerable_median": round(statistics.median(unans), 3) if unans else None,
                       "unanswerable_max": round(max(unans), 3) if unans else None},
        "ayush002_share_of_top5_for_non_ayush_questions": ayush2_share,
    }
    return summary, per_q


def run(mode: str, use_filters: bool, show_failures: bool) -> int:
    try:
        questions = load_questions()
        t0 = time.perf_counter()
        retriever = get_retriever(mode)
        build_s = time.perf_counter() - t0
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1

    summary, per_q = evaluate_retriever(retriever, questions, use_filters, mode)
    summary["build_seconds"] = round(build_s, 1)
    ans = [r for r in per_q if r["answerable"]]
    metric_names, metrics, by_cat = METRIC_NAMES, summary["metrics"], summary["by_category_exact"]
    ayush2_share = summary["ayush002_share_of_top5_for_non_ayush_questions"]
    out = ROOT / "data" / "eval" / f"results_{mode}{'_filtered' if use_filters else ''}.json"
    out.write_text(json.dumps({"summary": summary, "per_question": per_q}, indent=1, ensure_ascii=False),
                   encoding="utf-8")

    print(f"Mode: {mode}  filters: {'question category/jurisdiction' if use_filters else 'none'}  "
          f"answerable: {len(ans)}/{len(per_q)}  chunks: {len(retriever.chunks)}  "
          f"median query: {summary['median_query_ms']} ms\n")
    print(f"{'':<8}" + "".join(f"{m:>8}" for m in metric_names))
    for tol, label in (("exact", "exact"), ("pm1", "page±1")):
        print(f"{label:<8}" + "".join(f"{metrics[tol][m]:>8.3f}" for m in metric_names))
    print("\nBy category (exact): " + "  ".join(f"{c} n={v['n']} Hit@5={v['Hit@5']:.2f} MRR={v['MRR']:.2f}"
                                                for c, v in by_cat.items()))
    t1 = summary["top1_score"]
    print(f"Top-1 score: answerable median {t1['answerable_median']} (min {t1['answerable_min']}), "
          f"unanswerable median {t1['unanswerable_median']} (max {t1['unanswerable_max']})")
    print(f"AYUSH-002 share of top-5 for non-AYUSH questions: {ayush2_share:.0%}")
    if show_failures:
        print("\nNo exact hit in top 5:")
        for r in ans:
            if not r["exact"]["Hit@5"]:
                got = ", ".join(f"{t['doc_id']} p.{t['page']}" for t in r["top5"])
                near = " (±1 hit)" if r["pm1"]["Hit@5"] else ""
                print(f"  {r['qid']}{near} want {r['relevant_pages']} | got {got}")
    print(f"\n-> {out.relative_to(ROOT)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Evaluate retrieval on the eval set")
    ap.add_argument("--mode", default="tfidf", choices=["tfidf", "embedding", "chroma"])
    ap.add_argument("--filters", action="store_true", help="use each question's category/jurisdiction as filters")
    ap.add_argument("--show-failures", action="store_true")
    args = ap.parse_args(argv)
    return run(args.mode, args.filters, args.show_failures)


if __name__ == "__main__":
    sys.exit(main())
