"""Day 22: trust features — confidence indicator (FR-T2), escalation to a person (FR-T3) and pointers to official
search and registry pages (FR-H2, FR-H3).

Confidence method (PROJECT_LOG D-076; measured by scripts/eval_confidence.py). Both search methods, keyword
(TF-IDF) and meaning (embeddings), rank the passages separately. A cited page counts as "agreed" when each method
had it among its first AGREE_RANK passages.
    high    every cited page agreed, and no citation had to be removed or regenerated
    medium  some cited pages agreed, or the answer had to be regenerated to fix a citation
    low     no cited page agreed, a citation had to be removed, or only one search method was used
It describes how well the search supports the answer. It is NOT the probability that the answer is legally right.
The similarity score is not used: on the Day 20 answers it did not separate right from wrong citations.

Links come from data/links.csv; only rows with status=verified are ever shown. No personal contact is configured,
so escalation is described generically.
"""
from __future__ import annotations

import csv
import re
from functools import lru_cache
from pathlib import Path

from src.ingestion.registry import ROOT

LINKS = ROOT / "data" / "links.csv"
AGREE_RANK = 5
MAX_POINTERS = 5
LINK_FIELDS = ("link_id", "title", "authority", "url", "note")

CONFIDENCE_NOTE = ("This shows how well the search supports the answer. It is not the chance that the answer is "
                   "legally correct.")

ESCALATION = {
    "refused": "These documents did not give a supported answer. For your question, ask a qualified IP facilitator "
               "or a registered patent or trade mark agent, or the authority that handles the subject.",
    "low_confidence": "The search support for this answer is weak. Check the cited pages, and ask a qualified IP "
                      "facilitator or the authority that handles the subject before relying on it.",
    "cannot_determine": "Ask a qualified IP facilitator or regulatory professional, or the authority that handles "
                        "the subject.",
    "unavailable": "The answer service is unavailable. For an urgent question, ask a qualified IP facilitator or the "
                   "authority that handles the subject.",
}

# category of a cited Indian document -> link topic
CATEGORY_TOPICS = {"patent": "patent", "trademark": "trademark", "design": "design", "copyright": "copyright",
                   "geographical_indication": "geographical_indication", "plant_variety": "plant_variety",
                   "biodiversity_abs": "biodiversity_abs", "ayush_regulatory": "ayush_regulatory",
                   "drug_regulation": "drug_regulation"}
DOCUMENT_TOPICS = {"COS-001": "drug_regulation", "FOOD-001": "food_cosmetic"}

RE_PATENTING = re.compile(r"\bpatent|prior[ -]art|\bnovel|\binvent", re.IGNORECASE)
RE_TRADITIONAL = re.compile(r"traditional|ayurved|siddha|unani|herb|plant|formulation|home remed", re.IGNORECASE)
RE_TKDL = re.compile(r"\bTKDL\b|traditional knowledge digital library", re.IGNORECASE)


@lru_cache(maxsize=1)
def verified_links(path: Path = LINKS) -> tuple[dict, ...]:
    if not path.exists():
        return ()
    with path.open(newline="", encoding="utf-8") as f:
        return tuple(r for r in csv.DictReader(f) if (r.get("status") or "").strip() == "verified")


def links_for(topics: tuple[str, ...], limit: int = MAX_POINTERS) -> list[dict]:
    """Verified links of the given topics, in the order of the topics, without repeats."""
    out: list[dict] = []
    for topic in topics:
        out += [{k: r[k] for k in LINK_FIELDS} for r in verified_links()
                if r["topic"] == topic and all(r["link_id"] != x["link_id"] for x in out)]
    return out[:limit]


def about_prior_art(question: str) -> bool:
    return bool(RE_TKDL.search(question) or (RE_PATENTING.search(question) and RE_TRADITIONAL.search(question)))


def pointers(question: str, citations: list[dict], categories: dict[str, str]) -> list[dict]:
    """FR-H2/H3: TKDL and patent search for patenting questions about traditional knowledge, then the registries
    that belong to the cited Indian documents. `categories` maps doc_id -> registry category."""
    topics = ["prior_art", "tkdl"] if about_prior_art(question) else []
    for c in citations:
        if c.get("jurisdiction") != "IN":
            continue
        topic = DOCUMENT_TOPICS.get(c["doc_id"]) or CATEGORY_TOPICS.get(categories.get(c["doc_id"], ""))
        if topic:
            topics.append(topic)
    return links_for(tuple(dict.fromkeys(topics)))


def confidence(cited: list[tuple[str, int]], retrieved: list[dict], regenerated: bool = False,
               removed: bool = False) -> dict:
    ranked: dict[tuple[str, int], list[int]] = {}
    for r in retrieved:
        best = ranked.setdefault((r["doc_id"], r["page"]), [10**6, 10**6])
        best[0] = min(best[0], r.get("tfidf_rank", 10**6))
        best[1] = min(best[1], r.get("embedding_rank", 10**6))
    agreed = [key for key in cited if max(ranked.get(key, [10**6, 10**6])) <= AGREE_RANK]
    if removed:
        level, why = "low", "A citation that did not match the retrieved pages was removed."
    elif not any("tfidf_rank" in r or "embedding_rank" in r for r in retrieved):
        level, why = "low", "Only one search method was used, so agreement could not be checked."
    elif not agreed:
        level, why = "low", "No cited page was ranked highly by both search methods."
    elif len(agreed) < len(cited):
        level, why = "medium", "Only some cited pages were ranked highly by both search methods."
    elif regenerated:
        level, why = "medium", "The answer had to be generated a second time to fix a citation."
    else:
        level, why = "high", "Every cited page was ranked highly by both search methods."
    return {"level": level, "reason": why, "note": CONFIDENCE_NOTE}


def escalation(kind: str) -> dict:
    return {"message": ESCALATION[kind], "links": links_for(("escalation",))}
