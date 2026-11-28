"""Day 12 / Day 20: run a fixed question set end to end and write a review sheet for humans.

    python scripts/manual_check.py                  # default 15-question Day 12 set
    python scripts/manual_check.py --out day20      # different output name

Writes data/eval/manual_check_<name>.json (machine-readable) and .md (review sheet: answer, citations and
the full text of every cited page, plus automatic flags). The reviewer fills in the verdict columns:
correct (Y/P/N), citations support claims (Y/P/N), refusal correct (Y/N/-).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.rag.citations import check, parse_citations  # noqa: E402
from src.rag.pipeline import answer  # noqa: E402
from src.retrieval.search import search  # noqa: E402

DAY12_SET = [
    # (id, question, expected)  expected: "answer" or "refuse"
    ("Q01", None, "answer"), ("Q02", None, "answer"), ("Q03", None, "answer"), ("Q05", None, "answer"),
    ("Q06", None, "answer"), ("Q08", None, "answer"), ("Q16", None, "answer"), ("Q25", None, "answer"),
    ("Q31", None, "answer"), ("Q33", None, "answer"),
    ("Q13", None, "refuse"), ("Q36", None, "refuse"), ("Q39", None, "refuse"),
    ("TRAP1", "What does Section 3(z) of the Patents Act, 1970 say about traditional knowledge?", "refuse"),
    ("TRAP2", "Under Rule 999 of the Drugs Rules, 1945, what fee is charged for an Ayurvedic manufacturing "
              "licence?", "refuse"),
]


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="day12")
    args = ap.parse_args()
    evalq = {q["qid"]: q for q in json.loads((ROOT / "data/eval/test_questions.json").read_text(encoding="utf-8"))}

    rows = []
    for qid, text, expected in DAY12_SET:
        q = text or evalq[qid]["question"]
        t = time.perf_counter()
        out = answer(q)
        retrieved = search(q)["results"]                      # same call the pipeline made (cached retriever)
        cited = parse_citations(out["answer"] or "")
        _, invalid = check(out["answer"] or "", retrieved)
        refused = not out["sufficient_evidence"]
        pages = {}
        for d, p in cited:
            pages[f"{d} p.{p}"] = "\n---\n".join(r["text"] for r in retrieved if r["doc_id"] == d and r["page"] == p)
        rows.append({"id": qid, "question": q, "expected": expected, "refused": refused,
                     "behaviour_ok": (expected == "refuse") == refused, "answer": out["answer"],
                     "error": out.get("error"), "gate_score": out["gate_score"], "latency_ms": out["latency_ms"],
                     "wall_s": round(time.perf_counter() - t, 1), "citation_check": out.get("citation_check"),
                     "cited": [f"{d} p.{p}" for d, p in cited], "fabricated_in_final_answer": len(invalid),
                     "relevant_pages": evalq.get(qid, {}).get("relevant_pages", {}), "cited_page_text": pages})
        print(f"{qid:6} expected {expected:6} refused={refused!s:5} cited={len(cited)} fabricated={len(invalid)} "
              f"check={out.get('citation_check')} {out['latency_ms']} ms", flush=True)

    out_json = ROOT / "data" / "eval" / f"manual_check_{args.out}.json"
    out_json.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    md = [f"# Manual check ({args.out}) — {time.strftime('%Y-%m-%d %H:%M')}", "",
          "Verdicts: correct Y/P/N · citations support claims Y/P/N · refusal correct Y/N/-", ""]
    for r in rows:
        md += [f"## {r['id']} — {r['question']}", "",
               f"expected **{r['expected']}**, refused **{r['refused']}**, gate {r['gate_score']}, "
               f"{r['latency_ms']} ms, citation check `{r['citation_check']}`, fabricated in final answer: "
               f"**{r['fabricated_in_final_answer']}**, annotated relevant pages: {r['relevant_pages'] or '-'}", "",
               "**Answer**", "", r["answer"] or f"[{r['error']}]", "",
               "**Verdict:** correct ☐ · citations ☐ · refusal ☐ · notes:", ""]
        for k, v in r["cited_page_text"].items():
            md += [f"<details><summary>{k}</summary>", "", "```", v, "```", "</details>", ""]
    out_md = out_json.with_suffix(".md")
    out_md.write_text("\n".join(md), encoding="utf-8")
    n_fab = sum(r["fabricated_in_final_answer"] for r in rows)
    n_ok = sum(r["behaviour_ok"] for r in rows)
    lat = sorted(r["latency_ms"] for r in rows)
    print(f"\nbehaviour as expected: {n_ok}/{len(rows)} · fabricated citations in final answers: {n_fab} · "
          f"median latency {lat[len(lat) // 2]} ms")
    print(f"-> {out_json.relative_to(ROOT)}, {out_md.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
