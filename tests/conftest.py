"""Shared test setup. API tests never write the real audit log and are never rate limited by each other."""
import os

os.environ["WARMUP"] = "0"           # must be set before the app module is imported
# Phase 2 switches start at their defaults (off) whatever the developer's .env says (load_dotenv never overrides);
# a test that needs one sets it with monkeypatch.setenv.
os.environ["SEMCACHE"] = "false"
os.environ["PRUNE_MODE"] = "off"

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


class ConsentingClient(TestClient):
    """Sends the current consent with every /ask, unless the test sets consent_version itself."""

    def post(self, url, **kwargs):
        if url == "/ask" and isinstance(kwargs.get("json"), dict):
            kwargs["json"] = {"consent_version": M.PRIVACY["version"], **kwargs["json"]}
        return super().post(url, **kwargs)


def isolate(monkeypatch, tmp_path, ask_limit=0, other_limit=0):
    """No test writes the real audit log or is rate limited by an earlier one."""
    monkeypatch.setattr(M, "AUDIT", M.audit.AuditLog(tmp_path / "audit.jsonl", 30))
    monkeypatch.setattr(M, "LIMITS", {"/ask": M.RateLimiter(ask_limit), "auth": M.RateLimiter(0),
                                      "/analyze": M.RateLimiter(0),
                                      "other": M.RateLimiter(other_limit)})


@pytest.fixture
def client(monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path)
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
            raise RuntimeError(f"boom with secret details: {question}")
        return {"answer": "Approval is needed [BD-001 p.9].", "sufficient_evidence": True, "citations": [CIT],
                "disclaimer": "d", "latency_ms": 1234, "mode": mode, "gate_score": 0.8, "citation_check": {}}

    monkeypatch.setattr(M.pipeline, "answer", fake_answer)
    with ConsentingClient(M.app, raise_server_exceptions=False) as c:
        c.calls = calls
        c.audit = tmp_path / "audit.jsonl"
        yield c
