"""API tests (SRS section 6) with fake corpus data and a fake pipeline: no models, no network.
Run: python -m pytest -q
"""
import os

os.environ["WARMUP"] = "0"           # must be set before the app module is imported

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import backend.app.main as M  # noqa: E402

CHUNKS = [{"chunk_id": "BD-001_p9_c1", "doc_id": "BD-001"}, {"chunk_id": "BD-001_p9_c2", "doc_id": "BD-001"},
          {"chunk_id": "IP-003_p10_c1", "doc_id": "IP-003"}]
REGISTRY = [{"doc_id": "BD-001", "title": "BD Act", "authority": "NBA", "jurisdiction": "IN",
             "category": "biodiversity_abs", "doc_type": "act", "date": "2025-07-27", "official_url": "https://x",
             "local_path": "data/raw/india/nba/", "status": "verified", "notes": "n"}]
CIT = {"doc_id": "BD-001", "title": "BD Act", "authority": "NBA", "jurisdiction": "IN", "date": "2025-07-27",
       "page": 9, "section": "Section 6", "snippet": "prior approval", "url": "https://x", "score": 0.03}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(M, "load_chunks", lambda: CHUNKS)
    monkeypatch.setattr(M, "load_registry", lambda verified_only=True: REGISTRY)
    monkeypatch.setattr(M, "CACHE", M.AnswerCache(16))
    M.STATE.update(chunks=[], sources=[], error=None, warmup=None)
    calls = []

    def fake_answer(question, mode, k, jurisdiction, category, product, language):
        calls.append({"question": question, "mode": mode, "k": k, "jurisdiction": jurisdiction,
                      "category": category, "product": product, "language": language})
        if "outage" in question:
            return {"answer": None, "error": "llm_unavailable", "message": "unavailable", "detail": "503",
                    "citations": [CIT], "sufficient_evidence": True, "disclaimer": "d", "mode": mode,
                    "latency_ms": 5}
        if "crash" in question:
            raise RuntimeError("boom with secret details")
        return {"answer": "Approval is needed [BD-001 p.9].", "sufficient_evidence": True, "citations": [CIT],
                "disclaimer": "d", "latency_ms": 1234, "mode": mode, "gate_score": 0.8, "citation_check": {}}

    monkeypatch.setattr(M.pipeline, "answer", fake_answer)
    with TestClient(M.app, raise_server_exceptions=False) as c:
        c.calls = calls
        yield c


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "chunks": 3, "documents": 2}


def test_sources_hide_local_path(client):
    rows = client.get("/sources").json()
    assert rows[0]["doc_id"] == "BD-001" and "local_path" not in rows[0] and "status" not in rows[0]


def test_ask_ok_matches_srs_shape(client):
    r = client.post("/ask", json={"question": "  Do I need NBA approval?  ", "jurisdiction": "IN",
                                  "product": {"name": "Herbal X", "ingredients": ["Ashwagandha"]}})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"answer", "sufficient_evidence", "citations", "disclaimer", "latency_ms", "mode",
                         "confidence", "escalation", "pointers", "language", "question_en", "answer_en",
                         "translation_notice"}
    assert body["mode"] == "hybrid" and body["citations"][0]["page"] == 9
    assert client.calls[0] == {"question": "Do I need NBA approval?", "mode": "hybrid", "k": 5,
                               "jurisdiction": "IN", "category": None,
                               "product": {"name": "Herbal X", "ingredients": ["Ashwagandha"]}, "language": "en"}


def test_all_jurisdiction_means_no_filter(client):
    client.post("/ask", json={"question": "q", "jurisdiction": "ALL"})
    assert client.calls[0]["jurisdiction"] is None


@pytest.mark.parametrize("payload", [
    {}, {"question": ""}, {"question": "   "}, {"question": "x" * 1001}, {"question": "q", "jurisdiction": "US"},
    {"question": "q", "category": "medicine"}, {"question": "q", "mode": "bm25"}, {"question": "q", "top_k": 0},
    {"question": "q", "top_k": 50}, {"question": "q", "unknown": 1}, {"question": "q", "product": {"colour": "red"}},
])
def test_invalid_input_is_400(client, payload):
    r = client.post("/ask", json=payload)
    assert r.status_code == 400
    assert r.json()["error"] == "invalid_input" and r.json()["message"]
    assert client.calls == []


