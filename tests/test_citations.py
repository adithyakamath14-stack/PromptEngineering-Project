"""Unit tests for the citation post-check (Day 12). Run: python -m pytest -q"""
from src.rag.citations import (
    check,
    citation_objects,
    normalise_citations,
    parse_citations,
    strip_invalid,
    strip_sources_block,
)

RETRIEVED = [
    {"doc_id": "BD-001", "page": 9, "text": "NBA approval text", "title": "BD Act", "date": "2025-07-27"},
    {"doc_id": "BD-001", "page": 9, "text": "second chunk same page", "title": "BD Act", "date": "2025-07-27"},
    {"doc_id": "AYUSH-002", "page": 168, "text": "Form 24D", "title": "Drugs Rules"},
    {"doc_id": "AYUSH-002", "page": 170, "text": "Form 25D", "title": "Drugs Rules"},
]


def test_parse_variants():
    text = ("A [BD-001 p.9]. B [AYUSH-002 p.168, 170]. C [BD-001, p. 9]. D [IP-001 pp.23-24]. "
            "E [IP-003 p.3; WIPO-001 p.4]. F [AYUSH-002 p 168]. G [ip-001 p.12]")
    assert parse_citations(text) == [("BD-001", 9), ("AYUSH-002", 168), ("AYUSH-002", 170), ("IP-001", 23),
                                     ("IP-001", 24), ("IP-003", 3), ("WIPO-001", 4)]


def test_non_citation_brackets_ignored():
    assert parse_citations("Section 3(p) [See rule 5] and [1] and [***]") == []


def test_normalise():
    assert normalise_citations("x [AYUSH-002 p.168, 170] y [BD-001, p. 9]") == \
        "x [AYUSH-002 p.168] [AYUSH-002 p.170] y [BD-001 p.9]"


def test_repeated_citation_written_once():
    doubled = "a [BD-001 p.9] [BD-001 p.9]. b [BD-001 p.9, 9][BD-001 p.9]."
    assert normalise_citations(doubled) == "a [BD-001 p.9]. b [BD-001 p.9]."
    mixed = "[BD-001 p.9] [IP-001 p.9] [BD-001 p.9]"
    assert normalise_citations(mixed) == mixed
    apart = "x [BD-001 p.9] y [BD-001 p.9]"
    assert normalise_citations(apart) == apart


def test_check_and_strip_invalid():
    text = normalise_citations("Real [BD-001 p.9]. Wrong page [BD-001 p.10]. Unknown doc [IP-001 p.12].")
    valid, invalid = check(text, RETRIEVED)
    assert valid == [("BD-001", 9)]
    assert invalid == [("BD-001", 10), ("IP-001", 12)]
    assert strip_invalid(text, invalid) == "Real [BD-001 p.9]. Wrong page. Unknown doc."


def test_strip_sources_block():
    text = "The provided documents do not contain enough information.\n\nSources and dates:\nAYUSH-002 (2024-07-01)"
    assert strip_sources_block(text) == "The provided documents do not contain enough information."
    assert strip_sources_block("No block here.") == "No block here."


def test_citation_objects_one_per_page_best_chunk():
    objs = citation_objects([("AYUSH-002", 170), ("BD-001", 9), ("IP-001", 1)], RETRIEVED)
    assert [(o["doc_id"], o["page"]) for o in objs] == [("AYUSH-002", 170), ("BD-001", 9)]
    assert objs[1]["snippet"] == "NBA approval text"          # first (best-ranked) chunk of that page
