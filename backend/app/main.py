"""FastAPI app (Day 5 skeleton: GET /health only; /ask and /sources come on Day 13 - SRS section 6).

Run from the project root:
    uvicorn backend.app.main:app --reload
    -> http://127.0.0.1:8000/health   and Swagger UI at http://127.0.0.1:8000/docs
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from src.retrieval.corpus import load_chunks

STATE: dict = {"chunks": [], "error": None}


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load the corpus once at startup; the API still starts if it is missing so /health can say why.
    try:
        STATE["chunks"] = load_chunks()
    except (FileNotFoundError, ValueError) as e:
        STATE["error"] = str(e)
    yield


app = FastAPI(title="IP-SAKTI Sahayak API", version="0.1.0", lifespan=lifespan,
              description="Citation-first information assistant for Indian Ayurvedic regulatory and IP rules. "
                          "Information only. Not legal advice.")


@app.get("/health")
def health():
    """SRS §6: {"status": "ok", "chunks": N, "documents": M}; 503 with an error body if the corpus is not loaded."""
    if STATE["error"]:
        return JSONResponse(status_code=503, content={"error": "corpus_unavailable", "message": STATE["error"]})
    chunks = STATE["chunks"]
    return {"status": "ok", "chunks": len(chunks), "documents": len({c["doc_id"] for c in chunks})}