def test_malformed_json_is_400(client):
    r = client.post("/ask", content="{not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 400 and r.json()["error"] == "invalid_input"


def test_llm_unavailable_is_503_with_citations(client):
    r = client.post("/ask", json={"question": "simulate outage"})
    assert r.status_code == 503
    body = r.json()
    assert body["error"] == "llm_unavailable" and body["citations"][0]["doc_id"] == "BD-001" and body["disclaimer"]


def test_unexpected_error_is_500_without_details(client):
    r = client.post("/ask", json={"question": "crash please"})
    assert r.status_code == 500
    assert r.json() == {"error": "internal_error", "message": "Unexpected server error. Please try again."}


def test_error_replies_stay_readable_by_the_browser(client):
    """Without CORS headers a browser reports a 500 as a network failure."""
    origin = {"Origin": "http://localhost:5180"}
    for payload, status in (({"question": "crash please"}, 500), ({"question": ""}, 400),
                            ({"question": "simulate outage"}, 503)):
        r = client.post("/ask", json=payload, headers=origin)
        assert r.status_code == status
        assert r.headers.get("access-control-allow-origin") == "http://localhost:5180", status


def test_cache_hit_skips_pipeline(client):
    a = client.post("/ask", json={"question": "Do I need NBA approval?"}).json()
    b = client.post("/ask", json={"question": "  do I need   NBA approval? "}).json()
    assert len(client.calls) == 1 and a["answer"] == b["answer"]
    client.post("/ask", json={"question": "Do I need NBA approval?", "mode": "tfidf"})
    assert len(client.calls) == 2                    # different mode = different cache entry


def test_503_is_not_cached(client):
    client.post("/ask", json={"question": "simulate outage"})
    client.post("/ask", json={"question": "simulate outage"})
    assert len(client.calls) == 2


def test_cors_allows_vite_origin_only(client):
    ok = client.options("/ask", headers={"Origin": "http://localhost:5180", "Access-Control-Request-Method": "POST"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:5180"
    bad = client.options("/ask", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in bad.headers


def test_unknown_route_uses_error_shape(client):
    r = client.get("/nope")
    assert r.status_code == 404 and r.json()["error"] == "http_404"


def test_missing_corpus_gives_503(monkeypatch):
    def missing():
        raise FileNotFoundError("chunks.jsonl not found")
    monkeypatch.setattr(M, "load_chunks", missing)
    M.STATE.update(chunks=[], sources=[], error=None, warmup=None)
    with TestClient(M.app) as c:
        assert c.get("/health").status_code == 503
        r = c.post("/ask", json={"question": "q"})
        assert r.status_code == 503 and r.json()["error"] == "corpus_unavailable"
    M.STATE.update(error=None)


def test_classify_starts_with_the_first_question(client):
    r = client.post("/classify", json={})
    assert r.status_code == 200
    assert r.json()["status"] == "need_more" and r.json()["next_question"]["id"] == "use"


def test_classify_gives_a_cited_category(client, monkeypatch):
    from tests.test_classify import VERIFIED
    monkeypatch.setitem(M.STATE, "rules", VERIFIED)
    r = client.post("/classify", json={"answers": {"use": "treat", "route": "no", "basis": "fraction"}})
    body = r.json()
    assert r.status_code == 200 and body["category"]["id"] == "phytopharmaceutical"
    assert {(s["doc_id"], s["page"]) for s in body["statements"]} == {
        (c["doc_id"], c["page"]) for c in body["citations"]}
    assert body["disclaimer"]


def test_classify_without_verified_sources_cannot_determine(client):
    r = client.post("/classify", json={"answers": {"use": "treat", "route": "no", "basis": "fraction"}})
    assert r.status_code == 200 and r.json()["status"] == "cannot_determine"


@pytest.mark.parametrize("body", [{"answers": {"use": "sell"}}, {"answers": {"x": "y"}}, {"answers": []},
                                  {"extra": 1}])
def test_classify_rejects_bad_input(client, body):
    r = client.post("/classify", json=body)
    assert r.status_code == 400 and r.json()["error"] == "invalid_input"


def test_abs_starts_with_the_first_question_and_rejects_bad_input(client):
    r = client.post("/abs", json={})
    assert r.status_code == 200 and r.json()["next_question"]["id"] == "who"
    assert client.post("/abs", json={"answers": {"who": "alien"}}).status_code == 400


def test_abs_gives_a_cited_checklist(client, monkeypatch):
    from tests.test_abs import VERIFIED as ABS_VERIFIED
    monkeypatch.setitem(M.STATE, "abs_rules", ABS_VERIFIED)
    r = client.post("/abs", json={"answers": {"who": "foreign", "purpose": "commercial"}})
    body = r.json()
    assert r.status_code == 200 and body["status"] == "checklist" and body["category"] is None
    assert {(s["doc_id"], s["page"]) for s in body["statements"]} == {
        (c["doc_id"], c["page"]) for c in body["citations"]}


def test_language_is_passed_on_and_cached_separately(client):
    for language in ("en", "hi", "hi"):
        assert client.post("/ask", json={"question": "same question", "language": language}).status_code == 200
    assert [c["language"] for c in client.calls] == ["en", "hi"]
    assert client.post("/ask", json={"question": "q", "language": "fr"}).status_code == 400
