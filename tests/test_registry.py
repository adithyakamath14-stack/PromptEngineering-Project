"""Registry rules that keep Indian and international material apart (SRS FR-J, CR-1)."""
from src.ingestion.registry import load_registry
from src.retrieval.corpus import CATEGORIES


def test_jurisdiction_matches_the_source_folder():
    rows = load_registry(verified_only=True)
    assert rows
    for r in rows:
        expected = "INTL" if r["local_path"].startswith("data/raw/international/") else "IN"
        assert r["jurisdiction"] == expected, r["doc_id"]


def test_every_category_is_known_and_has_a_document():
    used = {r["category"] for r in load_registry(verified_only=True)}
    assert used == CATEGORIES


def test_foreign_and_treaty_documents_carry_a_status_notice():
    for r in load_registry(verified_only=True):
        if r["jurisdiction"] == "INTL" and r["doc_id"] != "WIPO-002":    # WIPO-002 is an explanatory brief
            assert r["notice"].strip(), r["doc_id"]
