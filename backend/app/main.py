"""FastAPI backend — SRS section 6: POST /ask, /classify, /abs; GET /health, /sources.

Run from the project root:
    uvicorn backend.app.main:app --port 8001          # start-up warms the models (about 15-60 s on CPU)
    -> Swagger UI at http://127.0.0.1:8001/docs

Settings (.env): FRONTEND_ORIGINS (comma-separated CORS origins, default the Vite dev server),
ANSWER_CACHE_SIZE (default 256; 0 disables), WARMUP (default 1; 0 skips model warm-up, used by tests).
Errors use {"error": code, "message": text}: 400 invalid input, 503 LLM unavailable (body also carries the
retrieved passages as citations), 500 unexpected. No stack traces or keys are sent to the client.
"""
from __future__ import annotations

import json
import logging
import os
import time
from collections import OrderedDict
from contextlib import asynccontextmanager
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app.schemas import (
    AskRequest,
    AskResponse,
    ClassifyRequest,
    ErrorResponse,
    GuidedResponse,
    Health,
    LLMUnavailableResponse,
    Source,
)
from src.ingestion.registry import ROOT, load_registry
from src.rag import abs_helper, pipeline, rules, trust
from src.rag import classify as classification
from src.rag import translate as translation
from src.rag.prompt import DISCLAIMER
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
                 "notes")


class AnswerCache:
    """Small thread-safe LRU cache of successful /ask responses (FR-G7, demo safety)."""

    def __init__(self, size: int):
        self.size, self._d, self._lock = size, OrderedDict(), Lock()
        self.hits = self.misses = 0

    @staticmethod
    def key(req: AskRequest) -> str:
        d = req.model_dump()
        d["question"] = " ".join(d["question"].lower().split())
        return json.dumps(d, sort_keys=True)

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


@asynccontextmanager
async def lifespan(app: FastAPI):
    t0 = time.perf_counter()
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


@app.middleware("http")
async def unexpected(request: Request, call_next):
    """Turn crashes into the SRS 500 body. Registered before CORS so that CORS wraps it: an app-level
    Exception handler runs outside CORS and the browser would report the 500 as a network failure."""
    try:
        return await call_next(request)
    except Exception:
        log.exception("unexpected error on %s", request.url.path)
        return error(500, "internal_error", "Unexpected server error. Please try again.")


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


@app.post("/classify", response_model=GuidedResponse,
          responses={400: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
def classify(req: ClassifyRequest):
    """FR-C: the next clarifying question, or the product category with cited statements. No LLM."""
    if STATE["error"]:
        return error(503, "corpus_unavailable", STATE["error"])
    try:
        return classification.classify(req.answers, STATE["rules"])
    except ValueError as e:
        return error(400, "invalid_input", str(e))


@app.post("/abs", response_model=GuidedResponse,
          responses={400: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
def benefit_sharing(req: ClassifyRequest):
    """FR-H1: the next question, or a cited access-and-benefit-sharing checklist. No LLM."""
    if STATE["error"]:
        return error(503, "corpus_unavailable", STATE["error"])
    try:
        return abs_helper.checklist(req.answers, STATE["abs_rules"])
    except ValueError as e:
        return error(400, "invalid_input", str(e))


@app.post("/ask", response_model=AskResponse,
          responses={400: {"model": ErrorResponse}, 503: {"model": LLMUnavailableResponse},
                     500: {"model": ErrorResponse}})
def ask(req: AskRequest):
    """Answer a question from the official documents, with [DOC_ID p.N] citations (or a refusal)."""
    t0 = time.perf_counter()
    if STATE["error"]:
        return error(503, "corpus_unavailable", STATE["error"], citations=[], disclaimer=DISCLAIMER)
    key = CACHE.key(req)
    hit = CACHE.get(key)
    if hit is not None:
        log.info("ask cache-hit mode=%s", req.mode)
        return {**hit, "latency_ms": round(1000 * (time.perf_counter() - t0))}
    try:
        out = pipeline.answer(req.question, mode=req.mode, k=req.top_k,
                              jurisdiction=None if req.jurisdiction == "ALL" else req.jurisdiction,
                              category=req.category,
                              product=req.product.model_dump(exclude_none=True) if req.product else None,
                              language=req.language)
    except ValueError as e:
        return error(400, "invalid_input", str(e))
    if out.get("error"):
        log.warning("ask llm_unavailable: %s", out.get("detail", "")[:200])
        return error(503, out["error"], out["message"], citations=out["citations"],
                     disclaimer=out.get("disclaimer", DISCLAIMER),
                     escalation=out.get("escalation") or trust.escalation("unavailable"),
                     pointers=out.get("pointers", []))
    body = AskResponse(answer=out["answer"], sufficient_evidence=out["sufficient_evidence"],
                       citations=out["citations"], disclaimer=out["disclaimer"], latency_ms=out["latency_ms"],
                       mode=out["mode"], confidence=out.get("confidence"), escalation=out.get("escalation"),
                       pointers=out.get("pointers", []), language=out.get("language", "en"),
                       question_en=out.get("question_en"), answer_en=out.get("answer_en"),
                       translation_notice=out.get("translation_notice")).model_dump()
    if out.get("translation_notice") != translation.HINDI["unverified"]:   # let a failed translation be retried
        CACHE.put(key, body)
    log.info("ask mode=%s sufficient=%s citations=%d latency=%dms", out["mode"], out["sufficient_evidence"],
             len(out["citations"]), out["latency_ms"])
    return body
