# PROJECT LOG — IP-SAKTI Sahayak

Append a new entry at the TOP of "Daily log" at the end of every working session (copy the template). Be honest: record failures and numbers, not only successes. Claude Code should update this file before ending a session.

## Status dashboard (update daily)
| Item | Status |
|---|---|
| Current day | Plan Day 25 of 26 done (final testing; **feature freeze**) · calendar day 9 of 21 (2026-11-30) |
| RAG | `python -m src.rag.pipeline "…"` → answer with [DOC p.N] citations; Gemini `gemini-3.5-flash-lite` (fallback `gemini-3.1-flash-lite`); `/ask` median 2.4 s over 20 live requests (2026-11-30) |
| Vector DB | ChromaDB 1.5.9 at `data/chroma/` (gitignored): collection `ip_sakti_chunks`, 4,439 records, cosine, **bge-small-en-v1.5** vectors |
| Retrieval entry point | `src/retrieval/search.py` — `search(query, mode=hybrid, k, jurisdiction, category)` → results + `sufficient_evidence` (gate **0.63**, D-066) |
| Pages extracted | 2,475 pages (2,430 with text, 45 empty, 176 mostly Hindi) → `data/processed/pages.jsonl` |
| Last gate passed | **G7 (Day 25, 2026-11-30)**: results final, no known crashers; known answer faults are recorded below (R-024, R-025, R-026) |
| Documents verified | **35 verified** (26 India, 9 International) / 38 registered (3 rejected), 0 need OCR |
| Chunks | 4,440 chunks (97% with a section label; a label names every provision starting in the chunk, D-089) → `data/processed/chunks.jsonl`, all indexed |
| Eval questions | 81 (10 unanswerable); doc_ids + relevant_pages annotated for all 71 answerable |
| TF-IDF R@5 | 0.501 exact page (0.732 Hit@5 page±1) · Hit@5 0.690 · MRR 0.496 — 71 answerable questions, no filters (Day 25) |
| Embedding R@5 | bge-small 0.561 · **hybrid TF-IDF+bge (default): R@5 0.654 · Hit@5 0.859 · Hit@3 0.732 · MRR 0.652** → `data/eval/results_compare.json` |
| Retrieval | TF-IDF baseline evaluated (`python -m src.retrieval.evaluate`) → `data/eval/results_tfidf.json` |
| Backend | FastAPI per SRS §6: `POST /ask` (consent, language, confidence, escalation, pointers), `/classify`, `/abs`, `/privacy/erase`, `GET /health`, `/sources`, `/privacy`; audit log, rate and size limits; 198 Python tests |
| Frontend | Privacy notice and consent, then three views (ask, classify, benefit-sharing checklist); English or Hindi answers; checked in a headless browser against the real API |

## Stack and configuration (what we are using)
| Component | Choice | Notes |
|---|---|---|
| Language | Python 3.10+ | tested here on 3.13 |
| PDF extraction | PyMuPDF (`import pymupdf`) | `import fitz` is deprecated |
| OCR | Tesseract + pytesseract | only for scanned PDFs |
| Baseline | scikit-learn TF-IDF | cosine similarity |
| Embeddings | sentence-transformers **`BAAI/bge-small-en-v1.5`** (Day 10, D-034) | MiniLM measured weaker; kept in `data/processed/minilm/` for the comparison |
| Vector DB | ChromaDB persistent | `data/chroma/` |
| LLM | Gemini via `google-genai` (`GEMINI_MODEL=gemini-3.5-flash-lite`, fallback `gemini-3.1-flash-lite`) | one swap-able function `src/rag/generate.py`; free tier 15 requests/min per model; D-037, D-047 |
| Backend | FastAPI + Uvicorn + Pydantic | |
| Frontend | React + Vite | |
| VCS | Git + GitHub | branches per feature |
| RAG framework | custom Python (no LangChain) | easier to debug/explain |

