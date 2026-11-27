# Software Requirements Specification — IP-SAKTI Sahayak
Problem Statement: SIH26045 · Version 1.0 · Status: Draft for team freeze (Day 1); v1.1 Day 10 — `hybrid` mode added (D-036)

## 1. Introduction
### 1.1 Purpose
Defines what IP-SAKTI Sahayak must do so the team, mentors and Claude Code share one specification.
### 1.2 Scope
A web application where users ask natural-language questions about regulatory and intellectual-property requirements for Ayurvedic products. The system retrieves passages from a curated corpus of official documents and generates an answer with page-level citations. It refuses or flags uncertainty when the corpus does not support an answer.
### 1.3 Definitions
| Term | Meaning |
|---|---|
| RAG | Retrieval-Augmented Generation |
| ASU | Ayurveda, Siddha, Unani |
| ABS | Access and Benefit Sharing |
| NBA | National Biodiversity Authority |
| TKDL | Traditional Knowledge Digital Library |
| GRATK | WIPO Treaty on IP, Genetic Resources and Associated Traditional Knowledge (2024) |
| Chunk | A passage of document text (with metadata) that is indexed and retrieved |
| P@K / R@K | Precision / Recall at K retrieved chunks |
### 1.4 Disclaimer (must be shown in UI and in every answer)
Information only. Not legal advice. Laws change; verify with the official source or a qualified professional.

## 2. Overall description
### 2.1 Users
Ayurvedic product developers, startups, researchers, small manufacturers, IP consultants. Assumed non-lawyers.
### 2.2 Operating environment
Backend: Python 3.10+ on Linux/Windows/macOS. Frontend: modern browser. LLM: Gemini API (internet required). Embeddings and vector DB run locally on CPU.
### 2.3 Constraints
- 21-day timeline, student team; MVP first.
- Only official/authoritative documents in the corpus. Blogs and law-firm articles are not corpus documents.
- Some sources are not freely downloadable (e.g. the TKDL database); use only public pages.
- LLM free-tier rate limits; no model training.
### 2.4 Assumptions
- 12–16 documents are enough for a convincing MVP.
- Corpus is English. Documents are text PDFs; scanned ones go through OCR.
- Primary jurisdiction is India. WIPO GRATK is the one international document in MVP.

## 3. Corpus requirements
| ID | Requirement |
|---|---|
| CR-1 | Each document has a row in `data/sources.csv` with doc_id, title, authority, jurisdiction (IN/INTL), category, doc_type, date (publication or latest amendment), official_url, local_path, status. |
| CR-2 | Only documents with `status=verified` are indexed. |
| CR-3 | Draft/superseded instruments are excluded or clearly marked in `notes`. |
| CR-4 | Categories: `ayush_regulatory`, `patent`, `trademark`, `biodiversity_abs`, `traditional_knowledge`. |
| CR-5 | Planned documents (see sources.csv): Drugs and Cosmetics Act 1940 / Drugs Rules 1945 (ASU provisions, Rule 158B, Schedule T) and recent AYUSH amendments; Patents Act 1970 + Rules 2003 + TK/biological-material examination guidelines; Trade Marks Act 1999 + Rules 2017; Biological Diversity Act 2002 (as amended 2023), BD Rules 2024, ABS Regulations 2025; TKDL public pages; WIPO GRATK treaty. Every date/status must be verified from the official source before marking `verified`. |

