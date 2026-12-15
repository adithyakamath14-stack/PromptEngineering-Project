# IP-SAKTI Sahayak (SIH26045)

AI-powered legal & regulatory information assistant for Ayurvedic products — RAG over official documents with page-level citations.

> Information assistant only. Not legal advice. Always verify with the official source or a qualified professional.

## Read first
**Results:** `docs/RESULTS.md` · `CLAUDE.md` (for Claude Code) · `docs/SRS.md` · `docs/PLAN_21_DAYS.md` · `docs/PROJECT_LOG.md` (update daily)

## Folder structure
```
ip-sakti-sahayak/
├── data/
│   ├── raw/                     # official PDFs, named <doc_id>.pdf
│   │   ├── india/{ayush,ipindia,nba,tkdl}/
│   │   └── international/wipo/
│   ├── processed/               # chunks.jsonl (Day 3–4)
│   ├── eval/test_questions.json # questions + relevant pages (ground truth)
│   └── sources.csv              # source registry = single source of truth for metadata
├── scripts/
│   ├── verify_setup.py          # Day 1: environment check
│   └── check_sources.py         # Day 1–2: registry + PDF validation
├── src/
│   ├── ingestion/               # Day 3–4: extract.py, chunk.py
│   ├── retrieval/               # Day 5: tfidf.py | Day 8–10: embed.py, vector_store.py | evaluate.py
│   └── rag/                     # Day 11–12: prompt.py, generate.py
├── backend/app/                 # Day 13: FastAPI (main.py, schemas.py)
├── frontend/                    # Day 15: React (Vite)
├── CLAUDE.md                    # auto-read by Claude Code
├── docs/
│   ├── SRS.md                   # requirements, API contract, schema
│   ├── PLAN_21_DAYS.md          # day-by-day plan + gates
│   ├── PROJECT_LOG.md           # daily log, decisions, metrics
│   └── scope.md                 # Day 1 scope freeze
├── tests/
├── requirements.txt
└── .env.example
```

## Setup (every teammate, Day 1)
```bash
git clone <your-repo-url> && cd ip-sakti-sahayak
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python scripts/verify_setup.py      # expect: RESULT: READY for Week 1
```

## Adding a document (Day 1–2)
1. Download it **from the official portal** (ayush.gov.in, ipindia.gov.in, nbaindia.org, egazette.gov.in, wipo.int).
2. Save as `data/raw/<folder>/<doc_id>.pdf` (doc_id from `sources.csv`).
3. In `sources.csv` fill `date` (publication or latest amendment), exact `official_url` of the PDF, set `status=verified`.
4. Run `python scripts/check_sources.py` → read `data/sources_report.csv`.

Rules: never use blogs/law-firm summaries as corpus documents (fine for understanding, not for citing). Prefer consolidated "as amended" texts; record the amendment date. Mark draft notifications as drafts in `notes` or exclude them.

## Run the pipeline (built so far)
One command rebuilds everything from the PDFs (~30 s) and prints the TF-IDF metrics:
```bash
python scripts/rebuild.py            # PDFs -> chunks -> TF-IDF metrics
python scripts/rebuild.py --embed    # + embeddings (~5 min CPU) -> ChromaDB (data/chroma) -> checks
```
Search: `python -m src.retrieval.search "…" --mode hybrid|embedding|tfidf --jurisdiction IN` ·
compare: `python -m src.retrieval.compare` · evaluate: `python -m src.retrieval.evaluate --mode tfidf|embedding|chroma`

Ask (retrieval + Gemini answer with citations; needs `GEMINI_API_KEY` in `.env`):
```bash
python -m src.rag.pipeline "Do I need NBA approval before patenting an invention based on an Indian plant?"
```
Or step by step:
```bash
python scripts/check_sources.py                  # registry vs PDFs -> data/sources_report.csv
python -m src.ingestion.extract                  # PDFs -> data/processed/pages.jsonl
python -m src.ingestion.chunk                    # pages -> data/processed/chunks.jsonl
python -m src.retrieval.tfidf "Can I patent a traditional Ayurvedic formulation?" -k 5
uvicorn backend.app.main:app --reload            # GET /health (Swagger at /docs)
```
Spot checks: `python -m src.ingestion.extract --sample 5` · `python -m src.ingestion.chunk --sample 20` · `python -m src.ingestion.clean BD-004 3`

## Run the app (two terminals, from the project root)
```bash
uvicorn backend.app.main:app --port 8001      # 1. API - wait for "Application startup complete"
cd frontend && npm install && npm run dev     # 2. web page -> http://localhost:5180
```
The first visit shows the privacy notice; questions can be asked after the consent box is ticked.
The page shows "Ready" once the API is up. With jurisdiction "Both" each question is asked twice
(India and International), so answers stay separate. The API address is `VITE_API_URL` (see `frontend/.env.example`);
allowed page origins are `FRONTEND_ORIGINS` (see `.env.example`).

