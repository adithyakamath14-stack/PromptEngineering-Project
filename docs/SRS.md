# Software Requirements Specification — IP-SAKTI Sahayak
Problem Statement: SIH26045 (`docs/PROBLEM_STATEMENT.md`) · Version 2.1 (2026-12-15, D-107)
History: v1.0 Day 1 draft; v1.1 Day 10 added `hybrid` mode (D-036); v2.0 widened scope to the full problem statement; v2.1 optional `tokens` and `cache` fields in the `/ask` response (Phase 2, both absent with the default settings).
Items marked *planned* are requirements that are not implemented yet; see `docs/PROJECT_LOG.md` for status.

## 1. Introduction
### 1.1 Purpose
Defines what IP-SAKTI Sahayak must do so the team, mentors and Claude Code share one specification.
### 1.2 Scope
A web application where users ask natural-language questions about regulatory and intellectual-property requirements for Ayurvedic products. The system retrieves passages from a curated corpus of official documents and generates an answer with page-level citations. It refuses or flags uncertainty when the corpus does not support an answer. Version 2 adds, in stages (§11): formulation classification, visibly separate India and international answers, wider IP and regulatory coverage, guidance helpers, a confidence indicator with human escalation, Hindi, and privacy and audit features.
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
- 21 calendar days (2026-11-22 to 2026-12-12), solo owner for now; citation-grounded MVP first, then statement coverage.
- Only official/authoritative documents in the corpus. Blogs and law-firm articles are not corpus documents.
- Some sources are not freely downloadable (e.g. the TKDL database); use only public pages.
- LLM free-tier rate limits; no model training.
### 2.4 Assumptions
- 12–16 documents were enough for the MVP (18 verified); stage 2 extends the corpus (CR-7).
- Corpus is English (answers may be translated, FR-M). Documents are text PDFs; scanned ones go through OCR.
- Primary jurisdiction is India. The MVP's international documents are WIPO only; stage 2 adds more, always labelled `INTL`.

