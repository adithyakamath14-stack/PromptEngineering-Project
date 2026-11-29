"""Day 3: extract text per page from every verified PDF -> data/processed/pages.jsonl.

One JSON object per PDF page (SRS section 7):
    {"doc_id": "BD-003", "page": 17, "text": "...", "has_text_layer": true}

- Only registry rows with status=verified are processed (SRS CR-2).
- `page` is the 1-based PDF page index, i.e. the number a PDF viewer shows, so a citation
  [doc_id p.N] opens the right page. It is NOT the number printed on the page.
- Text is stored exactly as PyMuPDF returns it; cleaning happens on Day 4 (clean.py).
- `has_text_layer` is false for pages with almost no extractable text (scanned forms,
  cover images). No OCR for MVP: no verified document needs it (see PROJECT_LOG R-003).

Usage (from the project root):
    python -m src.ingestion.extract                 # extract all verified docs
    python -m src.ingestion.extract --sample 5      # print 5 random pages per doc for spot-checking
    python -m src.ingestion.extract --sample 5 --doc BD-003
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import time
from pathlib import Path

from src.ingestion.registry import ROOT, known_hashes, load_registry, pdf_path

try:
    import pymupdf
except ImportError:  # pragma: no cover
    sys.exit("PyMuPDF is not installed: pip install -r requirements.txt")

OUT = ROOT / "data" / "processed" / "pages.jsonl"
MIN_CHARS = 25          # fewer non-space characters than this => treat page as having no text layer
HINDI_RATIO = 0.30      # share of Devanagari letters above which a page counts as Hindi (report/sample only)
# Booklets with two printed pages on each landscape PDF page: read the left half, then the right half.
# The citation page stays the PDF page.
TWO_UP = {"CBD-002"}


def devanagari_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum("ऀ" <= c <= "ॿ" for c in letters) / len(letters)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def page_text(doc_id: str, page) -> str:
    r = page.rect
    if doc_id in TWO_UP and r.width > r.height:
        middle = r.x0 + r.width / 2
        halves = (pymupdf.Rect(r.x0, r.y0, middle, r.y1), pymupdf.Rect(middle, r.y0, r.x1, r.y1))
        return "\n".join(page.get_text("text", clip=h) for h in halves)
    return page.get_text("text")


def extract_pdf(doc_id: str, path: Path) -> list[dict]:
    """Return one record per page. Raises on unreadable PDFs (caller reports and continues)."""
    records = []
    with pymupdf.open(path) as doc:
        if doc.needs_pass:
            raise ValueError("PDF is password-protected")
        for i, page in enumerate(doc, start=1):
            try:
                text = page_text(doc_id, page)
            except Exception as e:  # one broken page must not lose the whole document
                print(f"  [WARN] {doc_id} p.{i}: cannot read page ({e}); stored as empty", file=sys.stderr)
                text = ""
            n_chars = len("".join(text.split()))
            records.append({"doc_id": doc_id, "page": i, "text": text,
                            "has_text_layer": n_chars >= MIN_CHARS})
    return records


def run_extract() -> int:
    try:
        rows = load_registry(verified_only=True)
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 1
    if not rows:
        print("No verified documents in data/sources.csv - nothing to extract.", file=sys.stderr)
        return 1

    hashes = known_hashes()
    all_records, failed, stats = [], [], []
    t0 = time.time()
    for r in rows:
        doc_id = r["doc_id"]
        path = pdf_path(r)
        if path is None:
            failed.append((doc_id, "PDF not found at local_path"))
            continue
        expected = hashes.get(doc_id)
        if expected and sha256(path) != expected:
            print(f"  [WARN] {doc_id}: file differs from sources_report.csv - "
                  "re-run scripts/check_sources.py", file=sys.stderr)
        try:
            recs = extract_pdf(doc_id, path)
        except Exception as e:
            failed.append((doc_id, f"cannot open: {e}"))
            continue
        all_records.extend(recs)
        text_pages = [x for x in recs if x["has_text_layer"]]
        stats.append({
            "doc_id": doc_id,
            "pages": len(recs),
            "text": len(text_pages),
            "empty": len(recs) - len(text_pages),
            "hindi": sum(devanagari_ratio(x["text"]) > HINDI_RATIO for x in text_pages),
            "words": sum(len(x["text"].split()) for x in text_pages),
        })

    if not all_records:
        print("Nothing extracted.", file=sys.stderr)
        for d, why in failed:
            print(f"  [FAIL] {d}: {why}", file=sys.stderr)
        return 1

    # Write to a temp file first so a crash never leaves a half-written pages.jsonl.
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".jsonl.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for rec in all_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    tmp.replace(OUT)

    print(f"{'doc_id':<10}{'pages':>6}{'text':>6}{'empty':>6}{'hindi':>6}{'words':>9}")
    for s in stats:
        print(f"{s['doc_id']:<10}{s['pages']:>6}{s['text']:>6}{s['empty']:>6}{s['hindi']:>6}{s['words']:>9}")
    tot = {k: sum(s[k] for s in stats) for k in ("pages", "text", "empty", "hindi", "words")}
    print(f"{'TOTAL':<10}{tot['pages']:>6}{tot['text']:>6}{tot['empty']:>6}{tot['hindi']:>6}{tot['words']:>9}")
    print(f"\n{len(stats)} documents, {len(all_records)} pages -> {OUT.relative_to(ROOT)} "
          f"({time.time() - t0:.1f}s)")
    print("empty = no text layer (skipped later); hindi = pages >30% Devanagari "
          "(Day 4 clean.py removes Hindi line by line; some pages are mixed)")
    for d, why in failed:
        print(f"  [FAIL] {d}: {why}")
    return 1 if failed else 0


def run_sample(n: int, doc: str | None, seed: int, chars: int) -> int:
    """Print n random English text pages per document, to compare by eye against the PDF."""
    if not OUT.exists():
        print(f"{OUT.relative_to(ROOT)} not found - run `python -m src.ingestion.extract` first.",
              file=sys.stderr)
        return 1
    by_doc: dict[str, list[dict]] = {}
    with OUT.open(encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            if rec["has_text_layer"] and devanagari_ratio(rec["text"]) <= HINDI_RATIO:
                by_doc.setdefault(rec["doc_id"], []).append(rec)
    if doc:
        if doc not in by_doc:
            print(f"No English text pages for {doc}. Known: {', '.join(by_doc)}", file=sys.stderr)
            return 1
        by_doc = {doc: by_doc[doc]}
    rng = random.Random(seed)
    for doc_id, recs in by_doc.items():
        for rec in sorted(rng.sample(recs, min(n, len(recs))), key=lambda x: x["page"]):
            snippet = " ".join(rec["text"].split())[:chars]
            print(f"\n=== {doc_id}  PDF page {rec['page']} ===\n{snippet}")
    return 0


def main(argv: list[str] | None = None) -> int:
    # Windows consoles default to cp1252 and crash on Devanagari or symbols such as the rupee sign.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sample", type=int, metavar="N",
                    help="print N random pages per doc instead of extracting")
    ap.add_argument("--doc", help="with --sample: only this doc_id")
    ap.add_argument("--seed", type=int, default=7, help="random seed for --sample (default 7)")
    ap.add_argument("--chars", type=int, default=400,
                    help="characters to show per sampled page (default 400)")
    args = ap.parse_args(argv)
    if args.sample:
        return run_sample(args.sample, args.doc, args.seed, args.chars)
    return run_extract()


if __name__ == "__main__":
    sys.exit(main())
