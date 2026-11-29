"""Retrieval filters, tokenizer and gate on a tiny fake corpus (no models). Run: python -m pytest -q"""
import pytest

import src.retrieval.search as S
from src.retrieval.tfidf import TfidfRetriever, tokenize
from src.retrieval.vector_store import _where


def chunk(doc, page, jur, cat, text):
    return {"chunk_id": f"{doc}_p{page}_c1", "doc_id": doc, "page": page, "jurisdiction": jur, "category": cat,
            "section": "", "text": text}


CHUNKS = [
    chunk("IP-001", 1, "IN", "patent", "Section 3(p) traditional knowledge is not an invention under the patent law"),
    chunk("IP-004", 2, "IN", "trademark", "trade mark registration lasts ten years and may be renewed"),
    chunk("WIPO-001", 3, "INTL", "traditional_knowledge", "patent applicants disclose genetic resources source"),
    chunk("BD-001", 4, "IN", "biodiversity_abs", "benefit sharing approval from the biodiversity authority"),
    chunk("AY-001", 5, "IN", "ayush_regulatory", "ayurvedic drug manufacturing licence application fee"),
]


@pytest.fixture(scope="module")
def tfidf():
    return TfidfRetriever(CHUNKS)


def docs(results):
    return [r["doc_id"] for r in results]


def test_legal_references_tokenised():
    assert {"3(p)", "10(4)", "10(4)(d)", "158b"} <= set(tokenize("Section 3(p), 10(4)(d) and Rule 158B"))
    assert "trademark" in tokenize("Trade Marks") or "trademarks" in tokenize("Trade Marks")


def test_ranking_finds_the_obvious_chunk(tfidf):
    assert docs(tfidf.search("trademark renewal ten years"))[0] == "IP-004"
    assert docs(tfidf.search("what does section 3(p) exclude"))[0] == "IP-001"


def test_jurisdiction_filter(tfidf):
    assert docs(tfidf.search("patent disclose", jurisdiction="INTL")) == ["WIPO-001"]
    assert "WIPO-001" not in docs(tfidf.search("patent disclose", jurisdiction="IN"))
    assert "WIPO-001" in docs(tfidf.search("patent disclose", jurisdiction="ALL"))


def test_category_filter_and_combined(tfidf):
    assert docs(tfidf.search("patent", category="patent")) == ["IP-001"]
    assert tfidf.search("patent", jurisdiction="INTL", category="trademark") == []


def test_no_matching_terms_returns_nothing(tfidf):
    assert tfidf.search("zzzz qqqq") == []


@pytest.mark.parametrize("kwargs", [{"jurisdiction": "US"}, {"category": "food"}, {"k": 0}])
def test_invalid_filters_rejected(tfidf, kwargs):
    with pytest.raises(ValueError):
        tfidf.search("patent", **kwargs)


def test_chroma_where_clause():
    assert _where(None, None) is None and _where("ALL", None) is None
    assert _where("IN", None) == {"jurisdiction": "IN"}
    assert _where("IN", "patent") == {"$and": [{"jurisdiction": "IN"}, {"category": "patent"}]}
    with pytest.raises(ValueError):
        _where("US", None)


class Scripted:
    def __init__(self, gate):
        self.gate = gate

    def search(self, q, k=5, jurisdiction=None, category=None):
        return [{"chunk_id": "x", "doc_id": "D", "page": 1, "score": 0.01, "gate_score": self.gate}]


@pytest.mark.parametrize("gate,expected", [(0.64, True), (0.63, True), (0.62, False)])
def test_relevance_gate_threshold(monkeypatch, gate, expected):
    monkeypatch.setattr(S, "get_retriever", lambda mode: Scripted(gate))
    out = S.search("q", mode="hybrid")
    assert out["sufficient_evidence"] is expected and out["gate_score"] == gate


def test_search_rejects_bad_mode_and_filters(monkeypatch):
    with pytest.raises(ValueError):
        S.get_retriever("bm25")
    with pytest.raises(ValueError):
        S.search("q", jurisdiction="US")
