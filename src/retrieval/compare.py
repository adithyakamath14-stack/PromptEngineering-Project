"""Day 10: compare retrieval configurations on the eval set -> data/eval/results_compare.json (Gate G2).

Configurations (all without filters, exact-page hits, every answerable question of the evaluation set):
    tfidf            TF-IDF baseline
    bge              BAAI/bge-small-en-v1.5 embeddings (data/processed/, canonical)
    hybrid_bge       RRF(tfidf, bge)        (the default search mode)
    minilm, hybrid_minilm   only if data/processed/minilm/ matches the current chunks
Also: per-question wins/losses against TF-IDF (rank of first hit) and, for each configuration, how many
answerable questions are kept / unanswerable refused at candidate relevance thresholds.

Usage:  python -m src.retrieval.compare
"""
from __future__ import annotations

import json
import sys
import time

from src.ingestion.registry import ROOT
from src.retrieval.evaluate import evaluate_retriever, load_questions

OUT = ROOT / "data" / "eval" / "results_compare.json"
MINILM_DIR = ROOT / "data" / "processed" / "minilm"


def build_configs() -> dict:
    """bge-small is the canonical model (data/processed/). MiniLM is compared only if its vectors in
    data/processed/minilm/ match the current chunks (rebuild them with `embed --model ... --out-dir`)."""
    from src.retrieval.embed import EmbeddingRetriever
    from src.retrieval.search import HybridRetriever
    from src.retrieval.tfidf import TfidfRetriever
    tfidf = TfidfRetriever()
    bge = EmbeddingRetriever()
    cfg = {"tfidf": tfidf, "bge": bge, "hybrid_bge": HybridRetriever(tfidf, bge)}
    try:
        minilm = EmbeddingRetriever(MINILM_DIR, model=None)
        cfg.update(minilm=minilm, hybrid_minilm=HybridRetriever(tfidf, minilm))
    except (FileNotFoundError, ValueError) as e:
        print(f"[INFO] MiniLM configurations skipped: {e}", file=sys.stderr)
    return cfg


def threshold_table(per_q: list[dict]) -> list[dict]:
    """For thresholds at every observed gate score: answerable kept, answerable-with-hit kept, unanswerable refused."""
    ans = [r for r in per_q if r["answerable"]]
    una = [r for r in per_q if not r["answerable"]]
    rows = []
    for t in sorted({0.0, *[r["top1_score"] for r in per_q]}):
        rows.append({"threshold": round(t, 4),
                     "answerable_kept": sum(r["top1_score"] >= t for r in ans),
                     "answerable_with_hit_kept": sum(r["top1_score"] >= t and r["exact"]["Hit@5"] > 0 for r in ans),
                     "unanswerable_refused": sum(r["top1_score"] < t for r in una),
                     "n_answerable": len(ans), "n_unanswerable": len(una)})
    return rows


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        questions = load_questions()
        configs = build_configs()
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1

    summaries, perq = {}, {}
    for name, r in configs.items():
        t = time.perf_counter()
        summaries[name], perq[name] = evaluate_retriever(r, questions, use_filters=False, label=name)
        summaries[name]["eval_seconds"] = round(time.perf_counter() - t, 1)

    base = {r["qid"]: r for r in perq["tfidf"] if r["answerable"]}
    wins = {}
    for name, rows in perq.items():
        if name == "tfidf":
            continue
        w, losses = [], []
        for r in rows:
            if not r["answerable"]:
                continue
            a, b = base[r["qid"]]["exact"]["first_hit_rank"], r["exact"]["first_hit_rank"]
            a5, b5 = a is not None and a <= 5, b is not None and b <= 5
            if b5 and not a5:
                w.append(r["qid"])
            elif a5 and not b5:
                losses.append(r["qid"])
        wins[name] = {"hit5_gained_vs_tfidf": w, "hit5_lost_vs_tfidf": losses}

    n_answerable = next(iter(summaries.values()))["n_answerable"]
    result = {"created": time.strftime("%Y-%m-%d %H:%M:%S"),
              "setting": f"no filters, exact page, {n_answerable} answerable",
              "summary": summaries, "wins_losses_vs_tfidf": wins,
              "thresholds": {name: threshold_table(rows) for name, rows in perq.items()},
              "per_question_first_hit_rank": {r["qid"]: {n: next(x for x in perq[n] if x["qid"] == r["qid"])
                                                         .get("exact", {}).get("first_hit_rank") for n in perq}
                                              for r in perq["tfidf"] if r["answerable"]}}
    OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")

    show = ["Hit@1", "Hit@3", "Hit@5", "R@5", "P@5", "MRR"]
    print(f"{'config':<15}" + "".join(f"{m:>8}" for m in show) + f"{'±1 Hit@5':>10}{'ms':>7}")
    for name, s in summaries.items():
        print(f"{name:<15}" + "".join(f"{s['metrics']['exact'][m]:>8.3f}" for m in show)
              + f"{s['metrics']['pm1']['Hit@5']:>10.3f}{s['median_query_ms']:>7.0f}")
    print("\nvs TF-IDF (Hit@5):")
    for name, wl in wins.items():
        print(f"  {name:<15} gained {wl['hit5_gained_vs_tfidf']}  lost {wl['hit5_lost_vs_tfidf']}")
    print("\nGate score (top-1) answerable median/min vs unanswerable median/max:")
    for name, s in summaries.items():
        t = s["top1_score"]
        print(f"  {name:<15} {t['answerable_median']:.3f}/{t['answerable_min']:.3f}  vs  "
              f"{t['unanswerable_median']:.3f}/{t['unanswerable_max']:.3f}")
    print(f"\n-> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
