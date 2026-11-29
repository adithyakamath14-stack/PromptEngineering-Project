"""Load chunks.jsonl and join document metadata from data/sources.csv (SRS section 7).

Shared by the TF-IDF baseline (Day 5), the vector store (Day 9) and the API.
"""
from __future__ import annotations

import json
from pathlib import Path

from src.ingestion.registry import ROOT, load_registry

CHUNKS = ROOT / "data" / "processed" / "chunks.jsonl"
META_FIELDS = ("title", "authority", "jurisdiction", "category", "doc_type", "date", "official_url")
JURISDICTIONS = {"IN", "INTL"}
CATEGORIES = {"ayush_regulatory", "patent", "trademark", "biodiversity_abs", "traditional_knowledge",
              "drug_regulation", "food_cosmetic", "geographical_indication", "copyright", "design",
              "plant_variety", "advertising_labelling", "international_ip"}


def load_chunks(path: Path = CHUNKS) -> list[dict]:
    """Chunks of verified documents, each with registry metadata added (`url` = official_url)."""
    if not path.exists():
        raise FileNotFoundError(f"{path.relative_to(ROOT)} not found - run `python -m src.ingestion.chunk`")
    registry = {r["doc_id"]: r for r in load_registry(verified_only=True)}
    chunks, skipped = [], set()
    with path.open(encoding="utf-8") as f:
        for line in f:
            c = json.loads(line)
            row = registry.get(c["doc_id"])
            if row is None:            # document no longer verified: never serve it (SRS CR-2)
                skipped.add(c["doc_id"])
                continue
            for field in META_FIELDS:
                c[field] = (row.get(field) or "").strip()
            c["url"] = c.pop("official_url")
            chunks.append(c)
    if skipped:
        print(f"[WARN] chunks for non-verified docs ignored: {', '.join(sorted(skipped))} - re-run chunking")
    if not chunks:
        raise ValueError("chunks.jsonl contains no chunks of verified documents")
    return chunks
