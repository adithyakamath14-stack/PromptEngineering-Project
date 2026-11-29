"""Day 24 (FR-P1..P3): consent, privacy notice, audit log, limits and secret redaction. Fake pipeline, no network."""
import json
import logging
from datetime import datetime, timedelta, timezone

import pytest

import backend.app.main as M
from backend.app.audit import AuditLog, mask
from backend.app.privacy import notice
from backend.app.ratelimit import RateLimiter
from src.rag.generate import redact
from tests.conftest import isolate

QUESTION = "My secret churna: can I patent it? Write to inventor@example.com or +91 98765 43210"


def entries(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def test_notice_has_both_languages_and_a_version_that_follows_the_text():
    n = notice(30)
    assert set(n["text"]) == {"en", "hi"} and n["links"]
    assert len(n["text"]["en"]["sections"]) == len(n["text"]["hi"]["sections"])
    for lang in ("en", "hi"):
        body = json.dumps(n["text"][lang], ensure_ascii=False)
        assert "Gemini" in body and "55" in body and "30" in body and "18" in body
    assert "No contact person" in json.dumps(n["text"]["en"])
    assert notice(30)["version"] == n["version"]
    assert notice(7)["version"] != n["version"] != notice(30, "Asha, privacy@example.org")["version"]


@pytest.mark.parametrize("sent", [None, "", "an-older-version"])
def test_nothing_is_processed_without_current_consent(client, sent):
    r = client.post("/ask", json={"question": QUESTION, "consent_version": sent, "store_question": True})
    assert r.status_code == 403 and r.json()["error"] == "consent_required"
    assert client.calls == []                                   # not searched, not sent to the LLM
    [entry] = entries(client.audit)
    assert entry["outcome"] == "consent_required" and "question" not in entry and entry["notice_version"] is None


def test_privacy_endpoint(client):
    body = client.get("/privacy").json()
    assert body["version"] == M.PRIVACY["version"] and body["retention_days"] >= 1


def test_audit_entry_holds_no_question_or_product_by_default(client):
    r = client.post("/ask", json={"question": QUESTION, "jurisdiction": "IN",
                                  "product": {"name": "Hidden Name"}})
    assert r.json()["audit_id"] is None
    [entry] = entries(client.audit)
    assert entry["outcome"] == "answered" and entry["cited"] == ["BD-001 p.9"] and entry["jurisdiction"] == "IN"
    assert entry["cache_hit"] is False and entry["latency_ms"] >= 0
    text = client.audit.read_text(encoding="utf-8")
    for secret in ("churna", "inventor@example.com", "98765", "Hidden Name", "testclient"):
        assert secret not in text


def test_question_is_stored_only_with_consent_masked_and_erasable(client):
    a = client.post("/ask", json={"question": QUESTION, "store_question": True}).json()
    b = client.post("/ask", json={"question": QUESTION, "store_question": True}).json()      # cached answer
    c = client.post("/ask", json={"question": QUESTION}).json()                              # no storing
    assert len(client.calls) == 1 and a["audit_id"] and b["audit_id"] != a["audit_id"] and c["audit_id"] is None
    stored = [e["question"] for e in entries(client.audit) if "question" in e]
    assert stored == ["My secret churna: can I patent it? Write to [email] or [number]"] * 2
    r = client.post("/privacy/erase", json={"ids": [a["audit_id"], b["audit_id"], "0" * 32]})
    assert r.json() == {"erased": 2}
    assert "churna" not in client.audit.read_text(encoding="utf-8")
    assert len(entries(client.audit)) == 4                      # three requests and the erasure itself


@pytest.mark.parametrize("payload", [{}, {"ids": []}, {"ids": ["abc"]}, {"ids": ["0" * 32] * 101}])
def test_erase_rejects_bad_ids(client, payload):
    assert client.post("/privacy/erase", json=payload).status_code == 400


def test_outage_and_crash_are_audited_and_the_log_has_no_question(client, caplog):
    with caplog.at_level(logging.INFO):
        outage = client.post("/ask", json={"question": "outage about my churna", "store_question": True})
        client.post("/ask", json={"question": "crash about my churna"})
    assert outage.status_code == 503 and outage.json()["audit_id"]
    assert [(e["status"], e["outcome"]) for e in entries(client.audit)] == [(503, "llm_unavailable"), (500, "error")]
    assert "churna" not in caplog.text and "RuntimeError" in caplog.text   # type yes, message no


def test_guided_flows_are_audited_without_the_answers(client):
    assert client.post("/classify", json={"answers": {"use": "treat"}}).status_code == 200
    [entry] = entries(client.audit)
    assert entry["endpoint"] == "/classify" and entry["outcome"] == "need_more" and "answers" not in entry


def test_ask_rate_limit(client, monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path, ask_limit=2, other_limit=1)
    origin = {"Origin": "http://localhost:5180"}
    codes = [client.post("/ask", json={"question": f"q{i}"}, headers=origin) for i in range(3)]
    assert [r.status_code for r in codes] == [200, 200, 429]
    assert codes[2].json()["error"] == "rate_limited" and int(codes[2].headers["retry-after"]) >= 1
    assert codes[2].headers["access-control-allow-origin"] == "http://localhost:5180"
    assert len(client.calls) == 2
    assert client.post("/classify", json={}).status_code == 200          # separate allowance
    assert client.post("/abs", json={}).status_code == 429
    assert client.get("/health").status_code == 200                      # reading is not limited


def test_body_size_and_length_limits(client):
    big = client.post("/classify", content="x" * 20000, headers={"Content-Type": "application/json"})
    assert big.status_code == 413 and big.json()["error"] == "too_large"
    chunked = client.post("/classify", content=iter([b"{}"]), headers={"Content-Type": "application/json"})
    assert chunked.status_code == 411
    long_item = client.post("/ask", json={"question": "q", "product": {"ingredients": ["a" * 101]}})
    long_answer = client.post("/classify", json={"answers": {"use": "a" * 41}})
    assert long_item.status_code == long_answer.status_code == 400
    assert client.calls == []


def test_security_headers(client):
    h = client.get("/health").headers
    assert h["x-content-type-options"] == "nosniff" and h["cache-control"] == "no-store"


def test_access_log_is_switched_off(client):
    assert logging.getLogger("uvicorn.access").disabled


def test_old_entries_are_removed(tmp_path):
    now = [datetime(2026, 11, 1, tzinfo=timezone.utc)]
    audit = AuditLog(tmp_path / "a.jsonl", 30, clock=lambda: now[0])
    audit.write("old question", endpoint="/ask")
    (tmp_path / "a.jsonl").open("a", encoding="utf-8").write("not json\n")
    now[0] += timedelta(days=29)
    audit.write(endpoint="/ask")
    assert len(entries(tmp_path / "a.jsonl")) == 2              # the unreadable line went, both entries stayed
    now[0] += timedelta(days=2)
    audit.purge()
    assert [e["ts"][:10] for e in entries(tmp_path / "a.jsonl")] == ["2026-11-30"]


def test_audit_can_be_switched_off_and_never_raises(tmp_path):
    off = AuditLog(None, 30)
    assert off.write("q", endpoint="/ask") is None and off.erase(["0" * 32]) == 0
    off.purge()
    blocked = tmp_path / "file"
    blocked.write_text("x")
    assert AuditLog(blocked / "a.jsonl", 30).write("q", endpoint="/ask") is None     # parent is a file


@pytest.mark.parametrize("text,expected", [
    ("mail a.b+c@x.co.in now", "mail [email] now"),
    ("PAN ABCDE1234F", "PAN [id]"),
    ("Aadhaar 1234 5678 9012", "Aadhaar [number]"),
    ("phone 080-2345-6789", "phone [number]"),
    ("Act 39 of 1970, section 3(p), 2002-2023, Rs 50000, Form 24D", None),
])
def test_masking(text, expected):
    assert mask(text) == (expected or text)


def test_rate_limiter_window():
    t = [0.0]
    limiter = RateLimiter(2, window_s=60, clock=lambda: t[0])
    assert [limiter.check("a"), limiter.check("a"), limiter.check("a"), limiter.check("b")] == [0, 0, 60, 0]
    t[0] = 59.5
    assert limiter.check("a") == 1
    t[0] = 61
    assert limiter.check("a") == 0 and "b" not in limiter._calls
    assert all(RateLimiter(0).check("a") == 0 for _ in range(100))


def test_api_key_is_redacted(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "my-test-key-123")
    fake = "AIza" + "B" * 35
    out = redact(f"401 for key my-test-key-123 and {fake}")
    assert "my-test-key-123" not in out and fake not in out and out.count("[key]") == 2