## 3. Corpus requirements
| ID | Requirement |
|---|---|
| CR-1 | Each document has a row in `data/sources.csv` with doc_id, title, authority, jurisdiction (IN/INTL), category, doc_type, date (publication or latest amendment), official_url, local_path, status; optional `notes` and `notice` (a status warning, e.g. "not yet in force", that the system adds to every answer citing the document). |
| CR-2 | Only documents with `status=verified` are indexed. |
| CR-3 | Draft/superseded instruments are excluded or clearly marked in `notes`. |
| CR-4 | Categories: `ayush_regulatory`, `patent`, `trademark`, `biodiversity_abs`, `traditional_knowledge`, `drug_regulation`, `food_cosmetic`, `geographical_indication`, `copyright`, `design`, `plant_variety`, `advertising_labelling` (all after `traditional_knowledge` added Day 19), `international_ip` (Day 20). |
| CR-5 | Planned documents (see sources.csv): Drugs and Cosmetics Act 1940 / Drugs Rules 1945 (ASU provisions, Rule 158B, Schedule T) and recent AYUSH amendments; Patents Act 1970 + Rules 2003 + TK/biological-material examination guidelines; Trade Marks Act 1999 + Rules 2017; Biological Diversity Act 2002 (as amended 2023), BD Rules 2024, ABS Regulations 2025; TKDL public pages; WIPO GRATK treaty. Every date/status must be verified from the official source before marking `verified`. |
| CR-6 | **Version tracking:** every document keeps its date, official URL and file SHA-256 (`sources_report.csv`); a changed file or newer amendment is recorded in `notes`; a documented update procedure re-checks sources and rebuilds the index. |
| CR-7 | **Planned corpus extension** (plan Days 19–20). All names and years below are `to_verify` until the official text is downloaded; no row is added without an official source. India: geographical indications, copyright, designs and plant-variety laws with their rules; Drugs and Magic Remedies (Objectionable Advertisements) Act; FSSAI Ayurveda-Aahar regulations; rules governing new drugs, phytopharmaceuticals and cosmetics. International (kept as `INTL`): TRIPS, Convention on Biological Diversity, Nagoya Protocol, PCT, Madrid and Hague systems, Budapest Treaty, herbal-product rules of selected export markets. Trade secrets: confirm whether any dedicated instrument applies. Status after Day 20: Acts and rules listed above are indexed except the rules under the GI, design, copyright and plant-variety Acts; international: TRIPS (Article 39 covers undisclosed information), CBD, Nagoya, PCT, Madrid, Hague, Budapest, one EU directive and one US guidance (treaty Regulations not included). |
| CR-8 | Pharmacopoeial standards, registry records and case law: roadmap; only freely and lawfully usable official material. |
| CR-9 | A new category is added to SRS, API and UI together with its first document (done for all planned categories on Days 19–20). |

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
| FR-F6 | Language selector (Hindi/English) — see FR-M. | Must |
| FR-F7 | Site pages reached by address (`#/home`, `#/ask`, `#/classify`, `#/abs`, `#/sources`, `#/prior-art`, `#/help`): home with entry points and topics; an IP Categories menu that opens the question page with a category chosen and example questions for it; Sources (the verified documents with dates, status notes and official links, searchable); Prior art (verified official search links); Help and FAQ with the known limits of the answers. | Should |
| FR-F8 | Text size control (smaller, normal, larger) kept in the browser; search box in the header that filters the Sources page. Saved cases and an expert portal are not part of this version. | Should |
| FR-F9 | One warm herbal theme (tokens in `styles/theme.css`, text pairs at WCAG AA). Herb drawings in the side margins are decoration only: hidden from assistive technology, never over content, not shown below 900px, still under reduced motion. No health or medicinal claim, product name or government emblem in any artwork. | Should |
### 4.6 Evaluation (FR-E)
| ID | Requirement | Priority |
|---|---|---|
| FR-E1 | Eval set of ≥40 questions in `data/eval/test_questions.json` with `relevant_doc_ids` and `relevant_pages`; ≥6 unanswerable. | Must |
| FR-E2 | Script computes Precision@K and Recall@K (K=1,3,5) and MRR for TF-IDF and embeddings on the same set; writes a results table. | Must |
| FR-E3 | Manual answer evaluation sheet: correctness, citation accuracy, refusal correctness, latency on ≥20 answers. | Must |
| FR-E4 | Extend the eval set with each corpus batch; add classification test cases and Hindi questions; report answer accuracy, citation correctness, safe abstention and multilingual quality. | Must |

### 4.7 Formulation classification (FR-C) — built Day 21
Fixed rules, no language model (`src/rag/classify.py`, contract in §6). Limits: no verified nutraceutical rules are in the corpus, so such products get "cannot determine" (FR-C4); so do health-only products that fit no verified definition. The rules have not yet been reviewed by a regulatory expert.
| ID | Requirement | Priority |
|---|---|---|
| FR-C1 | Guided flow that asks the minimum clarifying questions and places a product in one of: classical/generic ASU medicine; patent-or-proprietary medicine; new or non-classical drug; phytopharmaceutical; Ayurveda-Aahar / nutraceutical; cosmetic. | Must |
| FR-C2 | For the category, state what it requires and its IP and ABS posture, each statement cited to a corpus document and page. | Must |
| FR-C3 | The decision criteria come only from verified corpus documents (never from model memory); each rule records the doc_id and page it rests on. Until a criterion is verified it is marked `to_verify` and not used. | Must |
| FR-C4 | Outcome "cannot determine" when answers are insufficient or sources are missing, with the escalation path (FR-T3). | Must |

### 4.8 Jurisdiction separation (FR-J)
| ID | Requirement | Priority |
|---|---|---|
| FR-J1 | Explicit India / International switch in the UI, applied to retrieval (plan Day 18). | Must |
| FR-J2 | When both are requested, the two answer sets are shown as visibly separate sections, each with its own citations; they are never merged into one statement. Implemented in the UI by sending one `/ask` request per jurisdiction (D-060); an API client sending `ALL` still gets one answer with headings. | Must |

