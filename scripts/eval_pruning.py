"""Phase 2: full evaluation of context pruning on all 81 eval questions with the real Gemini model
(docs/PHASE2_PRUNING_LOG.md sections 6 and 8).

    python scripts/eval_pruning.py              # 81 questions x 3 settings, about 265 Gemini requests, ~45 min
    python scripts/eval_pruning.py --resume     # keep the rows already written, ask the rest

Settings, asked one after the other for each question (so a run cut short still compares like with like):
    off    top-5, PRUNE_MODE=off           (the Day-25 setup, asked again today with the same model)
    embed  top-5, PRUNE_MODE=embed, 0.7    (the setting the app uses when pruning is on)
    widen  top-10, PRUNE_MODE=embed, 0.8   ("prune then widen", measurement only)
Prompt tokens are Gemini's usage_metadata (first request of a question, and all requests including a citation
regeneration). "Invalid citation" = the first answer cited a page that was not sent (then regenerated / stripped).
Paced at 4.4 s per request (15 per minute). While it runs, Windows is asked not to sleep (standby stalled runs).
Writes data/eval/results_pruning.json after every row.
"""
from __future__ import annotations

import argparse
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
DAY25 = ROOT / "data" / "eval" / "answers_day25.json"
OUT = ROOT / "data" / "eval" / "results_pruning.json"
SETTINGS = [("off", 5, "off", None), ("embed", 5, "embed", 0.7), ("widen", 10, "embed", 0.8)]
INTERVAL = 4.4
STOP_AFTER_ERRORS = 4          # consecutive failures: the quota is probably spent


def keep_awake(on: bool) -> None:
    """Windows: ask the system not to sleep while this process runs (cleared on exit)."""
    if sys.platform != "win32":
        return
    import ctypes
    es_continuous, es_system_required = 0x80000000, 0x00000001
    ctypes.windll.kernel32.SetThreadExecutionState(es_continuous | (es_system_required if on else 0))


def ask(q: dict, name: str, k: int, mode: str, threshold: float | None) -> dict:
    os.environ["PRUNE_MODE"] = mode
    if threshold is not None:
        os.environ["PRUNE_EMBED_THRESHOLD"] = str(threshold)
    jurisdiction = q["jurisdiction"] if q["jurisdiction"] in ("IN", "INTL") else None
    relevant = {(d, p) for d, pages in q["relevant_pages"].items() for p in pages}
    with G.metered() as calls:
        r = P.answer(q["question"], k=k, jurisdiction=jurisdiction)
    if r.get("error"):
        raise RuntimeError(r.get("detail", r["error"]))
    cited = {(c["doc_id"], c["page"]) for c in r["citations"]}
    check = r.get("citation_check") or {}
    prune = r.get("prune") or {}
    totals = G.token_totals(calls)
    return {"qid": q["qid"], "setting": name, "category": q["category"], "answerable": q["answerable"],
            "answered": r["sufficient_evidence"], "reason": check.get("reason"),
            "invalid_first_answer": bool(check.get("regenerated")), "citations_removed": check.get("removed", []),
            "citations": sorted(cited), "right_doc": bool({d for d, _ in cited} & set(q["relevant_doc_ids"])),
            "any_ok": bool(cited & relevant), "all_ok": bool(cited) and cited <= relevant,
            "level": (r.get("confidence") or {}).get("level"),
            "prompt_first_request": calls[0]["prompt_tokens"] if calls else None, "prompt_total": totals["prompt"],
            "output_total": totals["output"], "requests": totals["calls"], "models": [c["model"] for c in calls],
            "prune": {k_: prune.get(k_) for k_ in ("cut", "valve", "fired", "ms", "error") if k_ in prune} or None,
            "latency_ms": r["latency_ms"], "answer": r["answer"]}


