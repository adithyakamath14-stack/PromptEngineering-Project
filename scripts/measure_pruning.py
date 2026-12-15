"""Phase 2: how many prompt tokens embed-mode pruning removes, for all eval questions (no Gemini calls).

    python scripts/measure_pruning.py                      # thresholds 0.3 0.4 0.5 0.6 0.7 0.75
    python scripts/measure_pruning.py --thresholds 0.5 0.7

Each question goes through the app's own steps (retrieval, relevance gate, ASU exclusion, condition passages), then
the passages are pruned with src/rag/prune.py at each threshold. Token counts are a LOCAL ESTIMATE: the
bge-small-en-v1.5 WordPiece tokenizer applied to the whole prompt (system prompt + user message with the passage
headers), the same way for every setting. Gemini's own counts come from scripts/quick_check_pruning.py.
Writes data/eval/pruning_tokens.json.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.rag import pipeline as P  # noqa: E402
from src.rag import prune  # noqa: E402
from src.rag.prompt import (  # noqa: E402
    SYSTEM_PROMPT,
    asks_only_about_asu,
    build_user_message,
    excluded_for_asu,
    with_companions,
)
from src.retrieval.search import search  # noqa: E402

QUESTIONS = ROOT / "data" / "eval" / "test_questions.json"
OUT = ROOT / "data" / "eval" / "pruning_tokens.json"
THRESHOLDS = [0.3, 0.4, 0.5, 0.6, 0.7, 0.75]


def passages_for(q: dict, k: int = 5) -> tuple[list[dict], set[str], bool]:
    """The passages the app would send for this question, the companion chunk ids, and the gate result."""
    jurisdiction = q["jurisdiction"] if q["jurisdiction"] in ("IN", "INTL") else None
    asu = asks_only_about_asu(q["question"])
    s = search(q["question"], k=2 * k if asu else k, jurisdiction=jurisdiction)
    results = [r for r in s["results"] if not (asu and excluded_for_asu(r))][:k]
    full = with_companions(q["question"], results, P.corpus)
    ids = {r["chunk_id"] for r in results}
    return full, {r["chunk_id"] for r in full if r["chunk_id"] not in ids}, s["sufficient_evidence"]


def cache_scores() -> None:
    """Score each question's sentences once, whatever the threshold."""
    score, memo = prune.score_sentences, {}

    def cached(question, sentences, encoder, query_prefix=""):
        key = (question, tuple(sentences))
        if key not in memo:
            memo[key] = score(question, sentences, encoder, query_prefix)
        return memo[key]
    prune.score_sentences = cached


def measure(questions: list[dict], thresholds: list[float]) -> dict:
    cache_scores()
    encoder, prefix = prune._default_encoder()
    count = lambda t: prune.count_tokens(encoder, t)  # noqa: E731
    system = count(SYSTEM_PROMPT)
    rows = []
    for q in questions:
        passages, exempt, ok = passages_for(q)
        if not ok:
            rows.append({"qid": q["qid"], "gate": "refused"})     # no prompt is sent at all
            continue
        before = system + count(build_user_message(q["question"], passages))
        row = {"qid": q["qid"], "prompt_before": before}
        for t in thresholds:
            out, st = prune.prune(q["question"], passages, threshold=t, exempt=exempt, encoder=encoder,
                                  query_prefix=prefix)
            after = system + count(build_user_message(q["question"], out))
            row[str(t)] = {"prompt_after": after, "cut": round(1 - after / before, 4), "valve": st["valve"],
                           "fired": st["fired"], "sentences": st["sentences"], "kept": st["kept"], "ms": st["ms"]}
        rows.append(row)
        print(q["qid"], before, " ".join(f"{t}:{row[str(t)]['prompt_after']}" for t in thresholds), flush=True)
    sent = [r for r in rows if "prompt_before" in r]
    table = []
    for t in thresholds:
        cell = [r[str(t)] for r in sent]
        table.append({
            "threshold": t,
            "median_prompt_before": statistics.median(r["prompt_before"] for r in sent),
            "median_prompt_after": statistics.median(c["prompt_after"] for c in cell),
            "median_cut": round(statistics.median(c["cut"] for c in cell), 3),
            "total_cut": round(1 - sum(c["prompt_after"] for c in cell) / sum(r["prompt_before"] for r in sent), 3),
            "sentences_kept": round(sum(c["kept"] for c in cell) / sum(c["sentences"] for c in cell), 3),
            "valve_fired": sum(c["valve"] for c in cell),
            "rules": {rule: sum(c["fired"][rule] for c in cell) for rule in prune.RULES},
            "median_ms": statistics.median(c["ms"] for c in cell),
        })
    return {"questions": len(rows), "sent_to_llm": len(sent), "system_prompt_tokens": system,
            "token_estimate": "bge-small-en-v1.5 WordPiece tokenizer, whole prompt (system + user message)",
            "table": table, "rows": rows}


def print_table(res: dict) -> None:
    print(f"\n{res['sent_to_llm']}/{res['questions']} questions reach the LLM; system prompt "
          f"{res['system_prompt_tokens']} tokens; estimate: {res['token_estimate']}")
    print(f"{'threshold':>9} {'before':>7} {'after':>7} {'median cut':>10} {'total cut':>9} {'kept':>6} "
          f"{'valve':>5}  rules (best/heading/number/proviso/list)  ms")
    for r in res["table"]:
        rules = "/".join(str(r["rules"][k]) for k in prune.RULES)
        print(f"{r['threshold']:>9} {r['median_prompt_before']:>7} {r['median_prompt_after']:>7} "
              f"{r['median_cut']:>10.1%} {r['total_cut']:>9.1%} {r['sentences_kept']:>6.0%} {r['valve_fired']:>5}  "
              f"{rules:<40} {r['median_ms']}")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--thresholds", nargs="+", type=float, default=THRESHOLDS)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    res = measure(json.loads(QUESTIONS.read_text(encoding="utf-8")), args.thresholds)
    args.out.write_text(json.dumps({"created": time.strftime("%Y-%m-%d %H:%M:%S"), **res}, ensure_ascii=False,
                                   indent=1), encoding="utf-8")
    print_table(res)
    print(f"written: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