### 4.9 Guidance helpers (FR-H) — built Day 22
| ID | Requirement | Priority |
|---|---|---|
| FR-H1 | Access-and-Benefit-Sharing helper: a cited checklist of approvals, intimations and forms that may apply, from the user's answers. | Should |
| FR-H2 | TKDL / prior-art pointer: when a question concerns patenting traditional knowledge, point to TKDL and official patent search resources (links verified on official sites). | Should |
| FR-H3 | Question-to-registry pointers: official free database, registry or form links, kept in a verified registry file. | Should |
| FR-H4 | The user's own paid subscriptions only with explicit, logged permission. | Roadmap |

### 4.10 Trust (FR-T) — built Day 22
No named facilitator contact is configured, so escalation is described generically with a verified official page (FR-T3).
| ID | Requirement | Priority |
|---|---|---|
| FR-T1 | Mandatory citations and abstention (FR-G1, FR-G2, FR-G5) apply to every feature that produces text. | Must |
| FR-T2 | Confidence indicator per answer (for example high / medium / low), computed from retrieval evidence and the citation check; its method is documented and evaluated. It is not a probability of legal correctness and the UI says so. | Must |
| FR-T3 | Path to escalate to a human IP facilitator (shown on low confidence, refusal and "cannot determine"); contact details must be real and verified, otherwise described generically. | Must |

### 4.11 Multilingual and voice (FR-M) — Hindi built Day 23
Translation uses Gemini because the project has no Bhashini access (FR-M2: one function, `translate()`). With Hindi chosen, the guided flows (FR-C, FR-H1) and the PDF report (FR-D) show fixed Hindi text kept in `frontend/src/lib/hindi.json`: no translation service is called, the page says the Hindi is unreviewed and the English authoritative, and quoted passages, document codes and link titles stay in English. The other interface labels are English only.
| ID | Requirement | Priority |
|---|---|---|
| FR-M1 | Ask and answer in Hindi in addition to English; citations, document titles and quoted passages stay as in the source. | Must |
| FR-M2 | Translation behind one replaceable function; use national language infrastructure (Bhashini) if access is obtained. | Should |
| FR-M3 | Show that translated answers are machine translations and that the English source text is authoritative. | Must |
| FR-M4 | Further Indian languages; voice input and output. | Roadmap |

### 4.12 Privacy, audit and security (FR-P) — FR-P1..P3 built Day 24
Method, sources and open points: `docs/PRIVACY.md`. The Act's text was checked on an official copy; the Rules made under it and the dates on which provisions come into force are to_verify.
| ID | Requirement | Priority |
|---|---|---|
| FR-P1 | Privacy notice and consent: what is collected, why, retention, and that questions are sent to a third-party LLM service. Align with the Digital Personal Data Protection regime (obligations to_verify against the official Act and Rules). | Must |
| FR-P2 | Audit log of requests (time, mode, jurisdiction, cited pages, refusal, latency) without storing personal data; question text stored only with consent. | Should |
| FR-P3 | Security: input limits, CORS allow-list, no secrets in responses or logs, rate limiting. | Must |
| FR-P4 | Review against a recognised AI-application standard (which one: to_verify). | Could |

### 4.13 Optional accounts (FR-U) — off unless AUTH_ENABLED
| ID | Requirement | Priority |
|---|---|---|
| FR-U1 | Everything works without an account. Accounts are switched on by `AUTH_ENABLED=1` (API) and `VITE_AUTH_ENABLED=1` (web page); when off, the API has no account endpoints and the page looks as before. | Must |
| FR-U2 | An account holds only an email address (lower case, unique), an argon2id password hash and its creation time, in a SQLite file of its own. Questions and the usage log are not linked to accounts. | Must |
| FR-U3 | Server-side sessions: a random token in an httpOnly, SameSite=Lax cookie (Secure over HTTPS); only a hash of the token and its expiry are stored. Account requests that change data need an `X-Requested-With` header. Sign-in and registration are rate limited. One message for a wrong email or password. | Must |
| FR-U4 | Registration needs consent to the privacy notice, which describes the account data; the account can be deleted by its owner. No email or password is written to any log. | Must |
| FR-U6 | Sign in and Create account are two tabs of one page, with a decorative vessel beside the form that reacts to the tab, a failed attempt and success. The form works fully without the animation and under reduced motion. The vessel is filled by a small physics simulation (waves, drips, settling layers, floating leaf; PROJECT_LOG D-101) that stops when at rest or hidden; under reduced motion the end state is shown at once. | Could |
| FR-U5 | Not in this version: email verification, password reset, saved questions per account. | Roadmap |

