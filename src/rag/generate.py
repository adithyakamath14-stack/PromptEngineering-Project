"""Day 11: the ONE function that calls the LLM (SRS FR-G6). Swap the provider here and nowhere else.

    from src.rag.generate import generate, LLMUnavailable
    text = generate(system_prompt, user_message)      # raises LLMUnavailable after retries/fallback

Gemini via google-genai. Settings from .env: GEMINI_API_KEY, GEMINI_MODEL (default gemini-3.5-flash-lite),
GEMINI_FALLBACK_MODEL (default gemini-3.1-flash-lite; empty = none), LLM_TIMEOUT_S (default 20).
Timings (PROJECT_LOG D-037, D-047): 3.5-flash-lite 1.3 s, 3.1-flash-lite 3.3 s, 3.5-flash 89-115 s on the
same prompt, so the slow model cannot be a fallback under a 20 s timeout.
Phase 2 (token reduction): every successful call made inside a `metered()` block is recorded (model, token counts
from `usage_metadata`, seconds), so a request can report the Gemini tokens it used. Nothing else changes.
Transient errors (500, 502, 503, 504, timeouts) are retried once, then the fallback model is tried. A 429
(quota / rate limit) is not retried on the same model - it will not reset in seconds - so the fallback (a
different model, its own quota) is tried at once. Never logs the API key.
"""
from __future__ import annotations

import logging
import os
import re
import time
from contextlib import contextmanager
from contextvars import ContextVar

from src.ingestion.registry import ROOT

RETRY_CODES = {500, 502, 503, 504}
MAX_ATTEMPTS = 2          # per model (fail fast: the caller falls back to retrieval-only)
BACKOFF_S = 1.5           # pause before the second attempt
RE_API_KEY = re.compile(r"AIza[0-9A-Za-z_-]{20,}")

log = logging.getLogger("ip_sakti.llm")
_client = None
_calls: ContextVar[tuple] = ContextVar("llm_calls", default=())


class LLMUnavailable(RuntimeError):
    """The LLM could not produce an answer (no key, quota, outage, timeout). Callers fall back to retrieval-only."""


@contextmanager
def metered():
    """Collect the LLM calls made inside the block: `with metered() as calls: ...` -> list of dicts."""
    calls: list[dict] = []
    token = _calls.set((*_calls.get(), calls))              # blocks nest: each one sees the calls made inside it
    try:
        yield calls
    finally:
        _calls.reset(token)


def record(call: dict) -> None:
    for calls in _calls.get():
        calls.append(call)


def token_totals(calls: list[dict]) -> dict:
    """Sum of the recorded calls: prompt, output (incl. thinking) and total tokens."""
    total = lambda key: sum(c.get(key) or 0 for c in calls)  # noqa: E731
    return {"calls": len(calls), "prompt": total("prompt_tokens"),
            "output": total("output_tokens") + total("thinking_tokens"), "total": total("total_tokens")}


def _usage(resp) -> dict:
    u = getattr(resp, "usage_metadata", None)
    get = lambda name: getattr(u, name, None) if u is not None else None  # noqa: E731
    prompt, output, thoughts = get("prompt_token_count"), get("candidates_token_count"), get("thoughts_token_count")
    total = get("total_token_count") or sum(n or 0 for n in (prompt, output, thoughts))
    return {"prompt_tokens": prompt, "output_tokens": output, "thinking_tokens": thoughts, "total_tokens": total}


def _settings() -> dict:
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    return {"key": os.environ.get("GEMINI_API_KEY", "").strip(),
            "model": os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
            "fallback": os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-3.1-flash-lite").strip(),
            "timeout_s": float(os.environ.get("LLM_TIMEOUT_S", "20"))}


def _get_client(key: str, timeout_s: float):
    global _client
    if _client is None:
        from google import genai
        from google.genai import types
        _client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=int(timeout_s * 1000)))
    return _client


def redact(text: str) -> str:
    """Remove the API key from a message before it is logged or passed on (FR-P3)."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        text = text.replace(key, "[key]")
    return RE_API_KEY.sub("[key]", text)


def _status(e: Exception) -> int | None:
    code = getattr(e, "code", None) or getattr(e, "status_code", None)
    return code if isinstance(code, int) else None


def _quota_note(message: str) -> str:
    """For 429s: which quota was hit and its limit, if the API says (kept short for the log)."""
    ids = re.findall(r"quotaId'?:\s*'([\w-]+)'", message)
    vals = re.findall(r"quotaValue'?:\s*'(\d+)'", message)
    return f" [quota {ids[0]}" + (f" limit {vals[0]}" if vals else "") + "]" if ids else ""


def generate(system: str, user: str, temperature: float = 0.1, max_output_tokens: int = 2048) -> str:
    """Return the model's text answer. Raises LLMUnavailable if every attempt fails."""
    cfg = _settings()
    if not cfg["key"]:
        raise LLMUnavailable("GEMINI_API_KEY is not set in .env")
    from google.genai import types
    client = _get_client(cfg["key"], cfg["timeout_s"])
    config = types.GenerateContentConfig(system_instruction=system, temperature=temperature,
                                         max_output_tokens=max_output_tokens)
    errors = []
    for model in [m for m in (cfg["model"], cfg["fallback"]) if m]:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                t0 = time.perf_counter()
                resp = client.models.generate_content(model=model, contents=user, config=config)
                text = (resp.text or "").strip()
                if text:
                    record({"model": model, **_usage(resp), "seconds": round(time.perf_counter() - t0, 2)})
                    return text
                errors.append(f"{model}: empty response")
                break                                   # empty/blocked: retrying the same model won't help
            except Exception as e:  # google.genai.errors.APIError, httpx timeouts, network errors
                code = _status(e)
                transient = code in RETRY_CODES or code is None   # None: timeout / connection error
                note = _quota_note(str(e)) if code == 429 else ""
                errors.append(f"{model} attempt {attempt}: {code or type(e).__name__}{note}: "
                              f"{redact(str(e))[:120]}")
                log.warning("LLM call failed - %s", errors[-1])
                if not transient:
                    break                           # 400/401/403/404/429: try the fallback model instead
                if attempt < MAX_ATTEMPTS:
                    time.sleep(BACKOFF_S * 2 ** (attempt - 1))
    raise LLMUnavailable("; ".join(errors))
