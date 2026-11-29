"""Day 10: single retrieval entry point for the RAG pipeline and the API (SRS FR-R1..FR-R5).

    from src.retrieval.search import search
    out = search("Do I need NBA approval before filing a patent?", mode="hybrid", k=5, jurisdiction="IN")
    out -> {"mode", "results": [chunk + metadata + score], "sufficient_evidence": bool,
            "gate_score": float, "threshold": float}

Modes:
    tfidf      TF-IDF baseline (src.retrieval.tfidf)
    embedding  sentence embeddings served by ChromaDB (falls back to in-memory numpy if ChromaDB fails)
    hybrid     reciprocal rank fusion (RRF) of tfidf + embedding rankings
Relevance gate (FR-R4): `sufficient_evidence` = gate_score >= THRESHOLD[mode]. gate_score is the best
embedding cosine similarity for embedding/hybrid, the best TF-IDF cosine for tfidf. Thresholds chosen on
the eval set on Day 10 (PROJECT_LOG D-035).

CLI:  python -m src.retrieval.search "question" --mode hybrid -k 5 --jurisdiction IN
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict

from src.retrieval.corpus import CATEGORIES, JURISDICTIONS

MODES = ("hybrid", "embedding", "tfidf")
DEFAULT_MODE = "hybrid"
RRF_K = 60          # standard RRF constant (Cormack et al. 2009); not tuned on our eval set
FUSE_DEPTH = 50     # how many results each retriever contributes to the fusion
# bge-small (D-035, re-measured Day 19, D-066): 0.63 lies between off-topic queries (max 0.619 over 12 probes)
# and the weakest answerable question (0.648; 0.638 with the India filter). In-domain but unanswerable questions
# pass the gate and are refused by the LLM prompt (FR-G2). TF-IDF scores cannot separate them (R-009): minimal
# gate only.
THRESHOLD = {"hybrid": 0.63, "embedding": 0.63, "tfidf": 0.05}

_cache: dict[str, object] = {}


class HybridRetriever:
    """Reciprocal rank fusion: score(chunk) = sum over retrievers of 1 / (RRF_K + rank)."""

    def __init__(self, sparse, dense, rrf_k: int = RRF_K, depth: int = FUSE_DEPTH):
        self.sparse, self.dense, self.rrf_k, self.depth = sparse, dense, rrf_k, depth
        self.chunks = dense.chunks

    def search(self, query: str, k: int = 5, jurisdiction: str | None = None,
               category: str | None = None) -> list[dict]:
        a = self.sparse.search(query, k=self.depth, jurisdiction=jurisdiction, category=category)
        b = self.dense.search(query, k=self.depth, jurisdiction=jurisdiction, category=category)
        fused: dict[str, float] = defaultdict(float)
        rec: dict[str, dict] = {}
        for results, name in ((a, "tfidf_rank"), (b, "embedding_rank")):
            for rank, r in enumerate(results, 1):
                fused[r["chunk_id"]] += 1.0 / (self.rrf_k + rank)
                rec.setdefault(r["chunk_id"], {k_: v for k_, v in r.items() if k_ != "score"})[name] = rank
        gate = b[0]["score"] if b else 0.0      # best embedding similarity for this query
        order = sorted(fused, key=lambda cid: -fused[cid])[:k]
        return [{**rec[cid], "score": round(fused[cid], 5), "gate_score": gate} for cid in order]


def get_retriever(mode: str):
    """Build retrievers once per process (model load + TF-IDF fit take seconds) and share them."""
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, got {mode!r}")
    if mode in _cache:
        return _cache[mode]
    if mode == "tfidf":
        from src.retrieval.tfidf import TfidfRetriever
        _cache[mode] = TfidfRetriever()
    elif mode == "embedding":
        try:
            from src.retrieval.vector_store import ChromaRetriever
            _cache[mode] = ChromaRetriever()
        except Exception as e:  # missing/stale DB, ChromaDB error: keep serving from the .npy (D-030)
            print(f"[WARN] ChromaDB unavailable ({e}); using in-memory embeddings", file=sys.stderr)
            from src.retrieval.embed import EmbeddingRetriever
            _cache[mode] = EmbeddingRetriever()
    else:
        _cache[mode] = HybridRetriever(get_retriever("tfidf"), get_retriever("embedding"))
    return _cache[mode]


def search(query: str, mode: str = DEFAULT_MODE, k: int = 5, jurisdiction: str | None = None,
           category: str | None = None) -> dict:
    """Retrieve top-k chunks and decide whether the evidence is strong enough to answer."""
    if jurisdiction and jurisdiction != "ALL" and jurisdiction not in JURISDICTIONS:
        raise ValueError(f"jurisdiction must be ALL, IN or INTL, got {jurisdiction!r}")
    if category and category not in CATEGORIES:
        raise ValueError(f"category must be one of {sorted(CATEGORIES)}, got {category!r}")
    results = get_retriever(mode).search(query, k=k, jurisdiction=jurisdiction, category=category)
    gate = results[0].get("gate_score", results[0]["score"]) if results else 0.0
    return {"mode": mode, "results": results, "gate_score": round(float(gate), 4),
            "threshold": THRESHOLD[mode], "sufficient_evidence": bool(results) and gate >= THRESHOLD[mode]}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Search the corpus (tfidf | embedding | hybrid)")
    ap.add_argument("question")
    ap.add_argument("--mode", choices=MODES, default=DEFAULT_MODE)
    ap.add_argument("-k", type=int, default=5)
    ap.add_argument("--jurisdiction", choices=["ALL", *sorted(JURISDICTIONS)], default="ALL")
    ap.add_argument("--category", choices=sorted(CATEGORIES))
    args = ap.parse_args(argv)
    try:
        out = search(args.question, args.mode, args.k, args.jurisdiction, args.category)
    except (FileNotFoundError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    verdict = "sufficient" if out["sufficient_evidence"] else "INSUFFICIENT -> refuse"
    print(f"mode {out['mode']}  gate score {out['gate_score']:.3f} vs threshold {out['threshold']:.3f}: {verdict}\n")
    for i, r in enumerate(out["results"], 1):
        sec = f" · {r['section']}" if r["section"] else ""
        ranks = f"  (tfidf #{r.get('tfidf_rank', '-')}, emb #{r.get('embedding_rank', '-')})" \
            if out["mode"] == "hybrid" else ""
        print(f"{i}. [{r['doc_id']} p.{r['page']}]{sec}  score {r['score']}{ranks}\n   {r['text'][:200]}…\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
