"""Day 8: sentence embeddings for all chunks (SRS FR-R2).

Encodes every chunk with the model in EMBEDDING_MODEL (.env; default all-MiniLM-L6-v2), L2-normalised,
and saves:
    data/processed/embeddings.npy        float32 [n_chunks, dim], row i = chunk_ids[i]
    data/processed/embeddings_meta.json  model, pooling, chunk_ids, sha256 of chunks.jsonl, runtime

Pooling (MiniLM reads at most 256 tokens; 45% of our chunks are longer, see PROJECT_LOG D-029):
    truncate  embed the chunk as is; the model ignores everything after 256 tokens (default)
    windows   split a long chunk into <=254-token windows, embed each, token-weighted mean
              (measured on Day 8: same Hit@5, MRR +0.004, ~20% slower -> not the default)

Usage (from the project root):
    python -m src.retrieval.embed                         # build; only new or changed chunk texts are encoded
    python -m src.retrieval.embed --full                  # encode everything (~18 min on CPU)
    python -m src.retrieval.embed --pooling windows       # build with window pooling
    python -m src.retrieval.embed --query "Do I need NBA approval before filing a patent?"
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

from src.ingestion.registry import ROOT
from src.retrieval.corpus import CATEGORIES, CHUNKS, JURISDICTIONS, load_chunks

OUT_DIR = ROOT / "data" / "processed"
DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
WINDOW_TOKENS = 254          # + [CLS] and [SEP] = 256, the model's limit
BATCH = 64
# Some retrieval models expect an instruction in front of the *query* (never the passages).
QUERY_PREFIX = {"BAAI/bge-small-en-v1.5": "Represent this sentence for searching relevant passages: "}


def model_name() -> str:
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    return os.environ.get("EMBEDDING_MODEL", DEFAULT_MODEL)


def load_model(name: str | None = None):
    from sentence_transformers import SentenceTransformer  # slow import: only when needed
    from transformers.utils import logging as hf_logging
    hf_logging.set_verbosity_error()   # "sequence longer than 256" warning: windows never exceed the limit
    return SentenceTransformer(name or model_name(), device="cpu")


def _windows(tokenizer, text: str) -> list[tuple[str, int]]:
    """Split text into pieces of <= WINDOW_TOKENS tokens (by character offsets); returns (piece, n_tokens)."""
    enc = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True)
    offs = enc["offset_mapping"]
    if len(offs) <= WINDOW_TOKENS:
        return [(text, max(len(offs), 1))]
    pieces = []
    for s in range(0, len(offs), WINDOW_TOKENS):
        part = offs[s:s + WINDOW_TOKENS]
        pieces.append((text[part[0][0]:part[-1][1]], len(part)))
    return pieces


def embed_texts(model, texts: list[str], pooling: str = "windows", show_progress: bool = True) -> np.ndarray:
    """L2-normalised float32 embeddings, one row per text."""
    if pooling == "truncate":
        vecs = model.encode(texts, batch_size=BATCH, normalize_embeddings=True,
                            show_progress_bar=show_progress, convert_to_numpy=True)
        return vecs.astype(np.float32)
    if pooling != "windows":
        raise ValueError(f"unknown pooling {pooling!r}")
    pieces, owner, weight = [], [], []
    for i, t in enumerate(texts):
        for piece, n in _windows(model.tokenizer, t):
            pieces.append(piece)
            owner.append(i)
            weight.append(n)
    pv = model.encode(pieces, batch_size=BATCH, normalize_embeddings=True,
                      show_progress_bar=show_progress, convert_to_numpy=True)
    out = np.zeros((len(texts), pv.shape[1]), dtype=np.float32)
    np.add.at(out, np.array(owner), pv * np.array(weight, dtype=np.float32)[:, None])
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    return out


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text_sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def saved_vectors(out_dir: Path, name: str, pooling: str) -> dict[str, np.ndarray]:
    """text hash -> vector from the last build, only if it used the same model and pooling."""
    meta_path, npy = out_dir / "embeddings_meta.json", out_dir / "embeddings.npy"
    if not (meta_path.exists() and npy.exists()):
        return {}
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    vecs = np.load(npy)
    if (meta.get("model"), meta.get("pooling")) != (name, pooling) or len(meta.get("text_sha", [])) != len(vecs):
        return {}
    return dict(zip(meta["text_sha"], vecs, strict=True))


def build(pooling: str, out_dir: Path = OUT_DIR, name: str | None = None, reuse: bool = True) -> int:
    try:
        chunks = load_chunks()
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    name = name or model_name()
    t0 = time.perf_counter()
    try:
        model = load_model(name)
    except Exception as e:  # no internet on first download, bad model name, ...
        print(f"cannot load embedding model {name!r}: {e}", file=sys.stderr)
        return 1
    t1 = time.perf_counter()
    hashes = [text_sha(c["text"]) for c in chunks]
    old = saved_vectors(out_dir, name, pooling) if reuse else {}
    todo = [i for i, h in enumerate(hashes) if h not in old]
    print(f"{len(chunks) - len(todo)} chunks unchanged (vectors reused), {len(todo)} to encode")
    new = embed_texts(model, [chunks[i]["text"] for i in todo], pooling) if todo else []
    fresh = {hashes[i]: v for i, v in zip(todo, new, strict=True)}
    vecs = np.stack([fresh[h] if h in fresh else old[h] for h in hashes]).astype(np.float32)
    t2 = time.perf_counter()

    out_dir.mkdir(parents=True, exist_ok=True)
    np.save(out_dir / "embeddings.npy", vecs)
    meta = {"model": name, "pooling": pooling, "query_prefix": QUERY_PREFIX.get(name, ""),
            "max_seq_length": model.max_seq_length, "dim": int(vecs.shape[1]), "n": len(chunks),
            "chunk_ids": [c["chunk_id"] for c in chunks], "chunks_sha256": file_sha256(CHUNKS), "text_sha": hashes,
            "encoded": len(todo),
            "created": time.strftime("%Y-%m-%d %H:%M:%S"), "encode_seconds": round(t2 - t1, 1),
            "model_load_seconds": round(t1 - t0, 1)}
    (out_dir / "embeddings_meta.json").write_text(json.dumps(meta), encoding="utf-8")
    print(f"\n{len(chunks)} chunks -> {vecs.shape} float32 ({vecs.nbytes / 1e6:.1f} MB), model {name}, "
          f"pooling {pooling}")
    print(f"model load {t1 - t0:.1f}s, encode {t2 - t1:.1f}s ({1000 * (t2 - t1) / max(len(todo), 1):.0f} ms/chunk) "
          f"-> {(out_dir / 'embeddings.npy').relative_to(ROOT)}")
    return 0


class EmbeddingRetriever:
    """Cosine search over the saved embeddings in memory (same interface as TfidfRetriever).

    Used for evaluation and as a fallback; the API will use ChromaDB (Day 9-10).
    """

    def __init__(self, out_dir: Path = OUT_DIR, model=None):
        meta_path, npy = out_dir / "embeddings_meta.json", out_dir / "embeddings.npy"
        if not npy.exists() or not meta_path.exists():
            raise FileNotFoundError("embeddings not found - run `python -m src.retrieval.embed`")
        self.meta = json.loads(meta_path.read_text(encoding="utf-8"))
        self.chunks = load_chunks()
        if [c["chunk_id"] for c in self.chunks] != self.meta["chunk_ids"]:
            raise ValueError("embeddings are stale (chunk ids differ) - re-run `python -m src.retrieval.embed`")
        self.vectors = np.load(npy)
        self.model = model or load_model(self.meta["model"])
        self._jur = np.array([c["jurisdiction"] for c in self.chunks])
        self._cat = np.array([c["category"] for c in self.chunks])

    def search(self, query: str, k: int = 5, jurisdiction: str | None = None,
               category: str | None = None) -> list[dict]:
        query = (query or "").strip()
        if not query:
            raise ValueError("query is empty")
        if jurisdiction and jurisdiction != "ALL" and jurisdiction not in JURISDICTIONS:
            raise ValueError(f"jurisdiction must be ALL, IN or INTL, got {jurisdiction!r}")
        if category and category not in CATEGORIES:
            raise ValueError(f"category must be one of {sorted(CATEGORIES)}, got {category!r}")
        q = self.model.encode([self.meta.get("query_prefix", "") + query], normalize_embeddings=True,
                              convert_to_numpy=True)[0]
        scores = self.vectors @ q
        mask = np.ones(len(scores), dtype=bool)
        if jurisdiction and jurisdiction != "ALL":
            mask &= self._jur == jurisdiction
        if category:
            mask &= self._cat == category
        scores = np.where(mask, scores, -2.0)
        top = np.argsort(-scores, kind="stable")[:k]
        return [{**self.chunks[i], "score": round(float(scores[i]), 4)} for i in top if scores[i] > -2.0]


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Build or query chunk embeddings")
    ap.add_argument("--pooling", choices=["truncate", "windows"], default="truncate")
    ap.add_argument("--model", help="override EMBEDDING_MODEL from .env (e.g. BAAI/bge-small-en-v1.5)")
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR, help="where to write/read the embeddings")
    ap.add_argument("--query", help="search the saved embeddings instead of building")
    ap.add_argument("--full", action="store_true", help="encode every chunk, reuse nothing")
    ap.add_argument("-k", type=int, default=5)
    args = ap.parse_args(argv)
    out_dir = args.out_dir if args.out_dir.is_absolute() else ROOT / args.out_dir
    if not args.query:
        return build(args.pooling, out_dir, args.model, reuse=not args.full)
    try:
        r = EmbeddingRetriever(out_dir)
    except (FileNotFoundError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    print(f"Q: {args.query}   (model {r.meta['model']}, pooling {r.meta['pooling']})\n")
    for i, x in enumerate(r.search(args.query, k=args.k), 1):
        sec = f" · {x['section']}" if x["section"] else ""
        print(f"{i}. [{x['doc_id']} p.{x['page']}]{sec}  score {x['score']:.3f}\n   {x['text'][:250]}…\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
