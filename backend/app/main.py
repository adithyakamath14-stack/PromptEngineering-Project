"""FastAPI backend — SRS section 6.

POST /ask, /classify, /abs, /analyze, /privacy/erase; GET /health, /sources, /privacy.

Run from the project root:
    uvicorn backend.app.main:app --port 8001          # start-up warms the models (about 15-60 s on CPU)
    -> Swagger UI at http://127.0.0.1:8001/docs

Settings (.env): FRONTEND_ORIGINS (comma-separated CORS origins, default the Vite dev server),
ANSWER_CACHE_SIZE (default 256; 0 disables), WARMUP (default 1; 0 skips model warm-up, used by tests).
Phase 2: SEMCACHE (default false) reuses the answer of an earlier question with the same meaning
(src/rag/semantic_cache.py; SEMCACHE_THRESHOLD 0.92, SEMCACHE_MAX 500).
Privacy and security (Day 24, docs/PRIVACY.md): AUDIT_LOG (default 1), AUDIT_PATH, AUDIT_RETENTION_DAYS (30),
PRIVACY_CONTACT, ASK_RATE_PER_MIN (20), ANALYZE_RATE_PER_MIN (10), RATE_PER_MIN (60); 0 switches a limit off.
Errors use {"error": code, "message": text}: 400 invalid input, 403 consent required, 411/413 body size,
429 rate limited, 503 LLM unavailable (body also carries the retrieved passages as citations), 500 unexpected.
No stack traces or keys are sent to the client. The server log holds no question text and no client address:
uvicorn's access log is switched off and an unexpected error is logged without its message.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import time
import traceback
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app import audit, auth, privacy
from backend.app.ratelimit import RateLimiter
from backend.app.schemas import (
    AnalyzeResponse,
    AskRequest,
    AskResponse,
    ClassifyRequest,
    Erased,
    EraseRequest,
    ErrorResponse,
    GuidedResponse,
    Health,
    LLMUnavailableResponse,
    PrivacyNotice,
    SiteLink,
    Source,
)
from src.ingestion.registry import ROOT, load_registry
from src.ingestion.upload import MAX_PDF_BYTES, UploadError, read_pdf
from src.rag import abs_helper, describe, pipeline, rules, trust
from src.rag import classify as classification
from src.rag import translate as translation
from src.rag.prompt import DISCLAIMER
from src.rag.semantic_cache import SemanticCache, bge_encoder
from src.retrieval.corpus import load_chunks

log = logging.getLogger("ip_sakti.api")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

STATE: dict = {"chunks": [], "sources": [], "rules": {}, "abs_rules": {}, "error": None, "warmup": None}
SOURCE_FIELDS = ("doc_id", "title", "authority", "jurisdiction", "category", "doc_type", "date", "official_url",
                 "notes", "notice")
MAX_BODY_BYTES = 16 * 1024
AUDIT_ON = os.environ.get("AUDIT_LOG", "1") != "0"
RETENTION_DAYS = max(1, int(os.environ.get("AUDIT_RETENTION_DAYS", "30")))
AUDIT = audit.AuditLog(
    Path(os.environ.get("AUDIT_PATH") or ROOT / "data" / "audit" / "audit.jsonl") if AUDIT_ON else None,
    RETENTION_DAYS)
AUTH = auth.settings_from_env(ROOT)             # optional accounts, off unless AUTH_ENABLED=1 (FR-U)
PRIVACY = privacy.notice(RETENTION_DAYS, os.environ.get("PRIVACY_CONTACT", ""), AUDIT_ON,
                         AUTH.session_days if AUTH.enabled else None)
LIMITS = {"/ask": RateLimiter(int(os.environ.get("ASK_RATE_PER_MIN", "20"))),
          "/analyze": RateLimiter(int(os.environ.get("ANALYZE_RATE_PER_MIN", "10"))),
          "auth": RateLimiter(int(os.environ.get("AUTH_RATE_PER_MIN", "10"))),
          "other": RateLimiter(int(os.environ.get("RATE_PER_MIN", "60")))}
AUTH_ATTEMPTS = ("/api/auth/login", "/api/auth/register")


class AnswerCache:
    """Small thread-safe LRU cache of successful /ask responses (FR-G7, demo safety)."""

    def __init__(self, size: int):
        self.size, self._d, self._lock = size, OrderedDict(), Lock()
        self.hits = self.misses = 0

    @staticmethod
    def key(req: AskRequest) -> str:
        """A digest, so the question text is not kept as a key."""
        d = req.model_dump(exclude={"consent_version", "store_question"})
        d["question"] = " ".join(d["question"].lower().split())
        return hashlib.sha256(json.dumps(d, sort_keys=True).encode("utf-8")).hexdigest()

    def get(self, k: str) -> dict | None:
        with self._lock:
            if k in self._d:
                self._d.move_to_end(k)
                self.hits += 1
                return self._d[k]
            self.misses += 1
            return None

    def put(self, k: str, v: dict) -> None:
        if self.size <= 0:
            return
        with self._lock:
            self._d[k] = v
            self._d.move_to_end(k)
            while len(self._d) > self.size:
                self._d.popitem(last=False)


CACHE = AnswerCache(int(os.environ.get("ANSWER_CACHE_SIZE", "256")))


def semantic_cache() -> SemanticCache | None:
    """The semantic cache when SEMCACHE is on (built on first use, with the retriever's bge model)."""
    if os.environ.get("SEMCACHE", "false").strip().lower() not in ("1", "true", "yes", "on"):
        return None
    if STATE.get("semcache") is None:
        STATE["semcache"] = SemanticCache(bge_encoder(), float(os.environ.get("SEMCACHE_THRESHOLD") or 0.92),
                                          int(os.environ.get("SEMCACHE_MAX") or 500))
    return STATE["semcache"]


def semantic_context(req: AskRequest) -> dict:
    """Everything but the question must be equal for a stored answer to be reused, the pruning mode included."""
    d = req.model_dump(exclude={"question", "consent_version", "store_question"})
    d["prune_mode"] = (os.environ.get("PRUNE_MODE") or "off").strip().lower()
    return d


@asynccontextmanager
async def lifespan(app: FastAPI):
    t0 = time.perf_counter()
    logging.getLogger("uvicorn.access").disabled = True      # it would record client addresses (FR-P3)
    AUDIT.purge()
    if AUDIT_ON and not PRIVACY["contact"]:
        log.warning("PRIVACY_CONTACT is not set: the privacy notice names no contact")
    try:
        STATE["chunks"] = load_chunks()
        STATE["sources"] = [{k: (r.get(k) or "").strip() for k in SOURCE_FIELDS}
                            for r in load_registry(verified_only=True)]
        STATE["rules"] = classification.verify_rules(STATE["chunks"])
        STATE["abs_rules"] = rules.verify_rules(STATE["chunks"], abs_helper.R)
        unverified = sorted((set(classification.R) - set(STATE["rules"]))
                            | (set(abs_helper.R) - set(STATE["abs_rules"])))
        if unverified:
            log.warning("guided-flow rules to_verify (not shown to users): %s", ", ".join(unverified))
    except (FileNotFoundError, ValueError) as e:      # API still starts so /health can explain the problem
        STATE["error"] = str(e)
    if not STATE["error"] and os.environ.get("WARMUP", "1") != "0":
        try:                                          # load TF-IDF + embedding model + ChromaDB once, now
            from src.retrieval.search import DEFAULT_MODE, search
            search("warm-up query about Ayurvedic drug licensing", mode=DEFAULT_MODE, k=1)
            STATE["warmup"] = f"ok in {time.perf_counter() - t0:.1f}s"
        except Exception as e:                        # serve anyway; /ask will report the real error
            STATE["warmup"] = f"failed: {e}"
            log.warning("warm-up failed: %s", e)
    log.info("start-up done: %d chunks, %d sources, warm-up %s, error %s", len(STATE["chunks"]),
             len(STATE["sources"]), STATE["warmup"], STATE["error"])
    yield


app = FastAPI(title="IP-SAKTI Sahayak API", version="1.0.0", lifespan=lifespan,
              description="Citation-first information assistant for Indian regulatory and IP requirements for "
                          "Ayurvedic products. " + DISCLAIMER)
def error(status: int, code: str, message: str, **extra) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": code, "message": message, **extra})


def refuse_early(request: Request) -> JSONResponse | None:
    """Rate and size limits for POST requests, applied before the body is read (FR-P3)."""
    if request.method != "POST":
        return None
    path = request.url.path
    limiter = LIMITS[path if path in ("/ask", "/analyze") else "auth" if path in AUTH_ATTEMPTS else "other"]
    wait = limiter.check(request.client.host if request.client else "unknown")
    if wait:
        reply = error(429, "rate_limited", f"Too many requests. Please wait {wait} seconds and try again.")
        reply.headers["Retry-After"] = str(wait)
        return reply
    length = request.headers.get("content-length", "")
    if not length.isdigit():
        return error(411, "length_required", "The request must state its Content-Length.")
    limit = MAX_PDF_BYTES if path == "/analyze" else MAX_BODY_BYTES      # only the PDF upload may be large
    if int(length) > limit:
        size = f"{limit // (1024 * 1024)} MB" if limit > 1024 * 1024 else f"{limit // 1024} KB"
        return error(413, "too_large", f"The request is larger than {size}.")
    return None


@app.middleware("http")
async def guard(request: Request, call_next):
    """Limits, security headers and the SRS 500 body. Registered before CORS so that CORS wraps it: an app-level
    Exception handler runs outside CORS and the browser would report the 500 as a network failure."""
    try:
        response = refuse_early(request) or await call_next(request)
    except Exception as e:      # the message may quote the question, so only the type and the code path are logged
        log.error("unexpected %s on %s\n%s", type(e).__name__, request.url.path,
                  "".join(traceback.format_tb(e.__traceback__)))
        AUDIT.write(endpoint=request.url.path, status=500, outcome="error")
        response = error(500, "internal_error", "Unexpected server error. Please try again.")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get(
        "FRONTEND_ORIGINS", "http://localhost:5180,http://127.0.0.1:5180").split(",") if o.strip()],
    allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError):
    msgs = []
    for e in exc.errors():
        loc = ".".join(str(x) for x in e.get("loc", []) if x != "body")
        msgs.append(f"{loc}: {e.get('msg')}" if loc else str(e.get("msg")))
    return error(400, "invalid_input", "; ".join(msgs) or "invalid request")


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    return error(exc.status_code, f"http_{exc.status_code}", str(exc.detail))


