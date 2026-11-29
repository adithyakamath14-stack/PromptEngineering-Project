"""Day 22: evaluate the confidence indicator (SRS FR-T2) on every test question with the real LLM.

    python scripts/eval_confidence.py                 # about 81 Gemini requests, paced under 15 per minute

For each answered question it records the confidence level and whether the cited pages are among the pages
annotated as relevant in data/eval/test_questions.json:
    any_ok   at least one cited page is annotated
    all_ok   every cited page is annotated (stricter; an unannotated page can still support the answer)
Writes data/eval/confidence_day22.json. A level is only useful if the shares differ between levels; the
numbers are reported as they come out.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.rag import pipeline  # noqa: E402

QUESTIONS = ROOT / "data" / "eval" / "test_questions.json"
OUT = ROOT / "data" / "eval" / "confidence_day22.json"
INTERVAL = 4.4          # seconds between requests (free tier: 15 per minute per model)


def summarise(rows: list[dict]) -> dict:
    ok = [r for r in rows if "error" not in r]
    answered = [r for r in ok if r["answered"]]
    levels = {}
    for level in ("high", "medium", "low"):
        group = [r for r in answered if r["level"] == level and r["answerable"]]
        levels[level] = {"answers": len(group), "any_ok": sum(r["any_ok"] for r in group),
                         "all_ok": sum(r["all_ok"] for r in group)}
    return {
        "questions": len(rows), "errors": len(rows) - len(ok),
        "answerable_answered": sum(r["answerable"] and r["answered"] for r in ok),
        "answerable": sum(r["answerable"] for r in ok),
        "unanswerable_refused": sum(not r["answerable"] and not r["answered"] for r in ok),
        "unanswerable": sum(not r["answerable"] for r in ok),
        "answered_unanswerable_levels": [r["level"] for r in answered if not r["answerable"]],
        "by_level": levels,
    }


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    rows = []
    for q in json.loads(QUESTIONS.read_text(encoding="utf-8")):
        start = time.perf_counter()
        jurisdiction = q["jurisdiction"] if q["jurisdiction"] in ("IN", "INTL") else None
        try:
            r = pipeline.answer(q["question"], jurisdiction=jurisdiction)
            if r.get("error"):
                raise RuntimeError(r.get("detail", r["error"]))
            cited = {(c["doc_id"], c["page"]) for c in r["citations"]}
            relevant = {(d, p) for d, pages in q["relevant_pages"].items() for p in pages}
            rows.append({"qid": q["qid"], "answerable": q["answerable"], "answered": r["sufficient_evidence"],
                         "level": (r["confidence"] or {}).get("level"), "citations": sorted(cited),
                         "any_ok": bool(cited & relevant), "all_ok": bool(cited) and cited <= relevant,
                         "pointers": [p["link_id"] for p in r["pointers"]], "escalated": bool(r["escalation"]),
                         "answer": r["answer"]})
        except Exception as e:  # recorded, not hidden
            rows.append({"qid": q["qid"], "answerable": q["answerable"], "error": str(e)[:200]})
        print(q["qid"], rows[-1].get("answered", "ERROR"), rows[-1].get("level", ""), flush=True)
        OUT.write_text(json.dumps({"created": time.strftime("%Y-%m-%d %H:%M:%S"), "summary": summarise(rows),
                                   "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(max(0.0, INTERVAL - (time.perf_counter() - start)))
    print(json.dumps(summarise(rows), indent=1))
    return 1 if any("error" in r for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
