# 21-Day Plan — IP-SAKTI Sahayak

Roles (team of 6, rename to your people): **D1** Data lead · **D2** Data/ingestion · **M1** ML lead · **M2** ML/eval · **B** Backend · **F** Frontend.
"Done when" is a hard check. Log every day in `docs/PROJECT_LOG.md`.

## Gates and cut-lines
| Gate | When | Must be true | If not, cut |
|---|---|---|---|
| G1 | End Day 7 | ≥10 verified docs, chunks.jsonl, TF-IDF works, baseline metrics | Reduce corpus to 8 docs; skip OCR |
| G2 | End Day 10 | Embedding retrieval beats or is compared with TF-IDF | Keep MiniLM; no model tuning |
| G3 | End Day 14 | `/ask` returns answer + citations end to end | Drop caching, hybrid, `product` field |
| G4 | End Day 18 | React talks to API, filters work | Drop language stub, product field |
| G5 | End Day 20 | Eval + manual check done, no known crashers | Freeze features; only bug fixes |
Days 19–21 are the only place advanced features may go. If any gate is missed, the next day is spent recovering, not starting new work.

---
## WEEK 1 — Data and baseline
### Day 1 — Scope, setup, source registry
- All: unzip skeleton, push to GitHub, venv, `pip install -r requirements.txt`, `python scripts/verify_setup.py` → READY.
- All: read SRS + this plan; freeze scope; fill roles in `docs/scope.md`.
- D1+D2: start verifying `data/sources.csv` (exact PDF URL, date, authority).
- M2: grow eval questions toward 25. B: get Gemini key, `.env`. F: create empty Vite React app.
- **Done when:** everyone's env passes; ≥8 docs downloaded; 25 questions drafted; log entry written.
### Day 2 — Collect official documents
- D1+D2: download remaining PDFs from official portals only (ayush.gov.in, ipindia.gov.in, nbaindia.org, egazette.gov.in, wipo.int). Save as `<doc_id>.pdf`; set `status=verified` only after checking date and that it is not superseded/draft.
- Run `python scripts/check_sources.py`; list scanned PDFs.
- M2: finish 40 questions (≥6 unanswerable). B/F: repo conventions, branches, lint basics.
- **Done when:** ≥12 docs `verified`, report shows page counts, OCR list known.
### Day 3 — Text extraction
- D2 (+M1): write `src/ingestion/extract.py`: PyMuPDF per-page extraction → `data/processed/pages.jsonl` with `has_text_layer`.
- OCR scanned pages with Tesseract (`src/ingestion/ocr.py`) only if needed.
- **Done when:** pages.jsonl exists; spot-check 5 pages per doc against the PDF.
### Day 4 — Cleaning and chunking
- D2+M1: `src/ingestion/clean.py`, `src/ingestion/chunk.py`: de-hyphenate, strip headers/footers, detect section headings, 150–250 word chunks with overlap → `chunks.jsonl`.
- M2: annotate `relevant_pages` in eval set for the docs now available.
- **Done when:** chunk count/doc table printed; 20 random chunks read by a human for quality; no chunk crosses documents.
### Day 5 — TF-IDF baseline
- M1: `src/retrieval/tfidf.py` (TfidfVectorizer, 1–2 grams, English stop words, cosine top-K, returns text + metadata + score).
- B: draft FastAPI skeleton (`backend/app/main.py`, `/health`). F: layout wireframe of chat UI.
- **Done when:** `python -m src.retrieval.tfidf "question"` prints top 5 chunks with sources.
### Day 6 — Baseline evaluation
- M2: `src/retrieval/evaluate.py` computing P@K, R@K (K=1,3,5), MRR; results to `data/eval/results_tfidf.json` + table.
- M1: error analysis: which questions fail and why (vocabulary mismatch, chunk too long, etc.).
- **Done when:** baseline numbers recorded in the log.
### Day 7 — Dataset validation + Gate G1
- D1/D2: re-verify dates/status for every doc; fix metadata; delete bad extractions; re-run pipeline.
- Team: demo-day-style review of retrieval output. Write week-1 summary in log.
- **Done when:** G1 met. Buffer day: catch up on anything slipped.

