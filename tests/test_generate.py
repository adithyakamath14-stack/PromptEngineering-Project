"""Retry / fallback behaviour of the one LLM function, with a fake Gemini client (no network).
Run: python -m pytest -q
"""
import pytest

import src.rag.generate as G
from src.rag.prompt import format_passage


class ApiError(Exception):
    def __init__(self, code):
        super().__init__(f"HTTP {code}")
        self.code = code


class Reply:
    def __init__(self, text):
        self.text = text


@pytest.fixture
def llm(monkeypatch):
    """Script the replies per call; records which model each call used and the sleeps."""
    state = {"script": [], "models": [], "sleeps": [], "key": "test-key"}

    class Models:
        def generate_content(self, model, contents, config):
            state["models"].append(model)
            item = state["script"].pop(0)
            if isinstance(item, Exception):
                raise item
            return Reply(item)

    class Client:
        models = Models()

    monkeypatch.setattr(G, "_settings", lambda: {"key": state["key"], "model": "primary", "fallback": "backup",
                                                 "timeout_s": 5})
    monkeypatch.setattr(G, "_get_client", lambda key, t: Client())
    monkeypatch.setattr(G.time, "sleep", state["sleeps"].append)
    return state


def test_success_first_try(llm):
    llm["script"] = ["hello "]
    assert G.generate("s", "u") == "hello" and llm["models"] == ["primary"] and llm["sleeps"] == []


@pytest.mark.parametrize("code", [500, 502, 503, 504])
def test_transient_error_is_retried(llm, code):
    llm["script"] = [ApiError(code), "ok"]
    assert G.generate("s", "u") == "ok" and llm["models"] == ["primary", "primary"] and llm["sleeps"] == [1.5]


def test_timeout_without_status_is_retried(llm):
    llm["script"] = [TimeoutError("slow"), "ok"]
    assert G.generate("s", "u") == "ok" and len(llm["models"]) == 2


def test_falls_back_after_primary_exhausted(llm):
    llm["script"] = [ApiError(503), ApiError(503), "from backup"]
    assert G.generate("s", "u") == "from backup"
    assert llm["models"] == ["primary", "primary", "backup"]


@pytest.mark.parametrize("code", [400, 401, 403, 404])
def test_permanent_error_skips_to_fallback_without_retry(llm, code):
    llm["script"] = [ApiError(code), "ok"]
    assert G.generate("s", "u") == "ok" and llm["models"] == ["primary", "backup"] and llm["sleeps"] == []


def test_rate_limit_skips_straight_to_fallback(llm):
    llm["script"] = [ApiError(429), "from backup"]
    assert G.generate("s", "u") == "from backup"
    assert llm["models"] == ["primary", "backup"] and llm["sleeps"] == []


def test_quota_note_reads_api_details():
    quota = "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"
    msg = f"429 RESOURCE_EXHAUSTED ... 'quotaId': '{quota}', 'quotaValue': '15'"
    assert G._quota_note(msg) == f" [quota {quota} limit 15]"
    assert G._quota_note("429 busy") == ""


def test_empty_response_goes_to_fallback(llm):
    llm["script"] = ["", "ok"]
    assert G.generate("s", "u") == "ok" and llm["models"] == ["primary", "backup"]


def test_everything_fails_raises_unavailable(llm):
    llm["script"] = [ApiError(503)] * 4
    with pytest.raises(G.LLMUnavailable) as e:
        G.generate("s", "u")
    assert llm["models"] == ["primary", "primary", "backup", "backup"] and "503" in str(e.value)


def test_missing_key_raises_without_calling(llm):
    llm["key"] = ""
    with pytest.raises(G.LLMUnavailable):
        G.generate("s", "u")
    assert llm["models"] == []


def test_chapter_iv_passages_carry_the_exclusion_of_ayurvedic_drugs():
    passage = {"doc_id": "AYUSH-001", "page": 24, "text": "penalty", "jurisdiction": "IN"}
    assert "does NOT apply to Ayurvedic" in format_passage(1, passage)
    for other in ({**passage, "page": 35}, {**passage, "page": 31}, {**passage, "doc_id": "IP-001"}):
        assert "scope=" not in format_passage(1, other)


def test_metered_records_gemini_token_counts(llm, monkeypatch):
    class Usage:
        prompt_token_count, candidates_token_count, thoughts_token_count, total_token_count = 1200, 80, 20, 1300
    llm["script"] = ["outside metered(): nothing recorded, no error"]
    assert G.generate("s", "u").startswith("outside")
    monkeypatch.setattr(Reply, "usage_metadata", Usage(), raising=False)
    llm["script"] = ["answer"]
    with G.metered() as calls:
        assert G.generate("s", "u") == "answer"
    assert calls[0]["model"] == "primary" and calls[0]["prompt_tokens"] == 1200
    assert G.token_totals(calls) == {"calls": 1, "prompt": 1200, "output": 100, "total": 1300}