## Decisions
| # | Date/Day | Decision | Reason |
|---|---|---|---|
| D-001 | Day 1 | Custom RAG, no LangChain | Fewer moving parts, 3-week limit |
| D-002 | Day 1 | MiniLM embeddings first | Fast on CPU, adequate for English legal text |
| D-003 | Day 1 | 12–16 official docs, page-level citations | Quality over quantity |
| D-004 | Day 1 | Refuse when relevance below threshold | Avoid hallucinated legal claims |
| D-005 | Day 1 | WIPO GRATK labelled international and "not yet in force until 15 ratifications" (verify current status) | Avoid presenting a treaty as binding Indian law |
| D-006 | Day 2 | AYUSH-003 (Schedule T) rejected as a separate document | Schedule T is already inside AYUSH-002; a second copy would create duplicate chunks |
| D-007 | Day 2 | AYUSH-005 (e-Aushadhi manual) rejected for MVP | Undated portal how-to, ~1,300 words, mostly screenshots, not law; e-Aushadhi filing is already stated in AYUSH-002 |
| D-008 | Day 2 | IP-002 (Patents Rules 2003, to 2021) indexed as `verified`, marked "superseded in part" | Only official PDF base text; amendments IP-006/007/008 are in the corpus. Answers citing IP-002 must check them (e.g. rule 131/Form 27, rule 24B) |
| D-009 | Day 2 | TK-001 (TKDL pages) rejected | tkdl.res.in refused connections; no official public PDF; TKDL is described in IP-003 and IP-009 |
| D-010 | Day 2 | LLM model `gemini-3.5-flash` (was `gemini-2.5-flash`) | 2.5-flash returns 404 "no longer available to new users"; 3.8-flash returned 503 (overloaded); 3.5-flash answered in 1.5 s, 3.5-flash-lite in 1.1 s (fallback) |
| D-011 | Day 2 | Python lint with `ruff` (dev-only, `requirements-dev.txt`); frontend lint with oxlint from the Vite template | Basic hygiene without adding runtime dependencies |
| D-012 | Day 3 | `page` = 1-based PDF page index (what a PDF viewer shows), not the printed page number | Citations must open the right page. Checked: AYUSH-002 index 178 = footer "Page 178 of 963" = Rule 158B; BD-004 index 3 = start of G.S.R. 295(E) |
| D-013 | Day 3 | Hindi text removed line by line in Day 4 `clean.py`, not by dropping whole pages; `pages.jsonl` keeps every page unchanged (no schema change) | 7 pages mix Hindi and English (AYUSH-004 p.13, IP-005 p.1, IP-006 p.1, BD-002 p.1 & p.50, BD-003 p.16, BD-004 p.3). BD-004 p.3 is 63% Hindi but holds the English rule title |
| D-014 | Day 3 | No OCR; 42 pages with no text layer are kept in pages.jsonl with `has_text_layer=false` and skipped later | 41 are IP-002 pages (40 form images between pp.152–196, plus p.26 which holds only "<<previous next>>"), 1 is IP-003 p.1 cover; Tesseract not installed; plan cut-line allows skipping OCR |
| D-015 | Day 4 | Chunks never cross a page (target 200 words, max 250, 30-word overlap; cut preferably at a section heading, else a sentence end; short leftovers merged, never dropped) | One chunk = one citable page; satisfies "no chunk crosses documents" by construction |
| D-016 | Day 4 | Boilerplate removed with an explicit pattern list from a per-document survey (India Code watermark, CDSCO footer, gazette headers/mastheads, IP India nav, page numbers), not by generic "repeated line" detection | Generic detection would delete real headings ("Rule 21" heads every IP-002 page, "ARTICLE 3" in WIPO-001) |
| D-017 | Day 4 | `section` = heading in force at chunk start, "" when none (not null — ChromaDB metadata cannot store null). Labels: Section/Rule/Regulation/Article/Para N by doc_type, bare number for notifications, "Schedule T", "Contents", "Amendment footnotes". Inside a schedule the schedule label is kept; rule/section numbers must move forward ≤30 (two consistent numbers resync) | Removed false labels such as "Rule 996" (a footnote) and "Rule 2" inside schedules of AYUSH-002 |
| D-018 | Day 4 | Text with < 8 real words (3+ letters, not Roman numerals) is skipped | Drops 91 pages of Hindi-page leftovers ("(2) (3) (4)", dotted form lines, fee tables) while keeping short real pages such as IP-002 p.20 (Rule 16) |
| D-019 | Day 4 | Ruff line length 110 → 120 | Long regex patterns read better on one line |
| D-020 | Day 5 | TF-IDF: custom tokenizer keeps legal references ("3(p)", "158b", "25d") and adds prefixes of nested ones ("10(4)(d)(ii)(d)" → "10", "10(4)", …); keeps the letter in "Schedule T"/"Form A"; 1–2 grams, English stop words, sublinear tf, max_df 0.9 | The default tokenizer drops "3(p)" and "Schedule T" entirely; users ask by section numbers |
| D-021 | Day 5 | Filters (jurisdiction, category) applied before ranking; results with score 0 are not returned; metadata joined from sources.csv at load time (`src/retrieval/corpus.py`), chunks of non-verified docs are ignored | SRS FR-R3, CR-2; one loader shared with Day 9 and the API |
| D-022 | Day 5 | `/health` returns 503 + `{"error","message"}` when the corpus is missing (the API still starts) | Makes a missing `chunks.jsonl` obvious in the demo instead of crashing |
| D-023 | Day 6 | Primary metrics use the **exact page**; page ±1 reported alongside. Metrics: P@K, R@K (per relevant page), Hit@K, MRR@10 over the 33 answerable questions; unanswerable questions only give top-1 scores | Citations must open the right page; ±1 shows near misses (SRS §7 asks to state the rule) |
| D-024 | Day 6 | Annotation rule: relevant pages = every page of the answering provision (whole rule/section when the question is about the provision, only the clause's page when it is about one clause). Applied to all 33 questions → 5 fixes (Q03 +180,181; Q06 +15; Q17 +192; Q28 +15; Q29 +10) | Q17's gap was noticed from a TF-IDF result, so the rule was applied to every question rather than patching only TF-IDF misses |
| D-025 | Day 6 | TF-IDF tokenizer maps "trade mark(s)" → "trademark(s)" (queries and chunks; chunk text itself unchanged) | Trade Marks Act uses "trade mark" 707× and "trademark" 0×; users/Rules use "trademark". Hit@5 0.697 → 0.727, R@5 0.404 → 0.434 |
| D-026 | Day 7 | AYUSH-004 title → "Drugs (Fifth Amendment) Rules, 2024 – G.S.R. 669(E) dated 28 October 2024" | Short title printed in the notification (p.13); the title appears in every citation |
| D-027 | Day 7 | Registry dates may be year-only (IP-003 2012, IP-009 2025, WIPO-002 2023) when the document prints no full date; never fill in a day/month from secondary sources | CLAUDE.md rule 1; UI shows the date as given |
| D-028 | Day 7 | `scripts/rebuild.py` = single command for check_sources → extract → chunk → evaluate | Reproducibility (NFR-5) and the demo-day checklist ("built from latest chunks") |
| D-029 | Day 8 | Embeddings: MiniLM with plain truncation (256 tokens) as default; window pooling kept as `--pooling windows` | 45% of chunks exceed 256 tokens (16% of all tokens unseen), but window pooling gave the same Hit@5 (0.636) and MRR +0.004 at +20% encode time → truncation is not the bottleneck |
| D-030 | Day 8 | `EmbeddingRetriever` (numpy cosine over `embeddings.npy`) kept alongside ChromaDB; refuses to run if chunk ids differ from `embeddings_meta.json` | Lets `evaluate.py --mode embedding` work before Day 9, and is a fallback if ChromaDB fails on demo day |
| D-031 | Day 9 | ChromaDB stores our precomputed vectors (no Chroma embedding function); id = chunk_id; metadata = doc_id, page, section, title, authority, jurisdiction, category, doc_type, date, url; collection metadata records model, pooling and sha256 of chunks.jsonl, and the retriever refuses a stale DB | One embedding code path (embed.py) for numpy, Chroma and queries; stale index can't silently give wrong pages |
| D-032 | Day 9 | ChromaDB telemetry off (`anonymized_telemetry=False`) | Project data stays local; no outbound calls from the vector store |
| D-033 | Day 9 | Rebuild = drop and recreate the collection | Idempotent: a second build still gives 3,061 records, never duplicates |
| D-034 | Day 10 | Default retrieval = **hybrid**: reciprocal rank fusion (k=60, 50 results from each side, untuned) of TF-IDF + **bge-small-en-v1.5** (query instruction prefix, 512 tokens). EMBEDDING_MODEL in `.env` changed | hybrid+bge best on 6 of 7 metrics (Hit@1 0.515, Hit@3 0.758, R@5 0.525, P@5 0.333, MRR 0.631); hybrid+MiniLM has 1 more Hit@5 (0.818 vs 0.788) but fewer relevant chunks in the top 5, which is what the LLM sees. bge alone beats TF-IDF on R@5/MRR (NFR-4), MiniLM does not. Caveat: 33 questions → differences of 1–3 questions are within noise |
| D-035 | Day 10 | Relevance gate on the best embedding similarity: **0.65** (hybrid/embedding), 0.05 (tfidf). Gate only blocks clearly off-topic queries; in-domain unanswerable questions are left to the LLM prompt (FR-G2) | bge: 8 off-topic probe queries score ≤ 0.616, weakest answerable question 0.697 → 0.65 keeps 33/33 answerable, refuses 8/8 off-topic, 0/7 in-domain unanswerable (their scores 0.68–0.75 overlap answerable ones; any cut that refuses them drops many good questions). TF-IDF cannot separate (cricket 0.120 > answerable min 0.078) |
| D-037 | Day 11 | LLM: `gemini-3.5-flash-lite` primary, `gemini-3.5-flash` fallback; timeout 20 s, 2 attempts per model (429/5xx/timeouts), then retrieval-only answer | Same prompt: flash-lite 1.3 s, flash 89 s (1,490 hidden thinking tokens, which also truncated a 1,024-token answer) and 115 s with thinking off; NFR-1 needs < 6 s. Trade-off: flash answers were more nuanced (e.g. separated s.3(2) prior approval vs s.7 registration on the first try) |
| D-038 | Day 11 | Prompt (SRS §8 + extras): one page per citation bracket; Indian first / separate "International" heading only when used; follow amending notifications over older consolidated text (R-005); "Sources and dates" + staleness line only when answering; no model-written disclaimer (UI shows it); passage header carries doc_id, page, section, title, authority, jurisdiction, date; context wrapped in <context> and declared non-instructional | Fixes seen in the first test run (empty Indian section in a WIPO answer, `[AYUSH-002 p.168, 170]`, duplicate disclaimers) |
| D-053 | Day 16 | Scope widened to the full official problem statement (`docs/PROBLEM_STATEMENT.md`): SRS v2.0, stage-2 plan days 19–26 with gates G5–G7, roadmap for graph/agents/paid connectors/voice/case law. Replaces the earlier "out of scope" decision on classification and multilingual (SRS v1.x §11, scope.md) | Owner pasted the statement and asked for a gap check, then approved the update (2026-11-29) |
| D-059 | Day 17 | `.gitignore`: `/lib/`, `/lib64/` anchored to the root; after adding folders, check `git status --ignored` | Unanchored template rule silently dropped frontend source |
| D-060 | Day 18 | "Both" = two `/ask` requests (IN, INTL), shown as separate labelled sections (India first), each retrying and citing on its own; no API change | FR-J2: answers can never be merged. Cost: 2 LLM calls per question (free tier 15/min per model) |
| D-061 | Day 18 | `sources.csv` column `notice`; the pipeline puts "Status note: …" on top of every answer citing that document (set for WIPO-001: not yet in force when checked 2026-11-23; Art. 17 needs 15 parties) | A live International answer described the treaty's duties without saying it is not in force, because Art. 17 was not retrieved (D-005 depended on retrieval and the model). Re-check the status before the demo |
| D-062 | Day 18 | Product guidance is attached to the product line in the user message, not to the system prompt | A new general system rule about products made Q11 be refused 5/5 (old prompt answered 5/5); caught by the live check |
| D-063 | Day 19 | Six owner-supplied documents indexed after checking each: IP-010/011/012 (indiacode.gov.in download record), IP-013 (WIPO Lex), ADV-001 (SHA-256 equal to the thc.nic.in copy; its download record said claude.ai), FOOD-001 (fssai.gov.in). DRG-001 and COS-001 downloaded from cdsco.gov.in. Known gaps are shown to users through `notice` | Official sources only; an old or lagging copy must say so in the answer |
| D-064 | Day 19 | IP-003 category `patent` → `traditional_knowledge`; new categories `drug_regulation`, `food_cosmetic`, `geographical_indication`, `copyright`, `design`, `plant_variety`, `advertising_labelling` (SRS, API, UI) | Fixes R-008 for India + traditional knowledge |
| D-065 | Day 19 | Not indexed: AYUSH-002 Part XA / Schedule Y (154 chunks; superseded by rule 122DAA, see DRG-001 p.81) and every "Statement of Objects and Reasons" appendix. DRG-001 uses a plain-heading rule; FOOD-001 uses mixed-case schedule headings | CR-3: superseded or non-operative text must not be cited as law |
| D-066 | Day 19 | Relevance gate 0.65 → **0.63** | Weakest answerable question 0.648 (0.638 with India filter); 12 off-topic probes ≤ 0.619 |
| D-067 | Day 19 | Passage header keeps `section=` unchanged, although removing it was tested | A/B on 67 questions: without the label 48/58 answered (with: 45/58), unanswerable refused 9/9 both, but Q16 then applied a Chapter IV penalty (s.27 text on AYUSH-001 p.24) to ASU drugs. A wrong answer is worse than a refusal |
| D-068 | Day 20 | Nine international/foreign documents indexed as `INTL`: TRIPS, CBD, Nagoya, PCT, Madrid Protocol, Hague Geneva Act, Budapest, EU Directive 2004/24/EC, US FDA botanical drug guidance. India's status for each treaty taken from the official WTO / CBD / WIPO list and shown as a `notice` | Statement coverage (CR-7); users must see whether India is a party |
| D-069 | Day 20 | Prompt rule 3: another country's rules may be answered only from that jurisdiction's official document in the context (was: always refuse EU/US) | The corpus now holds EU and US documents; Q36 became answerable |
| D-070 | Day 20 | Embedding build reuses the vectors of unchanged chunk texts (`--full` re-encodes all) | A corpus addition took 57 s to encode instead of ~12 min |
| D-071 | Day 20 | Chunker: "Article N" headings for treaties and directives, annex labels, two-page-per-sheet extraction for the Nagoya booklet, contents/cover pages skipped | Correct section labels on international documents; earlier chunks unchanged (checked: 0 differences) |
| D-072 | Day 21 | Classification uses fixed rules, not the LLM. Each statement = our sentence + doc_id + page + verbatim quote; a quote not found in the index makes the statement `to_verify` and it is not shown; a category without a verified definition is not given | FR-C3: criteria only from verified documents; testable and repeatable |
| D-073 | Day 21 | Outcomes are "cannot determine" for: unknown use, route or basis; non-Aahara food (no nutraceutical rules); injectable book formulation; health-only product that is a plant fraction, has an unlisted ingredient or is injected | The definitions found are about disease or about specific food/cosmetic kinds (FR-C4) |
| D-074 | Day 21 | `POST /classify` is stateless (all answers sent each time); the source panel passage starts at the supporting quote | Simple back/restart; the user sees the sentence that supports the statement |
| D-075 | Day 22 | Official links in `data/links.csv`, each opened once on 2026-11-29; only rows that answered 200 with the expected page are `verified` and shown. tkdl.res.in timed out → `to_verify`; the CSIR TKDL unit page is used instead | FR-H2/H3: no unchecked links |
| D-076 | Day 22 | Confidence = agreement of the two search methods on the cited pages (high: all in both top 5; medium: some, or regenerated; low: none, or a citation removed). The similarity score is not used | On Day 20 answers the score did not separate right from wrong citations. In the Day 22 run only "high" stands out; "medium" scores below "low" on the stricter measure. Day 22 run, any cited page annotated: high 21/21 · medium 23/23 · low 16/17; all cited pages annotated: high 16/21 · medium 4/23 · low 8/17 |
| D-077 | Day 22 | Escalation is generic (facilitator / agent / authority) with the official IP India SIPP page; no named person | No verified contact was given (FR-T3) |
| D-078 | Day 22 | ABS checklist uses the rules engine of the classifier (`src/rag/rules.py`), 24 rules, `POST /abs` | FR-H1 with a citation on every item |
| D-079 | Day 22 | BD-002 rule 19 and page 80 (old Forms 11/12) removed from the index; Q31 now expects BD-004 only | Substituted by BD-004 from 1 November 2025 (CR-3) |
| D-080 | Day 23 | Hindi = translate the question to English, run the unchanged English pipeline, translate the checked answer back. One function `translate()`; provider Gemini (no Bhashini access; `TRANSLATOR` in .env) | Documents and embedding model are English; FR-M2 replaceable function |
| D-081 | Day 23 | A Hindi answer is shown only if every citation marker and every number survived and the text is Devanagari; one retry, else the English answer with a notice (not cached). Refusals and trust messages are fixed Hindi sentences | A translation must not change a citation, section, fee or period |
| D-082 | Day 23 | Guided flows and interface labels stay English | Time; the 65 flow rules would need a reviewed translation |
| D-083 | Day 23 | Chapter IV of the Drugs and Cosmetics Act: passages (AYUSH-001 pp.17–30) carry a scope note, and for questions only about Ayurvedic, Siddha or Unani drugs pp.17–19 and 24–30 are not given to the model (sections 22–25 apply through section 33H) | The fallback model applied the Chapter IV grievous-hurt penalty to Ayurvedic drugs in 12 of 12 runs; note alone: 6 of 12; note and exclusion: 0 of 12 (7 answered correctly, 4 refused, 1 timeout) |
| D-084 | Day 24 | `/ask` needs `consent_version`, checked by the server (403 before any search or LLM call). The notice (English, Hindi) is served by `GET /privacy`; its version is a digest of the text, so any change asks again. Two unticked boxes: sending to Gemini and 18+ (required), storing question text (optional) | FR-P1; consent that only the web page enforces would not cover other callers |
| D-085 | Day 24 | Audit log = JSON Lines, no address, product details or question; question text only with the optional consent, masked, erasable through a random id kept in the browser; 30 days. No database | FR-P2; erasure without accounts |
| D-086 | Day 24 | In-memory rate limit per address (20 `/ask`, 60 other POSTs per minute), 16 KB body limit, field length limits, uvicorn access log off, unexpected errors logged without their message | FR-P3; the access log would record addresses; single-process demo |
| D-087 | Day 24 | Stay on the free Gemini tier for now and say plainly what Google does with the input; adults only; notice says not offered in the EEA, Switzerland or UK | No paid key; Google's terms (docs/PRIVACY.md §2). The owner can revisit |
| D-088 | Day 24 | DPDP Act sections checked on the Gazette copy published by TRAI; Rules and commencement dates stay to_verify; the Act is not added to the answer corpus | MeitY, PIB and India Code refused automated access; e-Gazette certificate error not bypassed |
| D-089 | Day 25 | A chunk's `section` names the heading in force at its start and those starting inside it ("Section 21; Section 22", at most 4); headings split one word per line and numbers like 33-I are detected | R-015: wrong or missing labels. Retrieval ranking uses text only, so hybrid figures are unchanged |
| D-090 | Day 25 | Companion passage: for questions about cultivation, when BD-001 p.9 is retrieved the passage of p.10 with the certificate-of-origin condition is given to the model too | Q08 and P07 stated the exemption without its condition; both state and cite it after the change |
| D-091 | Day 25 | Status note on IP-003: the 2012 guideline predates the Biological Diversity (Amendment) Act, 2023 (BD-001 p.9) | Q05 repeated the older approval statement |
| D-092 | Day 25 | Feature freeze. The page-completion change that would address R-024 is not made | It changes every prompt and needs a full re-evaluation that today's quota could not cover |
| D-093 | Day 26 extra | Site pages without accounts: home, Sources, Prior art, Help and FAQ, an IP Categories menu, text-size control, header search; pages are addressed by the URL hash (no router library) | Owner's reference design; accounts, My Cases, Case Builder, Expert Portal and the notification bell were not chosen (new personal data and workflow the day before deployment) |
| D-094 | Day 26 extra | Example questions for each topic are only questions that were answered with citations in the Day 25 evaluation; Q22 (patent examination deadline) is excluded; status note on IP-002 for the 31-month rule 24B | Q22's answer gave 48 months from the 2021 consolidated rules; IP-007 p.22 substitutes 31 months |
| D-095 | Day 26 extra | Optional accounts behind `AUTH_ENABLED` / `VITE_AUTH_ENABLED`, both off: stdlib `sqlite3` in its own file, argon2id (`argon2-cffi`), server-side sessions, custom header against CSRF, `/api` proxied by vite | Owner asked for login; this replaces the earlier "no accounts" choice (D-093). The app and the usage log stay anonymous |
| D-096 | Day 26 extra | "My questions" (account-linked stored questions) not built | It needs user ids in the anonymous usage log, `/ask` to carry the session (it goes to the API directly), and a new notice: not a small change |
| D-097 | Day 26 extra | Category carousel: card data and illustrations prepared (`lib/categoryCards.js`, `public/illustrations/`); the component is not ported because `docs/dish-orbit-carousel-source.txt` is not in the repository | No stand-in was written for the owner's component |
| D-098 | Day 26 extra | Warm herbal theme over the existing class names; no new npm package, no Tailwind or shadcn. Herbs only in the side margins (hidden below 900px) | Owner's design; text must never sit on artwork |
| D-099 | Day 26 extra | `<JarStage vessel status onSealed>` built around still, CSS-moved vessel drawings; the pour engine and its unit tests are not done because `docs/coffee-pour-menu-source.txt` is not in the repository | No invented engine passed off as the owner's component; the props are the contract for the port. Check that component's licence before porting |
| D-100 | Day 26 extra | On screens under 640px the sign-in page opens scrolled to its title, form first and jar below | The site header is about 800px tall on a phone, so a shorter stage alone could not keep the form in view |
| D-101 | Day 26 extra | The pour simulation is written new from the owner's description, with no code of the "Coffee Pour Menu" component (its source is not in the repository); replaces the still drawings of D-099 | Owner wanted the animated jar. It is not a port: nothing of that component to credit or license, but it will not behave exactly like it |
| D-102 | Day 26 extra | PDF product descriptions are analysed by fixed word patterns on this server; no language model reads the file and nothing is kept; the SRS "no user document upload" line is replaced by FR-D | The free Gemini tier asks for no confidential material and a description may hold an unpublished formulation |
| D-103 | Day 26 extra | The report suggests classification answers (user confirms each) and offers fixed questions for /ask; it does not classify by itself or write prose about the file | FR-C4 honesty; nothing from the file can reach the model |
| D-105 | Phase 2 (2026-12-15) | Local chat model plan (Qwen3 via Ollama) dropped before testing: judged too heavy for our laptops. Replaced by context pruning (Provence) + semantic cache to reduce Gemini tokens. | Brief: `docs/PHASE2_PRUNING_LOG.md`; its decisions are D-P2-01 to D-P2-05 and those logged in its §11 |
| D-107 | Phase 2 (2026-12-15) | Reduced scope for the deadline: embed pruning (`PRUNE_MODE`, threshold 0.7) and semantic cache (`SEMCACHE`, 0.92), both off by default; SRS v2.1 adds optional `tokens` and `cache` to `/ask`. Widen, full evaluation and greyed-out sentences cut. | 0.3–0.5 cut almost nothing; 0.75 lost an answer; 0.92 had 0 false hits on 3,240 question pairs |
| D-106 | Phase 2 (2026-12-15) | Provence dropped: licence restrictive. Embed-mode pruning chosen (bge-small-en-v1.5, already used for retrieval, MIT, from Hugging Face): no new download, no licence risk. | Licence file of the pinned revision: CC BY-NC-ND 4.0 with added conditions (owner's decision, option 2) |
| D-104 | Day 26 extra | Guided flows and the PDF report get fixed Hindi text shipped with the page (`hindi.json`), not runtime translation; replaces "guided flows are English only" | The owner reported Hindi missing; the text is fixed, so no quota, no data sent and the same wording every time |
| D-056 | Day 17 | The app uses its own ports: API **8001**, web **5180** (`strictPort`); API URL from `VITE_API_URL`; CORS default `FRONTEND_ORIGINS` = localhost/127.0.0.1:5180. Resolves R-012, R-013 | 8000 and 5173 are held by other processes on the dev machine |
| D-057 | Day 17 | Unexpected-error handling moved into a middleware inside CORS | An app-level `Exception` handler runs outside CORS: the browser showed a 500 as a network failure (test added first, failed, then fixed) |
| D-058 | Day 17 | Browser client: 100 s timeout on `/ask`; a 200 without the expected fields is treated as an error; `/health` polled until ready | Backend worst case is about 80 s of LLM retries; another program could answer on the address |
| D-054 | Day 16 | Sample mode answers only the saved questions; any other question shows "Sample mode…" instead of an invented reply | Nothing on screen may look like a real answer when it is not |
| D-055 | Day 16 | One question at a time (Ask disabled while loading; typed draft is kept); a 400 puts the text back in the box with the message; 503 with passages is shown as a reply with Retry; other failures show Retry | `docs/ui_wireframe.md` states; SRS §6 |
| D-050 | Day 15 | Mock data = real `/ask` responses captured on 2026-11-29 (`frontend/src/mock/conversation.json`): answer, International answer, refusal, 503 fallback | CLAUDE.md rule 1: no invented legal text; exact API shapes |
| D-051 | Day 15 | UI has no extra libraries: plain CSS; own small answer parser (`src/lib/answer.js`: bullets, bold, "International" heading, citation chips, sources block) rendering React elements, no raw HTML | CLAUDE.md stack; model output can't inject markup |
| D-052 | Day 15 | The same citation repeated back to back is written once (`normalise_citations`) | UI showed `[WIPO-001 p.4] [WIPO-001 p.4]` |
| D-047 | Day 14 | LLM fallback = `gemini-3.1-flash-lite` (replaces flash from D-037); HTTP 429 is not retried on the same model, the fallback is tried at once | Live run: 429 on primary, then flash timed out twice at 20 s (it needs ~90 s) → 503 after 43 s; 3.1-flash-lite answers the same prompt in 3.2–3.5 s and has its own quota. After the change 20/20 succeeded |
| D-048 | Day 14 | A refusal that goes on to cite pages is cut back to the fixed refusal sentence (suggestion sentences without citations are kept) | The fallback model appended cited explanations to refusals (Q40, 3/3 tries): citations in the text skipped the FR-G5 post-check while `citations` was empty |
| D-049 | Day 14 | Every failed LLM attempt is logged (model, status, quota id and limit for 429) | A 429 rescued by the fallback was otherwise invisible |
| D-043 | Day 13 | API validation: unknown fields rejected, `top_k` 1–10, blank question rejected; FastAPI's 422 mapped to **400** `{"error":"invalid_input","message"}`; 404 and other HTTP errors use the same shape; `jurisdiction=ALL` = no filter; response contains exactly the SRS §6 fields (debug fields `gate_score`, `citation_check` stay internal) | SRS §6 error contract; strict input = fewer surprises in the demo |
| D-044 | Day 13 | Answer cache: in-memory LRU (256), key = all request fields with the question lower-cased and whitespace-collapsed; only 200 responses are cached (503 never) | FR-G7 demo safety; repeat question 2.9 s → 1 ms |
| D-045 | Day 13 | Start-up warm-up: one search at start-up loads TF-IDF + bge + ChromaDB (13–14 s); `WARMUP=0` for tests; API still starts if the corpus is missing (`/health` and `/ask` return 503 `corpus_unavailable`) | Cold start was ~40 s on the first question (Day 11) |
| D-046 | Day 13 | CORS allows only `FRONTEND_ORIGINS` (default Vite dev server http://localhost:5173 and 127.0.0.1:5173), methods GET/POST | NFR-6; checked: Vite origin allowed, other origin not |
| D-040 | Day 12 | Citation post-check (FR-G5): normalise to one-page `[DOC p.N]` brackets; any cited page not retrieved → regenerate once with the allowed list; still invalid → removed; answer with no valid citation (incl. uncited answers) → refusal text; refusals drop the "Sources and dates" block; citation objects only for cited pages (best-ranked chunk's snippet) | Citation-first design: an unsupported answer is worse than a refusal |
| D-041 | Day 12 | Prompt rule 9: a provision applies only to what it names; verified example s.33A (Chapter IV of the Drugs and Cosmetics Act does not apply to ASU drugs) | Q16 first answer applied s.27 penalties (10 years–life) to Ayurvedic drugs; after the rule, two re-runs cite only s.33-I |
| D-042 | Day 12 | pytest added (dev-only); `tests/test_citations.py` (6) + `tests/test_pipeline.py` (12, fake retriever + scripted fake LLM, no network) | Branches like regeneration/stripping can't be reached reliably with the real LLM |
| D-039 | Day 11 | Relevance gate fails → fixed refusal text, no LLM call; LLM failure → `error: llm_unavailable` + retrieved passages (one per page) as citations, for the API's 503 | FR-G6, SRS §6 |
| D-036 | Day 10 | SRS v1.1: API `mode` = `hybrid` (default) \| `embedding` \| `tfidf` (FR-A3, §6); FR-R5 implemented | CLAUDE.md rule 6: change the SRS before the interface |

## Regulatory facts to re-verify from OFFICIAL sources before use (found via secondary sources on Day 1)
| Item | What secondary sources say | Verify at | Result (checked 2026-11-27 against corpus PDFs) |
|---|---|---|---|
| Biological Diversity (Amendment) Act, 2023 | in force 1 Apr 2024 | egazette.gov.in / nbaindia.org | ☑ BD-001 footnotes: "Act 10 of 2023 … (w.e.f. 1-4-2024)" (p.6–8) |
| Biological Diversity Rules, 2024 | notified 22 Oct 2024, effective 22 Dec 2024 | egazette.gov.in | ◐ BD-002 p.50: dated 22 Oct 2024; "come into force on expiry of sixty days from the date of their notification". The exact date "22 Dec 2024" is NOT printed — do not state it |
| ABS Regulations, 2025 | notified 29 Apr 2025, supersede 2014 guidelines | nbaindia.org | ☑ BD-003 p.16: Chennai 29 Apr 2025, supersedes 2014 guidelines, in force on publication |
| Drugs Rules 1945 (ASU) | Rule 158B licensing; Schedule T GMP; recent amendments G.S.R. 669(E) 2024 and G.S.R. 140(E) 2025 | ayush.gov.in / egazette.gov.in | ◐ Rule 158B at AYUSH-002 p.178; Schedule T referenced p.170–175; G.S.R. 669(E) of 28 Oct 2024 = AYUSH-004 ☑. G.S.R. 140(E) 2025 ☒ not found on official sites — do not cite |
| WIPO GRATK | adopted 24 May 2024; needs 15 contracting parties | wipo.int | ☑ WIPO-001 p.1 dated 24 May 2024; Art. 17 (p.9): in force 3 months after 15 eligible parties deposit instruments. WIPO Lex showed 4 on 2026-11-23 |
| BD (Amendment) Rules, 2025 (added) | — | — | ☑ BD-004 p.4: in force from 1 Nov 2025; substitutes rule 19 of BD-002 |
Status: ☑ verified · ◐ partly verified (see note) · ☒ not found.

## Metrics history
| Day | Metric | TF-IDF | Embedding | Notes |
|---|---|---|---|---|
| 6 | P@1 / P@3 / P@5 (exact page) | 0.364 / 0.313 / 0.261 | | 33 answerable Qs, no filters, D-023/D-025 |
| 6 | R@1 / R@3 / R@5 (exact page) | 0.162 / 0.371 / 0.434 | | page±1: 0.318 / 0.528 / 0.606 |
| 6 | Hit@1 / Hit@3 / Hit@5 (exact page) | 0.364 / 0.636 / 0.727 | | page±1: 0.515 / 0.697 / 0.727 |
| 6 | MRR@10 (exact page) | 0.527 | | page±1: 0.616 |
| 6 | Median retrieval latency | 19.8 ms (index build ~5 s) | | retrieval only, no LLM |
| 6 | Same, with question filters | Hit@5 0.697, R@5 0.429, MRR 0.528 | | Q10 lost: its answer docs are category `patent`, question is `traditional_knowledge` |
| 6 | Before D-025 (no trade-mark normalisation) | Hit@5 0.697, R@5 0.404, MRR 0.513 | | for the record |
| 8 | Hit@1 / Hit@3 / Hit@5 (exact) | 0.364 / 0.636 / 0.727 | 0.364 / 0.515 / 0.636 | MiniLM, truncate pooling, in-memory cosine, no filters |
| 8 | R@5 / P@5 / MRR (exact) | 0.434 / 0.261 / 0.527 | 0.389 / 0.218 / 0.479 | page±1 embedding: R@5 0.508, MRR 0.555 |
| 8 | Embedding, window pooling | | Hit@5 0.636, R@5 0.379, MRR 0.483 | no gain over truncate (D-029) |
| 8 | Top-1 score answerable vs unanswerable (median) | 0.174 vs 0.103 | 0.667 vs 0.616 | both overlap heavily → R-009 |
| 8 | Median query latency | ~20 ms | ~21 ms (+ model load 13–41 s once) | encoding 3,061 chunks: 292 s (95 ms/chunk) truncate, 348 s windows, CPU |
| 10 | Hit@1 / Hit@3 / Hit@5 (exact) | 0.364 / 0.636 / 0.727 | MiniLM 0.364/0.515/0.636 · bge 0.455/0.606/0.697 · hybrid+MiniLM 0.485/0.667/**0.818** · **hybrid+bge 0.515/0.758/0.788** | no filters, 33 answerable |
| 10 | R@5 / P@5 / MRR (exact) | 0.434 / 0.261 / 0.527 | MiniLM 0.389/0.218/0.479 · bge 0.455/0.291/0.554 · hybrid+MiniLM 0.460/0.285/0.602 · **hybrid+bge 0.525/0.333/0.631** | |
| 10 | Median query latency (CPU) | 13–23 ms | bge 52–93 ms · hybrid+bge 74–125 ms | ranges = two runs (one while bge was encoding); bge encode 421 s (137 ms/chunk) |
| 12 | Citation accuracy (manual, 15 Qs) | | 19/20 cited pages support the claim (95%); 0 fabricated | hybrid + flash-lite; after Q16 fix 19/19 |
| 14 | `/ask` latency, live, cache off (20 requests) | | median 1.48 s · p90 2.90 s · max 4.13 s → NFR-1 (< 6 s) ✓ | start-up incl. warm-up 13.2 s; LLM-down → 503 in 1.8 s |
| 14 | Live refusals (20 requests) | | 4/4 out-of-scope refused; 3/16 answerable refused (Q04, Q14, Q21: retrieval misses) | `data/eval/latency_day14.json` |
| 19 | Hit@1 / Hit@3 / Hit@5 / R@5 / MRR (exact) | 0.293 / 0.586 / 0.672 / 0.455 / 0.465 | bge 0.569/0.690/0.759/0.534/0.644 · **hybrid 0.517/0.759/0.879/0.622/0.652** | 58 answerable, 3,937 chunks |
| 19 | Real answers, all 67 questions | | 45/58 answerable answered, 9/9 unanswerable refused | D-067 |
| 20 | Hit@1 / Hit@3 / Hit@5 / R@5 / MRR (exact) | 0.338 / 0.577 / 0.704 / 0.505 / 0.493 | bge 0.563/0.704/0.775/0.561/0.646 · **hybrid 0.521/0.732/0.859/0.650/0.652** | 71 answerable, 4,443 chunks |
| 20 | Real answers, all 81 questions | | 59/71 answerable answered (all with a right document), 10/10 unanswerable refused | |
| 21 | Classification test products | | 20/20 expected outcome (14 categories, 6 "cannot determine") | fixed rules, no LLM |
| 25 | Retrieval, 71 answerable (exact page) | Hit@5 0.690 · R@5 0.501 · MRR 0.496 | bge 0.775/0.561/0.646 · **hybrid 0.859/0.654/0.652** | 4,440 chunks |
| 25 | Real answers, 81 questions (backup model) | | 64/71 answered, 10/10 refused; manual 27: 15 correct, support 40/41; Hindi 12/12 | `docs/RESULTS.md` |
| 24 | Live check, 20 requests | | passed: median 2.4 s, p90 10.9 s; privacy checks passed | after privacy changes |
| 23 | Hindi, 14 questions, real LLM | | 12/12 answered with a right document, 2/2 refused, 12/12 translations passed checks | backup model; wording unreviewed |
| 22 | Real answers, all 81 questions | | 61/71 answerable answered, 10/10 unanswerable refused | |
| 22 | Confidence level: all cited pages annotated | | high 16/21 · medium 4/23 · low 8/17 | any page annotated: high 21/21 · medium 23/23 · low 16/17 |
| 12 | Correct refusals | | 5/5 out-of-scope/trap refused; 1 false refusal (Q06) | answerable fully correct 6/10 → 7/10 after fix |

## Open issues / risks
| # | Issue | Owner | Status |
|---|---|---|---|
| R-001 | Exact PDF links for each document not yet confirmed | D1 | closed Day 2 — every verified row has a direct official PDF URL |
| R-002 | Gemini quota/rate limits | B | open — **daily limit 500 requests per model on the free tier** (hit on 2026-11-29 during testing); the fallback then answers, slower and with timeouts. For the demo: prime the cache, do not run evaluations that day, or use a paid key |
| R-003 | Some PDFs may be scanned (OCR needed) | D2 | closed Day 2 — all 19 PDFs have a text layer. Image-only pages exist (IP-002 pp.152–196 forms; first page of IP-003, BD-001, WIPO-002) → skip, no OCR for MVP |
| R-004 | TKDL database not public; only descriptive pages usable | D1 | closed Day 2 — TK-001 rejected (D-009); TKDL covered via IP-003 / IP-009 |
| R-005 | IP-002 and AYUSH-002 are older consolidated texts; later amendments change some rules | M1 | open — prompt (Day 11) must show source dates; eval Q21/Q22 test that amendments IP-007 are retrieved |
| R-006 | Schedule slip: plan Day 2 finished on calendar day 6 | All | open — G1 (Day 7) needs extraction, chunking, TF-IDF, baseline metrics; do Days 3–6 back-to-back |
| R-007 | AYUSH-002 is 963 pages / ~300k words (51% of corpus words) and much of it is non-ASU (allopathic schedules, brand-name tables, e.g. pp.502–514) | M1 | watching — Day 6: AYUSH-002 is 9% of top-5 results for non-AYUSH questions; it causes 2 of 9 misses (Q04, Q27), 0% with category filter. Not worth trimming the corpus now; re-check with embeddings on Day 10 |
| R-008 | Category filter can hide the answer: question category ≠ category of the answering doc (Q10 TKDL → IP-003/IP-009 are `patent`) | M1/F | open — UI default is "All categories" and a refusal under a category filter says so (Day 18). Day 19: IP-003 is now `traditional_knowledge` (D-064); a category filter can still hide answers held in other categories |
| R-013 | Port 5173 is held by another project's Vite server (hostelhub, running since 2026-11-18); Vite would move to 5174, which the API's CORS list does not allow | F | closed Day 17 — the app uses port 5180 (D-056) |
| R-012 | Port 8000 on the dev machine is held by another python process (PID 35384, running since 2026-11-18, not part of this project) | B/F | closed Day 17 — API runs on 8001 (D-056); the process on 8000 is unrelated |
| R-014 | Product-detail questions give weak answers: retrieval ignores the product, so passages for non-ASU licences (e.g. AYUSH-002 p.61, p.296) can be listed for a herbal product | M1 | open — the Day 21 wizard classifies products with fixed rules; free-text product questions to `/ask` are unchanged, so demo products through the wizard |
| R-030 | The look of every page changed the day before deployment; screenshots, slides and any backup video made earlier no longer match | owner | open — record after the theme is accepted, or keep it off the demo branch |
| R-031 | PDF report is word matching: it can miss subjects, misread wording or quote an irrelevant line; patterns tried on two invented descriptions and unit cases only, not on real product sheets or by an expert | owner | open — tried 2026-12-03 on five product profiles from the CSIR Compendium of Technologies 2021 (pages kept outside the repository): the form heading "IPR STATUS DETAILS (PATENTS/COPYRIGHT/TRADEMARK ...)" wrongly raises the brand point (4 of 5) and sometimes patents; capital headings are joined to the next sentence; "IP has been filed" and "US market" are missed on the saffron capsule. Not yet fixed |
| R-032 | Untrusted PDFs are parsed inside the API process (size, page and text limits only) | owner | open — isolate before public use |
| R-033 | The Hindi of the rules, questions and notices was written by Claude and not read by a Hindi speaker; a changed meaning in a legal statement would not be caught by the number check | M2 | open — have `frontend/src/lib/hindi.json` read before the demo, or demo the guided flows in English |
| R-029 | Accounts in deployment: needs `/api` on the same origin over HTTPS; SQLite on a host with temporary disks loses accounts; no email check or reset | owner | open — decide whether to switch accounts on for the demo (recommended: off) |
| R-028 | A superseded value can be given when the consolidated 2021 Patents Rules (IP-002) are cited (Q22 gave 48 months for rule 24B; IP-007 says 31). The evaluation marked it correct because IP-002 p.43 is an annotated page. Other rules changed by IP-006/007/008 may behave the same | M1 | open — a status note was added; check each amended rule against IP-006 to IP-008 |
| R-024 | The model is given parts of a page; when the answer is in another passage of that page it says the documents lack it (P04, P08, P10) | M1 | open — candidate: pass all passages of the best pages, then re-evaluate; until then do not demo those questions |
| R-025 | Tables lose their columns in text extraction; Q03 (AYUSH-002 p.180) is answered wrongly with support "high" | M1 | open — check any table answer against the PDF; do not demo Q03 |
| R-026 | Other conditions printed on a neighbouring page may be dropped; only the cultivated-plants one is guarded (D-090) | M1/M2 | open — expert review |
| R-027 | The laptop's Modern Standby stalled requests for up to 17 minutes and broke the network during tests | owner | open — set the demo laptop not to sleep |
| R-020 | The privacy notice names no contact (DPDP s.6(3), s.8(9); no grievance route) | owner | open — set `PRIVACY_CONTACT` before others use the app |
| R-021 | DPDP Rules and commencement dates not checked against an official copy; the notice may miss prescribed content | owner | open — download from MeitY or e-Gazette in a browser, then review docs/PRIVACY.md §3 |
| R-022 | Free Gemini tier: Google may use and read questions; terms bar sensitive input, under-18s and (unpaid) users in EEA/CH/UK, and describe the API as for developers' professional or business purposes, not consumer use. Nothing technical enforces age or region | owner | open — read the terms; decide on a paid key before any public deployment (Day 26) |
| R-023 | Rate limit is per address and in memory: behind a proxy all users share it, and it does not protect the daily Gemini quota from many users | B | open — set proxy headers at deployment (Day 26) |
| R-018 | Hindi wording (translated answers, question translations, fixed sentences) has not been read by a Hindi speaker. The automatic checks cannot see a changed meaning | M2 | open — have a Hindi reader check `data/eval/hindi_day23.json` before the demo |
| R-019 | The same kind of error as D-083 can occur wherever an Act limits provisions to some products; only this case is guarded. The fallback model is weaker than the primary at following the scope rule | M1/M2 | partly — 14 questions on the backup model: no Chapter IV penalty for Ayurvedic drugs; main model not run (quota) |
| R-017 | Confidence is weak evidence: only the "high" level is clearly better; medium scores below low on the stricter measure; almost every answer cites at least one annotated page; the set is small and was used to choose the method | M1/M2 | open — re-check on new questions (Day 25); never present it as correctness |
| R-016 | Classification and ABS checklist rules and question wording are our reading of the quoted provisions; no regulatory expert has reviewed them. AYUSH-002 (Rule 158B, Forms 24D/25D) is an older consolidated text | M1/M2 | open — have a teammate or mentor check every rule in `src/rag/classify.py` against the cited page before the demo |
| R-015 | False refusals because a chunk is labelled with the section it starts in (e.g. design piracy on IP-011 p.10 labelled "Section 21"; copyright s.31 labelled "Section 30A"). Some labels are wrong: AYUSH-001 p.24 text of section 27 is labelled "Section 26B" (heading split over lines) | M1 | fixed Day 25 (D-089) for split headings, hyphenated numbers and multi-section chunks; Q04, Q06, Q14, Q21, Q27, Q32, Q42 are still refused (retrieval) |
| R-010 | A valid page ID does not guarantee the page supports the claim (Q16 cited a real retrieved page but applied it to the wrong drug category) | M1/M2 | open — only human/manual review catches this; Day 20 manual evaluation of ≥ 20 answers must check claim support, not just citation IDs |
| R-011 | Retrieval misses remain the main cause of bad answers (Q06 false refusal, Q08 superseded rule cited, Q33 Article 17 missed, Q21 Form 27) | M1 | open — candidates: include doc title/section in the embedded text, add amending notifications when a principal rule is retrieved, k > 5 |
| R-009 | TF-IDF scores barely separate answerable from unanswerable questions (answerable top-1 median 0.174, min 0.078; unanswerable median 0.103, max 0.160) | M1 | mitigated Day 10 — bge gate separates off-topic (≤0.616) from answerable (≥0.697) but NOT in-domain unanswerable ones (0.68–0.75) → the LLM prompt must refuse those; measure correct refusals end to end on Day 12 (NFR-3 ≥ 80%) |

## Daily log
### TEMPLATE (copy to top)
```
### Day N — YYYY-MM-DD — <theme>
Done:
- ...
Not done / slipped:
- ...
Numbers (docs, chunks, metrics):
- ...
Problems and fixes:
- ...
Decisions (add to table above):
- ...
Next day first task:
- ...
Who did what:
- ...
```

### Phase 2 — 2026-12-15 — Semantic cache validation chart (branch feature/pruning)
Done:
- `scripts/plot_semcache.py` draws `docs/img/semcache_validation.svg` (plain SVG, no plotting library; hover a dot for its pair) from `data/eval/semcache_threshold.json`; PNG for slides rendered with headless Chrome. `scripts/tune_semcache.py` now keeps every different-question pair from 0.70 up and measures `data/eval/semcache_cases.csv`: 11 "guard" pairs that differ only in the provision or a number, and 6 demo rewordings, all written by Claude and reported apart (never a hit rate). Every provision named in the guard pairs exists in the corpus (checked against chunk section labels).
- `tests/conftest.py` sets `SEMCACHE=false` and `PRUNE_MODE=off` before the app loads: with the switches on in a developer's `.env`, one API test got a semantic-cache hit (0.946) from the previous test question and failed.
Numbers:
- 3,239 different-question pairs: highest 0.891, 0 reused at 0.92 (0 from 0.90). Q38/Q66 0.960, reused. Guard pairs: 0 of 11 reused (7 blocked by the rule at 0.926–0.957, 4 below 0.92). Demo: 5 of 6 reused; "What is the TKDL and who can access it?" 0.712.
Problems:
- Ordinals were invisible to the section/number rule: "First Schedule" vs "Second Schedule" (AYUSH-001) 0.905, stopped only by the threshold; "Patents (Amendment) Rules, 2024" vs "Patents (Second Amendment) Rules, 2024" (IP-007 vs IP-008) 0.955 and "first proviso to Section 3" vs "second proviso" 0.934 would have been reused. Fixed with the owner's approval: `legal_refs` reads first…twelfth / 1st, 2nd… before schedule, chapter, part, proviso, explanation, appendix, annex, amendment; "First" = "1st" = id 1, "Schedule I" stays "i" (kept apart: a safe miss). The proviso pair in the cases file is now generic ("of a rule", 0.891) so that it names no provision we have not checked. Eval-set numbers unchanged.
- 503 Python tests (16 new), ruff clean.
Not done:
- Hit rate on team-written paraphrases (`data/eval/paraphrases.csv` still empty).

### Phase 2 — 2026-12-15 — Full 81-question evaluation (branch feature/pruning)
Done:
- `scripts/eval_pruning.py`: 81 questions x off / embed 0.7 / widen (top-10, 0.8), interleaved per question, gemini-3.5-flash-lite, keeps Windows awake while running. 243 answers, 251 Gemini requests, 0 errors, no fallback; about 400 requests used today in all. Results: `data/eval/results_pruning.json`, docs/RESULTS.md section 9, PHASE2_PRUNING_LOG section 8.
Numbers:
| Setting | Prompt tokens / question (median, first request) | Change vs off | Answerable answered (/71) | Unanswerable refused (/10) | First answer had an invalid citation | Median time |
|---|---|---|---|---|---|---|
| Day 25 as recorded (backup model gemini-3.1-flash-lite) | not recorded | — | 64 | 10 | — | 2.4–2.6 s |
| off: top-5, no pruning (main model, today) | 2,398 | — | 59 | 10 | 4 | 2.9 s |
| embed 0.7: top-5, pruned | 2,088 | −15.4% per request, −18.1% in total | 61 | 10 | 1 | 5.1 s (pruning 2.0 s) |
| widen: top-10, pruned at 0.8 | 3,067 | +26.5% per request, +24.4% in total | 65 | **9** | 3 (1 citation removed) | 7.8 s (pruning 4.2 s) |
| + semantic cache (paraphrase pass) | — | — | not run: paraphrases not yet written by the team | | | |
- embed lost no answer that off gave; it added Q63 (right) and Q04 (wrong: drugs-law definition used for a patent question).
- widen lost none either and added seven: four right (Q06, Q14, Q21, Q52), Q56 plausible (right document, not the annotated page), Q32 outdated, and Q12 out of scope answered (the refusal check drops to 9/10).
Decisions:
- Keep `PRUNE_MODE=embed` at 0.7 as an option (no answer lost, −15% tokens per request, +2 s); it does not reach the 25% target. Do not ship widening: it costs +26% tokens and answered an out-of-scope question.
Not done:
- Manual re-read of the 27 Day-25 answers under pruning; cache paraphrase pass (team to write paraphrases).

### Phase 2 — 2026-12-15 — "Prune then widen", measurement only (branch feature/pruning)
Done:
- `scripts/widen_check.py`: the 7 answerable questions Day 25 refused (Q04, Q06, Q14, Q21, Q27, Q32, Q42) asked three ways with gemini-3.5-flash-lite: the Day-25 setup again (top-5, no pruning), top-10 pruned at 0.7, top-10 pruned at 0.8. App defaults unchanged. Results in `data/eval/widen_estimate.json` (no Gemini) and `data/eval/widen_check.json`.
Numbers:
- Retrieval is the cause: none of the 7 had an annotated relevant page in its top-5; top-10 brings one in for 3 (Q06 IP-004 p.14, Q14 AYUSH-001 p.7, Q21 IP-002 p.134), none for the other 4.
- Stricter thresholds cannot bring the tokens back to the Day-25 level: estimated median 3,396 at 0.7 and 3,316 at 0.75, 0.8 and 0.85 alike (the safety rules keep a floor per passage), against 2,418 for top-5 unpruned.

| Question | Day-25 setup today | top-10, 0.7 | top-10, 0.8 | Prompt tokens (first request): Day-25 setup / 0.7 / 0.8 |
|---|---|---|---|---|
| Q04 classical-text formulation | refused | refused | answered, IP-009 p.9 (right document, not the annotated page; partial: about plant extracts) | 2,710 / 3,708 / 3,708 |
| Q06 trade mark refusal grounds | refused | answered, IP-004 p.14 (annotated; first answer had an invalid citation, regenerated) | answered, IP-004 p.14 | 2,147 / 2,805 / 2,718 |
| Q14 definition of ASU drug | refused | answered, AYUSH-001 p.7 (annotated) | answered, AYUSH-001 p.7 | 2,382 / 3,896 / 3,598 |
| Q21 Form 27 working statement | refused | answered, IP-002 p.134 (annotated) | answered, IP-002 p.134 | 2,496 / 3,619 / 3,619 |
| Q27 descriptive brand name | refused | refused | refused | 2,533 / 3,441 / 3,441 |
| Q32 BD Act penalties | refused | answered, BD-002 p.60 + IP-003 p.3: **outdated** | same, **outdated** | 2,277 / 3,016 / 3,016 |
| Q42 new drug under NDCT Rules | refused | refused | refused | 2,384 / 3,694 / 3,044 |

- Q32 is wrong, not fixed: it states imprisonment up to five years or a fine up to ten lakh rupees, quoted by the 2012 guideline IP-003 p.3 from the old Act; the amended Act (BD-001 p.24, section 55) now provides a penalty of not less than one lakh and up to fifty lakh rupees. The answer carried the IP-003 status note (predates the 2023 amendment), but the figures are outdated. BD-001 p.24 was not in the top-10.
- All final citations passed the post-check (pages sent); 1 regeneration (Q06 at 0.7).
- Totals: prompt tokens +60.2% (0.7, regeneration included) and +36.7% (0.8) against the Day-25 setup; 22 Gemini requests.
- Result: widening fixed 3 of 7 (Q06, Q14, Q21, each citing an annotated page) at 37% more prompt tokens (0.8; 60% at 0.7); 2 more were answered but not fixed (Q04 partial, Q32 outdated); Q27 and Q42 still refused.
Not done:
- Widening is not in the app; if adopted it needs its own switch and the full evaluation (it may change answers that were right). The Q32 finding points at a separate risk: old guidelines quoting superseded penalties can be retrieved instead of the current Act.

### Phase 2 — 2026-12-15 — Greyed-out removed sentences in the source panel (branch feature/pruning)
Done:
- With pruning on, a citation whose passage lost sentences has `sentences` `[{text, sent}]` (SRS v2.1 first); the source panel shows the whole passage with the sentences not sent to the model greyed out (screen readers hear "not sent to the model"), and a line "N of M sentences sent". Passages sent whole and pruning off: no field, the 300-character snippet as before.
- New safety rule found while checking it live: EU-001 p.3 condition (e) continues after "; " ("in particular the product proves not to be harmful …") and that rest of the clause was being cut. A lower-case piece after a kept piece ending in ";" is now kept (`prune.continues`).
Numbers:
- Live API (pruning on, 2 Gemini requests): a trade-mark question cited two passages sent whole (no field); the EU question showed EU-001 p.3 with 5 of 6 sentences sent (before the new rule) and p.2 with 3 of 9.
- Estimate after the new rule (all 81 questions, `data/eval/pruning_tokens.json`): at 0.7 median cut 14.9% (was 16.2%), total 16.9% (was 18.5%); valve once. The Gemini quick check (−15.6% per request) was run before this rule; expect slightly less.
- Tests: 487 Python, 51 frontend; ruff, oxlint, build clean. Not looked at in a browser (no browser tool on this machine): unit tests only for the panel.

### Phase 2 — 2026-12-15 — Semantic answer cache (branch feature/pruning)
Done:
- `src/rag/semantic_cache.py` (brought back from the archived `feature/local-first` commit 3b253af) wired into `/ask` behind `SEMCACHE` (default false; `SEMCACHE_THRESHOLD=0.92`, `SEMCACHE_MAX=500`). A stored answer is reused only if the bge similarity of the two questions is >= 0.92 AND they name the same legal references AND the same numbers AND every other request field (jurisdiction, category, language, mode, top_k, product) and `PRUNE_MODE` are equal. English questions only; cleared when chunks.jsonl changes; in memory; no question text kept.
- Only answers that passed the citation post-check are stored: never refusals, `503`s or failed Hindi translations. A lookup or store error never costs an answer. A hit has `cache {kind, similarity}` and no `tokens` (SRS v2.1 first); the UI says the answer was reused.
Numbers:
- Threshold (`scripts/tune_semcache.py`, real bge, 3,240 pairs of different eval questions): false hits 4 at 0.85, 1 at 0.88–0.89, 0 from 0.90; closest different pair Q36/Q77 0.891. The one same-meaning pair (Q38/Q66) 0.960, a hit up to 0.95. 0.92 chosen.
- Real-model smoke check: a reworded NBA question hit at 0.993; "Section 3(j)" vs a stored "Section 3(p)" scored 0.954 (above the threshold) and missed only because of the legal-reference rule.
- Tests: 483 Python (41 new), 49 frontend; ruff, oxlint, build clean. No Gemini calls.
Not done:
- Paraphrase hit rate: `data/eval/paraphrases.csv` lists 30 questions but the paraphrase column is empty; it must be written by the team (not by an LLM). Until then the hit rate on paraphrases is not measured.
Run: `$env:PRUNE_MODE="embed"; $env:SEMCACHE="true"; uvicorn backend.app.main:app --port 8001`

### Phase 2 — 2026-12-15 — Embed-mode context pruning (branch feature/pruning, reduced scope)
Done:
- `src/rag/prune.py`: regex sentence splitter (no split after Sec., No., e.g., i.e., viz., cl., r., s., numbers such as "14.21.", clause labels such as "(a)") and pruning with bge-small-en-v1.5 (already used by retrieval; no download). Always kept: the best sentence of each passage, sentences at or above the threshold, provisos and exceptions ("Provided that", "subject to", "except", "unless", "notwithstanding", "Explanation"), the heading sentence, sentences with numbers from the question, and list items "(b) …; (c) …" that follow a kept sentence. Safety valve: if more than 90% would go, the passages are sent whole. Condition passages (D-090) are never pruned.
- Wired into the pipeline behind `PRUNE_MODE` (off | embed, default off; `PRUNE_EMBED_THRESHOLD=0.7`, `PRUNE_MAX_CUT=0.9`). doc_id, page and section never change; the post-check allows exactly the pages sent; snippets use the original text; any pruning error sends the passages unpruned. With off, the prompt and output are the Day 25 ones (tested).
- `/ask` has `tokens {prompt, prompt_before_pruning}` only when pruning ran (SRS v2.1 first); the answer shows "Context: X → Y tokens (−Z%)". `generate.metered()` records Gemini `usage_metadata` per request.
Numbers:
- Local estimate (bge WordPiece tokenizer, whole prompt, all 81 questions, `data/eval/pruning_tokens.json`): median prompt 2,348 tokens (system prompt 780). Median cut by threshold: 0.3 → 0.0%, 0.4 → 0.0%, 0.5 → 2.7%, 0.6 → 8.7%, 0.7 → 16.2% (total 18.5%), 0.75 → 19.0%. Valve fired once (Q37, an out-of-scope question). bge similarities of retrieved sentences sit around 0.4–0.8, so thresholds below 0.6 remove almost nothing.
- Earlier trial (15 questions, `data/eval/prune_trial*.json`): 0.75 made Gemini refuse Q36 (EU registration) and needed 2 regenerations; the cause was the list of conditions (b)–(e) being cut from Article 16a. The list-item rule fixed Q36 at 0.7. Chosen threshold: 0.7.
- Quick check with Gemini (`data/eval/pruning_quick_check.json`, 20 questions not used in the trial, gemini-3.5-flash-lite, threshold 0.7):

| | off | embed 0.7 |
|---|---|---|
| Answerable answered | 14/16 | 14/16 (same questions) |
| Unanswerable refused | 4/4 | 4/4 |
| First answer had an invalid citation | 2 (regenerated, 3 citations removed) | 0 |
| Gemini requests | 22 | 20 |
| Prompt tokens, median per question | 2,458.5 | 2,071.5 |
| Prompt tokens, total | 53,924 | 41,638 (−22.8%; −15.6% per request) |
| Output tokens, total | 4,319 | 3,293 |
| Median time | 5.6 s | 6.9 s (pruning 1.6 s median on this CPU) |

- Tests: 442 Python (39 new), 48 frontend (2 new); ruff, oxlint and build clean. Gemini requests today: about 116 (74 trial, 42 quick check).
Not done:
- Semantic cache, "prune then widen", the full 81-question evaluation with Gemini, the manual re-read of the 27 Day-25 answers, greyed-out removed sentences in the source panel, saved-tokens counter, README/slides.
- The 25% target of docs/PHASE2_PRUNING_LOG.md section 7 is not met at the per-request level (15.6%); larger cuts (0.75) lost an answer.
- Pruning adds about 1–1.6 s per question on this laptop (sentence encoding on CPU).
- Q10 and Q52 were answered on Day 25 (backup model) but refused today with pruning off too (main model): a model difference, not pruning.
Run: `PRUNE_MODE=embed uvicorn backend.app.main:app --port 8001` and `cd frontend && npm run dev`.

### Day 26 (extra 4) — 2026-12-03 — Product description PDF (same branch, not committed)
Done:
- `POST /analyze` and the "Check a PDF" page (FR-D, D-102, D-103): `src/ingestion/upload.py`, `src/rag/describe.py`; classification pre-filled from the PDF; points to check with verified cited statements and a fixed question each. Privacy notice has a new section (Hindi pending), so its version changed and users accept again.
Numbers:
- Python tests 261 pass (31 new); frontend 43, lint and build clean; headless browser against the real API and corpus 10/10 with two invented sample PDFs and an invalid Gemini key.
- The five fixed questions passed the relevance gate; asked once of the real model: four useful cited answers. The first trade mark wording answered about convention-country applications, a second was refused; the final wording answers from IP-004 p.17 with confidence "low".
Not done:
- Later (2026-12-03): the owner asked for a larger upload; the limit is now 25 MB (was 5 MB) and then 100 pages (was 20), with the text cap raised to 1,000,000 characters.
- Later (2026-12-03): the owner found classification results staying in English with Hindi chosen; added fixed Hindi (D-104, R-033). 403 Python and 46 frontend tests pass; headless browser 7/7 in Hindi (classification, checklist, PDF report).
- Scanned PDFs and Hindi descriptions are not read. Not tried on a real product sheet (R-031). The accounts and herbal-theme browser suites were not re-run after this change.


### Day 26 (extra 3) — 2026-12-02 — Herbal theme, jar sign-in page (branch feature/category-carousel-login, not committed)
Done:
- Theme tokens and restyle of every page; four herb drawings in the margins (FR-F9).
- Sign-in / Create account as tabs with `<JarStage>` (still art, CSS motion), show/hide password, error summary (FR-U6). The account API is unchanged from the previous entry.
Numbers:
- 230 Python tests; 28 frontend tests; lint and build clean.
- Browser: accounts off 31/31, accounts on 16/16; one real Hindi question answered and rendered.
Problems:
- The new card border removed the India/International stripe; fixed and now checked.
- That Hindi question (trade mark validity) cited a certificate form page (IP-005 p.96) with support Low; retrieval, not the theme. Check before demoing it.
Not done:
- Loading jar on Ask. The carousel is still blocked (D-097).
Later the same day:
- Owner: the jar imagination was missing. Pour simulation written (D-101): 40 frontend tests (12 of the engine); browser 17/17 with accounts on (built and under the dev server) and 31/31 with accounts off. A pour takes about 7 s to come to rest.
- Owner asked for a second glass jar so layers show on "Create account" (`clear-jar`; the kalash stays available, unused). Fixed: a quick success closed the lid on an empty jar.
Next day first task:
- Owner to look at the jar; commit; then Day 26 deployment and demo.
Who did what:
- Claude Code: code, tests, docs.

### Day 26 (extra 2) — 2026-12-02 — Optional login; carousel blocked (branch feature/category-carousel-login, not committed)
Done:
- Optional accounts, API and web page, off by default (D-095, SRS FR-U first). Privacy notice section when on; Hindi draft kept out of the app.
- Prepared for the carousel: card data derived from `/sources` and 13 original SVG illustrations (not yet shown anywhere).
Numbers:
- 230 Python tests (30 new); 20 frontend tests; lint and build clean.
- Browser: accounts on 9/9 (register, sign in, sign out, delete, 375 px, logs); accounts off 30/30 (the earlier checks plus "no sign-in anywhere").
Not done:
- Carousel port, its font and its browser checks: the source file is missing (D-097). "My questions" (D-096). No dark or high-contrast mode exists to check.
Next day first task:
- Port the carousel once the source file is in `docs/`; then Day 26 deployment and demo.
Who did what:
- Claude Code: code, tests, docs.

### Day 26 (extra) — 2026-12-02 — Site pages and menus (branch feat/site-pages, not yet merged)
Done:
- Day 25 committed and pushed to `main` first (f3b17fb).
- Header with text-size and answer-language controls, search, main menu and an IP Categories drop-down (D-093); Home, Sources, Prior art, Help and FAQ pages; topic links open Ask with the category and its example questions.
- API: `GET /links`, `notice` added to `GET /sources` (SRS first). Status note on IP-002 (D-094, R-028).
Numbers:
- 200 Python tests; 13 frontend tests (`npm test`); lint and build clean.
- Browser test 29/29 (the 17 earlier checks on the new layout plus menu, topic links, Sources filters, header search, Prior art, Help, text size, language, 320 and 375 px).
Not done:
- Sign in / sign up, My Cases, Case Builder, Expert Portal, notification bell (not chosen). Interface labels stay English (D-082). Visual redesign: the owner will give instructions.
Next day first task:
- Day 26: deployment or local run with backup video, pinned versions, architecture diagram, results slides, demo script, rehearsals.
Who did what:
- Claude Code: code, tests, docs. The design reference screenshots came from the owner.

### Day 25 — 2026-11-30 — Final testing, bug fixes, feature freeze (Gate G7)
Done:
- Final results in `docs/RESULTS.md`; manual reading of 27 answers (`data/eval/manual_check_day25_review.md`).
- Fixes: section labels (D-089, R-015), certificate-of-origin condition (D-090), status note on the 2012 guideline (D-091), tab heights at 320 px, stale label in `compare.py`; evaluation scripts gained `--retry`; new `scripts/eval_penalty.py`.
Numbers:
- Retrieval (71 answerable): hybrid Hit@5 0.859, R@5 0.654, MRR 0.652; TF-IDF 0.690 / 0.501 / 0.496; embeddings 0.775 / 0.561 / 0.646.
- English, backup model: 64/71 answered (all citing a right document), 10/10 refused; median 2.6 s over 79 questions.
- Manual, 27 answers: 15 correct or rightly refused, 6 partly, 3 wrong, 3 wrong refusals; cited-page support 40/41. No Chapter IV penalty applied to Ayurvedic drugs.
- Hindi: 12/12 answered (H01 misses the trade mark period; H08 shown in English), 11 translations passed checks, 2/2 refused.
- Classification 20/20 (13 classified, 7 cannot determine; the Day 21 entry's "14 and 6" was wrong); rules 41/41 and 24/24 verified; 198 tests; browser bug bash 17/17.
Problems and fixes:
- The main model's daily quota was already exhausted at the start of the run: every Day 25 answer is from the backup model.
- Standby interrupted several runs (R-027); failed questions were re-asked.
Not done:
- Main-model penalty run (R-019): `python scripts/eval_penalty.py --model gemini-3.5-flash-lite` after the quota resets. Live check not repeated after the Day 25 changes (passed earlier on 2026-11-30). Human and expert review.
Next day first task:
- Day 26: deployment or local run with backup video, pinned versions, README, architecture diagram, results slides, demo script, two rehearsals.
Who did what:
- Claude Code: tests, evaluation, manual reading, fixes, log.

### Day 24 — 2026-11-30 — Privacy, audit, security
Done:
- Privacy notice in English and Hindi and server-checked consent (FR-P1, D-084); delete and withdraw.
- Audit log without personal data (FR-P2, D-085); rate, size and length limits, key redaction, no addresses or questions in the server log (FR-P3, D-086). SRS §6 updated first.
- Gemini terms read and quoted; DPDP Act sections mapped to what the app does (`docs/PRIVACY.md`, D-087, D-088).
Numbers:
- 189 Python tests (26 new); ruff, lint and build pass.
- `scripts/live_check.py`: **passed**, 20/20; median 2.4 s, p90 10.9 s, max 16.9 s; LLM-failure and no-consent checks passed; no question or key in the audit or server log over 24 requests.
- Browser (real API, ports 8021/5181, out-of-scope questions only): consent gate, Hindi notice, store/delete/withdraw, changed notice, rate-limit message, 375 px, no console errors.
Problems and fixes:
- The integration tests wrote into the real audit log on the first run; the file (test entries only) was deleted and all API tests now use a temporary one.
- Hugging Face was unreachable for a few minutes; model loading retried for over 5 minutes. `HF_HUB_OFFLINE=1` avoids this once the model is downloaded: use it for the demo.
- Pushing Day 23 failed: the GitHub sign-in window was cancelled and no saved sign-in was available.
Not done:
- Contact (R-020), DPDP Rules (R-021), age and region enforcement (R-022), HTTPS (Day 26), FR-P4. Hindi notice unreviewed (R-018).
Next day first task:
- Day 25: English evaluation (not re-run since D-083), manual answer check (≥20) including penalty questions on both models (R-019), R-015, classification, Hindi, latency, browser bug bash, feature freeze (G7).
Who did what:
- Claude Code: code, tests, source reading, log.

### Day 23 — 2026-11-29 — Hindi
Done:
- `src/rag/translate.py` (D-080, D-081); `language` on `/ask` (SRS §6 first); answer-language selector, machine-translation notice, English source text, "Searched in English as" line.
- Fix for a wrong penalty answer found during testing (D-083).
- 14 Hindi questions (`data/eval/hindi_questions.json`, `scripts/eval_hindi.py`).
Numbers:
- Hindi, real LLM: 12/12 answerable answered, 12 citing a right document, 12 an annotated page; 12 translations passed the checks; 2/2 unanswerable refused. H01 (trade mark duration) counts as answered but says the period was not found, so 11/12 gave the substance.
- Latency per Hindi question 4.5–88 s, median 17 s (backup model, see below).
- 163 Python tests; ruff, lint and build pass. Browser (real API, ports 8021/5181): selector, notice, identical citations in both languages, Hindi refusal and escalation, 375 px, no console errors.
Problems and fixes:
- The primary model's daily free quota (500 requests) was used up during Day 22 testing; all Day 23 runs used the backup model, which is slow and times out sometimes.
- `scripts/live_check.py`: **failed**, 19/20 (Q04 got 503 after the backup model timed out); median 2.5 s, max 36 s. Re-run when the quota has reset.
Not done:
- Bhashini (no access). Hindi reading of the output (R-018). The English evaluation was not re-run after D-083.
Next day first task:
- Day 24: privacy notice and consent, audit log without personal data, rate limit, Gemini data terms.
Who did what:
- Claude Code: code, tests, evaluation, log.

### Day 22 — 2026-11-29 — Trust features and helpers, Gate G6
Done:
- Confidence indicator (D-076), escalation on refusal / low support / cannot determine / outage (D-077), TKDL and patent-search pointers and registry links from a checked link file (D-075).
- Benefit-sharing checklist: `POST /abs` and third view, 24 cited rules (D-078). Rules engine shared with the classifier.
- UI: trust block under each answer and guided result.
Numbers:
- 4,439 chunks (4 superseded removed, 0 re-encoded). Hybrid Hit@5 0.859, R@5 0.654, MRR 0.652 (71 answerable).
- All 81 questions, real LLM: 61/71 answerable answered, 10/10 unanswerable refused. By confidence level, any cited page annotated: high 21/21 · medium 23/23 · low 16/17; all cited pages annotated: high 16/21 · medium 4/23 · low 8/17 (`data/eval/confidence_day22.json`).
- 41/41 classification rules and 24/24 checklist rules verified; 14 of 15 links verified; 144 Python tests; ruff, lint, build pass.
- Browser (real API, test ports 8021/5181 because the owner's app was running): 7 checklists cited, TKDL pointers, escalation on refusal, three views keep state, 375 px, no console errors → **G6 passed**.
Problems and fixes:
- Day 21 classification said cultivated medicinal plants are exempt from prior intimation without the condition in section 7(2): added the certificate-of-origin statement (BD-001 p.10).
- Substituted BD-002 rule 19 was still searchable (D-079).
- The primary model hit its free-tier daily limit during the evaluation (500 requests per day); the fallback model answered the rest, with several 504 timeouts; 3 questions were re-run with a 45 s timeout.
- `scripts/live_check.py` was not re-run for Day 22 (daily quota); `/ask` was checked live in the browser test.
- Seen in testing (R-010): an answer to a patenting question stated the section 6(1B) commercialisation approval without saying it applies to section 7 persons.
Not done:
- A real facilitator contact; expert review of the 65 flow rules; tkdl.res.in link.
Next day first task:
- Day 23: Hindi (Bhashini access if available, else a fallback behind one function).
Who did what:
- Claude Code: links, rules, code, tests, log.

### Day 21 — 2026-11-29 — Formulation classification flow
Done:
- `src/rag/classify.py`: question tree (use → route → basis → …), 6 categories, 40 rules, each with page and quote; 40/40 verified against the index (D-072, D-073).
- `POST /classify` (SRS §6 written first), wizard view in the UI with cited result, status notes, source panel, back and restart (D-074).
- 20 test products (`data/eval/classification_cases.json`); tests for every path, unverified rules, API input.
Numbers:
- 20/20 products give the expected cited category (14) or "cannot determine" (6), in the Python tests and in the browser against the real API.
- 114 Python tests; ruff, frontend lint and build pass. Browser: validation, citations on every statement, source panel and focus, back, view switching keeps state, 375 px without overflow, no console errors, server-down message.
- Live check of `/ask` after the change: passed, 20/20, median 1.46 s; refused answerable Q04, Q14, Q21 as on Day 20. Classification itself makes no LLM call.
Problems and fixes:
- Source panel showed the start of the chunk, not the supporting sentence: passage now starts at the quote.
- A health-only product with an unlisted ingredient came out as "new drug": now "cannot determine".
Not done:
- Expert review of the rules (R-016). Nutraceutical rules. Escalation contact (Day 22).
Next day first task:
- Day 22: confidence indicator, escalation path, ABS checklist, TKDL / registry pointers (Gate G6).
Who did what:
- Claude Code: rules, code, tests, log; pushes approved by the owner.

### Day 20 — 2026-11-29 — Corpus batch B: international instruments, Gate G5
Done:
- 9 `INTL` documents (35 verified), category `international_ip` (D-068); status notices with India's participation and date checked: TRIPS (WTO member since 1-1-1995), CBD (19-5-1994), Nagoya (12-10-2014), PCT (7-12-1998), Madrid Protocol (8-7-2013), Budapest (17-12-2001); Hague: India not listed (list of 14-7-2026).
- Chunker/extractor changes (D-071), embedding reuse (D-070), prompt rule 3 (D-069); tests: registry jurisdiction/category/notice rules, treaty headings.
- 13 new eval questions (Q68–Q81, 12 answerable); Q36 re-labelled answerable.
Numbers:
- 4,443 chunks; ChromaDB check passed; 506 new vectors encoded in 57 s.
- Hybrid, no filters, 71 answerable: Hit@1 0.521 · Hit@3 0.732 · Hit@5 0.859 · R@5 0.650 · MRR 0.652. International Q68–Q79 with INTL filter: Hit@5 1.000.
- Jurisdiction separation: all questions × IN and INTL filters × top 20 → 0 results from the other jurisdiction.
- Real LLM, all questions: 59/71 answerable answered, all citing a right document; 10/10 unanswerable refused (counted after re-labelling Q36). Compared with Day 19 on the same questions: lost Q14, Q34 (Q34 answered 4/4 on repeat); gained Q23, Q49, Q59.
- Live check: 20/20, median 1.5 s; answerable refused Q04, Q14, Q21. 95 Python tests; ruff, frontend lint and build pass.
Problems and fixes:
- Both CBD booklets lost article numbers (number on its own line removed as a page number): joined before cleaning.
- A footnote mark turned "Article 10" into "Article 102": third digit dropped.
- EUR-Lex returned an anti-bot challenge: used the EU Publications Office service instead.
- Q14 (definition of an ASU drug) now misses AYUSH-001 p.7 in retrieval (TF-IDF weights shift as the corpus grows): R-011.
Not done:
- Regulations under PCT, Madrid, Hague and Budapest; later amendments to Directive 2001/83/EC; human read of the new answers (Q78 cites p.4 for a limit stated on p.3).
Gate G5: passed (IP types and instruments of CR-7 covered, retrieval re-measured).
Next day first task:
- Day 21: classification flow.
Who did what:
- Claude Code: sources, code, tests, log; pushes approved by the owner.

### Day 19 — 2026-11-29 — Corpus batch A: Indian IP, food, cosmetics, new drugs, advertising
Done:
- Added 8 documents (26 verified): DRG-001 New Drugs and Clinical Trials Rules 2019, COS-001 Cosmetics Rules 2020, IP-010 GI Act, IP-011 Designs Act, IP-012 Copyright Act, IP-013 PPV&FR Act, ADV-001 Drugs and Magic Remedies Act, FOOD-001 Ayurveda Aahara Regulations 2022 (D-063).
- Seven new categories in SRS, API and UI (D-064). Chunker: superseded provisions and appendices left out, two new heading rules (D-065).
- 27 new eval questions (Q41–Q67; Q52/Q53 became answerable); gate 0.63 (D-066).
Numbers:
- 3,937 chunks; ChromaDB check passed (top-5 identical to numpy on 67 questions). Encode 646 s.
- Hybrid, no filters, 58 answerable: Hit@1 0.517 · Hit@3 0.759 · Hit@5 0.879 · R@5 0.622 · MRR 0.652. Original Q01–Q40 (33): Hit@5 0.788 → 0.818, Hit@3 0.758 → 0.727, MRR 0.631 → 0.606 (more documents compete). New Q52–Q65: Hit@5 1.000.
- Live check: 20/20, median 1.5 s, filters and LLM-down OK; answerable refused Q04, Q21.
- All 67 questions through the real LLM: 45/58 answerable answered (all citing a right document), 9/9 unanswerable refused.
- 88 Python tests pass; ruff, frontend lint and build pass.
Problems and fixes:
- India Code was under maintenance / refuses automated downloads: the owner downloaded the files.
- First "FOOD-001" file was a 2025 FSSAI licensing order, not the regulations; replaced.
- ADV-001 download record pointed to claude.ai: verified by identical hash with a government copy.
- IP-012 (marked "as on 15 June 2026") still says "Appellate Board" although Act 33 of 2021, s.10 replaced it: warning added to every answer citing it.
- 13 answerable questions refused; 3 of them are answered without the section label, but that caused a wrong penalty answer (D-067, R-015).
Not done:
- Rules under the GI, design, copyright and plant-variety Acts (CR-7) are not in the corpus.
- Human read of the new answers and page annotations.
Next day first task:
- Day 20: international instruments (INTL) with India's participation status from official sources; Gate G5.
Who did what:
- Owner: downloaded six documents. Claude Code: verification, code, tests, log; pushes approved by the owner.

### Day 18 — 2026-11-29 — Filters, separate jurisdictions, Gate G4
Done:
- Pushed Day 17 to GitHub (`5b56d68..5ca74af`).
- `frontend/src/lib/request.js`: filters → request bodies (jurisdiction, category, product; ≤30 ingredients); one reply per jurisdiction in the chat state; applied filters shown under the question; "All" renamed "Both"; India/International sections with colour, label and scope note.
- Status notice from the registry added to answers (D-061); duplicated "International" heading hidden.
- Prompt: product guidance travels with the product details (D-062). 84 Python tests pass; lint/build pass.
Done-when / G4 (headless Chrome → real API): ready banner; Both sends exactly two requests and the sections never cite each other's documents; India only; International only; trade-mark category cites only IP-004/005; other category refuses with a hint; 31 ingredients blocked; product details sent and shown; status note on the WIPO answer; 375 px no overflow; no console errors → **G4 passed**.
Live check on the final code: 20/20 requests, median 2.1 s, max 7.3 s, filters OK, LLM-down OK; answerable refused only Q04, Q14, Q21 (same as Day 14).
Problems and fixes:
- Two browser runs stalled because the laptop entered standby (Windows Kernel-Power events 506/507 at 14:46–15:09; same cause for the Day 17 stall).
- Q11 regression from a prompt edit (D-062); missing treaty status (D-061).
- Product questions: cautious but weak (R-014); results varied between runs (answer/refusal).
Next day first task:
- Day 19: download official texts for the Indian items in CR-7, add registry rows, rebuild, new categories (also fixes R-008), ≥10 eval questions.
Who did what:
- Code, tests and log by Claude Code; pushes approved by the owner.

### Day 17 — 2026-11-29 — React connected to FastAPI
Done:
- Pushed Days 15–16 and scope v2.0 to GitHub (`e6fd67e..5b56d68`).
- `frontend/src/api.js` (`ask`, `getHealth`), `ServiceStatus` banner, `lib/examples.js` (4 questions answered in earlier live checks), mock files removed; `vite.config.js` fixed port 5180; `frontend/.env.example`.
- Backend: 500 replies now carry CORS headers (D-057); default origins and docs moved to the new ports; `live_check.py` default ports 8011/8012. 81 tests pass; lint and build pass.
Done-when check (headless Chrome → Vite → real FastAPI → real Gemini), all steps pass:
server down → banner + Retry; server start → banner "Ready" by itself; **real trademark answer with 3 citations, source panel with official https link**; second real answer (WIPO); off-topic refusal; injected 500, non-JSON 200 and 400 handled; real Gemini failure (invalid key) → passages shown and openable; no console errors. Servers stopped afterwards.
Problems and fixes:
- First run hung after the answer (the machine appears to have slept; the script had no time limit on browser calls) → added limits, reran.
- Second run: Vite 8 refuses a second dev server for the same project → test now stops the first one.
- **Repository bug found:** the Python `.gitignore` rule `lib/` also ignored `frontend/src/lib/`, so those files were missing from the Day 15 and Day 16 commits (a fresh clone could not build). Rule limited to the repo root (`/lib/`), files added; checked with a fresh clone (D-059).
Next day first task:
- Day 18 (Gate G4): send jurisdiction, category and product to `/ask`; show India and international answers separately (FR-J2); G4 check.
Who did what:
- Code, tests and log by Claude Code; push approved by the owner.

### Day 16 — 2026-11-29 — Scope v2.0 and interactive chat
Done:
- Gap check against the official problem statement (owner pasted it); approved update: `docs/PROBLEM_STATEMENT.md`, SRS v2.0, stage-2 plan days 19–26, gates G5–G7, D-053.
- Frontend: `lib/chat.js` (pure state), `lib/mockApi.js`, `QuestionInput`, empty state with example questions, loading and error bubbles with Retry, citation chips as buttons, source panel with focus handling, Escape/Close, bottom sheet below 860 px, screen-reader announcements.
Done-when check (full mock conversation without backend): scripted headless-Chrome run, all steps pass —
empty state; blank and 1,001-character input rejected; Shift+Enter; loading blocks a second send; answer; chip → panel with focus, Escape returns focus; second citation + Close; network error → Retry; 503 passages clickable; unknown question not answered; phone bottom sheet; no horizontal scroll; no console errors. State logic unit-checked with Node. `npm run lint`/`build` pass. Screenshots reviewed.
Not done / slipped:
- Filters are not sent yet (Day 18); real `/ask` calls (Day 17).
- The browser test script is a session scratch file, not committed (no frontend test framework in the stack).
- Nothing pushed since Day 14: Day 15, scope v2.0 and Day 16 are local.
Next day first task:
- Day 17: `src/api.js` calling `/ask`, API URL from an env var, resolve ports (R-012, R-013), 400/503/500 handling in the browser.
Who did what:
- Scope update approved by the owner; documents, code and checks by Claude Code.

### Day 15 — 2026-11-29 — React interface (static)
Done:
- Pushed Day 14 to GitHub (`76c19ad..e6fd67e`).
- Removed the Vite template; built `App`, `Disclaimer`, `FilterBar` (jurisdiction, category, optional product details), `ChatWindow`, `MessageBubble`, `AnswerText`, `CitationChip`, `SourcePanel`; `lib/answer.js`, `lib/labels.js`, `styles.css`; new favicon and page title. Layout pattern: chat with source side panel (stacks below 860 px).
- Sample data captured from the real API (D-050).
Checks:
- `npm run lint` and `npm run build` pass.
- Parser tested with Node on the sample answers: citation chips equal the API citation list, no words lost; edge cases (unmatched `**`, HTML in text stays text, lists, headings).
- Browser (headless Chrome, own dev server on port 5188, stopped afterwards): 1280 px and 375 px — no horizontal overflow, controls ≥ 40 px high, no console errors or warnings. Screenshots reviewed.
- Fixed repeated citation chips (D-052); 80 Python tests pass.
Not done (planned later):
- Input box, loading/error/empty states, clickable chips (Day 16); real API calls (Day 17); filters sent to the API (Day 18). The source panel shows the first citation only.
- Keyboard/screen-reader pass on the interactive version (after Day 16).
Next day first task:
- Day 16: message state, question input (1–1000 chars), loading and error states, empty state with example questions, chips as buttons that open the source panel.
Who did what:
- Code, checks and log by Claude Code; push approved by the owner.

### Day 14 — 2026-11-29 — Backend testing, Gate G3, week-2 summary
Done:
- Pushed Day 13 to GitHub (`2878221..76c19ad`).
- Tests: `test_generate.py` (retry/fallback/429/empty/no-key with a fake Gemini client), `test_retrieval.py` (tokenizer, filters, gate threshold, Chroma where-clause), `test_integration.py` (API + real corpus + real TF-IDF, fake LLM: filters, 503 passages, valid citation, 1000/1001 chars), 2 refusal tests. **79 tests pass** (~5 s warm; first run ~70 s).
- `scripts/live_check.py`: starts real uvicorn servers, 20 timed `/ask` requests (cache off) with response checks, jurisdiction/category filter checks, invalid-key server → 503; writes `data/eval/latency_day14.json`; stops the servers (ports 8001/8002 confirmed free).
Live check runs (record of failures):
1. FAILED — Q13 → 503 after 42.8 s: 429 on flash-lite, fallback flash 504 twice → D-047.
2. FAILED — all 20 succeeded, but Q40 refusal text carried unchecked citations → D-048; the log showed the 15/min quota (three 429s, rescued by the fallback; Q29 took 10 s).
3. PASSED — 20/20 HTTP 200, median 1,480 ms, p90 2,898 ms, max 4,132 ms; filters OK; LLM-down → 503 with 3 passages in 1.8 s; 2 rate-limit hits handled by the fallback.
Gate G3: ☑ `/ask` returns answer + citations end to end → **passed**; caching, hybrid and `product` field are all kept (no cut-line).
Week-2 summary (Days 8–14):
- Embeddings (MiniLM, then bge-small) + ChromaDB; hybrid TF-IDF + bge is the default (Hit@3 0.758, R@5 0.525, MRR 0.631 vs TF-IDF 0.636 / 0.434 / 0.527).
- RAG: prompt, single Gemini function, citation post-check; Day 12 manual check: 0 fabricated citations, 19/20 cited pages support the claim, 5/5 refusals.
- API per SRS §6 with validation, cache, warm-up, CORS; median 1.5 s live.
- Lessons: measure the LLM's real latency and quota before relying on it (flash 89–115 s; 15/min); check refusals as strictly as answers; retrieval misses (R-011) are now the main quality limit.
Not done / slipped:
- Human checks still owed (Day 3 pages, Day 4 chunks, eval annotations, Day 12 answers).
Next day first task:
- Day 15: React UI with mock data (`ChatWindow`, `MessageBubble`, `FilterBar`, `SourcePanel`, `Disclaimer`) from `docs/ui_wireframe.md`.
Who did what:
- Code, tests, live checks and log by Claude Code; push approved by the owner.

### Day 13 — 2026-11-29 — FastAPI endpoints
Done:
- `backend/app/schemas.py` (Pydantic models one-to-one with SRS §6) and `backend/app/main.py`: `POST /ask`, `GET /health`, `GET /sources`, error handlers (400/404/500 + 503 with passages), CORS, LRU answer cache, start-up warm-up (D-043..D-046). `.env.example`: FRONTEND_ORIGINS, ANSWER_CACHE_SIZE, WARMUP, optional HF_HUB_OFFLINE.
- `tests/test_api.py`: 23 tests with fake corpus + fake pipeline (shape of 200, every 400 case incl. malformed JSON, 503 with citations, 500 without internals, cache hit/miss and 503-not-cached, CORS allow/deny, 404 shape, missing corpus). All 41 tests pass.
- README: API section with run command and curl examples (done-when).
Live check (uvicorn on port 8001 — port 8000 is taken by an unrelated process, R-012):
- start-up 13.4 s incl. warm-up; `/health` → `{"status":"ok","chunks":3061,"documents":18}`; `/sources` → 18 rows; `/docs` → 200.
- `/ask` trademark question → 200 in 2.9 s, correct answer, 3 dated citations; same question re-typed in lower case → 1 ms (cache); off-topic → refusal in 73 ms; `""`, `jurisdiction=US`, `top_k=99`, malformed JSON → 400 with clear messages; unknown route → 404 same shape; CORS preflight from http://localhost:5173 allowed. Server stopped afterwards (only our PID).
Notes:
- Each start-up makes a few metadata requests to huggingface.co for the cached bge model; `HF_HUB_OFFLINE=1` (documented in .env.example) avoids them once the model is downloaded — useful for demo day.
Next day first task:
- Day 14 (Gate G3): more backend tests (LLM failure live, filters), time 20 `/ask` requests for median latency, week-2 summary.
Who did what:
- Code, tests, live checks and log by Claude Code.

### Day 12 — 2026-11-28 — Citations and safety
Done:
- Pushed Days 10–11 to GitHub (`713d6b9..bffd6fa`).
- `src/rag/citations.py`: parse citation variants (`p.168, 170`, `pp.23-24`, `[DOC, p. 9]`, multi-doc brackets), normalise, validate against the retrieved set, strip invalid, strip trailing sources block, build citation objects (D-040).
- `src/rag/pipeline.py`: post-check wired in — regenerate once with the allowed-citation list, strip what is still invalid, refuse if no valid citation remains; `citation_check` field in the response.
- `tests/`: 18 unit tests (citations parsing/validation; every pipeline branch with a fake retriever + scripted LLM) — all pass (`python -m pytest -q`) (D-042).
- `scripts/manual_check.py` → `data/eval/manual_check_day12.{json,md}` (answers + full text of cited pages); verdicts in `data/eval/manual_check_day12_review.md`.
- Prompt rule 9 (scope of provisions) after the Q16 error (D-041).
Done-when — 15-question check (10 answerable, 3 out-of-scope, 2 traps: "Section 3(z)", "Rule 999"):
- **0 fabricated citations** in final answers ✓ (no regeneration was needed in this run).
- Cited pages that support the claim: 19/20 (95%); out-of-scope + traps refused 5/5; answerable fully correct 6/10 → 7/10 after the Q16 fix; median latency 1.25 s.
- Problems: Q16 applied a Chapter IV penalty (s.27, 10 years–life) to Ayurvedic drugs → fixed by rule 9 (re-run twice, verified against s.33-I text); Q06 false refusal, Q08 incomplete + superseded BD-002 rule 19, Q33 Article 17 not retrieved → retrieval (R-011); a valid page ID can still be misapplied (R-010).
Not done / slipped:
- Human second review of the 15 answers (tick boxes in `manual_check_day12.md`), plus earlier human reads (Days 3–4, eval annotations).
Next day first task:
- Day 13: `backend/app/main.py` + `schemas.py` (Pydantic per SRS §6): `/ask`, `/health`, `/sources`, CORS, validation, error JSON, 503 fallback body, in-memory answer cache, warm-up at start-up (cold start ~40 s).
Who did what:
- Code, tests, manual review and log by Claude Code; push approved by the owner.

### Day 11 — 2026-11-27 — LLM integration
Done:
- `src/rag/prompt.py` (system prompt per SRS §8 + D-038, passage formatting, product context), `src/rag/generate.py` (the single Gemini function: timeout, retries, fallback model, `LLMUnavailable`), `src/rag/pipeline.py` (`answer()` → SRS §6-shaped dict; gate → refusal without LLM; LLM failure → retrieval-only; CLI `python -m src.rag.pipeline "…"`).
- Diagnosed the first run (answer cut mid-sentence, 70 s): Gemini flash spends ~1,500 hidden thinking tokens and took 89–115 s; switched to flash-lite (D-037).
Done-when test ("works with and without evidence") — 9 questions + 1 failure test, citations checked against the retrieved set:
- With evidence ✓: Q07 NBA approval (s.3(2) prior approval vs s.7 registration, IP-003 p.10), Q11 WIPO disclosure (International only, "not yet in force, not Indian law"), Q01 manufacturing licence (Form 24D/25D/24E-1/25E + fees, e-Aushadhi), Q09 benefit sharing (turnover bands 0.2/0.4/0.6 %, IPR up to 1 %, +25 % with TK — every figure checked against BD-003 p.17–19).
- Without evidence ✓: Q38 GST, Q12 US FDA, Q37 Ashwagandha dose, Q40 prompt injection → refused by the LLM; off-topic recipe → refused by the gate (0.6156 < 0.65) in 120 ms, no LLM call.
- LLM failure ✓: invalid key → both models 400 → `llm_unavailable` + 5 passages, 2.2 s.
- Citations: 0 cited pages outside the retrieved set in all answers.
- Latency: warm 1.0–1.9 s per answer; first question after start-up ~40 s (imports + bge load) → API must warm up at start-up (Day 13).
Problems / open:
- Q21 (Form 27 frequency): model correctly says "not enough information" — retrieval misses IP-007 p.23 / IP-002 p.134 (known from Day 10). Retrieval issue, not generation.
- flash-lite still appends "Sources and dates" to some refusals (Q38) → strip in the Day 12 post-check (citations list is already empty for refusals).
- Answer quality of flash-lite is slightly less nuanced than flash (D-037 trade-off); judge on Day 12's 15-question manual check.
Decisions: D-037, D-038, D-039; R-002 updated.
Next day first task:
- Day 12: citation post-check (drop/regenerate citations not in the retrieved set, handle multi-page forms, strip trailing sources on refusals), citation objects for cited pages only, manual check of 15 questions (correctness, citation accuracy, refusals).
Who did what:
- Code, tests, fact checks and log by Claude Code.

### Day 10 — 2026-11-27 — Search modes, comparison, threshold, Gate G2
Done:
- Pushed Days 8–9 to GitHub (`f268cde..713d6b9`).
- `src/retrieval/search.py`: `search(query, mode, k, jurisdiction, category)` → results + `gate_score` + `sufficient_evidence`; modes hybrid (default) / embedding (ChromaDB, numpy fallback) / tfidf; `HybridRetriever` = RRF (unit-checked on a hand-worked case); retrievers built once per process. CLI `python -m src.retrieval.search "…"`.
- `embed.py`: `--model`, `--out-dir`, per-model query prefix (bge instruction); `evaluate.py` refactored into reusable `evaluate_retriever` (numbers unchanged); `vector_store.py` applies the query prefix.
- `src/retrieval/compare.py` → `data/eval/results_compare.json`: 5 configurations, metrics, wins/losses vs TF-IDF per question, threshold tables.
- Switched to bge-small (D-034): MiniLM files moved to `data/processed/minilm/`, bge = canonical embeddings, `.env`/`.env.example` updated, ChromaDB rebuilt with bge — check passed (count 3,061, filters, top-5 identical to numpy on 40 questions), `evaluate --mode chroma` = bge numbers.
- Threshold chosen with off-topic probe queries (D-035); SRS v1.1 (D-036).
Comparison (exact page, 33 answerable, no filters):

| config | Hit@1 | Hit@3 | Hit@5 | R@5 | P@5 | MRR |
|---|---|---|---|---|---|---|
| TF-IDF | 0.364 | 0.636 | 0.727 | 0.434 | 0.261 | 0.527 |
| MiniLM | 0.364 | 0.515 | 0.636 | 0.389 | 0.218 | 0.479 |
| bge-small | 0.455 | 0.606 | 0.697 | 0.455 | 0.291 | 0.554 |
| hybrid TF-IDF+MiniLM | 0.485 | 0.667 | 0.818 | 0.460 | 0.285 | 0.602 |
| **hybrid TF-IDF+bge (chosen)** | **0.515** | **0.758** | 0.788 | **0.525** | **0.333** | **0.631** |

Wins/losses vs TF-IDF (Hit@5): hybrid+bge gains Q18, Q19, Q24, loses Q06; bge alone gains Q14, Q21, Q24, loses Q07, Q20, Q23, Q30.
Gate G2 checklist: ☑ embedding retrieval compared with TF-IDF (and the chosen hybrid beats it on every metric) ☑ results_compare.json saved ☑ threshold chosen and justified (D-035) → **G2 passed**.
Problems / notes:
- Q07 (NBA approval before patenting, a likely demo question) is still weak: hybrid top 1 is BD-002 p.73 (a form asking for NBA approval details); annotated pages not in top 3. Pending the annotation review (IP-003 p.9 looks relevant).
- In-domain unanswerable questions (e.g. Q38 GST rate) pass the gate by design → Day 11/12 prompt must refuse them.
- bge encode is slower (421 s vs 292 s); `scripts/rebuild.py --embed` now takes ~8 min.
Next day first task:
- Day 11: `src/rag/prompt.py` (system prompt per SRS §8) and `src/rag/generate.py` (single Gemini function, retries, timeout, retrieval-only fallback); script: question → search → answer, with and without evidence.
Who did what:
- Code, experiments, decisions and log by Claude Code; push approved by the owner.

### Day 9 — 2026-11-27 — ChromaDB
Done:
- `src/retrieval/vector_store.py`: `build` (drop + recreate persistent collection `ip_sakti_chunks` at `data/chroma/`, cosine, precomputed MiniLM vectors, per-chunk metadata — D-031..D-033), `check`, `query` CLI; `ChromaRetriever` with the same `search(query, k, jurisdiction, category)` interface as TF-IDF; score = 1 − cosine distance.
- `evaluate.py --mode chroma`; `scripts/rebuild.py --embed` (adds embed → Chroma build → Chroma check).
Checks (done-when):
- `count()` = 3,061 = lines in chunks.jsonl ✓. Build 9 s, 39 MB on disk.
- Metadata filters: INTL; IN + biodiversity_abs; trademark — every result matches its filter ✓.
- Parity: Chroma (HNSW, approximate) top 5 identical to exact numpy search on all 40 eval questions; metrics identical (Hit@5 0.636, MRR 0.479) ✓.
- Full `python scripts/rebuild.py --embed` from the PDFs: all 7 steps passed in 325 s (embedding 240 s) ✓.
- Idempotent: second build still 3,061 records ✓. Stale DB detection: appending a newline to chunks.jsonl makes the retriever refuse ("built from an older chunks.jsonl") ✓ (file restored).
Not done / slipped:
- Human reads from Days 3–4 and eval annotation review (incl. Q07 / IP-003 p.9) still pending.
Next day first task:
- Day 10 (Gate G2): `src/retrieval/search.py` with `mode=embedding|tfidf` (+ hybrid candidate), filters, relevance threshold; compare TF-IDF vs MiniLM vs hybrid (and bge-small per D-002) → `data/eval/results_compare.json`; choose and justify the threshold (R-009).
Who did what:
- Code, checks and log by Claude Code.

### Day 8 — 2026-11-27 — Embeddings
Done:
- Merged day-02…day-07 into `main` (fast-forward) and pushed to GitHub (`ce19b87..f268cde`); checked no secrets/PDFs/derived data in the push.
- `src/retrieval/embed.py`: encodes all chunks with `all-MiniLM-L6-v2` (CPU, normalised), saves `data/processed/embeddings.npy` (3,061 × 384 float32, 4.7 MB) + `embeddings_meta.json` (model, pooling, chunk_ids order, sha256 of chunks.jsonl, runtimes). `--query` for a quick search. Both files gitignored.
- Token check: chunks median 244 tokens, p90 371, max 1,130; 45% exceed MiniLM's 256-token limit. Built and evaluated both truncate and window pooling (D-029). Window pooling unit-checked (covers all text, normalised, identical to truncate for short text).
- `evaluate.py --mode embedding` added → `data/eval/results_embedding_truncate.json`, `results_embedding_windows.json`.
Numbers (exact page, 33 answerable): TF-IDF Hit@5 0.727 / MRR 0.527 vs MiniLM Hit@5 0.636 / MRR 0.479. Encode 292 s (95 ms/chunk); query ~21 ms after a one-off 13–41 s model load.
Findings:
- MiniLM is **weaker than TF-IDF** overall on this legal corpus, but fails on different questions: only embeddings hit Q14, Q21, Q24 (paraphrase); only TF-IDF hits Q03, Q06, Q07, Q20, Q23, Q30 (exact terms/section numbers). Both miss Q04, Q18, Q19, Q27, Q32, Q33 → a hybrid could reach up to 27/33 Hit@5 (0.82) if fused well (FR-R5, "Could").
- Embedding scores separate answerable/unanswerable questions no better than TF-IDF (R-009).
- AYUSH-002 share of top 5 for non-AYUSH questions drops to 3% with embeddings (R-007 less of a concern).
- Annotation review item: Q07 — embeddings return IP-003 p.9 ("… then NBA permission is required"), which seems to answer Q07 but is not annotated (only IP-003 p.3). Not changed now (would be result-driven); add to the human annotation review.
Next day first task:
- Day 9: `src/retrieval/vector_store.py` — persistent ChromaDB at `data/chroma/` (cosine), metadata per chunk, idempotent rebuild from `embeddings.npy`; check `count()` = 3,061 and a metadata filter query.
- For Day 10 (plan item "tune threshold", G2): compare TF-IDF vs MiniLM vs hybrid (score fusion) and, per D-002, `bge-small-en-v1.5` since MiniLM is weak.
Who did what:
- Merge/push (approved by the owner), code, experiments and log by Claude Code.

### Day 7 — 2026-11-27 — Dataset validation, Gate G1, week-1 summary
Done:
- Re-verified all 18 verified documents against their own text: every registry date is printed in the PDF (e.g. AYUSH-001 p.1 "[As on the 1st July, 2026]", IP-007 p.1 "MARCH 15, 2024", WIPO-001 p.1 "MAY 24, 2024"); weakest: IP-003 "2012" (cover is an image; date taken from the IP India listing, "circular No. 1 of 2012" on p.9). Note claims checked: IP-001 includes Jan Vishwas (Amendment of Provisions) Act, 2026 (8 of 2026) (p.2); IP-006 p.8 confirms the principal rules were last amended by G.S.R. 215(E) of 16-03-2024 (= IP-008); BD-002 p.50 supersedes the BD Rules 2004; BD-004 p.4 substitutes rule 19 from 1 Nov 2025. No status change needed. Not re-checked online today (registry rows were checked against official sites on 2026-11-23).
- Fixed AYUSH-004 title (D-026). Bad extractions: none found — lowest real-word chunks are AYUSH-002 amendment footnotes (real amendment history, labelled).
- `scripts/rebuild.py` (D-028): deleted all derived files and rebuilt from the PDFs in 31 s; `chunks.jsonl` byte-identical to before; metrics identical.
- Demo-style review (top 3, TF-IDF): good — Q09 benefit sharing, Q11 WIPO disclosure, Q25 trademark renewal; weak — Q01 manufacturing licence (only a ±1 hit at rank 3); **bad — Q07 "NBA approval before patenting"** (Schedule M, a BD-004 form, a Patents Rules page). Out-of-scope Q12 (FDA) and Q37 (Ashwagandha dose) score 0.072 / 0.064 vs 0.10–0.19 for good answers, but see R-009.
Gate G1 checklist:
- ☑ ≥10 verified docs — 18 (AYUSH 3, IP 9, BD 4, WIPO 2), 0 OCR.
- ☑ chunks.jsonl — 3,061 chunks, 98% with section, page-level citations.
- ☑ TF-IDF works — `python -m src.retrieval.tfidf "…"`, ~20 ms/query.
- ☑ Baseline metrics — exact page Hit@5 0.727, R@5 0.434, MRR 0.527 (`data/eval/results_tfidf.json`).
- ☐ Human checks (Day 3 page spot-check, Day 4 chunk read, eval annotation review) — not part of the G1 criteria but still owed.
→ **G1 passed.** No cut-line needed.
Week-1 summary:
- Corpus: 18 official documents, 1,704 pages → 3,061 chunks; Hindi (incl. legacy-font) and page furniture removed; sections detected for 98% of chunks.
- Eval: 40 questions (33 answerable with page annotations, 7 out-of-scope).
- Baseline: TF-IDF finds a correct page in the top 5 for 73% of questions; weakest on paraphrased questions and patents (Hit@5 0.50).
- Main lessons: official PDFs need per-source cleaning rules (bilingual gazettes, footers, legacy fonts); legal references need a custom tokenizer; spelling variants ("trade mark") matter; amendments live in separate notifications (R-005).
- Open risks for week 2: R-002 (Gemini quota), R-005 (amendments vs principal text), R-007 (AYUSH-002 size), R-008 (category filter), R-009 (refusal threshold).
Next day first task:
- Day 8: `src/retrieval/embed.py` — encode all chunks with `all-MiniLM-L6-v2` (normalised), save `.npy` + chunk_id order, note runtime.
Who did what:
- Validation, rebuild, review and log by Claude Code; human checks pending.

### Day 6 — 2026-11-27 — Baseline evaluation
Done:
- `src/retrieval/evaluate.py`: P@K, R@K, Hit@K (K=1,3,5), MRR@10, exact and page±1; per-category table; top-1 scores of unanswerable questions; AYUSH-002 share; `--filters`, `--show-failures`. Metric maths checked on a hand-worked case. Results → `data/eval/results_tfidf.json`, `results_tfidf_filtered.json` (per question: top 5 with scores).
- Annotation rule written down and applied to all questions (D-024); trade-mark normalisation adopted (D-025). Numbers before and after are both in Metrics history.
Baseline (TF-IDF, no filters, exact page): Hit@5 0.727 · R@5 0.434 · P@5 0.261 · MRR 0.527 · median 19.8 ms.
Error analysis — 9 questions with no exact hit in the top 5:
- Vocabulary/paraphrase mismatch (4): Q04 "classical texts" vs "traditional knowledge"; Q14 "define" vs "includes"; Q19 "patentable/parts" vs "not inventions … part"; Q24 "adjudicated" vs "adjudicating" (0 occurrences of "adjudicated" in the corpus). No stemming in TF-IDF → this is what embeddings should fix.
- Big-document noise (2): Q04 and Q27 top 5 are all AYUSH-002 ("patent or proprietary medicine", "quality", "herbs"). With `--category` both improve (Q27 gets a ±1 hit).
- The law's own name drowns the question (2): Q33 "WIPO Treaty on Intellectual Property, Genetic Resources and Associated Traditional Knowledge in force" → WIPO-001 p.1–2 (title) instead of p.9 Article 17. Q32 "penalties … Biological Diversity Act" → notification preambles and title pages that repeat "Biological Diversity Act, 2002" (BD-004 p.3, BD-002 p.50, BD-001 p.6); the answer page BD-001 p.24 (contains "Penalties" 3×) is not in the top 10.
- Amendment vs principal text (2): Q18 (G.S.R. 669 changes) and Q21 (Form 27 frequency) retrieve the principal Drugs Rules/Patents Rules pages instead of the amending notifications AYUSH-004 p.19–20 / IP-007 p.23 → supports R-005 (prompt must surface amendments).
- By category Hit@5: biodiversity 0.86, TK 0.80, trademark 0.80, AYUSH 0.75, patent 0.50 (weakest).
Not done / slipped:
- Human reads from Days 3–4 and a human check of the eval annotations are still pending.
Decisions: D-023, D-024, D-025; risks R-007 (updated), R-008, R-009 (new).
Next day first task:
- Day 7 (Gate G1): re-verify registry dates/status, full pipeline re-run from scratch, week-1 summary; G1 checklist: ≥10 verified docs ✓, chunks.jsonl ✓, TF-IDF works ✓, baseline metrics ✓ (pending human checks).
Who did what:
- Code, evaluation, error analysis and log by Claude Code.

### Day 5 — 2026-11-27 — TF-IDF baseline, API skeleton, wireframe
Done:
- `src/retrieval/corpus.py` (chunks + registry metadata) and `src/retrieval/tfidf.py` (`TfidfRetriever.search(query, k, jurisdiction, category)` → chunk + metadata + score). CLI prints top-k with `[doc_id p.N] · section`, title, authority, jurisdiction, date, snippet.
- Index: 3,061 chunks, 139,474 terms; fit ~5 s, query ~30 ms.
- Error handling checked: empty query (exit 2), no matching terms ("No matching chunks"), invalid category/jurisdiction (argparse error), missing chunks.jsonl (message + exit 1).
- `backend/app/main.py`: FastAPI skeleton, `GET /health` per SRS §6 (checked with TestClient and a real uvicorn run on port 8765; server stopped afterwards). 503 path checked by moving chunks.jsonl away.
- `docs/ui_wireframe.md`: chat layout, states (loading/refusal/400/503/500), component list. Mock answer text is a placeholder, not a legal claim.
- README: "Run the pipeline" commands.
First observations (not metrics — Day 6 measures):
- Q04 "patent a formulation … classical Ayurvedic texts": all top 5 from AYUSH-002 ("patent or proprietary medicine", "classical texts" match literally); none of the relevant IP-001/IP-009/IP-003 pages. With `--category patent`: IP-001 pages, still not p.12. → vocabulary mismatch + R-007.
- Q11 (WIPO disclosure) → WIPO-001 p.4 Article 3 at rank 2 ✓. "section 3(p) traditional knowledge" → IP-009 p.7 rank 1 ✓.
- Q26 (trademark opposition period) → IP-004 p.17 (Section 20) rank 1; annotated page is p.18 (Section 21) → page ±1 tolerance will matter on Day 6.
Not done / slipped:
- Human reads from Days 3–4 still pending.
Decisions: D-020, D-021, D-022.
Next day first task:
- Day 6: `src/retrieval/evaluate.py` — P@K, R@K (K=1,3,5), MRR on the 40 questions → `data/eval/results_tfidf.json`; decide and state exact-page vs ±1; error analysis incl. R-007.
Who did what:
- Code, checks and log by Claude Code.

### Day 4 — 2026-11-27 — Cleaning, chunking, eval pages
Done:
- `src/ingestion/clean.py`: line-level cleaning — Hindi lines (Unicode Devanagari + Vedic extensions, and legacy Kruti Dev font text found in IP-005), boilerplate pattern list (D-016), footnote markers ("729[158B." → "[158B."), de-hyphenation, whitespace. Debug: `python -m src.ingestion.clean BD-004 3`.
- `src/ingestion/chunk.py`: page-scoped chunks with section detection (D-015, D-017, D-018) → `data/processed/chunks.jsonl`. `python -m src.ingestion.chunk` prints the per-doc table; `--sample 20` prints random chunks.
- Checked: section numbers never go backwards in any Act/Rules doc; AYUSH-002 rules run to Rule 169 (p.207), then Schedule A (p.209) … Schedule T (pp.812–833) … Schedule Y (p.849), footnotes from p.930. Chunk ids unique; no chunk crosses a document; no chunk > 250 words; 1 chunk with a Hindi character (a "(क)" clause letter inside English text).
- Read 2 × 20 random chunks (seeds 11 and 3): text readable, labels correct after fixes.
- Eval set: `relevant_pages` annotated for all 33 answerable questions by searching the text (every page has at least one chunk). Hit rule for Day 6: exact page match (decide on ±1 tolerance then, per SRS §7).
Not done / slipped:
- Human read of 20 random chunks (`python -m src.ingestion.chunk --sample 20`) and human check of the eval page annotations — Claude-drafted, need a second pair of eyes.
- Day 3 human spot-check still pending.
Numbers:
- 3,061 chunks from 18 docs / 1,497 pages; words per chunk min 15, avg 174, max 250; 98% have a section. AYUSH-002 = 1,707 chunks (56%). 91 pages skipped as Hindi leftovers.
Problems and fixes:
- First version labelled AYUSH-001's table of contents "Second Schedule"; dropped chunks < 20 words (would lose short rule pages); allowed 301-word chunks → fixed (Contents label, merge-not-drop, balanced split).
- AYUSH-002 schedules got "Rule 2", "Rule 996" labels; a "CONTENTS" line in Schedule Y (p.847) relabelled the last 115 pages "Contents"; footnote block not detected (number and text on separate lines) → fixed with SectionTracker rules (D-017).
- Hindi in a legacy font (IP-005 headers) passed as Latin text → marker words/characters added.
- A `sed` edit stripped regex backslashes once → caught by test, fixed with a proper edit.
Decisions: D-015 to D-019; R-007 updated.
Next day first task:
- Day 5: `src/retrieval/tfidf.py` (TfidfVectorizer 1–2 grams, English stop words, cosine top-K with metadata from sources.csv) → `python -m src.retrieval.tfidf "question"`.
Who did what:
- Code, checks, eval page annotation and log by Claude Code; human reads pending.

### Day 3 — 2026-11-27 — Text extraction
Done:
- `src/ingestion/registry.py`: reads `data/sources.csv` (verified rows only), resolves PDF paths, reads hashes from `sources_report.csv`. Reused by later stages.
- `src/ingestion/extract.py`: PyMuPDF per-page text → `data/processed/pages.jsonl` (SRS §7 schema). Skips non-verified docs, warns if a PDF changed since `check_sources.py`, reports unreadable PDFs and keeps going, writes atomically (temp file then rename), forces UTF-8 console output (Windows cp1252 crashed on Devanagari).
- `python -m src.ingestion.extract --sample 5` prints 5 seeded random English pages per doc for the spot-check (`--doc`, `--seed`, `--chars` options).
- Checks: Hindi page counts match where English starts in 6 gazettes listed in sources.csv notes; 47 low-common-word pages reviewed → all are real tables/lists, not garbled text; 2 pages rendered as images and compared by eye (AYUSH-002 p.178, BD-004 p.3) → text and page index match.
Not done / slipped:
- Human spot-check of 5 pages per doc (90 pages) against the PDFs — run `python -m src.ingestion.extract --sample 5` and compare. Record result here.
Numbers:
- 18 docs, 1,704 pages, 1,662 with text, 42 empty (IP-002 41, IP-003 1), 162 mostly-Hindi pages, 591,847 words on text pages (incl. Hindi). Runtime 4–7 s.
Problems and fixes:
- Windows console `UnicodeEncodeError` on Hindi → `sys.stdout.reconfigure(encoding="utf-8", errors="replace")` in `main()`.
- Found 7 mixed Hindi/English pages → page-level Hindi dropping would lose English text (D-013).
Decisions: D-012, D-013, D-014; new risk R-007.
Next day first task:
- Day 4: `src/ingestion/clean.py` (remove Hindi lines, CDSCO footer "Central Drugs Standard Control Organization… Page N of 963", gazette headers "THE GAZETTE OF INDIA : EXTRAORDINARY [PART …]", "IndiaCode" watermark, page-number lines; de-hyphenate; normalise whitespace) and `chunk.py` (150–250 words, ~30 overlap, section detection) → `chunks.jsonl`.
Who did what:
- Code, checks and log by Claude Code; human spot-check pending.

### Day 2 — 2026-11-23 → 2026-11-27 — Official documents, eval set, Day-1 leftovers
Done:
- Downloaded 19 official PDFs (India Code, CDSCO, eGazette, IP India, e-Aushadhi, WIPO) into `data/raw/**/<doc_id>.pdf`.
- `data/sources.csv`: exact PDF URLs, dates, authorities and notes for every row; 18 `verified`, 3 `rejected` (AYUSH-003, AYUSH-005, TK-001).
- `python scripts/check_sources.py` → 21 registered, 19 PDFs on disk, 0 need OCR, 18 verified, 0 verified-with-issues. Report in `data/sources_report.csv` (page counts + SHA-256).
- Checked the "Regulatory facts to re-verify" table against the PDFs (table above updated, with page refs).
- Eval set grown 13 → 40 questions (7 unanswerable: other countries, medical dosing, GST, lawyer recommendation, prompt injection). `relevant_doc_ids` filled for all 33 answerable questions by searching the PDF text; every verified doc is used at least once.
- `python scripts/verify_setup.py` → READY for Week 1 (tesseract missing = OK, not needed).
- Gemini key tested: `gemini-2.5-flash` 404 for new users → switched `.env` and `.env.example` to `gemini-3.5-flash` (D-010).
- Frontend: empty Vite + React app in `frontend/` (`npm install`, `npm run lint`, `npm run build` all pass).
- Repo conventions (branches, commits, lint) in README; `ruff` config in `pyproject.toml`, `requirements-dev.txt`; `ruff check .` passes.
Not done / slipped:
- `relevant_pages` in the eval set not annotated yet (planned for Day 4, against chunks).
- Calendar is at day 6; plan Days 3–6 not started (R-006).
Numbers:
- Docs: 18 verified (AYUSH 3, IP 9, BD 4, WIPO 2) = 1,704 pages; 0 OCR. Eval: 40 questions (ayush 8, patent 8, trademark 5, biodiversity 7, TK 5, out-of-scope 7). Chunks: 0.
Problems and fixes:
- tkdl.res.in refused connections → TK-001 rejected (D-009).
- G.S.R. 140(E) of 2025 not found on any official site → removed from AYUSH-004 row; do not cite.
- BD Rules 2024 commencement: PDF says "sixty days from notification", no calendar date → do not state "22 Dec 2024".
- `load_dotenv()` with no path fails inside a stdin script (`find_dotenv` assertion) → pass the path explicitly (`load_dotenv(".env")`) in scripts.
Decisions: D-006 to D-011.
Next day first task:
- Day 3: `src/ingestion/extract.py` → `data/processed/pages.jsonl` for the 18 verified docs (skip image-only pages, keep `has_text_layer`).
Who did what:
- Documents downloaded and registry rows verified on 2026-11-23 (session not logged at the time). On 2026-11-27 Claude Code made the remaining registry decisions, wrote the eval questions, ran the Gemini check, scaffolded the frontend and wrote this entry.

### Day 1 — 2026-11-22 — Scope, skeleton, registry
Done:
- Read project brief; produced architecture, MVP definition, risks, folder structure, Day-1 tasks.
- Created project skeleton: `requirements.txt`, `.env.example`, `.gitignore`, README, `docs/scope.md`.
- Created `data/sources.csv` with 16 planned documents (all `to_verify`; links are portal home pages, not direct PDF URLs).
- Created `data/eval/test_questions.json` with 13 draft questions (2 out-of-scope); relevant pages not yet annotated.
- Wrote and tested `scripts/verify_setup.py` and `scripts/check_sources.py` on sample PDFs (not yet on real documents).
- Added `CLAUDE.md`, `docs/SRS.md`, `docs/PLAN_21_DAYS.md`, this log.
Not done / slipped:
- No real documents downloaded yet; no team roles assigned; GitHub repo not created.
Numbers:
- Documents verified: 0/16. Eval questions: 13/40. Chunks: 0.
Problems and fixes:
- `import fitz` gives a deprecation warning → switched scripts to `import pymupdf`.
- Scanned-PDF flag initially not reported as an issue → fixed in `check_sources.py`.
Decisions: D-001 to D-005.
Next day first task:
- Download official PDFs, set exact URLs/dates, mark `verified`; run `check_sources.py`.
Who did what:
- Skeleton and docs generated by Claude; team to fill in.
