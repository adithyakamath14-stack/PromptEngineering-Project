# CLAUDE.md — IP-SAKTI Sahayak (SIH26045)

Claude Code reads this file automatically. Keep it short and current.

## What this project is
A citation-first RAG assistant that answers questions about Indian regulatory + IP requirements for Ayurvedic products (AYUSH licensing, patents, trademarks, biodiversity/ABS, traditional knowledge, WIPO GRATK), using ONLY official documents. It refuses when evidence is weak. It is an information tool, not legal advice.

## Read these first
- `docs/SRS.md` — requirements, API contract, data schema (source of truth)
- `docs/PLAN_21_DAYS.md` — day-by-day plan and cut-lines
- `docs/PROJECT_LOG.md` — what is done, decisions, problems. **Update it at the end of every working session.**
- `data/sources.csv` — document registry (single source of truth for metadata)

## Tech stack (fixed unless a log entry says otherwise)
Python 3.10+, PyMuPDF (`import pymupdf`), Tesseract (only if scanned), scikit-learn TF-IDF baseline, sentence-transformers (`all-MiniLM-L6-v2`), ChromaDB (persistent, `data/chroma/`), Gemini via `google-genai` behind ONE function, FastAPI + Uvicorn, React + Vite, Git/GitHub. No LangChain, no extra frameworks.

## Rules for Claude Code
1. Never invent legal sections, rules, dates or citations. If unsure, say so and mark `to_verify`.
2. Every chunk keeps: doc_id, page, section (if found). Title/authority/date/URL come from `data/sources.csv` by doc_id.
3. Build in day order. Don't start a later stage until the earlier one runs. Respect cut-lines in the plan.
4. Complete, runnable code with exact file paths; list install commands and how to run; add error handling.
5. Keep modules small: `src/ingestion`, `src/retrieval`, `src/rag`, `backend/app`, `frontend`.
6. Public interfaces must match `docs/SRS.md` §6 (API) and §7 (schema). Change the SRS first if they must change, and log it.
7. Run the code you write and check the output before saying it works.
8. Never commit `.env`, API keys, or raw PDFs (see `.gitignore`).
9. Prefer the simplest thing that works for a student hackathon demo.

## Key paths
```
data/raw/**/<doc_id>.pdf      official PDFs
data/processed/pages.jsonl    page-level text (Day 3)
data/processed/chunks.jsonl   chunks (Day 4)
data/eval/test_questions.json eval set
data/chroma/                  vector DB (gitignored)
```

## Commands
```
pip install -r requirements.txt
python scripts/verify_setup.py
python scripts/check_sources.py
# added later: python -m src.ingestion.extract | chunk ; python -m src.retrieval.tfidf | evaluate ;
# uvicorn backend.app.main:app --reload ; cd frontend && npm run dev
```

## Current status
See the latest entry in `docs/PROJECT_LOG.md`.
