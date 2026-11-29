"""Confidence, escalation and official links (SRS FR-T2, FR-T3, FR-H2, FR-H3). Run: python -m pytest -q"""
import csv

import pytest

from src.rag import trust
from src.retrieval.corpus import CHUNKS, load_chunks


def passage(doc, page, tf=None, emb=None):
    ranks = {k: v for k, v in (("tfidf_rank", tf), ("embedding_rank", emb)) if v is not None}
    return {"doc_id": doc, "page": page, **ranks}


RESULTS = [passage("A-001", 1, 1, 2), passage("A-001", 2, 30, 1), passage("A-001", 3, 2, None)]


@pytest.mark.parametrize("cited,kwargs,level", [
    ([("A-001", 1)], {}, "high"),
    ([("A-001", 1)], {"regenerated": True}, "medium"),
    ([("A-001", 1), ("A-001", 2)], {}, "medium"),
    ([("A-001", 2), ("A-001", 3)], {}, "low"),
    ([("A-001", 1)], {"removed": True}, "low"),
])
def test_confidence_levels(cited, kwargs, level):
    out = trust.confidence(cited, RESULTS, **kwargs)
    assert out["level"] == level and out["reason"] and "not the chance" in out["note"]


def test_two_passages_of_one_page_count_together():
    results = [passage("A-001", 1, tf=3), passage("A-001", 1, emb=4)]
    assert trust.confidence([("A-001", 1)], results)["level"] == "high"


def test_single_search_method_is_low():
    assert trust.confidence([("A-001", 1)], [passage("A-001", 1)])["level"] == "low"


def test_only_verified_https_links_are_shown():
    with trust.LINKS.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len({r["link_id"] for r in rows}) == len(rows)
    assert all(r["url"].startswith("https://") for r in rows)
    shown = {r["link_id"] for r in trust.verified_links()}
    assert shown == {r["link_id"] for r in rows if r["status"] == "verified"}
    assert all(r["http_status"] == "200" and r["checked_on"] for r in rows if r["status"] == "verified")


def test_escalation_is_generic_and_points_to_the_official_list():
    out = trust.escalation("refused")
    assert "facilitator" in out["message"] and [x["link_id"] for x in out["links"]] == ["facilitators"]
    assert "@" not in out["message"]                       # no personal contact is invented


def test_tkdl_pointer_only_for_patenting_traditional_knowledge():
    ids = [x["link_id"] for x in trust.pointers("Can I patent an Ayurvedic herbal formulation?", [], {})]
    assert {"inpass", "patentscope", "tkdl_unit"} <= set(ids) and "tkdl_site" not in ids
    assert trust.pointers("How long is a trade mark registration valid?", [], {}) == []
    assert trust.about_prior_art("Who can access the TKDL?")


def test_registry_pointers_follow_cited_indian_documents_only():
    cites = [{"doc_id": "IP-004", "jurisdiction": "IN"}, {"doc_id": "WTO-001", "jurisdiction": "INTL"}]
    ids = [x["link_id"] for x in trust.pointers("q", cites, {"IP-004": "trademark", "WTO-001": "international_ip"})]
    assert ids == ["tm_search"]
    food = trust.pointers("q", [{"doc_id": "FOOD-001", "jurisdiction": "IN"}], {"FOOD-001": "food_cosmetic"})
    assert [x["link_id"] for x in food] == ["foscos"]


@pytest.mark.skipif(not CHUNKS.exists(), reason="needs data/processed/chunks.jsonl")
def test_tkdl_search_instruction_is_in_the_patent_guidelines():
    page = " ".join(c["text"] for c in load_chunks() if c["doc_id"] == "IP-003" and c["page"] == 4)
    assert "TKDL" in page