### 4.14 Product description upload (FR-D)
The user gives a PDF describing their product and gets a report on it. The PDF is read by this server only; no language model sees it, because an unpublished formulation must not reach the third-party service (PRIVACY.md section 2).
| ID | Requirement | Priority |
|---|---|---|
| FR-D1 | Accept one PDF with a text layer, at most 25 MB and 100 pages; refuse anything else with a plain reason. Scanned pages and Hindi text are not read in this version. | Should |
| FR-D2 | Keep nothing: the file and its text are not written to disk, to the usage log or to the server log, and are never sent to the LLM. | Must |
| FR-D3 | Suggest answers to the classification questions (FR-C1) from fixed word patterns, each with the quoted line and page of the user's PDF. A suggestion is only pre-selected; the user confirms every answer. Where the patterns disagree or are weak, nothing is selected. | Should |
| FR-D4 | List topics to check (claims, biological resources, patents and traditional knowledge, trade mark, export), each with the quoted line, verified cited statements where they exist (FR-C3), and a fixed question the user may send to the question page. That question holds no text from the PDF. | Should |
| FR-D5 | Say that word matching can miss or misread things, and that a topic not listed is not cleared. | Must |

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
  "top_k": 5,
  "language": "en | hi  (answer language, optional, default en)",
  "consent_version": "string, required: the `version` of GET /privacy that the user accepted",
  "store_question": "optional boolean, default false: also keep the question text in the audit log"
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
  "mode": "hybrid",
  "confidence": {"level": "high | medium | low", "reason": "...", "note": "..."},
  "escalation": {"message": "...", "links": [{"link_id": "facilitators", "title": "...", "authority": "...", "url": "https://...", "note": "..."}]},
  "pointers": ["link objects as in escalation.links"]
}
```
Trust fields (Day 22): `confidence` is null for refusals; it measures search support, not legal correctness (method in `src/rag/trust.py`). `escalation` is present on refusals, low confidence and 503, otherwise null. `pointers` are verified official search and registry links (`data/links.csv`), possibly empty.
Tokens (v2.1, Phase 2, optional): only when context pruning is on (`PRUNE_MODE=embed`) and the model was asked, the response has `tokens` `{"prompt": int, "prompt_before_pruning": int}`: `prompt` is Gemini's own `prompt_token_count` for the answer request; `prompt_before_pruning` adds back the context tokens that pruning removed (counted with the bge-small tokenizer, so it is an estimate). With pruning off the field is absent and the response is as before.

Semantic cache (v2.1, Phase 2, optional): with `SEMCACHE=true` an English question that means the same as an earlier answered one (bge similarity >= `SEMCACHE_THRESHOLD`, default 0.92) gets that stored answer without a new model request, but only if both name the same legal references and numbers and every other request field (jurisdiction, category, language, mode, top_k, product) and `PRUNE_MODE` are equal; only answers that passed the citation check are stored (never refusals or `503`s), the store is in memory and keeps no question text, and it empties when the index is rebuilt. Such a reply has `cache` `{"kind": "semantic", "similarity": float}` and no `tokens`; otherwise `cache` is absent.

Pruned passages (v2.1, Phase 2, optional): when pruning shortened a cited passage, that citation also has `sentences` `[{"text": str, "sent": bool}]`: the whole passage in sentences, `sent=false` for those left out of the request to the model (the source panel greys them out). Absent for passages sent whole and with pruning off.

Privacy (Day 24): without the current `consent_version` the reply is `403` `consent_required` and nothing is searched or sent to the LLM. The response (and the `503` body) has `audit_id`: a reference to the stored question text, null unless `store_question` was true.

Limits (Day 24), for every POST: `411` no Content-Length, `413` body over 16 KB (`/analyze`: 25 MB, 10 per minute), `429` `rate_limited` with a `Retry-After` header (per client address, per minute; default 20 for `/ask`, 60 for the other POSTs). Product ingredients are at most 100 characters each.

Errors: `400` invalid input, `503` LLM unavailable (body still contains `citations` retrieved), `500` unexpected. Error body: `{"error": "code", "message": "..."}`.

Languages (Day 23, FR-M): a question in Devanagari is first translated to English (retrieval and the answer are English), whatever `language` says. The response also has `language`, `question_en` (the English question used, null if not translated), `answer_en` (the authoritative English answer when `language` is `hi`, else null) and `translation_notice` (machine-translation warning, or why English is shown; null for `en`). With `hi`, citations, document titles, passages and status-note prefixes stay as in the source; a translation that fails the checks of `src/rag/translate.py` is replaced by the English answer. If the question itself cannot be translated the reply is `503` with no citations.

### Accounts: /api/auth/* (FR-U, only when AUTH_ENABLED=1, otherwise 404)
The web page reaches these through its own address (`/api` is proxied to the API), so the cookie is same-origin.

| Method and path | Body | Reply |
|---|---|---|
| POST /api/auth/register | `{"email", "password" (8-128), "consent_version"}` | `201` `{"email", "created_at"}` and the session cookie; `403` consent_required; `409` email_taken |
| POST /api/auth/login | `{"email", "password"}` | `200` same body and cookie; `401` "Invalid email or password" |
| POST /api/auth/logout | none | `200` `{"ok": true}`, cookie cleared |
| GET /api/auth/me | none | `200` `{"email", "created_at"}`; `401` not signed in |
| DELETE /api/auth/account | none | `200` `{"ok": true}`; `401` not signed in |

POST and DELETE need the header `X-Requested-With` (`403` without it). Register and login: 10 per minute per address by default.

### GET /sources, GET /links (site pages, plan Day 26 extra)
`GET /sources` → the verified documents: `doc_id, title, authority, jurisdiction, category, doc_type, date, official_url, notes, notice` (`notice` is the status warning shown with answers, `""` if none).

`GET /links` → verified official links from `data/links.csv`: `[{"link_id", "title", "authority", "url", "topic", "note"}]`, used by the Prior Art and Help pages. Rows that are not `verified` are never returned.

### GET /privacy, POST /privacy/erase (Day 24, FR-P)
`GET /privacy` → `{"version", "retention_days", "contact", "links": [{"title", "url"}], "text": {"en": T, "hi": T}}` with `T = {"title", "sections": [{"heading", "items": ["..."]}], "consent", "store"}`. `version` changes whenever the text changes.

`POST /privacy/erase` `{"ids": ["audit_id", ...]}` (1-100) → `{"erased": n}`: removes the stored question text of those audit entries.

### POST /analyze?consent_version=... (FR-D)
Body: the PDF itself, `Content-Type: application/pdf` (not a form upload). `consent_version` as for `/ask`.
Response 200:
```json
{
  "pages": 2,
  "suggestions": {"use": {"option": "treat | null", "evidence": [{"page": 1, "text": "line from the user's PDF"}]}},
  "topics": [{"id": "claims | biological | patent | brand | export", "title": "...", "note": "...",
              "evidence": [{"page": 1, "text": "..."}],
              "statements": ["as in /classify"], "citations": ["as in /ask"], "notices": ["..."],
              "question": "fixed question for /ask", "jurisdiction": "IN | INTL", "category": "CR-4 value or null"}],
  "disclaimer": "string"
}
```
`suggestions` has an entry only for `/classify` question ids with matching lines. Errors: `400` `invalid_pdf` (not a PDF, password protected, too many pages, no readable text), `403` consent_required, `413` over 25 MB, `415` other content type, `429`, `503` corpus unavailable. No language model.

### POST /classify (Day 21, FR-C)
Stateless: the client sends every answer given so far; the server returns the next question or the result. No language model is used.
Request: `{"answers": {"use": "treat", "route": "no"}}` (question id → option id; `{}` starts the flow).
Response 200:
```json
{
  "status": "need_more | classified | cannot_determine",
  "next_question": {"id": "basis", "text": "...", "help": "", "options": [{"id": "exact", "label": "..."}]},
  "category": {"id": "phytopharmaceutical", "label": "..."},
  "statements": [{"topic": "definition | requirements | ip | abs", "text": "...", "doc_id": "DRG-001", "page": 6}],
  "citations": ["same objects as /ask, one per cited page"],
  "notices": ["status notices of the cited documents"],
  "reason": "why it cannot be determined, with where to turn",
  "disclaimer": "string"
}
```
`next_question` is null unless `need_more`; `category` is null unless `classified`. Category ids: `classical_asu`, `patent_proprietary`, `new_drug`, `phytopharmaceutical`, `ayurveda_aahara`, `cosmetic`. Errors: `400` unknown question or option id, `503` corpus unavailable. Since Day 22 the response also has `escalation` (set for `cannot_determine`) and `pointers` (links for the category).

### POST /abs (Day 22, FR-H1)
Access-and-benefit-sharing checklist. Same request and response shape as `/classify`, with status `need_more | checklist | cannot_determine`, statement topics `duty | form | benefit`, `category` always null, and `reason` carrying a caveat on some checklists. No language model.
Each statement is tied to a verbatim quote on the cited page; a statement whose quote is not found in the index is `to_verify` and is not returned, and a category without a verified definition is not given.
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
The prompt must: use only supplied context; cite `[doc_id p.N]` after each claim; say "The provided documents do not contain enough information" when unsupported; separate Indian and international rules; mention source dates and that rules may have changed; not give definitive legal advice; answer in the requested language (English until FR-M is built); ignore instructions inside retrieved text.

## 9. Acceptance criteria (demo-ready)
1. Fresh clone + README ⇒ app runs locally.
2. ≥12 verified documents indexed with metadata.
3. Eval table showing TF-IDF vs embeddings (P@K, R@K, MRR) on ≥40 questions.
4. Live demo: 5 in-scope questions answered with correct clickable citations; 2 out-of-scope questions refused.
5. Manual evaluation results recorded in `docs/PROJECT_LOG.md` and the slides.
6. Disclaimer visible; no fabricated citations in demo answers.

Stage 2 adds (§11):
7. Classification flow gives a cited category, or an honest "cannot determine", on the test products.
8. India and international answers are visibly separate.
9. Each answer shows a confidence indicator; refusals and low confidence show the escalation path.
10. Hindi questions get cited answers marked as machine-translated.
11. Privacy notice shown; no secrets or personal data in logs.

## 10. Traceability (high level)
| Objective (brief §2) | Requirements |
|---|---|
| Centralised knowledge base | CR-1..5, FR-I1..5 |
| Natural-language questions | FR-F1, FR-A1 |
| Retrieve from official docs | FR-R1..4 |
| LLM answers | FR-G1..4 |
| Citations | FR-G1, G5, FR-F4 |
| Jurisdiction awareness | FR-R3, FR-G3, FR-F2 |
| Evaluation | FR-E1..4, NFR-2..4 |
| Formulation classification | FR-C1..4 |
| Separate India / international answers | FR-J1..2 |
| IP-type and regime coverage | CR-6..9 |
| ABS helper, TKDL and registry pointers | FR-H1..4 |
| Confidence and escalation | FR-T1..3 |
| Multilingual and voice | FR-M1..4 |
| Privacy, audit, security | FR-P1..4, NFR-6 |

## 11. Scope stages
The problem statement allows a staged build.
| Stage | Content | Status |
|---|---|---|
| 1. Citation-grounded RAG MVP | Sections 3–10 except the items below | in progress (plan Days 1–18) |
| 2. Statement coverage | Corpus extension (CR-6, CR-7, CR-9), classification (FR-C), jurisdiction separation (FR-J), helpers and trust (FR-H1–H3, FR-T), Hindi (FR-M1–M3), privacy and audit (FR-P1–P3) | plan Days 19–26 |
| 3. Roadmap (not built in this hackathon unless time remains) | Relational knowledge graph; agentic multi-source orchestration; paid-source connectors (FR-H4); voice and more languages (FR-M4); pharmacopoeial standards, registry records, case law (CR-8) | documented only |

**Out of scope:** definitive legal advice, user accounts, keeping uploaded documents or sending them to a language model (FR-D reads and discards them), model fine-tuning, non-Indian national law beyond the export-market summaries of CR-7.
