"""Phase 2: choose the semantic cache threshold (docs/PHASE2_PRUNING_LOG.md section 5.4).

Uses the real bge model, question against question, as the cache does.
  Must miss: every pair of different evaluation questions (81 questions -> 3,240 pairs), except pairs listed in
             SAME_INTENT (two eval questions that ask the same thing). A pair counts as a false hit at a
             threshold if its similarity reaches it AND its legal references and numbers match (the cache's
             other rules); jurisdiction is ignored here, which is stricter than the cache.
  Should hit: the reworded questions in data/eval/paraphrases.csv (written by the team, not by an LLM), and the
             SAME_INTENT pairs.
  Cases:     data/eval/semcache_cases.csv, written by Claude and reported separately (never counted as a hit rate):
             "guard" pairs differ only in a section, rule, form or number and must never be reused; "demo" pairs
             are the rewordings used to show the cache in the app.

    python scripts/tune_semcache.py               # table for thresholds 0.80-0.98, closest pairs
    python scripts/plot_semcache.py               # then the chart: docs/img/semcache_validation.svg
Writes data/eval/semcache_threshold.json.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.rag.semantic_cache import legal_refs, numbers  # noqa: E402
from src.retrieval.embed import load_model, model_name  # noqa: E402

QUESTIONS = ROOT / "data" / "eval" / "test_questions.json"
PARAPHRASES = ROOT / "data" / "eval" / "paraphrases.csv"
CASES = ROOT / "data" / "eval" / "semcache_cases.csv"
OUT = ROOT / "data" / "eval" / "semcache_threshold.json"
THRESHOLDS = [round(0.80 + 0.01 * i, 2) for i in range(19)]
SAME_INTENT = {("Q38", "Q66")}     # both ask the GST rate on Ayurvedic medicines
CHOSEN = 0.92                      # SEMCACHE_THRESHOLD default in backend/app/main.py
NEAR = 0.70                        # different-question pairs from here up are kept one by one (for the chart)


def guards_match(a: str, b: str) -> bool:
    return legal_refs(a) == legal_refs(b) and numbers(a) == numbers(b)


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--top", type=int, default=15, help="closest different-question pairs to print")
    args = ap.parse_args()

    qs = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    paras = []
    if PARAPHRASES.exists():
        with PARAPHRASES.open(encoding="utf-8-sig", newline="") as f:
            paras = [p for p in csv.DictReader(f) if (p.get("paraphrase") or "").strip()]
    model = load_model(model_name())
    enc = lambda texts: model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)  # noqa: E731
    vec = enc([q["question"] for q in qs])
    sim = vec @ vec.T

    negatives, same = [], []
    for i, j in combinations(range(len(qs)), 2):
        a, b = qs[i], qs[j]
        row = {"a": a["qid"], "b": b["qid"], "similarity": round(float(sim[i, j]), 4),
               "guards_match": guards_match(a["question"], b["question"])}
        (same if (a["qid"], b["qid"]) in SAME_INTENT else negatives).append(row)
    by_qid = {q["qid"]: q["question"] for q in qs}
    positives = [{"qid": p["qid"], "source": "paraphrases.csv", "author": p.get("written_by", ""),
                  "guards_match": guards_match(by_qid[p["qid"]], p["paraphrase"])} for p in paras]
    if paras:
        pv = enc([p["paraphrase"] for p in paras])
        ov = enc([by_qid[p["qid"]] for p in paras])
        for row, s in zip(positives, (pv * ov).sum(axis=1), strict=True):
            row["similarity"] = round(float(s), 4)
    positives += [{"qid": f"{r['a']}~{r['b']}", "source": "SAME_INTENT", "similarity": r["similarity"],
                   "guards_match": r["guards_match"]} for r in same]

    table = []
    for t in THRESHOLDS:
        table.append({"threshold": t,
                      "false_hits": sum(r["similarity"] >= t and r["guards_match"] for r in negatives),
                      "false_hits_without_guards": sum(r["similarity"] >= t for r in negatives),
                      "true_hits": sum(r["similarity"] >= t and r["guards_match"] for r in positives),
                      "positives": len(positives)})
    print(f"{len(qs)} questions, {len(negatives)} different-question pairs, {len(positives)} same-meaning pairs "
          f"({len(paras)} from paraphrases.csv)\n")
    print("threshold  false hits (with guards / similarity only)  true hits")
    for r in table:
        print(f"  {r['threshold']:.2f}     {r['false_hits']:4d} / {r['false_hits_without_guards']:4d}"
              f"                          {r['true_hits']}/{r['positives']}")
    print("\nclosest different-question pairs:")
    for r in sorted(negatives, key=lambda r: -r["similarity"])[:args.top]:
        print(f"  {r['similarity']:.3f}  guards {'match' if r['guards_match'] else 'differ'}  "
              f"{r['a']}: {by_qid[r['a']][:60]}\n{'':24}{r['b']}: {by_qid[r['b']][:60]}")
    if positives:
        print("\nsame-meaning pairs, lowest similarity first:")
        for r in sorted(positives, key=lambda r: r["similarity"]):
            print(f"  {r['similarity']:.3f}  guards {'match' if r['guards_match'] else 'differ'}  {r['qid']}")
    cases = []
    if CASES.exists():
        with CASES.open(encoding="utf-8-sig", newline="") as f:
            cases = list(csv.DictReader(f))
    if cases:
        ca = enc([c["question_a"] for c in cases])
        cb = enc([c["question_b"] for c in cases])
        for c, s in zip(cases, (ca * cb).sum(axis=1), strict=True):
            c["similarity"] = round(float(s), 4)
            c["guards_match"] = guards_match(c["question_a"], c["question_b"])
            c["reused"] = c["similarity"] >= CHOSEN and c["guards_match"]
        print(f"\ncases at threshold {CHOSEN} (written by Claude; not a hit rate):")
        for c in cases:
            print(f"  {c['kind']:5}  {c['similarity']:.3f}  guards {'match ' if c['guards_match'] else 'differ'}  "
                  f"{'REUSED' if c['reused'] else 'not reused':10}  {c['question_b'][:60]}")
    sims = sorted((r["similarity"] for r in negatives), reverse=True)
    OUT.write_text(json.dumps({
        "model": model_name(), "chosen_threshold": CHOSEN, "same_intent": sorted(map(list, SAME_INTENT)),
        "table": table, "positives": positives,
        "negatives": {"count": len(negatives), "max": sims[0] if sims else None, "near_from": NEAR,
                      "below_near": sum(s < NEAR for s in sims),
                      "near": sorted((r for r in negatives if r["similarity"] >= NEAR),
                                     key=lambda r: -r["similarity"])},
        "cases": cases,
        "closest_negatives": sorted(negatives, key=lambda r: -r["similarity"])[:50]}, indent=1), encoding="utf-8")
    print(f"\nwritten: {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