## Check a product description (PDF)
`#/product` ("Check a PDF" in the menu). The API reads the text of one PDF (English, at most 100 pages and 25 MB, no
scans), suggests answers to the classification questions with the quoted lines, and lists points to check with cited
statements. No language model sees the file and nothing of it is kept. It matches words, so it can miss things.
Contract: `docs/SRS.md` §6 (`POST /analyze`), FR-D. Without the web page:
```bash
python -m src.rag.describe path/to/description.pdf
```

## Saving Gemini tokens (optional, Phase 2)
Two switches in `.env`, both off by default (with them off the app behaves exactly as on Day 25):
```
PRUNE_MODE=embed     # send only the sentences of each passage that match the question
SEMCACHE=true        # reuse a checked answer for a question with the same meaning
```
- **Pruning** (`src/rag/prune.py`) never drops a proviso or exception ("Provided that", "subject to", "except", "unless", "notwithstanding", "Explanation"), the heading sentence, list items of a kept rule, or sentences with numbers from the question, and sends everything when more than 90% would go. Citations can only point to the pages sent. Measured on 20 questions: prompt tokens −15.6% per request, same answers and refusals, about 1–1.6 s of extra time on a laptop CPU.
- **Semantic cache** (`src/rag/semantic_cache.py`) reuses an answer only when the questions are at least 0.92 similar AND name the same sections/rules and numbers AND every other setting matches ("Section 3(p)" never gets the answer for "Section 3(j)"). Only checked answers are kept, in memory, without the question text.
- Each answer shows "Context: X → Y tokens (−Z%)" or that it was reused; the Ask page shows the tokens saved this session.
- Measure again: `python scripts/measure_pruning.py` (no Gemini), `python scripts/quick_check_pruning.py` (40 Gemini requests), `python scripts/tune_semcache.py` then `python scripts/plot_semcache.py` (no Gemini; chart in `docs/img/semcache_validation.svg`).

