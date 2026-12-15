"""Phase 2: "prune then widen" (docs/PHASE2_PRUNING_LOG.md section 5.3), measurement only - the app is unchanged.

The answerable eval questions that Day 25 did not answer are asked with top-10 retrieval instead of top-5, the
passages pruned, and compared with the Day-25 setup (top-5, no pruning) asked again today with the same model.

    python scripts/widen_check.py --estimate              # no Gemini: relevant pages found, estimated tokens
    python scripts/widen_check.py --live 0.8              # 7 questions x 3 settings (strict threshold 0.8)

Settings (live): day25 = top-5, PRUNE_MODE=off;  widen = top-10, embed 0.7;  widen-strict = top-10, embed <given>.
Day 25 recorded no token counts, so the token baseline is the Day-25 setup re-run today (Gemini's own
usage_metadata, first request of each question). Writes data/eval/widen_check.json (live) or
data/eval/widen_estimate.json (estimate).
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
sys.path.insert(0, str(ROOT / "scripts"))

import measure_pruning as MP  # noqa: E402

from src.rag import generate as G  # noqa: E402
from src.rag import pipeline as P  # noqa: E402
from src.rag import prune  # noqa: E402
from src.rag.prompt import SYSTEM_PROMPT, build_user_message  # noqa: E402

QUESTIONS = ROOT / "data" / "eval" / "test_questions.json"
DAY25 = ROOT / "data" / "eval" / "answers_day25.json"
THRESHOLDS = [0.7, 0.75, 0.8, 0.85]
INTERVAL = 4.4


def day25_misses() -> list[str]:
    """Answerable questions that Day 25 refused, failed, or answered from the wrong document."""
    rows = json.loads(DAY25.read_text(encoding="utf-8"))["rows"]
    return [r["qid"] for r in rows if r["answerable"] and (not r.get("answered") or "error" in r
                                                           or not r.get("right_doc"))]


def relevant(q: dict) -> set[tuple[str, int]]:
    return {(d, p) for d, pages in q["relevant_pages"].items() for p in pages}


def estimate(questions: list[dict]) -> dict:
    MP.cache_scores()
    encoder, prefix = prune._default_encoder()
    count = lambda t: prune.count_tokens(encoder, t)  # noqa: E731
    system = count(SYSTEM_PROMPT)
    rows = []
    for q in questions:
        five, _, _ = MP.passages_for(q, k=5)
        ten, exempt, ok = MP.passages_for(q, k=10)
        row = {"qid": q["qid"], "gate": ok,
               "relevant_in_top5": sorted({(r["doc_id"], r["page"]) for r in five} & relevant(q)),
               "relevant_in_top10": sorted({(r["doc_id"], r["page"]) for r in ten} & relevant(q)),
               "tokens_top5_off": system + count(build_user_message(q["question"], five)),
               "tokens_top10_off": system + count(build_user_message(q["question"], ten))}
        for t in THRESHOLDS:
            out, st = prune.prune(q["question"], ten, threshold=t, exempt=exempt, encoder=encoder,
                                  query_prefix=prefix)
            kept_relevant = sorted({(r["doc_id"], r["page"]) for r in out} & relevant(q))
            row[str(t)] = {"tokens": system + count(build_user_message(q["question"], out)), "valve": st["valve"],
                           "relevant_sent": kept_relevant}
        rows.append(row)
        print(q["qid"], "top5 rel", row["relevant_in_top5"], "top10 rel", row["relevant_in_top10"],
              "tokens top5-off", row["tokens_top5_off"], "top10-off", row["tokens_top10_off"],
              " ".join(f"{t}:{row[str(t)]['tokens']}" for t in THRESHOLDS), flush=True)
    base = statistics.median(r["tokens_top5_off"] for r in rows)
    summary = {"median_tokens_top5_off": base,
               "median_tokens_top10_off": statistics.median(r["tokens_top10_off"] for r in rows),
               "questions_with_new_relevant_page_in_top10": sum(
                   len(r["relevant_in_top10"]) > len(r["relevant_in_top5"]) for r in rows)}
    for t in THRESHOLDS:
        summary[str(t)] = statistics.median(r[str(t)]["tokens"] for r in rows)
    summary["estimate"] = "bge-small WordPiece tokenizer, whole prompt"
    return {"summary": summary, "rows": rows}


SETTINGS = [("day25", 5, "off", None), ("widen", 10, "embed", 0.7)]


def live(questions: list[dict], strict: float) -> dict:
    settings = SETTINGS + [("widen-strict", 10, "embed", strict)]
    day25 = {r["qid"]: r for r in json.loads(DAY25.read_text(encoding="utf-8"))["rows"]}
    rows = []
    for q in questions:
        jurisdiction = q["jurisdiction"] if q["jurisdiction"] in ("IN", "INTL") else None
        for name, k, mode, threshold in settings:
            start = time.perf_counter()
            os.environ["PRUNE_MODE"] = mode
            if threshold is not None:
                os.environ["PRUNE_EMBED_THRESHOLD"] = str(threshold)
            try:
                with G.metered() as calls:
                    r = P.answer(q["question"], k=k, jurisdiction=jurisdiction)
                if r.get("error"):
                    raise RuntimeError(r.get("detail", r["error"]))
                cited = {(c["doc_id"], c["page"]) for c in r["citations"]}
                check = r.get("citation_check") or {}
                rows.append({"qid": q["qid"], "setting": name, "k": k, "threshold": threshold,
                             "answered": r["sufficient_evidence"], "reason": check.get("reason"),
                             "invalid_first_answer": bool(check.get("regenerated")),
                             "citations_removed": check.get("removed", []), "citations": sorted(cited),
                             "cites_annotated_page": bool(cited & relevant(q)),
                             "right_doc": bool({d for d, _ in cited} & set(q["relevant_doc_ids"])),
                             "prompt_first_request": calls[0]["prompt_tokens"] if calls else None,
                             "prompt_total": G.token_totals(calls)["prompt"], "requests": len(calls),
                             "prune": r.get("prune"), "latency_ms": r["latency_ms"],
                             "day25": {"answered": day25[q["qid"]].get("answered"),
                                       "reason": (day25[q["qid"]].get("check") or {}).get("reason")},
                             "answer": r["answer"]})
            except Exception as e:  # recorded, not hidden
                rows.append({"qid": q["qid"], "setting": name, "error": str(e)[:200]})
            x = rows[-1]
            print(name, q["qid"], "ERROR " + x["error"][:80] if "error" in x else
                  f"answered={x['answered']} cites_ok={x['cites_annotated_page']} "
                  f"prompt={x['prompt_first_request']} req={x['requests']}", flush=True)
            time.sleep(max(0.0, INTERVAL - (time.perf_counter() - start)))
    os.environ["PRUNE_MODE"] = "off"
    return {"strict_threshold": strict, "summary": summarise(rows, [s[0] for s in settings]), "rows": rows}


def summarise(rows: list[dict], names: list[str]) -> dict:
    ok = [r for r in rows if "error" not in r]
    by = {(r["setting"], r["qid"]): r for r in ok}
    out = {}
    for name in names:
        group = [r for r in ok if r["setting"] == name]
        out[name] = {"answered": sum(r["answered"] for r in group), "of": len(group),
                     "answered_citing_annotated_page": sum(r["answered"] and r["cites_annotated_page"]
                                                           for r in group),
                     "invalid_first_answer": sum(r["invalid_first_answer"] for r in group),
                     "requests": sum(r["requests"] for r in group),
                     "prompt_first_request_median": statistics.median(
                         r["prompt_first_request"] for r in group if r["prompt_first_request"]) if group else None,
                     "prompt_total": sum(r["prompt_total"] for r in group)}
        same = [q for (s, q) in by if s == name and ("day25", q) in by]
        base = sum(by[("day25", q)]["prompt_total"] for q in same)
        if name != "day25" and base:
            out[name]["prompt_total_vs_day25_setup"] = round(sum(by[(name, q)]["prompt_total"] for q in same)
                                                             / base - 1, 3)
            out[name]["fixed_vs_day25_setup_today"] = sorted(q for q in same if by[(name, q)]["answered"]
                                                             and not by[("day25", q)]["answered"])
    out["gemini_requests"] = sum(r["requests"] for r in ok)
    return out


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--estimate", action="store_true")
    ap.add_argument("--live", type=float, metavar="STRICT_THRESHOLD")
    args = ap.parse_args()
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    qs = {q["qid"]: q for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))}
    questions = [qs[qid] for qid in day25_misses()]
    if args.estimate:
        res, out = estimate(questions), ROOT / "data" / "eval" / "widen_estimate.json"
    elif args.live:
        res, out = live(questions, args.live), ROOT / "data" / "eval" / "widen_check.json"
    else:
        ap.error("give --estimate or --live STRICT_THRESHOLD")
    out.write_text(json.dumps({"created": time.strftime("%Y-%m-%d %H:%M:%S"), **res}, ensure_ascii=False,
                              indent=1), encoding="utf-8")
    print(json.dumps(res["summary"], indent=1))
    print(f"written: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
