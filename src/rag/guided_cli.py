"""Command line for the guided flows: verify their rules, or walk them with question=answer pairs."""
from __future__ import annotations

import argparse
import sys
from collections.abc import Callable

from src.rag.rules import verify_rules
from src.retrieval.corpus import load_chunks


def run(rules: dict, questions: dict, reply: Callable[[dict, dict], dict], argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Walk a guided flow with answers such as who=indian")
    ap.add_argument("answers", nargs="*", help="question=answer pairs")
    ap.add_argument("--check", action="store_true", help="verify every rule against the indexed text")
    args = ap.parse_args(argv)
    try:
        verified = verify_rules(load_chunks(), rules)
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    if args.check:
        missing = [k for k in rules if k not in verified]
        for k in missing:
            print(f"to_verify  {k}: {rules[k].doc_id} p.{rules[k].page}  {rules[k].quote!r}")
        print(f"{len(rules) - len(missing)}/{len(rules)} rules verified")
        return 1 if missing else 0
    try:
        out = reply(dict(a.split("=", 1) for a in args.answers), verified)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if out["status"] == "need_more":
        q = out["next_question"]
        print(f"Next question ({q['id']}): {q['text']}")
        for o in q["options"]:
            print(f"  {q['id']}={o['id']}: {o['label']}")
        assert q["id"] in questions
        return 0
    if out["category"]:
        print(out["category"]["label"])
    print(out["reason"])
    for s in out["statements"]:
        print(f"  [{s['topic']}] {s['text']} [{s['doc_id']} p.{s['page']}]")
    for n in out["notices"]:
        print(f"  Status note: {n}")
    return 0
