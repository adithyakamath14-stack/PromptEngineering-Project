"""Day 5: TF-IDF baseline retrieval (SRS FR-R1, FR-R3, FR-R4).

Fits a TfidfVectorizer (1-2 grams, English stop words, sublinear tf) on all chunks and ranks
chunks by cosine similarity to the question. Optional jurisdiction/category filters.

Usage (from the project root):
    python -m src.retrieval.tfidf "Can I patent a traditional Ayurvedic formulation?"
    python -m src.retrieval.tfidf "trademark opposition period" -k 3 --category trademark
    python -m src.retrieval.tfidf "disclosure of origin" --jurisdiction INTL
"""
from __future__ import annotations

import argparse
import re
import sys
import time

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

from src.retrieval.corpus import CATEGORIES, JURISDICTIONS, load_chunks

# Legal references keep their brackets: "3(p)", "10(4)(d)(ii)(d)", "158b", "25d".
# A single letter is kept only after "schedule"/"form"/"part" ("Schedule T", "Form A").
RE_TOKEN = re.compile(r"\b\w+(?:\(\w{1,4}\))+|\b\w\w+\b|(?<=schedule )[a-z]\b|(?<=form )[a-z]\b|(?<=part )[a-z]\b")
RE_REF_PART = re.compile(r"\(\w{1,4}\)")
# The Trade Marks Act writes "trade mark" (707x, never "trademark"); the 2017 Rules and users write "trademark".
RE_TRADE_MARK = re.compile(r"\btrade[\s-]+mark(s?)\b")


def tokenize(text: str) -> list[str]:
    """Lower-cased tokens; a nested reference also yields its prefixes so "10(4)" matches "10(4)(d)(ii)(d)"."""
    out: list[str] = []
    text = RE_TRADE_MARK.sub(r"trademark\1", text.lower())
    for tok in RE_TOKEN.findall(text):
        if "(" in tok:
            base = tok[: tok.index("(")]
            out.append(base)
            for part in RE_REF_PART.findall(tok):
                base += part
                out.append(base)
        else:
            out.append(tok)
    return out


class TfidfRetriever:
    def __init__(self, chunks: list[dict] | None = None):
        self.chunks = chunks if chunks is not None else load_chunks()
        self.vectorizer = TfidfVectorizer(tokenizer=tokenize, token_pattern=None, lowercase=False,
                                          stop_words="english", ngram_range=(1, 2), sublinear_tf=True,
                                          min_df=1, max_df=0.9)
        self.matrix = self.vectorizer.fit_transform(c["text"] for c in self.chunks)
        self._jur = np.array([c["jurisdiction"] for c in self.chunks])
        self._cat = np.array([c["category"] for c in self.chunks])

    def search(self, query: str, k: int = 5, jurisdiction: str | None = None,
               category: str | None = None) -> list[dict]:
        """Top-k chunks with score > 0, best first. Each result = chunk fields + metadata + score."""
        query = (query or "").strip()
        if not query:
            raise ValueError("query is empty")
        if jurisdiction and jurisdiction != "ALL" and jurisdiction not in JURISDICTIONS:
            raise ValueError(f"jurisdiction must be ALL, IN or INTL, got {jurisdiction!r}")
        if category and category not in CATEGORIES:
            raise ValueError(f"category must be one of {sorted(CATEGORIES)}, got {category!r}")
        if k < 1:
            raise ValueError("k must be >= 1")

        scores = linear_kernel(self.vectorizer.transform([query]), self.matrix).ravel()  # rows are L2-normalised
        mask = np.ones(len(scores), dtype=bool)
        if jurisdiction and jurisdiction != "ALL":
            mask &= self._jur == jurisdiction
        if category:
            mask &= self._cat == category
        scores = np.where(mask, scores, -1.0)

        top = np.argsort(-scores, kind="stable")[:k]
        return [{**self.chunks[i], "score": round(float(scores[i]), 4)} for i in top if scores[i] > 0]


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="TF-IDF search over the chunked corpus")
    ap.add_argument("question")
    ap.add_argument("-k", type=int, default=5, help="number of results (default 5)")
    ap.add_argument("--jurisdiction", choices=["ALL", *sorted(JURISDICTIONS)], default="ALL")
    ap.add_argument("--category", choices=sorted(CATEGORIES))
    ap.add_argument("--chars", type=int, default=300, help="snippet length (default 300)")
    args = ap.parse_args(argv)

    t0 = time.perf_counter()
    try:
        retriever = TfidfRetriever()
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    t1 = time.perf_counter()
    try:
        results = retriever.search(args.question, k=args.k, jurisdiction=args.jurisdiction, category=args.category)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    t2 = time.perf_counter()

    print(f"Q: {args.question}")
    print(f"index: {len(retriever.chunks)} chunks, {len(retriever.vectorizer.vocabulary_):,} terms "
          f"(fit {t1 - t0:.1f}s, query {1000 * (t2 - t1):.0f} ms)\n")
    if not results:
        print("No matching chunks (no query term appears in the corpus).")
    for rank, r in enumerate(results, 1):
        sec = f" · {r['section']}" if r["section"] else ""
        print(f"{rank}. [{r['doc_id']} p.{r['page']}]{sec}  score {r['score']:.3f}")
        print(f"   {r['title']} — {r['authority']} ({r['jurisdiction']}, {r['date'] or 'undated'})")
        print(f"   {r['text'][:args.chars]}{'…' if len(r['text']) > args.chars else ''}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
