"""Days 23 and 25: Hindi questions end to end with the real model (SRS FR-M1, FR-E4).

    python scripts/eval_hindi.py                 # about 3 Gemini requests per question

data/eval/hindi_questions.json holds Hindi versions of English test questions (`source_qid`), so retrieval and
answers can be compared with the English annotation. For each question it records: the English translation used for
search, answered or refused, whether a cited page is from a relevant document / an annotated page, and whether the
Hindi translation passed the automatic checks (citations and numbers kept). It does NOT judge the Hindi wording:
a Hindi reader has to read the answers in data/eval/hindi_day25.json (--out to change).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.rag import pipeline, translate  # noqa: E402

EVAL = ROOT / "data" / "eval"
OUT = EVAL / "hindi_day25.json"
INTERVAL = 13.0          # seconds per question: three model calls, under 15 requests per minute


def summarise(rows: list[dict]) -> dict:
    ok = [r for r in rows if "error" not in r]
    answerable = [r for r in ok if r["answerable"]]
    answered = [r for r in answerable if r["answered"]]
    return {"questions": len(rows), "errors": len(rows) - len(ok), "answerable": len(answerable),
            "answered": len(answered), "answered_citing_right_document": sum(r["right_doc"] for r in answered),
            "answered_citing_annotated_page": sum(r["right_page"] for r in answered),
            "translations_passed": sum(r["translated"] for r in answered),
            "unanswerable": sum(not r["answerable"] for r in ok),
            "unanswerable_refused": sum(not r["answerable"] and not r["answered"] for r in ok)}


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    english = {q["qid"]: q for q in json.loads((EVAL / "test_questions.json").read_text(encoding="utf-8"))}
    questions = json.loads((EVAL / "hindi_questions.json").read_text(encoding="utf-8"))
    done = {}
    if "--retry" in sys.argv and OUT.exists():                    # keep the rows that worked
        done = {r["qid"]: r for r in json.loads(OUT.read_text(encoding="utf-8"))["rows"] if "error" not in r}
    rows = []
    for item in questions:
        if item["qid"] in done:
            rows.append(done[item["qid"]])
            continue
        start = time.perf_counter()
        source = english[item["source_qid"]]
        row = {"qid": item["qid"], "source_qid": item["source_qid"], "question": item["question"],
               "answerable": source["answerable"]}
        try:
            r = pipeline.answer(item["question"], jurisdiction=item["jurisdiction"], language="hi")
            if r.get("error"):
                raise RuntimeError(r.get("detail", r["error"]))
            cited = {(c["doc_id"], c["page"]) for c in r["citations"]}
            relevant = {(d, p) for d, pages in source["relevant_pages"].items() for p in pages}
            row.update(question_en=r["question_en"], answered=r["sufficient_evidence"], citations=sorted(cited),
                       right_doc=bool({d for d, _ in cited} & set(source["relevant_doc_ids"])),
                       right_page=bool(cited & relevant), level=(r["confidence"] or {}).get("level"),
                       translated=r["translation_notice"] == translate.HINDI["notice"], answer=r["answer"],
                       answer_en=r["answer_en"], latency_ms=r["latency_ms"])
        except Exception as e:  # recorded, not hidden
            row["error"] = str(e)[:200]
        rows.append(row)
        print(row["qid"], row.get("answered", "ERROR"), "translated" if row.get("translated") else "", flush=True)
        OUT.write_text(json.dumps({"created": time.strftime("%Y-%m-%d %H:%M:%S"), "summary": summarise(rows),
                                   "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(max(0.0, INTERVAL - (time.perf_counter() - start)))
    OUT.write_text(json.dumps({"created": time.strftime("%Y-%m-%d %H:%M:%S"), "summary": summarise(rows),
                               "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summarise(rows), indent=1))
    return 1 if any("error" in r for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