Both features use **bge-small-en-v1.5** by BAAI (MIT licence, https://huggingface.co/BAAI/bge-small-en-v1.5), the embedding model the retriever already loads: no extra download.

## Hindi
The answer language switch (top of the page) also turns the classification, benefit-sharing and PDF report text into
Hindi from `frontend/src/lib/hindi.json`. It has not been read by a Hindi speaker. `tests/test_hindi_guided.py` fails
when a rule or question changes without its Hindi.

## API (FastAPI)
```bash
uvicorn backend.app.main:app --port 8001     # warm-up 15-60 s (models load once)
```
Swagger UI: http://127.0.0.1:8001/docs · contract: `docs/SRS.md` §6 · tests: `python -m pytest -q`

```bash
curl http://127.0.0.1:8001/health
# {"status":"ok","chunks":4439,"documents":35}

curl http://127.0.0.1:8001/sources            # the verified official documents

curl http://127.0.0.1:8001/privacy            # the privacy notice; /ask needs its "version"

curl -X POST http://127.0.0.1:8001/ask -H "Content-Type: application/json" \
  -d '{"question":"How long is a trademark registration valid in India and can it be renewed?",
       "jurisdiction":"IN","consent_version":"<version from /privacy>"}'
# {"answer":"A trademark registration is valid for a period of ten years [IP-005 p.96] [IP-004 p.19]. ...",
#  "sufficient_evidence":true,"citations":[{"doc_id":"IP-005","page":96,...}, ...],
#  "disclaimer":"Information only. Not legal advice. ...","latency_ms":2900,"mode":"hybrid"}

curl -X POST http://127.0.0.1:8001/ask -H "Content-Type: application/json" -d '{"question":""}'
# 400 {"error":"invalid_input","message":"question: String should have at least 1 character"}
```
Product classification (no language model; send the answers so far, get the next question or the result):
```bash
curl -X POST http://127.0.0.1:8001/classify -H "Content-Type: application/json" \
  -d '{"answers":{"use":"treat","route":"no","basis":"fraction"}}'
# {"status":"classified","category":{"id":"phytopharmaceutical",...},"statements":[...],"citations":[...]}
python -m src.rag.classify --check     # every rule's quote must be found on its cited page
```
Rules live in `src/rag/classify.py`; 20 test products in `data/eval/classification_cases.json`.

Access-and-benefit-sharing checklist (same request and reply shape):
```bash
curl -X POST http://127.0.0.1:8001/abs -H "Content-Type: application/json" \
  -d '{"answers":{"who":"indian","purpose":"commercial","resource":"wild"}}'
python -m src.rag.abs_helper --check
```
Hindi: send `"language": "hi"` (or choose हिन्दी in the app). A Devanagari question is translated to English,
answered from the English documents and translated back; the reply also carries the authoritative English text
(`answer_en`). Translation is one function (`src/rag/translate.py`, Gemini; no Bhashini access yet) and a
translation that loses a citation or number is not shown. A Hindi question uses three model calls.
```bash
python scripts/eval_hindi.py           # 14 Hindi questions with the real LLM (--retry re-runs failed ones)
```

Trust features: each `/ask` answer carries `confidence` (search support, not legal correctness; method in
`src/rag/trust.py`), refusals and low support carry `escalation`, and `pointers` list official search and
registry pages from `data/links.csv` (only `verified` rows are shown).
```bash
python scripts/check_links.py          # opens each link once
python scripts/eval_confidence.py      # all 81 test questions with the real LLM (--retry re-asks failures)
python scripts/eval_penalty.py --model gemini-3.5-flash-lite   # penalty and eligibility questions, one model
```

Optional request fields of `/ask`: `category` (the codes in `docs/SRS.md` CR-4),
`product` (`{"name","type","ingredients":[...]}`), `mode` (`hybrid|embedding|tfidf`), `top_k` (1–10).
Errors: 400 invalid input · 403 `consent_required` · 411/413 body size · 429 `rate_limited` · 503 `llm_unavailable`
(body still lists the retrieved passages) · 500 unexpected.
Repeated questions are served from an in-memory cache. On Windows PowerShell use `curl.exe` and escape quotes, or use Swagger.

## Privacy and security
What is collected, where it goes, the LLM provider's terms and the open legal points: `docs/PRIVACY.md`.
Settings (`.env.example`): `PRIVACY_CONTACT` (**set it before anyone else uses the app**), `AUDIT_LOG`,
`AUDIT_RETENTION_DAYS`, `ASK_RATE_PER_MIN`, `RATE_PER_MIN`. The audit log is `data/audit/audit.jsonl`
(gitignored). The free Gemini tier lets Google use and read what is sent: do not enter personal or unpublished
information.

## Optional accounts (off by default)
Everything works without an account. To switch accounts on:
```powershell
# .env
AUTH_ENABLED=1
# frontend\.env.local
VITE_AUTH_ENABLED=1
```
Then restart both servers (`pip install -r requirements.txt` first, for `argon2-cffi`). The page calls `/api/auth/*` on
its own address; `vite` and `vite preview` proxy `/api` to `VITE_API_URL`. A deployed site needs the same rule in its
web server (same origin, HTTPS). Data: `data/auth/users.db`. Contract: `docs/SRS.md` §6, FR-U.

## Look and decoration
Colours are tokens in `frontend/src/styles/theme.css` (contrast checked by `npm test`). The herbs (`components/herbs/`) and the vessels on the sign-in page (`components/jar-pour/`) are drawn in code, decorative only. The pour is a simulation written for this project: `engine.js` (waves, liquids, springs), `scene.js` (one vessel), `paint.js` (to SVG).

## Tests
```bash
pip install -r requirements-dev.txt
python -m pytest -q                    # unit + API + integration tests (no network, no Gemini quota)
python scripts/live_check.py           # real servers + real Gemini: 20 timed requests, filters, failure, privacy
```
`live_check.py` uses about 25 Gemini requests; the free tier allows 15 per minute per model, so the fallback
model (`GEMINI_FALLBACK_MODEL`) may answer some of them. Results: `data/eval/latency_day14.json`.

## Frontend (Vite + React)
```bash
cd frontend
npm install
npm run dev        # http://localhost:5180 (fixed port; needs the API running)
npm run lint       # oxlint (ships with the Vite template)
npm test           # Node's built-in test runner on src/lib (routes, topics, text size, search)
```
Pages are addressed by the URL hash: `#/` home, `#/ask?category=patent`, `#/classify`, `#/abs`, `#/sources?q=nagoya`,
`#/prior-art`, `#/help`. The IP Categories menu and its example questions are in `frontend/src/lib/topics.js`;
every example must be an evaluation question that was answered with citations (`npm test` checks it).
`GET /sources` and `GET /links` feed the Sources, Prior art and Help pages.

## Working conventions
- **Branches:** `main` is always runnable. Work on `day-NN-<topic>` (e.g. `day-03-extract`) or `feat/<topic>` / `fix/<topic>`; merge to `main` only after the day's "Done when" check passes.
- **Commits:** small, present tense, prefix the area: `data: verify BD-002`, `ingestion: add extract.py`, `eval: add 27 questions`, `docs: day 2 log`.
- **Python lint:** `pip install -r requirements-dev.txt` then `ruff check .` (config in `pyproject.toml`). Fix lint errors before merging.
- **Frontend lint:** `cd frontend && npm run lint`.
- **Every session ends with:** run what you built → update `docs/PROJECT_LOG.md` → commit.
- **Never commit:** `.env`, API keys, raw PDFs, `data/chroma/`, `node_modules/`.

## Pipeline (built step by step)
PDF → PyMuPDF page text → clean → chunk (keep page + section) → TF-IDF baseline / MiniLM embeddings in ChromaDB → top-k chunks → Gemini with strict citation prompt → FastAPI `/ask` → React chat.