app.include_router(auth.router(lambda: AUTH, lambda: PRIVACY["version"]))


@app.get("/health", response_model=Health, responses={503: {"model": ErrorResponse}})
def health():
    """SRS §6: {"status": "ok", "chunks": N, "documents": M}."""
    if STATE["error"]:
        return error(503, "corpus_unavailable", STATE["error"])
    chunks = STATE["chunks"]
    return {"status": "ok", "chunks": len(chunks), "documents": len({c["doc_id"] for c in chunks})}


@app.get("/sources", response_model=list[Source])
def sources():
    """Registry rows with status=verified (title, authority, jurisdiction, category, date, official URL)."""
    return STATE["sources"]


@app.get("/privacy", response_model=PrivacyNotice)
def privacy_notice():
    """FR-P1: what is collected, why, for how long and who receives it."""
    return PRIVACY


@app.post("/privacy/erase", response_model=Erased, responses={400: {"model": ErrorResponse}})
def erase(req: EraseRequest):
    """Remove the stored text of these questions from the audit log."""
    try:
        count = AUDIT.erase(req.ids)
    except OSError:
        return error(503, "erase_failed", "The stored questions could not be deleted. Please try again.")
    AUDIT.write(endpoint="/privacy/erase", status=200, outcome="erased", erased=count)
    return {"erased": count}


