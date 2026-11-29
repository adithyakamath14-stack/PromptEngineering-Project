# IP-SAKTI Sahayak — Day 1 Scope Freeze (SIH26045)

> **Superseded on 2026-11-29:** scope now follows `docs/PROBLEM_STATEMENT.md` and `docs/SRS.md` v2.0 (stages in SRS §11). The Day 1 text below is kept for history.

## One-line pitch
A citation-first assistant that answers questions about Indian regulatory and IP requirements for Ayurvedic products, using only official documents, and says "not found in our sources" when it can't support an answer.

## MVP: IN scope (must work by Day 21)
- Corpus: **12–16 official documents** (see `data/sources.csv`) across 5 categories:
  AYUSH regulatory, patent, trademark, biodiversity/ABS, traditional knowledge (+ WIPO GRATK as the one international doc).
- Page-level chunks with metadata: doc_id, title, authority, jurisdiction, date, page, section (when detectable), URL.
- TF-IDF baseline + embedding retrieval (Sentence Transformers + ChromaDB), both evaluated on the same question set.
- RAG answers with inline citations `[doc_id p.N]`, refusal when evidence is weak, legal disclaimer.
- FastAPI: `POST /ask`, `GET /health`, `GET /sources`.
- React: chat box, jurisdiction filter (India / International / All), category filter, answer + clickable citations, loading/error states.

## MVP: OUT of scope (only if Days 19+ are free)
- Product classification, multilingual Q&A, non-Indian national laws (US FDA, EU), user accounts, document upload by users, fine-tuning.

## Success criteria (what we show the judges)
| Metric | Target |
|---|---|
| Recall@5, embeddings vs TF-IDF | embeddings clearly higher on the 40-question set |
| Citation accuracy (cited page actually supports claim) | ≥ 85% on manual check of 20 answers |
| Out-of-scope questions correctly refused | ≥ 80% |
| Median response time | < 6 s |

## Team roles (solo for now; reassign if teammates join)
| Role | Owner | Week 1 focus |
|---|---|---|
| Data lead | Solo owner | collect + verify documents, fill sources.csv |
| Data 2 | Solo owner | extraction, OCR, chunking |
| ML lead | Solo owner | TF-IDF baseline + evaluation script |
| ML 2 | Solo owner | write 40 eval questions + annotate relevant pages |
| Backend | Solo owner | FastAPI skeleton, config |
| Frontend | Solo owner | React skeleton + chat UI mock |

## Decisions log
- LLM: Gemini (free tier, swap-able behind one function). Fallback: any OpenAI-compatible API.
- Embeddings: `all-MiniLM-L6-v2` first (fast, CPU); try `BAAI/bge-small-en-v1.5` only if Recall@5 is weak.
- No LangChain for MVP: custom ~150-line pipeline is easier to debug and explain.
