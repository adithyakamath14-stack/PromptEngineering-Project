"""Days 11-12: question -> retrieval -> relevance gate -> prompt -> LLM -> citation post-check -> response
shaped like SRS section 6.

    from src.rag.pipeline import answer
    out = answer("Do I need NBA approval before filing a patent?", jurisdiction="IN")

Returns {"answer", "sufficient_evidence", "citations", "disclaimer", "latency_ms", "mode", "gate_score",
"citation_check", "confidence", "escalation", "pointers"} (the last three: src/rag/trust.py).
When the LLM fails: {"error": "llm_unavailable", "message", "detail"}, answer=None and the retrieved passages
(one per page) as citations - the API turns that into HTTP 503 (SRS section 6).

Citation post-check (FR-G5, Day 12): citations are normalised to "[DOC_ID p.N]"; any cited page that was not
retrieved makes the pipeline regenerate once with the list of allowed citations; citations still invalid are
removed. An answer left with no valid citation is replaced by the refusal text (nothing it says is supported).
Refusals carry no citations and no "Sources and dates" block; a refusal that goes on to cite pages is cut back to
the fixed refusal sentence.

CLI:  python -m src.rag.pipeline "question" [--mode hybrid] [--jurisdiction IN] [--category patent] [-k 5]
"""
from __future__ import annotations

import argparse
import sys
import time

from src.ingestion.registry import document_notices
from src.rag import trust
from src.rag.citations import (
    check,
    citation_objects,
    normalise_citations,
    parse_citations,
    strip_invalid,
    strip_sources_block,
)
from src.rag.generate import LLMUnavailable, generate
from src.rag.prompt import DISCLAIMER, INSUFFICIENT, SYSTEM_PROMPT, build_user_message
from src.retrieval.search import DEFAULT_MODE, MODES, search

MAX_QUESTION_CHARS = 1000


def one_per_page(results: list[dict]) -> list[dict]:
    """Keep the best-ranked chunk of each (doc_id, page), in rank order."""
    seen, out = set(), []
    for r in results:
        if (r["doc_id"], r["page"]) not in seen:
            seen.add((r["doc_id"], r["page"]))
            out.append(r)
    return out


def cited_pages(text: str) -> list[tuple[str, int]]:
    """Kept for callers of the Day 11 API; see src.rag.citations.parse_citations."""
    return parse_citations(text)


def is_refusal(text: str) -> bool:
    return (text or "").lstrip("*_ ").startswith(INSUFFICIENT[:45])


def clean_refusal(text: str) -> str:
    """The refusal to show. The model may add one sentence on where to look; if it goes on to cite pages, that is
    content outside the citation post-check, so only the fixed refusal sentence is returned (FR-G5)."""
    body = strip_sources_block(text)
    return INSUFFICIENT if parse_citations(body) else body


def correction_note(invalid: list[tuple[str, int]], allowed: list[tuple[str, int]]) -> str:
    bad = ", ".join(f"[{d} p.{p}]" for d, p in invalid)
    ok = ", ".join(f"[{d} p.{p}]" for d, p in allowed)
    return ("\n\n" f"CORRECTION: your previous answer cited {bad}, which is not in <context>. Rewrite the answer "
            f"citing only these pages: {ok}. Remove any statement you cannot support with them.")


def with_status_notes(text: str, cited: list[tuple[str, int]]) -> str:
    """Put the registry's status notice (e.g. "treaty not yet in force") on top of any answer citing that
    document, so the warning never depends on the model or on which passages were retrieved."""
    notices = document_notices()
    docs = dict.fromkeys(d for d, _ in cited)           # unique, in order of first use
    notes = [f"Status note: {notices[d]}" for d in docs if d in notices]
    return "\n".join(notes) + "\n\n" + text if notes else text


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
    categories = {r["doc_id"]: r.get("category", "") for r in results}

    def done(escalate: str | None = None, **kw) -> dict:
        return {**base, "confidence": None, **kw,
                "escalation": trust.escalation(escalate) if escalate else None,
                "pointers": trust.pointers(question, kw.get("citations", []), categories),
                "latency_ms": round(1000 * (time.perf_counter() - t0))}

    if not retrieval["sufficient_evidence"]:          # relevance gate: don't ask the LLM at all
        return done("refused", answer=INSUFFICIENT, sufficient_evidence=False, citations=[],
                    citation_check={"reason": "relevance_gate"})

    user = build_user_message(question, results, product)
    try:
        text = generate(SYSTEM_PROMPT, user)
    except LLMUnavailable as e:                       # FR-G6: retrieval-only fallback
        return done("unavailable", answer=None, sufficient_evidence=True, error="llm_unavailable",
                    message="The answer service is unavailable. The most relevant passages are listed instead.",
                    detail=str(e)[:300], citations=citation_objects(
                        [(r["doc_id"], r["page"]) for r in one_per_page(results)], results))

    if is_refusal(text):
        return done("refused", answer=clean_refusal(text), sufficient_evidence=False, citations=[],
                    citation_check={"reason": "model_refused"})

    # FR-G5: every cited page must be one of the retrieved passages.
    text = normalise_citations(text)
    valid, invalid = check(text, results)
    regenerated, removed = False, []
    if invalid:
        allowed = [(r["doc_id"], r["page"]) for r in one_per_page(results)]
        try:
            retry = normalise_citations(generate(SYSTEM_PROMPT, user + correction_note(invalid, allowed)))
            regenerated = True
            if is_refusal(retry):
                return done("refused", answer=clean_refusal(retry), sufficient_evidence=False, citations=[],
                            citation_check={"reason": "model_refused_after_correction", "regenerated": True,
                                            "first_invalid": [f"{d} p.{p}" for d, p in invalid]})
            text = retry
            valid, invalid = check(text, results)
        except LLMUnavailable:
            pass                                      # keep the first answer and strip what is invalid
        if invalid:
            text = strip_invalid(text, invalid)
            removed = [f"{d} p.{p}" for d, p in invalid]
    check_info = {"regenerated": regenerated, "removed": removed, "valid": len(valid)}

    if not valid:                                     # nothing in the answer is backed by a retrieved page
        return done("refused", answer=INSUFFICIENT, sufficient_evidence=False, citations=[],
                    citation_check={**check_info, "reason": "no_valid_citations"})
    confidence = trust.confidence(valid, results, regenerated, bool(removed))
    return done("low_confidence" if confidence["level"] == "low" else None,
                answer=with_status_notes(text, valid), sufficient_evidence=True,
                citations=citation_objects(valid, results), citation_check=check_info, confidence=confidence)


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
    if out["confidence"]:
        print(f"confidence: {out['confidence']['level']} - {out['confidence']['reason']}")
    if out["escalation"]:
        print(out["escalation"]["message"])
    for p in out["pointers"] + (out["escalation"] or {}).get("links", []):
        print(f"  link: {p['title']} - {p['url']}")
    print(f"\n{out['disclaimer']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