def summarise(rows: list[dict]) -> dict:
    ok = [r for r in rows if "error" not in r]
    by = {(r["setting"], r["qid"]): r for r in ok}
    out = {}
    for name, *_ in SETTINGS:
        g = [r for r in ok if r["setting"] == name]
        if not g:
            continue
        ans = [r for r in g if r["answerable"]]
        firsts = [r["prompt_first_request"] for r in g if r["prompt_first_request"]]
        s = {"rows": len(g), "errors": sum(r["setting"] == name and "error" in r for r in rows),
             "answerable_answered": sum(r["answered"] for r in ans), "answerable": len(ans),
             "answered_right_document": sum(r["answered"] and r["right_doc"] for r in ans),
             "answered_citing_annotated_page": sum(r["answered"] and r["any_ok"] for r in ans),
             "unanswerable_refused": sum(not r["answered"] for r in g if not r["answerable"]),
             "unanswerable": sum(not r["answerable"] for r in g),
             "invalid_first_answer": sum(r["invalid_first_answer"] for r in g),
             "citations_removed": sum(len(r["citations_removed"]) for r in g),
             "requests": sum(r["requests"] for r in g),
             "prompt_first_request_median": statistics.median(firsts) if firsts else None,
             "prompt_total": sum(r["prompt_total"] for r in g), "output_total": sum(r["output_total"] for r in g),
             "median_time_ms": statistics.median(r["latency_ms"] for r in g),
             "models": sorted({m for r in g for m in r["models"]})}
        pr = [r["prune"] for r in g if r.get("prune")]
        if pr:
            s["valve_fired"] = sum(bool(p.get("valve")) for p in pr)
            s["pruning_errors"] = sum("error" in p for p in pr)
            s["rules_fired"] = {k: sum((p.get("fired") or {}).get(k, 0) for p in pr)
                                for k in ("best", "heading", "number", "proviso", "list")}
            s["prune_ms_median"] = statistics.median(p["ms"] for p in pr if p.get("ms") is not None)
        if name != "off":
            same = [q for (n, q) in by if n == name and ("off", q) in by]
            base = sum(by[("off", q)]["prompt_total"] for q in same)
            base_first = [by[("off", q)]["prompt_first_request"] for q in same]
            s["prompt_total_vs_off"] = round(sum(by[(name, q)]["prompt_total"] for q in same) / base - 1, 3) \
                if base else None
            s["prompt_per_request_vs_off"] = round(
                sum(by[(name, q)]["prompt_first_request"] or 0 for q in same) / sum(x or 0 for x in base_first) - 1,
                3) if base_first else None
            s["answered_by_off_not_here"] = sorted(q for q in same if by[("off", q)]["answered"]
                                                   and not by[(name, q)]["answered"])
            s["answered_here_not_by_off"] = sorted(q for q in same if by[(name, q)]["answered"]
                                                   and not by[("off", q)]["answered"])
        out[name] = s
    out["gemini_requests"] = sum(r["requests"] for r in ok)
    day25 = json.loads(DAY25.read_text(encoding="utf-8"))["summary"]
    out["day25_recorded"] = {"answerable_answered": day25["answerable_answered"],
                             "unanswerable_refused": day25["unanswerable_refused"],
                             "model": "gemini-3.1-flash-lite (backup)"}
    return out


def write(rows: list[dict]) -> dict:
    summary = summarise(rows)
    OUT.write_text(json.dumps({"created": time.strftime("%Y-%m-%d %H:%M:%S"),
                               "settings": [{"name": n, "top_k": k, "prune_mode": m, "threshold": t}
                                            for n, k, m, t in SETTINGS],
                               "summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    return summary


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    rows: list[dict] = []
    if args.resume and OUT.exists():
        rows = [r for r in json.loads(OUT.read_text(encoding="utf-8"))["rows"] if "error" not in r]
    done = {(r["setting"], r["qid"]) for r in rows}
    keep_awake(True)
    failures = 0
    try:
        for q in json.loads(QUESTIONS.read_text(encoding="utf-8")):
            for name, k, mode, threshold in SETTINGS:
                if (name, q["qid"]) in done:
                    continue
                start = time.perf_counter()
                try:
                    rows.append(ask(q, name, k, mode, threshold))
                    failures = 0
                except Exception as e:  # recorded, not hidden
                    rows.append({"qid": q["qid"], "setting": name, "error": str(e)[:200]})
                    failures += 1
                x = rows[-1]
                print(name, q["qid"], "ERROR " + x["error"][:80] if "error" in x else
                      f"answered={x['answered']} any_ok={x['any_ok']} prompt={x['prompt_first_request']} "
                      f"req={x['requests']} {x['models'][-1] if x['models'] else '-'}", flush=True)
                write(rows)
                if failures >= STOP_AFTER_ERRORS:
                    print("stopping: too many failures in a row (quota?)", flush=True)
                    raise SystemExit(2)
                time.sleep(max(0.0, INTERVAL - (time.perf_counter() - start)))
    finally:
        keep_awake(False)
        os.environ["PRUNE_MODE"] = "off"
    print(json.dumps(write(rows), indent=1))
    print(f"written: {OUT}")
    return 1 if any("error" in r for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
