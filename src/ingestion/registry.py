"""Read the document registry (data/sources.csv).

The registry is the single source of truth for document metadata; every later stage
(extraction, chunking, indexing, API) gets title/authority/date/url from here by doc_id.
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "data" / "sources.csv"
REPORT = ROOT / "data" / "sources_report.csv"


def load_registry(verified_only: bool = True, path: Path = REGISTRY) -> list[dict]:
    """Return registry rows (as dicts). By default only rows with status=verified (SRS CR-2)."""
    if not path.exists():
        raise FileNotFoundError(f"Registry not found: {path}")
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if verified_only:
        rows = [r for r in rows if (r.get("status") or "").strip() == "verified"]
    return rows


def document_notices(path: Path = REGISTRY) -> dict[str, str]:
    """doc_id -> status notice that must accompany any answer citing that document (column `notice`)."""
    return {r["doc_id"]: r["notice"].strip() for r in load_registry(path=path) if (r.get("notice") or "").strip()}


def pdf_path(row: dict) -> Path | None:
    """Resolve a row's PDF: local_path may be the file itself or its folder (<folder>/<doc_id>.pdf)."""
    lp = (row.get("local_path") or "").strip()
    if not lp:
        return None
    p = ROOT / lp
    if p.is_file():
        return p
    guess = p / f"{row['doc_id']}.pdf"
    return guess if guess.is_file() else None


def known_hashes(path: Path = REPORT) -> dict[str, str]:
    """doc_id -> sha256 recorded by scripts/check_sources.py (empty if the report is missing)."""
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as f:
        return {r["doc_id"]: r["sha256"] for r in csv.DictReader(f) if r.get("sha256")}
