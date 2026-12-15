"""Phase 2 Day 28: semantic cache. A fake word-count encoder stands in for bge (no model, no network)."""
import re
import zlib

import numpy as np
import pytest

from src.rag.semantic_cache import SemanticCache, legal_refs, numbers

CTX = {"jurisdiction": "IN", "category": None, "language": "en", "mode": "hybrid", "top_k": 5, "product": None}
ANSWER = {"answer": "A trademark registration is valid for ten years [IP-004 p.19].", "sufficient_evidence": True}


def bag_of_words(texts):
    """Same words in any order -> similarity 1.0; shared words -> partial similarity."""
    out = np.zeros((len(texts), 512), dtype=np.float32)
    for i, t in enumerate(texts):
        for w in re.findall(r"[a-z0-9()]+", t.lower()):
            out[i, zlib.crc32(w.encode()) % 512] += 1
    return out


def cache(threshold=0.9, size=10, version=lambda: "v1"):
    return SemanticCache(bag_of_words, threshold=threshold, max_entries=size, version=version)


@pytest.mark.parametrize("text, expected", [
    ("Is an invention under Section 3(p) patentable?", {("section", "3(p)")}),
    ("what does sec. 3 (p) say", {("section", "3(p)")}),
    ("Does s.3(j) apply?", {("section", "3(j)")}),
    ("Explain Rule 158B and r.158-B", {("rule", "158b"), ("rule", "158-b")}),
    ("What is Schedule T?", {("schedule", "t")}),
    ("Which form, Form 24D or Form 25D?", {("form", "24d"), ("form", "25d")}),
    ("When does Article 17 apply?", {("article", "17")}),
    ("Is Chapter IV relevant?", {("chapter", "iv")}),
    ("Is a 3(p) invention allowed?", {("ref", "3(p)")}),
    ("Section 10(4)(d) of the Act", {("section", "10(4)(d)")}),
    ("Which section of the Act applies to the company's 2 products?", set()),
    ("What does the First Schedule list?", {("schedule", "1")}),
    ("What does the 2nd schedule list?", {("schedule", "2")}),
    ("What did the Patents (Second Amendment) Rules, 2024 change?", {("amendment", "2")}),
    ("What did the Drugs (Fifth Amendment) Rules change?", {("amendment", "5")}),
    ("What does the second proviso to Section 3 say?", {("proviso", "2"), ("section", "3")}),
    ("Is Schedule I the same as the First Schedule?", {("schedule", "i"), ("schedule", "1")}),
    ("Who filed the first application?", set()),
    ("How long is a trademark valid?", set()),
])
def test_legal_refs(text, expected):
    assert legal_refs(text) == expected


def test_numbers():
    assert numbers("valid for 10 years, renewal at 6 months") == {"10", "6"}
    assert numbers("Form 024") == numbers("Form 24")
    assert numbers("no numbers here") == set()


def test_reworded_question_hits():
    c = cache()
    assert c.store("How long is a trademark registration valid in India?", CTX, ANSWER)
    hit = c.lookup("In India how long is a trademark registration valid?", CTX)
    assert hit is not None and hit.value == ANSWER and hit.similarity >= 0.99
    assert (c.hits, c.misses) == (1, 0)


def test_unrelated_question_misses():
    c = cache()
    c.store("How long is a trademark registration valid in India?", CTX, ANSWER)
    assert c.lookup("Who approves access to biological resources for research?", CTX) is None


def test_different_section_misses_even_with_no_similarity_threshold():
    c = cache(threshold=0.0)                        # only the legal-reference rule can refuse the hit
    c.store("What does Section 3(p) of the Patents Act exclude?", CTX, ANSWER)
    assert c.lookup("What does Section 3(j) of the Patents Act exclude?", CTX) is None
    assert c.lookup("What does Section 3(p) of the Patents Act exclude?", CTX) is not None


@pytest.mark.parametrize("stored, asked", [
    ("What does the First Schedule of the Drugs and Cosmetics Act list?",
     "What does the Second Schedule of the Drugs and Cosmetics Act list?"),
    ("What did the Patents (Amendment) Rules, 2024 change?",
     "What did the Patents (Second Amendment) Rules, 2024 change?"),
    ("What does the first proviso of a rule mean?", "What does the second proviso of a rule mean?"),
])
def test_different_ordinal_misses_even_with_no_similarity_threshold(stored, asked):
    c = cache(threshold=0.0)
    c.store(stored, CTX, ANSWER)
    assert c.lookup(asked, CTX) is None
    assert c.lookup(stored, CTX) is not None


def test_reference_written_differently_still_hits():
    c = cache(threshold=0.5)
    c.store("What does Section 3(p) of the Patents Act exclude?", CTX, ANSWER)
    assert c.lookup("what does sec. 3 (p) of the patents act exclude", CTX) is not None


def test_different_number_misses():
    c = cache(threshold=0.0)
    c.store("Can I renew a trademark after 10 years?", CTX, ANSWER)
    assert c.lookup("Can I renew a trademark after 20 years?", CTX) is None


@pytest.mark.parametrize("field, value", [("jurisdiction", "INTL"), ("language", "hi"), ("category", "patent"),
                                          ("mode", "tfidf"), ("top_k", 3),
                                          ("product", {"name": "X", "type": "classical"})])
def test_any_other_request_field_must_match(field, value):
    c = cache(threshold=0.0)
    q = "How long is a trademark registration valid?"
    c.store(q, CTX, ANSWER)
    assert c.lookup(q, {**CTX, field: value}) is None
    assert c.lookup(q, CTX) is not None


def test_rebuilt_index_clears_the_cache():
    version = {"v": "index-1"}
    c = cache(version=lambda: version["v"])
    q = "How long is a trademark registration valid?"
    c.store(q, CTX, ANSWER)
    assert c.lookup(q, CTX) is not None
    version["v"] = "index-2"                        # chunks.jsonl rebuilt
    assert c.lookup(q, CTX) is None
    assert len(c) == 0


def test_size_limit_drops_least_recently_used():
    c = cache(size=2, threshold=0.99)
    c.store("trademark validity period", CTX, {"n": 1})
    c.store("patent term length", CTX, {"n": 2})
    assert c.lookup("trademark validity period", CTX).value == {"n": 1}     # now the most recent
    c.store("design registration duration", CTX, {"n": 3})
    assert len(c) == 2
    assert c.lookup("patent term length", CTX) is None
    assert c.lookup("trademark validity period", CTX) is not None


def test_hindi_questions_are_never_matched_by_meaning():
    c = cache(threshold=0.0)
    q = "भारत में ट्रेडमार्क पंजीकरण कितने समय तक वैध है?"
    assert not c.store(q, CTX, ANSWER)
    assert c.lookup(q, CTX) is None and len(c) == 0


def test_size_zero_disables_the_cache():
    c = cache(size=0)
    assert not c.store("How long is a trademark registration valid?", CTX, ANSWER)
    assert c.lookup("How long is a trademark registration valid?", CTX) is None


def test_question_text_is_not_kept():
    c = cache()
    q = "How long is a trademark registration valid in Pune for my company Herbex?"
    c.store(q, CTX, ANSWER)
    kept = repr(c._d)
    assert "Herbex" not in kept and "Pune" not in kept