def guided(endpoint: str, run, answers: dict, rule_set: dict):
    """One step of a guided flow, with its audit entry (the answers themselves are not logged)."""
    if STATE["error"]:
        return error(503, "corpus_unavailable", STATE["error"])
    t0 = time.perf_counter()
    try:
        out = run(answers, rule_set)
    except ValueError as e:
        return error(400, "invalid_input", str(e))
    AUDIT.write(endpoint=endpoint, status=200, outcome=out["status"],
                cited=[f"{c['doc_id']} p.{c['page']}" for c in out["citations"]],
                latency_ms=round(1000 * (time.perf_counter() - t0)))
    return out


@app.get("/links", response_model=list[SiteLink])
def links():
    """Verified official links (search portals, registries, TKDL) for the Prior Art and Help pages."""
    return [{k: r[k] for k in (*trust.LINK_FIELDS, "topic")} for r in trust.verified_links()]


@app.post("/classify", response_model=GuidedResponse,
          responses={400: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
def classify(req: ClassifyRequest):
    """FR-C: the next clarifying question, or the product category with cited statements. No LLM."""
    return guided("/classify", classification.classify, req.answers, STATE["rules"])


@app.post("/abs", response_model=GuidedResponse,
          responses={400: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
def benefit_sharing(req: ClassifyRequest):
    """FR-H1: the next question, or a cited access-and-benefit-sharing checklist. No LLM."""
    return guided("/abs", abs_helper.checklist, req.answers, STATE["abs_rules"])


def analyse_pdf(data: bytes) -> dict:
    return describe.describe(read_pdf(data), STATE["rules"])


@app.post("/analyze", response_model=AnalyzeResponse,
          responses={code: {"model": ErrorResponse} for code in (400, 403, 413, 415, 429, 503)},
          openapi_extra={"requestBody": {"required": True, "content": {
              "application/pdf": {"schema": {"type": "string", "format": "binary"}}}}})
async def analyze(request: Request, consent_version: str | None = None):
    """FR-D: what a PDF product description says and what to check. No LLM; the file is not kept or logged."""
    t0 = time.perf_counter()

    def record(status: int, outcome: str, **fields) -> None:        # nothing from the file
        AUDIT.write(endpoint="/analyze", status=status, outcome=outcome,
                    latency_ms=round(1000 * (time.perf_counter() - t0)), **fields)

    if consent_version != PRIVACY["version"]:
        record(403, "consent_required")
        return error(403, "consent_required", "Please read and accept the privacy notice (GET /privacy) first.")
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/pdf":
        return error(415, "unsupported_type", "Send the PDF itself, with Content-Type application/pdf.")
    if STATE["error"]:
        return error(503, "corpus_unavailable", STATE["error"])
    data = await request.body()
    try:
        out = await run_in_threadpool(analyse_pdf, data)
    except UploadError as e:
        record(400, "invalid_pdf")
        return error(400, "invalid_pdf", str(e))
    record(200, "analyzed", cited=[f"{c['doc_id']} p.{c['page']}" for t in out["topics"] for c in t["citations"]])
    return out


def record_ask(req: AskRequest, status: int, outcome: str, t0: float, **fields) -> str | None:
    """Audit entry of one /ask request; returns its id only if the question text was stored (consent)."""
    consented = req.consent_version == PRIVACY["version"]
    return AUDIT.write(req.question if consented and req.store_question else None, endpoint="/ask", status=status,
                       outcome=outcome, mode=req.mode, jurisdiction=req.jurisdiction, category=req.category,
                       language=req.language, notice_version=req.consent_version if consented else None,
                       latency_ms=round(1000 * (time.perf_counter() - t0)), **fields)


def answered_fields(body: dict, cache_hit: bool) -> dict:
    return {"cited": [f"{c['doc_id']} p.{c['page']}" for c in body["citations"]], "cache_hit": cache_hit,
            "confidence": (body.get("confidence") or {}).get("level")}


@app.post("/ask", response_model=AskResponse,
          responses={400: {"model": ErrorResponse}, 403: {"model": ErrorResponse},
                     429: {"model": ErrorResponse}, 503: {"model": LLMUnavailableResponse},
                     500: {"model": ErrorResponse}})
def ask(req: AskRequest):
    """Answer a question from the official documents, with [DOC_ID p.N] citations (or a refusal)."""
    t0 = time.perf_counter()
    if req.consent_version != PRIVACY["version"]:          # nothing is searched or sent without consent
        record_ask(req, 403, "consent_required", t0)
        return error(403, "consent_required",
                     "Please read and accept the privacy notice (GET /privacy) before asking a question.")
    if STATE["error"]:
        record_ask(req, 503, "corpus_unavailable", t0)
        return error(503, "corpus_unavailable", STATE["error"], citations=[], disclaimer=DISCLAIMER)
    key = CACHE.key(req)
    hit = CACHE.get(key)
    if hit is not None:
        log.info("ask cache-hit mode=%s", req.mode)
        stored = record_ask(req, 200, "answered" if hit["sufficient_evidence"] else "refused", t0,
                            **answered_fields(hit, True))
        return {**hit, "latency_ms": round(1000 * (time.perf_counter() - t0)), "audit_id": stored}
    semcache = semantic_cache()
    if semcache is not None:
        try:
            similar = semcache.lookup(req.question, semantic_context(req))
        except Exception as e:  # the cache must never cost an answer
            log.warning("semantic cache lookup failed: %s", type(e).__name__)
            similar = None
        if similar is not None:
            log.info("ask semantic-cache-hit mode=%s similarity=%.3f", req.mode, similar.similarity)
            body = {**similar.value, "tokens": None, "cache": {"kind": "semantic", "similarity": similar.similarity},
                    "latency_ms": round(1000 * (time.perf_counter() - t0))}
            body = AskResponse(**body).model_dump()
            stored = record_ask(req, 200, "answered", t0, **answered_fields(body, True))
            return {**body, "audit_id": stored}
    try:
        out = pipeline.answer(req.question, mode=req.mode, k=req.top_k,
                              jurisdiction=None if req.jurisdiction == "ALL" else req.jurisdiction,
                              category=req.category,
                              product=req.product.model_dump(exclude_none=True) if req.product else None,
                              language=req.language)
    except ValueError as e:
        record_ask(req, 400, "invalid_input", t0)
        return error(400, "invalid_input", str(e))
    if out.get("error"):
        log.warning("ask llm_unavailable: %s", out.get("detail", "")[:200])
        stored = record_ask(req, 503, out["error"], t0, **answered_fields(out, False))
        return error(503, out["error"], out["message"], citations=out["citations"], audit_id=stored,
                     disclaimer=out.get("disclaimer", DISCLAIMER),
                     escalation=out.get("escalation") or trust.escalation("unavailable"),
                     pointers=out.get("pointers", []))
    body = AskResponse(answer=out["answer"], sufficient_evidence=out["sufficient_evidence"],
                       citations=out["citations"], disclaimer=out["disclaimer"], latency_ms=out["latency_ms"],
                       mode=out["mode"], confidence=out.get("confidence"), escalation=out.get("escalation"),
                       pointers=out.get("pointers", []), language=out.get("language", "en"),
                       question_en=out.get("question_en"), answer_en=out.get("answer_en"),
                       translation_notice=out.get("translation_notice"), tokens=out.get("tokens")).model_dump()
    if out.get("translation_notice") != translation.HINDI["unverified"]:   # let a failed translation be retried
        CACHE.put(key, body)
        if semcache is not None and body["sufficient_evidence"]:          # answers that passed the post-check only
            try:
                semcache.store(req.question, semantic_context(req), body)
            except Exception as e:
                log.warning("semantic cache store failed: %s", type(e).__name__)
    log.info("ask mode=%s sufficient=%s citations=%d latency=%dms", out["mode"], out["sufficient_evidence"],
             len(out["citations"]), out["latency_ms"])
    stored = record_ask(req, 200, "answered" if body["sufficient_evidence"] else "refused", t0,
                        **answered_fields(body, False))
    return {**body, "audit_id": stored}
