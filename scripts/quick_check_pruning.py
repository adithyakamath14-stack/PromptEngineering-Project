"""Phase 2: quick quality check of embed pruning with the real Gemini model (20 questions x off/embed = 40 requests,
plus any citation regenerations).

    python scripts/quick_check_pruning.py                 # threshold from PRUNE_EMBED_THRESHOLD (default 0.7)

Each question runs through the real pipeline (pipeline.answer) twice, PRUNE_MODE=off then PRUNE_MODE=embed, one
after the other, paced at 4.4 s per request (free tier: 15 per minute). Prompt tokens are Gemini's own
usage_metadata.prompt_token_count, summed over the requests of the question (a regeneration is a second request).
"Invalid citation" = the first answer cited a page that was not sent (the pipeline then regenerates, and strips what
is still invalid). The question set is not the one of the Day 27 trial (scripts were tuned on that one).
Writes data/eval/pruning_quick_check.json.
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.rag import generate as G  # noqa: E402
from src.rag import pipeline as P  # noqa: E402

QUESTIONS = ROOT / "data" / "eval" / "test_questions.json"
OUT = ROOT / "data" / "eval" / "pruning_quick_check.json"
ANSWERABLE = ["Q63", "Q02", "Q08", "Q59", "Q56", "Q41", "Q48", "Q54", "Q69", "Q19", "Q61", "Q26", "Q11", "Q42",
              "Q09", "Q14"]                     # second question of each category, then three more
UNANSWERABLE = ["Q13", "Q37", "Q38", "Q66"]
SETTINGS = ("off", "embed")
INTERVAL = 4.4


def ask(q: dict, setting: str) -> dict:
    os.environ["PRUNE_MODE"] = setting
    jurisdiction = q["jurisdiction"] if q["jurisdiction"] in ("IN", "INTL") else None
    relevant = {(d, p) for d, pages in q["relevant_pages"].items() for p in pages}
    with G.metered() as calls:
        r = P.answer(q["question"], jurisdiction=jurisdiction)
    if r.get("error"):
        raise RuntimeError(r.get("detail", r["error"]))
    cited = {(c["doc_id"], c["page"]) for c in r["citations"]}
    check = r.get("citation_check") or {}
    return {"qid": q["qid"], "setting": setting, "category": q["category"], "answerable": q["answerable"],
            "answered": r["sufficient_evidence"], "refused": not r["sufficient_evidence"],
            "refusal_reason": check.get("reason"), "invalid_citation": bool(check.get("regenerated")),
            "citations_removed": len(check.get("removed", [])), "citations": sorted(cited),
            "cites_annotated_page": bool(cited & relevant), "tokens": G.token_totals(calls),
            "models": [c["model"] for c in calls], "prune": r.get("prune"), "latency_ms": r["latency_ms"],
            "answer": r["answer"]}


def summarise(rows: list[dict]) -> dict:
    out = {}
    for s in SETTINGS:
        ok = [r for r in rows if r["setting"] == s and "error" not in r]
        answerable = [r for r in ok if r["answerable"]]
        prompts = [r["tokens"]["prompt"] for r in ok if r["tokens"]["calls"]]
        out[s] = {"rows": len(ok), "errors": sum(r["setting"] == s and "error" in r for r in rows),
                  "gemini_requests": sum(r["tokens"]["calls"] for r in ok),
                  "answerable_answered": f"{sum(r['answered'] for r in answerable)}/{len(answerable)}",
                  "answered_citing_annotated_page": sum(r["answered"] and r["cites_annotated_page"]
                                                        for r in answerable),
                  "unanswerable_refused": f"{sum(r['refused'] for r in ok if not r['answerable'])}/"
                                          f"{sum(not r['answerable'] for r in ok)}",
                  "invalid_citation_first_answer": sum(r["invalid_citation"] for r in ok),
                  "citations_removed": sum(r["citations_removed"] for r in ok),
                  "prompt_tokens_median": statistics.median(prompts) if prompts else None,
                  "prompt_tokens_total": sum(prompts),
                  "output_tokens_total": sum(r["tokens"]["output"] for r in ok),
                  "median_time_ms": statistics.median(r["latency_ms"] for r in ok) if ok else None,
                  "models": sorted({m for r in ok for m in r["models"]})}
        if s == "embed":
            st = [r["prune"] for r in ok if r.get("prune") and "error" not in r["prune"]]
            out[s]["valve_fired"] = sum(p["valve"] for p in st)
            out[s]["pruning_errors"] = sum(bool(r.get("prune") and "error" in r["prune"]) for r in ok)
            out[s]["prune_ms_median"] = statistics.median(p["ms"] for p in st) if st else None
            out[s]["rules_fired"] = {k: sum(p["fired"][k] for p in st) for k in ("best", "heading", "number",
                                                                                 "proviso", "list")}
    both = {r["qid"] for r in rows if "error" not in r and r["setting"] == "off"} & \
        {r["qid"] for r in rows if "error" not in r and r["setting"] == "embed"}
    by = {(r["setting"], r["qid"]): r for r in rows if "error" not in r}
    if both:
        off = sum(by[("off", q)]["tokens"]["prompt"] for q in both)
        emb = sum(by[("embed", q)]["tokens"]["prompt"] for q in both)
        out["prompt_cut_same_questions"] = round(1 - emb / off, 3) if off else None
        out["answered_differently"] = sorted(q for q in both if by[("off", q)]["answered"] !=
                                             by[("embed", q)]["answered"])
    return out


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    qs = {q["qid"]: q for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))}
    rows = []
    for qid in ANSWERABLE + UNANSWERABLE:
        for setting in SETTINGS:
            start = time.perf_counter()
            try:
                rows.append(ask(qs[qid], setting))
            except Exception as e:  # recorded, not hidden
                rows.append({"qid": qid, "setting": setting, "error": str(e)[:200]})
            r = rows[-1]
            print(setting, qid, "ERROR " + r["error"][:80] if "error" in r else
                  f"answered={r['answered']} prompt={r['tokens']['prompt']} {r['latency_ms']} ms", flush=True)
            time.sleep(max(0.0, INTERVAL - (time.perf_counter() - start)))
    os.environ["PRUNE_MODE"] = "off"
    summary = summarise(rows)
    OUT.write_text(json.dumps({"created": time.strftime("%Y-%m-%d %H:%M:%S"), "threshold":
                               float(os.getenv("PRUNE_EMBED_THRESHOLD") or 0.7), "summary": summary, "rows": rows},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    print(f"written: {OUT}")
    return 1 if any("error" in r for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
