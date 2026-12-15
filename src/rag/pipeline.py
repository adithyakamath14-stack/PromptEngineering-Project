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

Context pruning (Phase 2, src/rag/prune.py): with PRUNE_MODE=embed the passages are cut to their relevant sentences
before the prompt is built; the post-check then allows exactly the pages that were sent, and citation snippets use
the original text. PRUNE_MODE=off (default) changes nothing. With embed, the output carries "prune" (statistics).

Hindi (Day 23, FR-M): a Devanagari question is translated to English before retrieval, and with language="hi" the
checked English answer is translated afterwards (src/rag/translate.py); "answer_en" keeps the English text.

CLI:  python -m src.rag.pipeline "question" [--jurisdiction IN] [--category patent] [--language hi] [-k 5]
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
from functools import lru_cache

from src.ingestion.registry import document_notices
from src.rag import prune as pruning
from src.rag import translate as translation
from src.rag import trust
from src.rag.citations import (
    check,
    citation_objects,
    normalise_citations,
    parse_citations,
    strip_invalid,
    strip_sources_block,
)
from src.rag.generate import LLMUnavailable, generate, metered
from src.rag.prompt import (
    DISCLAIMER,
    INSUFFICIENT,
    SYSTEM_PROMPT,
    asks_only_about_asu,
    build_user_message,
    excluded_for_asu,
    with_companions,
)
from src.retrieval.corpus import load_chunks
from src.retrieval.search import DEFAULT_MODE, MODES, search

MAX_QUESTION_CHARS = 1000
log = logging.getLogger("ip_sakti.pipeline")


@lru_cache(maxsize=1)
def corpus() -> list[dict]:
    return load_chunks()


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


def prune_passages(question: str, results: list[dict], n_retrieved: int) -> tuple[list[dict], dict | None]:
    """The passages to send: unchanged with PRUNE_MODE=off; pruned with embed (condition passages added after the
    first `n_retrieved` are sent whole). Any pruning failure sends the passages unpruned."""
    try:
        cfg = pruning.settings()
    except ValueError as e:
        log.warning("%s; pruning is off", e)
        return results, None
    if cfg["mode"] == "off":
        return results, None
    exempt = {r["chunk_id"] for r in results[n_retrieved:] if r.get("chunk_id")}
    try:
        return pruning.prune(question, results, threshold=cfg["threshold"], max_cut=cfg["max_cut"], exempt=exempt)
    except Exception as e:  # never lose an answer to pruning
        log.warning("pruning failed, passages sent unpruned: %s", e)
        return results, {"mode": "embed", "error": str(e)[:200]}


def answer(question: str, mode: str = DEFAULT_MODE, k: int = 5, jurisdiction: str | None = None,
           category: str | None = None, product: dict | None = None, language: str = "en") -> dict:
    t0 = time.perf_counter()
    question = (question or "").strip()
    if not question or len(question) > MAX_QUESTION_CHARS:
        raise ValueError(f"question must be 1-{MAX_QUESTION_CHARS} characters")
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}")
    if language not in translation.LANGUAGES:
        raise ValueError(f"language must be one of {list(translation.LANGUAGES)}")

    question_en = None
    if translation.is_hindi(question):
        try:
            question_en = translation.translate(question, "hi", "en").strip()[:MAX_QUESTION_CHARS]
            if not question_en or translation.is_hindi(question_en):
                raise LLMUnavailable("the question was not translated")
        except LLMUnavailable as e:
            return untranslated(language, mode, str(e), t0)

    out = answer_english(question_en or question, mode, k, jurisdiction, category, product)
    out = in_language(out, language)
    return {**out, "question_en": question_en, "latency_ms": round(1000 * (time.perf_counter() - t0))}


def untranslated(language: str, mode: str, detail: str, t0: float) -> dict:
    """The question could not be translated, so nothing can be searched."""
    message = "The question could not be translated, so no search was made. Try again, or ask in English."
    if language == "hi":
        message = "प्रश्न का अनुवाद नहीं हो सका, इसलिए खोज नहीं हुई। दोबारा प्रयास करें या अंग्रेज़ी में पूछें। " + message
    return {"answer": None, "sufficient_evidence": False, "citations": [], "error": "llm_unavailable",
            "message": message, "detail": detail[:300], "disclaimer": DISCLAIMER, "mode": mode, "gate_score": 0.0,
            "confidence": None, "escalation": trust.escalation("unavailable"), "pointers": [],
            "language": language, "answer_en": None, "translation_notice": None, "question_en": None,
            "latency_ms": round(1000 * (time.perf_counter() - t0))}


