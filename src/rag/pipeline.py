"""Day 11: question -> retrieval -> relevance gate -> prompt -> LLM -> response shaped like SRS section 6.

    from src.rag.pipeline import answer
    out = answer("Do I need NBA approval before filing a patent?", jurisdiction="IN")

Returns {"answer", "sufficient_evidence", "citations", "disclaimer", "latency_ms", "mode"} and, when the LLM
fails, also {"error": "llm_unavailable", "message"} with answer=None and the retrieved passages as citations
(the API turns that into HTTP 503, SRS section 6). Citations = retrieved passages that the answer cites
as [DOC_ID p.N]; the full citation post-check (FR-G5) comes on Day 12.

CLI:  python -m src.rag.pipeline "question" [--mode hybrid] [--jurisdiction IN] [--category patent] [-k 5]
"""
from __future__ import annotations

import argparse
import re
import sys
import time

from src.rag.generate import LLMUnavailable, generate
from src.rag.prompt import DISCLAIMER, INSUFFICIENT, SYSTEM_PROMPT, build_user_message
from src.retrieval.search import DEFAULT_MODE, MODES, search

MAX_QUESTION_CHARS = 1000
SNIPPET_CHARS = 300
RE_CITE = re.compile(r"\[([A-Z]+-\d{3})\s+p\.?\s*(\d+)\]")


def citation(r: dict) -> dict:
    return {"doc_id": r["doc_id"], "title": r.get("title", ""), "authority": r.get("authority", ""),
            "jurisdiction": r.get("jurisdiction", ""), "date": r.get("date", ""), "page": r["page"],
            "section": r.get("section", ""), "snippet": r["text"][:SNIPPET_CHARS], "url": r.get("url", ""),
            "score": r.get("score")}


def one_per_page(results: list[dict]) -> list[dict]:
    """Keep the best-ranked chunk of each (doc_id, page), in rank order."""
    seen, out = set(), []
    for r in results:
        if (r["doc_id"], r["page"]) not in seen:
            seen.add((r["doc_id"], r["page"]))
            out.append(r)
    return out


def cited_pages(text: str) -> list[tuple[str, int]]:
    seen, out = set(), []
    for d, p in RE_CITE.findall(text or ""):
        if (d, int(p)) not in seen:
            seen.add((d, int(p)))
            out.append((d, int(p)))
    return out


def answer(question: str, mode: str = DEFAULT_MODE, k: int = 5, jurisdiction: str | None = None,
           category: str | None = None, product: dict | None = None) -> dict:
    t0 = time.perf_counter()
    question = (question or "").strip()
    if not question or len(question) > MAX_QUESTION_CHARS:
        raise ValueError(f"question must be 1-{MAX_QUESTION_CHARS} characters")
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")

    retrieval = search(question, mode=mode, k=k, jurisdiction=jurisdiction, category=category)
    results = retrieval["results"]
    base = {"disclaimer": DISCLAIMER, "mode": mode, "gate_score": retrieval["gate_score"]}

    if not retrieval["sufficient_evidence"]:          # relevance gate: don't ask the LLM at all
        return {**base, "answer": INSUFFICIENT, "sufficient_evidence": False, "citations": [],
                "latency_ms": round(1000 * (time.perf_counter() - t0))}

    try:
        text = generate(SYSTEM_PROMPT, build_user_message(question, results, product))
    except LLMUnavailable as e:                       # FR-G6: retrieval-only fallback
        return {**base, "answer": None, "sufficient_evidence": True, "error": "llm_unavailable",
                "message": "The answer service is unavailable. The most relevant passages are listed instead.",
                "detail": str(e)[:300], "citations": [citation(r) for r in one_per_page(results)],
                "latency_ms": round(1000 * (time.perf_counter() - t0))}

    by_page = {(r["doc_id"], r["page"]): r for r in results}
    cits = [citation(by_page[c]) for c in cited_pages(text) if c in by_page]
    refused = text.startswith(INSUFFICIENT[:45])
    return {**base, "answer": text, "sufficient_evidence": not refused, "citations": [] if refused else cits,
            "latency_ms": round(1000 * (time.perf_counter() - t0))}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Ask a question (retrieval + Gemini answer)")
    ap.add_argument("question")
    ap.add_argument("--mode", choices=MODES, default=DEFAULT_MODE)
    ap.add_argument("-k", type=int, default=5)
    ap.add_argument("--jurisdiction", choices=["ALL", "IN", "INTL"], default="ALL")
    ap.add_argument("--category")
    args = ap.parse_args(argv)
    try:
        out = answer(args.question, args.mode, args.k, args.jurisdiction, args.category)
    except (ValueError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(f"Q: {args.question}\n")
    if out.get("error"):
        print(f"[{out['error']}] {out['message']}\n  detail: {out['detail']}")
    else:
        print(out["answer"])
    print(f"\nsufficient_evidence={out['sufficient_evidence']}  gate={out['gate_score']}  "
          f"latency={out['latency_ms']} ms  mode={out['mode']}")
    for c in out["citations"]:
        print(f"  [{c['doc_id']} p.{c['page']}] {c['section'] or '-'} · {c['title'][:70]} ({c['date']})")
    print(f"\n{out['disclaimer']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
