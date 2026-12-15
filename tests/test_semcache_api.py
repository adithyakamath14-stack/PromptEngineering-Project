"""Phase 2: the semantic cache in POST /ask (SEMCACHE), with a fake encoder and the conftest fake pipeline."""
import numpy as np
import pytest

import backend.app.main as M
from src.rag.semantic_cache import SemanticCache

WORDS = ["nba", "approval", "patent", "trade", "mark", "licence"]


def encode(texts):
    """Bag of a few key words: rewordings with the same key words are identical vectors."""
    out = np.array([[t.lower().count(w) for w in WORDS] + [0.01] for t in texts], dtype=float)
    return out / np.linalg.norm(out, axis=1, keepdims=True)


@pytest.fixture
def semcache(client, monkeypatch):
    monkeypatch.setenv("SEMCACHE", "true")
    monkeypatch.delenv("PRUNE_MODE", raising=False)
    monkeypatch.setitem(M.STATE, "semcache", SemanticCache(encode, threshold=0.92, version=lambda: "v1"))
    return client


def ask(client, question, **kw):
    return client.post("/ask", json={"question": question, **kw})


def test_off_by_default_every_rewording_goes_to_the_pipeline(client, monkeypatch):
    monkeypatch.delenv("SEMCACHE", raising=False)
    assert "cache" not in ask(client, "Do I need NBA approval for a patent?").json()
    assert "cache" not in ask(client, "Is NBA approval needed before a patent?").json()
    assert len(client.calls) == 2


def test_rewording_reuses_the_checked_answer_without_the_pipeline(semcache):
    first = ask(semcache, "Do I need NBA approval for a patent?").json()
    second = ask(semcache, "Is NBA approval needed before a patent?").json()
    assert len(semcache.calls) == 1
    assert second["cache"] == {"kind": "semantic", "similarity": 1.0}
    assert second["answer"] == first["answer"] and second["citations"] == first["citations"]
    assert "tokens" not in second and "cache" not in first


def test_section_3p_and_3j_never_share_an_answer(semcache):
    ask(semcache, "What does Section 3(p) say about a patent?")
    r = ask(semcache, "What does Section 3(j) say about a patent?").json()
    assert len(semcache.calls) == 2 and "cache" not in r


@pytest.mark.parametrize("field, value", [("jurisdiction", "INTL"), ("language", "hi"), ("mode", "tfidf"),
                                          ("category", "patent"), ("top_k", 3)])
def test_a_different_request_field_misses(semcache, field, value):
    ask(semcache, "Do I need NBA approval for a patent?")
    ask(semcache, "Is NBA approval needed before a patent?", **{field: value})
    assert len(semcache.calls) == 2


def test_a_different_prune_mode_misses(semcache, monkeypatch):
    ask(semcache, "Do I need NBA approval for a patent?")
    monkeypatch.setenv("PRUNE_MODE", "embed")
    ask(semcache, "Is NBA approval needed before a patent?")
    assert len(semcache.calls) == 2


def test_503_answers_are_never_stored(semcache):
    assert ask(semcache, "outage: do I need NBA approval for a patent?").status_code == 503
    assert ask(semcache, "outage: is NBA approval needed before a patent?").status_code == 503
    assert len(semcache.calls) == 2


def test_refusals_are_never_stored(semcache, monkeypatch):
    def refuse(question, mode, k, jurisdiction, category, product, language):
        semcache.calls.append(question)
        return {"answer": "The provided documents do not contain enough information to answer this question.",
                "sufficient_evidence": False, "citations": [], "disclaimer": "d", "latency_ms": 9, "mode": mode}
    monkeypatch.setattr(M.pipeline, "answer", refuse)
    ask(semcache, "Do I need NBA approval for a patent?")
    ask(semcache, "Is NBA approval needed before a patent?")
    assert len(semcache.calls) == 2 and len(M.STATE["semcache"]) == 0


def test_a_broken_cache_never_costs_an_answer(semcache, monkeypatch):
    def broken(*a, **kw):
        raise RuntimeError("encoder gone")
    monkeypatch.setattr(M.STATE["semcache"], "lookup", broken)
    monkeypatch.setattr(M.STATE["semcache"], "store", broken)
    r = ask(semcache, "Do I need NBA approval for a patent?")
    assert r.status_code == 200 and len(semcache.calls) == 1
