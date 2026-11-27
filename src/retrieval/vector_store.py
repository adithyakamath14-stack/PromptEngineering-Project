"""Day 9: persistent ChromaDB vector store (SRS FR-R2, FR-R3).

Loads the vectors from data/processed/embeddings.npy (built by src.retrieval.embed) into a persistent
ChromaDB collection at CHROMA_DIR (.env; default data/chroma), cosine space, one record per chunk:
    id = chunk_id, document = chunk text, embedding = precomputed vector,
    metadata = doc_id, page, section, title, authority, jurisdiction, category, doc_type, date, url
Rebuilding is idempotent: the collection is dropped and recreated from the current files.

Usage (from the project root):
    python -m src.retrieval.vector_store build      # (re)build the collection
    python -m src.retrieval.vector_store check      # count == chunks, filter query, parity with numpy search
    python -m src.retrieval.vector_store query "Do I need NBA approval?" --jurisdiction IN -k 5
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

from src.ingestion.registry import ROOT
from src.retrieval.corpus import CATEGORIES, CHUNKS, JURISDICTIONS, load_chunks
from src.retrieval.embed import OUT_DIR, file_sha256, load_model

COLLECTION = "ip_sakti_chunks"
META_KEYS = ("doc_id", "page", "section", "title", "authority", "jurisdiction", "category", "doc_type", "date",
             "url")


def chroma_dir() -> Path:
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    return ROOT / os.environ.get("CHROMA_DIR", "data/chroma")


def get_client(path: Path | None = None):
    import chromadb
    from chromadb.config import Settings
    return chromadb.PersistentClient(path=str(path or chroma_dir()),
                                     settings=Settings(anonymized_telemetry=False))


def _load_embeddings() -> tuple[list[dict], np.ndarray, dict]:
    meta_path, npy = OUT_DIR / "embeddings_meta.json", OUT_DIR / "embeddings.npy"
    if not npy.exists() or not meta_path.exists():
        raise FileNotFoundError("embeddings not found - run `python -m src.retrieval.embed`")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    chunks = load_chunks()
    if [c["chunk_id"] for c in chunks] != meta["chunk_ids"]:
        raise ValueError("embeddings are stale (chunk ids differ) - re-run `python -m src.retrieval.embed`")
    vecs = np.load(npy)
    if vecs.shape[0] != len(chunks):
        raise ValueError(f"embeddings.npy has {vecs.shape[0]} rows but there are {len(chunks)} chunks")
    return chunks, vecs, meta


def build(path: Path | None = None) -> int:
    try:
        chunks, vecs, meta = _load_embeddings()
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    t0 = time.perf_counter()
    client = get_client(path)
    if COLLECTION in [c.name for c in client.list_collections()]:
        client.delete_collection(COLLECTION)                      # idempotent rebuild
    col = client.create_collection(
        COLLECTION, configuration={"hnsw": {"space": "cosine"}},
        metadata={"embedding_model": meta["model"], "pooling": meta["pooling"],
                  "query_prefix": meta.get("query_prefix", ""),
                  "chunks_sha256": meta["chunks_sha256"], "built": time.strftime("%Y-%m-%d %H:%M:%S")})
    batch = min(client.get_max_batch_size(), 1000)
    for s in range(0, len(chunks), batch):
        part = chunks[s:s + batch]
        col.add(ids=[c["chunk_id"] for c in part],
                documents=[c["text"] for c in part],
                embeddings=vecs[s:s + batch].tolist(),
                metadatas=[{k: c[k] for k in META_KEYS} for c in part])   # values are str/int, never None
    print(f"collection '{COLLECTION}' at {chroma_dir().relative_to(ROOT)}: {col.count()} records "
          f"({meta['model']}, {meta['pooling']}) in {time.perf_counter() - t0:.1f}s")
    return 0 if col.count() == len(chunks) else 1


def _where(jurisdiction: str | None, category: str | None) -> dict | None:
    conds = []
    if jurisdiction and jurisdiction != "ALL":
        if jurisdiction not in JURISDICTIONS:
            raise ValueError(f"jurisdiction must be ALL, IN or INTL, got {jurisdiction!r}")
        conds.append({"jurisdiction": jurisdiction})
    if category:
        if category not in CATEGORIES:
            raise ValueError(f"category must be one of {sorted(CATEGORIES)}, got {category!r}")
        conds.append({"category": category})
    if not conds:
        return None
    return conds[0] if len(conds) == 1 else {"$and": conds}


class ChromaRetriever:
    """Embedding search through ChromaDB; same interface as TfidfRetriever / EmbeddingRetriever."""

    def __init__(self, path: Path | None = None, model=None):
        client = get_client(path)
        try:
            self.collection = client.get_collection(COLLECTION)
        except Exception as e:
            raise FileNotFoundError(f"ChromaDB collection '{COLLECTION}' not found - run "
                                    f"`python -m src.retrieval.vector_store build` ({e})") from e
        self.info = self.collection.metadata or {}
        if CHUNKS.exists() and self.info.get("chunks_sha256") != file_sha256(CHUNKS):
            raise ValueError("ChromaDB was built from an older chunks.jsonl - re-run embed + vector_store build")
        self.model = model or load_model(self.info.get("embedding_model"))
        self.chunks = load_chunks()          # for evaluate.py (count) and metadata parity

    def search(self, query: str, k: int = 5, jurisdiction: str | None = None,
               category: str | None = None) -> list[dict]:
        query = (query or "").strip()
        if not query:
            raise ValueError("query is empty")
        where = _where(jurisdiction, category)
        q = self.model.encode([self.info.get("query_prefix", "") + query], normalize_embeddings=True,
                              convert_to_numpy=True)[0]
        res = self.collection.query(query_embeddings=[q.tolist()], n_results=k, where=where,
                                    include=["documents", "metadatas", "distances"])
        out = []
        for cid, doc, md, dist in zip(res["ids"][0], res["documents"][0], res["metadatas"][0],
                                      res["distances"][0], strict=True):
            out.append({"chunk_id": cid, "text": doc, **md, "score": round(1.0 - float(dist), 4)})
        return out


def check() -> int:
    """Done-when checks for Day 9."""
    from src.retrieval.embed import EmbeddingRetriever
    from src.retrieval.evaluate import load_questions
    try:
        r = ChromaRetriever()
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    n_lines = sum(1 for _ in CHUNKS.open(encoding="utf-8"))
    ok = True
    print(f"count(): {r.collection.count()}  chunks.jsonl lines: {n_lines}  "
          f"{'OK' if r.collection.count() == n_lines else 'MISMATCH'}")
    ok &= r.collection.count() == n_lines

    q = "disclosure of the source of genetic resources in patent applications"
    for jur, cat in (("INTL", None), ("IN", "biodiversity_abs"), (None, "trademark")):
        res = r.search(q, k=5, jurisdiction=jur, category=cat)
        good = all((not jur or x["jurisdiction"] == jur) and (not cat or x["category"] == cat) for x in res)
        ok &= good and len(res) > 0
        print(f"filter jurisdiction={jur} category={cat}: {len(res)} results, all match filter: {good} "
              f"-> {', '.join(x['doc_id'] + ' p.' + str(x['page']) for x in res)}")

    # Parity with exact numpy search: HNSW is approximate, so compare top-5 ids on the eval questions.
    exact = EmbeddingRetriever(model=r.model)
    same, overlap = 0, []
    for qq in load_questions():
        a = [x["chunk_id"] for x in r.search(qq["question"], k=5)]
        b = [x["chunk_id"] for x in exact.search(qq["question"], k=5)]
        same += a == b
        overlap.append(len(set(a) & set(b)) / 5)
    print(f"parity with numpy search on {len(overlap)} questions: identical top-5 for {same}, "
          f"mean top-5 overlap {sum(overlap) / len(overlap):.3f}")
    print("CHECK", "PASSED" if ok else "FAILED")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="ChromaDB vector store")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    sub.add_parser("check")
    qp = sub.add_parser("query")
    qp.add_argument("question")
    qp.add_argument("-k", type=int, default=5)
    qp.add_argument("--jurisdiction", choices=["ALL", *sorted(JURISDICTIONS)], default="ALL")
    qp.add_argument("--category", choices=sorted(CATEGORIES))
    args = ap.parse_args(argv)
    if args.cmd == "build":
        return build()
    if args.cmd == "check":
        return check()
    try:
        r = ChromaRetriever()
        results = r.search(args.question, k=args.k, jurisdiction=args.jurisdiction, category=args.category)
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    for i, x in enumerate(results, 1):
        sec = f" · {x['section']}" if x["section"] else ""
        print(f"{i}. [{x['doc_id']} p.{x['page']}]{sec}  score {x['score']:.3f}  ({x['jurisdiction']}, {x['date']})")
        print(f"   {x['title']}\n   {x['text'][:220]}…\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