## WEEK 2 — RAG and backend
### Day 8 — Embeddings
- M1: `src/retrieval/embed.py`: load `all-MiniLM-L6-v2`, batch-encode chunks, save embeddings (`.npy`) with chunk_id order. Normalise vectors.
- **Done when:** embeddings for all chunks generated; runtime noted.
### Day 9 — ChromaDB
- M1+B: `src/retrieval/vector_store.py`: persistent client at `data/chroma/`, collection with cosine space, metadata (doc_id, title, authority, jurisdiction, category, date, page, section, url). Idempotent rebuild script.
- **Done when:** `count()` equals chunks.jsonl lines; a metadata filter query works.
### Day 10 — Semantic retrieval + comparison (Gate G2)
- M1: `src/retrieval/search.py` with `mode=embedding|tfidf`, jurisdiction/category filters, relevance threshold.
- M2: run `evaluate.py` on both; build comparison table + per-question wins/losses; tune threshold on eval set.
- **Done when:** results table TF-IDF vs embeddings saved to `data/eval/results_compare.json`; threshold chosen and justified in log.
### Day 11 — LLM integration
- M1+B: `src/rag/prompt.py` (system prompt per SRS §8), `src/rag/generate.py` (single Gemini function, retries, timeout, fallback).
- **Done when:** a script takes a question → retrieves → answers; works with and without evidence.
### Day 12 — Citations and safety
- M1: post-check that cited `[doc_id p.N]` ⊂ retrieved set; build citation objects; handle "insufficient evidence" and out-of-scope refusals; prompt-injection note in prompt.
- M2: manual test of 15 questions; record issues.
- **Done when:** no fabricated citations on the 15-question check.
### Day 13 — FastAPI endpoints
- B: `backend/app/main.py`, `schemas.py` (Pydantic per SRS §6), `/ask`, `/health`, `/sources`, CORS, validation, error JSON, simple in-memory cache.
- **Done when:** `uvicorn backend.app.main:app --reload`; Swagger at `/docs` works; curl examples saved in README.
### Day 14 — Backend testing (Gate G3)
- B+M2: `tests/` for schema validation, empty/oversized question, LLM failure fallback, filters; time 20 requests (median latency).
- **Done when:** G3 met; week-2 summary in log.

## WEEK 3 — Frontend, integration, delivery
### Day 15 — React interface
- F: Vite app structure: `ChatWindow`, `MessageBubble`, `FilterBar`, `SourcePanel`, `Disclaimer`; static mock data.
- **Done when:** UI renders with mock answer + citations.
### Day 16 — Chat interface
- F: message state, input box, loading indicator, error state, clickable citation chips that open `SourcePanel`.
- **Done when:** full mock conversation works without backend.
### Day 17 — Connect React ↔ FastAPI
- F+B: `frontend/src/api.js`, env var for API URL, CORS fix, real `/ask` calls; handle 400/503/500.
- **Done when:** a real question shows a real answer with real citations in the browser.
### Day 18 — Jurisdiction and product inputs (Gate G4)
- F+B: jurisdiction + category filters wired to API; optional product field passed to `/ask`.
- M1: improve prompt to use product context without inventing facts.
- **Done when:** filters change results visibly; G4 met.
### Day 19 — Selected advanced features
Pick at most TWO, in this order, only if G1–G4 passed: (1) answer cache + retrieval-only fallback polish, (2) simple hybrid retrieval / reranking, (3) basic product-category hint, (4) language selector stub. Improve citation display (snippet highlight, official URL link).
- **Done when:** chosen features pass the eval set without lowering earlier metrics.
### Day 20 — Final testing and bugs (Gate G5)
- M2: final eval run (TF-IDF vs embeddings), manual evaluation of ≥20 answers (correctness, citation accuracy, refusal, latency). All: bug bash on browser, error cases, slow network.
- **Done when:** results tables final; critical bugs closed; feature freeze.
### Day 21 — Deployment, docs, presentation
- B: deploy (options: Render/Railway for API, Vercel/Netlify for React; or run locally with a recorded backup demo video). Pin versions.
- All: README final, architecture diagram, results slides, 5-minute demo script (5 in-scope + 2 refused questions), Q&A prep (limitations, disclaimer, why RAG not fine-tuning).
- **Done when:** full rehearsal run twice; backup video recorded; final log entry.

## Recurring daily routine (15 min)
Morning stand-up (blockers) → work → evening: commit, run what you built, update `docs/PROJECT_LOG.md`.

## Demo-day checklist
- [ ] `.env` set, Gemini key valid, quota checked
- [ ] Chroma folder built from latest chunks
- [ ] Cache primed with demo questions
- [ ] Backup video + screenshots
- [ ] Disclaimer visible; every document date shown in citations