def in_language(out: dict, language: str) -> dict:
    out = {**out, "language": language, "answer_en": None, "translation_notice": None}
    if language != "hi":
        return out
    fixed = translation.HINDI
    confidence, escalation = trust.in_hindi(out.get("confidence"), out.get("escalation"))
    out.update(confidence=confidence, escalation=escalation, disclaimer=fixed["disclaimer"])
    if out.get("answer") is None:                              # retrieval-only fallback
        return out
    out["answer_en"] = out["answer"]
    if not out["sufficient_evidence"]:                         # refusals use the fixed Hindi sentence
        out.update(answer=fixed["insufficient"], translation_notice=fixed["notice"])
    else:
        text, ok = translation.answer_to_hindi(out["answer"])
        out.update(answer=text, translation_notice=fixed["notice"] if ok else fixed["unverified"])
    return out


def answer_english(question: str, mode: str, k: int, jurisdiction: str | None, category: str | None,
                   product: dict | None) -> dict:
    with metered() as calls:
        out = answer_pruned(question, mode, k, jurisdiction, category, product)
    prune_stats = out.get("prune") or {}
    if calls and calls[0].get("prompt_tokens") and "tokens_before" in prune_stats:
        prompt = calls[0]["prompt_tokens"]          # Gemini's count for the (pruned) answer request
        out["tokens"] = {"prompt": prompt,
                         "prompt_before_pruning": prompt + prune_stats["tokens_before"] - prune_stats["tokens_after"]}
    return out


def answer_pruned(question: str, mode: str, k: int, jurisdiction: str | None, category: str | None,
                  product: dict | None) -> dict:
    t0 = time.perf_counter()
    asu = asks_only_about_asu(question)          # then provisions that exclude those drugs are left out (D-083)
    retrieval = search(question, mode=mode, k=2 * k if asu else k, jurisdiction=jurisdiction, category=category)
    results = [r for r in retrieval["results"] if not (asu and excluded_for_asu(r))][:k]
    n_retrieved = len(results)
    results = with_companions(question, results, corpus)
    base = {"disclaimer": DISCLAIMER, "mode": mode, "gate_score": retrieval["gate_score"]}
    categories = {r["doc_id"]: r.get("category", "") for r in results}

    def done(escalate: str | None = None, **kw) -> dict:
        return {**base, "confidence": None, **kw,
                "escalation": trust.escalation(escalate) if escalate else None,
                "pointers": trust.pointers(question, kw.get("citations", []), categories),
                "latency_ms": round(1000 * (time.perf_counter() - t0))}

    if not retrieval["sufficient_evidence"] or not results:   # relevance gate: don't ask the LLM at all
        return done("refused", answer=INSUFFICIENT, sufficient_evidence=False, citations=[],
                    citation_check={"reason": "relevance_gate"})

    sent, prune_stats = prune_passages(question, results, n_retrieved)
    if prune_stats:
        base["prune"] = prune_stats
    user = build_user_message(question, sent, product)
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

    # FR-G5: every cited page must be one of the passages sent.
    text = normalise_citations(text)
    valid, invalid = check(text, sent)
    regenerated, removed = False, []
    if invalid:
        allowed = [(r["doc_id"], r["page"]) for r in one_per_page(sent)]
        try:
            retry = normalise_citations(generate(SYSTEM_PROMPT, user + correction_note(invalid, allowed)))
            regenerated = True
            if is_refusal(retry):
                return done("refused", answer=clean_refusal(retry), sufficient_evidence=False, citations=[],
                            citation_check={"reason": "model_refused_after_correction", "regenerated": True,
                                            "first_invalid": [f"{d} p.{p}" for d, p in invalid]})
            text = retry
            valid, invalid = check(text, sent)
        except LLMUnavailable:
            pass                                      # keep the first answer and strip what is invalid
        if invalid:
            text = strip_invalid(text, invalid)
            removed = [f"{d} p.{p}" for d, p in invalid]
    check_info = {"regenerated": regenerated, "removed": removed, "valid": len(valid)}

    if not valid:                                     # nothing in the answer is backed by a retrieved page
        return done("refused", answer=INSUFFICIENT, sufficient_evidence=False, citations=[],
                    citation_check={**check_info, "reason": "no_valid_citations"})
    confidence = trust.confidence(valid, sent, regenerated, bool(removed))
    return done("low_confidence" if confidence["level"] == "low" else None,
                answer=with_status_notes(text, valid), sufficient_evidence=True,
                citations=pruning.with_sentences(citation_objects(valid, pruning.full_text(sent)), sent),
                citation_check=check_info,
                confidence=confidence)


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
    ap.add_argument("--language", choices=list(translation.LANGUAGES), default="en")
    args = ap.parse_args(argv)
    try:
        out = answer(args.question, args.mode, args.k, args.jurisdiction, args.category, language=args.language)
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