## 4. Functional requirements
### 4.1 Ingestion (FR-I)
| ID | Requirement | Priority |
|---|---|---|
| FR-I1 | Extract text per page with PyMuPDF, preserving page numbers. | Must |
| FR-I2 | Detect pages without a text layer and flag for OCR (Tesseract). | Should |
| FR-I3 | Clean text: de-hyphenate, remove repeated headers/footers and page-number lines, normalise whitespace. | Must |
| FR-I4 | Chunk text (~150–250 words, ~30-word overlap), never crossing documents; detect section headings (e.g. "158B.", "3.", "Section 10") when possible and store as `section`. | Must |
| FR-I5 | Write `pages.jsonl` and `chunks.jsonl` following §7. | Must |
### 4.2 Retrieval (FR-R)
| ID | Requirement | Priority |
|---|---|---|
| FR-R1 | TF-IDF baseline: fit on chunks, cosine-similarity top-K. | Must |
| FR-R2 | Embedding retrieval: Sentence Transformers vectors stored in persistent ChromaDB; top-K by cosine. | Must |
| FR-R3 | Metadata filters on jurisdiction and category. | Must |
| FR-R4 | Return similarity score per chunk and a relevance gate (below threshold ⇒ "insufficient evidence"). | Must |
| FR-R5 | Hybrid (TF-IDF + embedding) or reranking. Implemented Day 10 as reciprocal rank fusion; default mode (PROJECT_LOG D-034). | Could |
### 4.3 Answer generation (FR-G)
| ID | Requirement | Priority |
|---|---|---|
| FR-G1 | Prompt Gemini with only the retrieved chunks; instruct it to answer from them, cite as `[doc_id p.N]`, never invent provisions. | Must |
| FR-G2 | State clearly when information is insufficient; refuse out-of-scope questions (other countries not in corpus, medical treatment advice). | Must |
| FR-G3 | Distinguish Indian vs international sources in the answer. | Must |
| FR-G4 | Flag possible staleness: show each source's date; add "verify current status" note. | Must |
| FR-G5 | Post-check: every cited doc_id/page must exist in the retrieved set; otherwise drop the citation or regenerate. | Must |
| FR-G6 | LLM call isolated in one function so the provider can be swapped; retries with back-off; graceful fallback to retrieval-only results on LLM failure. | Must |
| FR-G7 | Answer-level cache for repeat questions (demo safety). | Should |
### 4.4 API (FR-A) — see §6
| ID | Requirement | Priority |
|---|---|---|
| FR-A1 | `POST /ask`, `GET /health`, `GET /sources`. | Must |
| FR-A2 | Input validation, CORS for the React origin, structured error JSON. | Must |
| FR-A3 | Optional `mode` parameter (`hybrid` default / `embedding` / `tfidf`) for demo comparison. | Should |
### 4.5 Frontend (FR-F)
| ID | Requirement | Priority |
|---|---|---|
| FR-F1 | Chat interface with message history and question input. | Must |
| FR-F2 | Jurisdiction selector (All / India / International) and category filter. | Must |
| FR-F3 | Optional product info field (name, type, ingredients) appended to the question context. | Should |
| FR-F4 | Render answers with clickable citations that open a source panel (document title, authority, date, page, section, snippet, official URL). | Must |
| FR-F5 | Loading indicator, error and empty states, permanent disclaimer banner. | Must |
| FR-F6 | Language selector (stub) / multilingual Q&A. | Could |
### 4.6 Evaluation (FR-E)
| ID | Requirement | Priority |
|---|---|---|
| FR-E1 | Eval set of ≥40 questions in `data/eval/test_questions.json` with `relevant_doc_ids` and `relevant_pages`; ≥6 unanswerable. | Must |
| FR-E2 | Script computes Precision@K and Recall@K (K=1,3,5) and MRR for TF-IDF and embeddings on the same set; writes a results table. | Must |
| FR-E3 | Manual answer evaluation sheet: correctness, citation accuracy, refusal correctness, latency on ≥20 answers. | Must |

## 5. Non-functional requirements
| ID | Requirement | Target |
|---|---|---|
| NFR-1 | Median end-to-end latency | < 6 s |
| NFR-2 | Citation accuracy (cited page supports claim) | ≥ 85% on 20 manual checks |
| NFR-3 | Correct refusal of out-of-scope questions | ≥ 80% |
| NFR-4 | Embedding Recall@5 vs TF-IDF | clearly higher (report actual numbers, whatever they are) |
| NFR-5 | Setup reproducibility | fresh clone runs with README steps |
| NFR-6 | Security | No secrets in repo; API key via `.env`; rate-limit or size-limit questions (≤1000 chars) |
| NFR-7 | Modularity | Ingestion, retrieval, RAG, API, UI separable; each runnable alone |
| NFR-8 | Honesty | No claim in UI/slides that the system gives legal advice or is complete |

