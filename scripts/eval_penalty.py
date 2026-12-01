"""Day 25 (PROJECT_LOG R-019): penalty and eligibility questions on one model at a time, with the cited text kept
for reading.

    python scripts/eval_penalty.py --model gemini-3.5-flash-lite
    python scripts/eval_penalty.py --model gemini-3.1-flash-lite --timeout 45

The model is forced (no fallback), so each run shows what that model does. Questions and the correct position are in
data/eval/penalty_questions.json. Automatic flags only say whether an expected page was cited and whether a phrase
that would be wrong appears; whether the answer is right is decided by reading it against the page.
Writes data/eval/penalty_day25_<model>.json (add --repeat N to ask every question N times; --retry keeps the
rows that worked and asks only the failed or missing ones again).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.rag import pipeline  # noqa: E402
from src.retrieval.corpus import load_chunks  # noqa: E402

EVAL = ROOT / "data" / "eval"
INTERVAL = 4.4


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--timeout", type=int, default=30)
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--only", help="comma-separated question ids")
    ap.add_argument("--retry", action="store_true")
    args = ap.parse_args()
    os.environ.update(GEMINI_MODEL=args.model, GEMINI_FALLBACK_MODEL="", LLM_TIMEOUT_S=str(args.timeout))
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")                           # does not override the three values set above
    questions = json.loads((EVAL / "penalty_questions.json").read_text(encoding="utf-8"))
    if args.only:
        questions = [q for q in questions if q["id"] in args.only.split(",")]
    texts: dict = {}
    for c in load_chunks():
        texts.setdefault((c["doc_id"], c["page"]), []).append(c["text"])
    suffix = f"_{args.only.replace(',', '-')}" if args.only else ""
    out = EVAL / f"penalty_day25_{args.model}{suffix}.json"
    done = {}
    if args.retry and out.exists():
        done = {(r["id"], r["run"]): r for r in json.loads(out.read_text(encoding="utf-8"))["rows"]
                if "error" not in r}
    rows = []
    for q in questions:
        for run in range(1, args.repeat + 1):
            if (q["id"], run) in done:
                rows.append(done[q["id"], run])
                continue
            start = time.perf_counter()
            row = {"id": q["id"], "run": run, "question": q["question"], "correct_position": q["correct"]}
            try:
                r = pipeline.answer(q["question"], jurisdiction="IN")
                if r.get("error"):
                    raise RuntimeError(r.get("detail", r["error"]))
                cited = [(c["doc_id"], c["page"]) for c in r["citations"]]
                expected = {(d, p) for d, pages in q["expect_pages"].items() for p in pages}
                row.update(answered=r["sufficient_evidence"], answer=r["answer"],
                           cited=[f"{d} p.{p}" for d, p in cited], expected_page_cited=bool(set(cited) & expected),
                           forbidden=bool(q.get("must_not") and re.search(q["must_not"], r["answer"], re.I)),
                           latency_ms=r["latency_ms"],
                           cited_text={f"{d} p.{p}": texts.get((d, p), []) for d, p in cited})
            except Exception as e:  # recorded, not hidden
                row["error"] = str(e)[:200]
            rows.append(row)
            print(row["id"], run, "ERROR" if "error" in row else
                  f"answered={row['answered']} page={row['expected_page_cited']} forbidden={row['forbidden']}",
                  flush=True)
            out.write_text(json.dumps({"model": args.model, "created": time.strftime("%Y-%m-%d %H:%M:%S"),
                                       "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(max(0.0, INTERVAL - (time.perf_counter() - start)))
    out.write_text(json.dumps({"model": args.model, "created": time.strftime("%Y-%m-%d %H:%M:%S"), "rows": rows},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    ok = [r for r in rows if "error" not in r]
    print(f"{args.model}: {len(rows)} runs, {len(rows) - len(ok)} errors, {sum(r['answered'] for r in ok)} answered, "
          f"{sum(r['expected_page_cited'] for r in ok)} citing an expected page, "
          f"{sum(r['forbidden'] for r in ok)} with a forbidden phrase -> {out.relative_to(ROOT)}")
    return 1 if len(ok) < len(rows) else 0


if __name__ == "__main__":
    sys.exit(main())
