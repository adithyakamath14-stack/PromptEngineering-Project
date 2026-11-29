"""API + real corpus + real TF-IDF retrieval, with the LLM replaced (no network, no embedding model).
Skipped when data/processed/chunks.jsonl has not been built. Run: python -m pytest -q
"""
import pytest
from fastapi.testclient import TestClient

import backend.app.main as M
import src.rag.pipeline as P
from src.rag.generate import LLMUnavailable
from src.retrieval.corpus import CHUNKS
from tests.conftest import isolate

pytestmark = pytest.mark.skipif(not CHUNKS.exists(), reason="corpus not built (python scripts/rebuild.py)")


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        isolate(patch, tmp_path_factory.mktemp("audit"))
        with TestClient(M.app) as c:
            yield c


@pytest.fixture
def outage(monkeypatch):
    """LLM down: /ask must return 503 with the retrieved passages - which lets us check what was retrieved."""
    def down(system, user):
        raise LLMUnavailable("test outage")
    monkeypatch.setattr(P, "generate", down)


def ask(client, **body):
    return client.post("/ask", json={"mode": "tfidf", "consent_version": M.PRIVACY["version"], **body})


def test_health_and_sources(client):
    assert client.get("/health").json()["chunks"] > 1000
    assert len(client.get("/sources").json()) == client.get("/health").json()["documents"]


def test_fallback_returns_real_passages(client, outage):
    r = ask(client, question="How long is a trademark registration valid and can it be renewed?")
    assert r.status_code == 503
    cits = r.json()["citations"]
    assert cits and all(c["url"].startswith("http") and c["page"] >= 1 and c["snippet"] for c in cits)
    assert any(c["doc_id"] in ("IP-004", "IP-005") for c in cits)


@pytest.mark.parametrize("jurisdiction", ["IN", "INTL"])
def test_jurisdiction_filter_end_to_end(client, outage, jurisdiction):
    r = ask(client, question="disclosure of genetic resources in patent applications", jurisdiction=jurisdiction)
    assert r.json()["citations"] and {c["jurisdiction"] for c in r.json()["citations"]} == {jurisdiction}


def test_category_filter_end_to_end(client, outage):
    r = ask(client, question="registration application fee and renewal", category="trademark")
    assert {c["doc_id"] for c in r.json()["citations"]} <= {"IP-004", "IP-005"} and r.json()["citations"]


def test_answer_with_valid_citation_end_to_end(client, monkeypatch):
    def cite_first(system, user):
        doc = user.split("DOC_ID=")[1].split(" |")[0]
        page = user.split("| page=")[1].split(" |")[0]
        return f"Supported statement [{doc} p.{page}]."
    monkeypatch.setattr(P, "generate", cite_first)
    r = ask(client, question="grounds for refusal of trade mark registration", top_k=3)
    assert r.status_code == 200 and r.json()["sufficient_evidence"] and len(r.json()["citations"]) == 1


def test_oversized_question_rejected(client):
    assert ask(client, question="a" * 1001).status_code == 400
    assert ask(client, question="a" * 1000).status_code != 400