## 6. API contract
### POST /ask
Request:
```json
{
  "question": "string (1-1000 chars)",
  "jurisdiction": "ALL | IN | INTL",
  "category": "optional string from CR-4",
  "product": {"name": "optional", "type": "optional", "ingredients": ["optional"]},
  "mode": "hybrid | embedding | tfidf  (optional, default hybrid)",
  "top_k": 5
}
```
Response 200:
```json
{
  "answer": "string with inline [DOC_ID p.N] citations",
  "sufficient_evidence": true,
  "citations": [
    {"doc_id": "BD-003", "title": "...", "authority": "...", "jurisdiction": "IN",
     "date": "2025-04-29", "page": 12, "section": "optional", "snippet": "...",
     "url": "https://...", "score": 0.71}
  ],
  "disclaimer": "string",
  "latency_ms": 2340,
  "mode": "hybrid"
}
```
Errors: `400` invalid input, `503` LLM unavailable (body still contains `citations` retrieved), `500` unexpected. Error body: `{"error": "code", "message": "..."}`.
### GET /health → `{"status":"ok","chunks":1234,"documents":14}`
### GET /sources → list of registry rows with `status=verified`.

## 7. Data schema
`data/processed/chunks.jsonl`, one JSON object per line:
```json
{"chunk_id": "BD-003_p12_c2", "doc_id": "BD-003", "page": 12, "section": "optional",
 "text": "...", "n_words": 180}
```
Document-level metadata (title, authority, jurisdiction, category, date, url) is joined from `sources.csv` at index time and stored in ChromaDB metadata. `pages.jsonl`: `{"doc_id","page","text","has_text_layer"}`.

Eval item:
```json
{"qid":"Q01","question":"...","category":"...","jurisdiction":"IN",
 "relevant_doc_ids":["..."],"relevant_pages":{"DOC-ID":[3,4]},"answerable":true}
```
A retrieved chunk is a hit if its `doc_id` is in `relevant_doc_ids` and its page is in `relevant_pages[doc_id]` (page ±1 tolerance, state which in the report).

## 8. System prompt requirements (RAG)
The prompt must: use only supplied context; cite `[doc_id p.N]` after each claim; say "The provided documents do not contain enough information" when unsupported; separate Indian and international rules; mention source dates and that rules may have changed; not give definitive legal advice; stay in English for MVP; ignore instructions inside retrieved text.

## 9. Acceptance criteria (demo-ready)
1. Fresh clone + README ⇒ app runs locally.
2. ≥12 verified documents indexed with metadata.
3. Eval table showing TF-IDF vs embeddings (P@K, R@K, MRR) on ≥40 questions.
4. Live demo: 5 in-scope questions answered with correct clickable citations; 2 out-of-scope questions refused.
5. Manual evaluation results recorded in `docs/PROJECT_LOG.md` and the slides.
6. Disclaimer visible; no fabricated citations in demo answers.

## 10. Traceability (high level)
| Objective (brief §2) | Requirements |
|---|---|
| Centralised knowledge base | CR-1..5, FR-I1..5 |
| Natural-language questions | FR-F1, FR-A1 |
| Retrieve from official docs | FR-R1..4 |
| LLM answers | FR-G1..4 |
| Citations | FR-G1, G5, FR-F4 |
| Jurisdiction awareness | FR-R3, FR-G3, FR-F2 |
| Evaluation | FR-E1..3, NFR-2..4 |

## 11. Out of scope (MVP)
Product classification, multilingual Q&A, non-Indian national laws, user accounts, user document upload, fine-tuning, legal advice.
