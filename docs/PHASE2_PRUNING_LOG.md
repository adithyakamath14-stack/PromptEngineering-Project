# PHASE 2 LOG (v2): Token reduction with context pruning and a semantic cache
Project: IP-SAKTI Sahayak (SIH26045) · Phase 2 · Written 2026-12-15
**Replaces** the earlier `PHASE2_LOCAL_FIRST_LOG.md` (local Qwen/Ollama plan). That plan was dropped before testing: a local chat model was judged too heavy for our laptops.

> For Claude Code: read this whole file before writing code. It is the brief for Days 27–31.
> Also read `CLAUDE.md`, `docs/SRS.md` (v2.0), `docs/PROJECT_LOG.md` and `docs/RESULTS.md`.
> Check every file name and function named below against the real repo. If something differs, follow the repo and record the difference in §10. Do not invent code that "should" exist.

---

## 1. Why this phase exists

The professor's feedback on the finished app (Days 1–25):
- A general AI assistant has a much bigger knowledge base than our 35 documents and may answer better.
- We need something that sets us apart: **reduce token usage** and **use Hugging Face models**.

First attempt (dropped before testing): run a local chat model (Qwen3 via Ollama). **Judged too heavy for our laptops.**

**New approach:** keep Gemini for writing answers, but **send it far fewer tokens**:
1. A **semantic cache**: repeated or paraphrased questions get earlier answers. 0 tokens, no LLM call.
2. **Context pruning** with the Hugging Face embedding model we already use for retrieval, **`BAAI/bge-small-en-v1.5`** (MIT licence): each sentence of the retrieved passages is scored against the question, and sentences that don't help are removed before the passages are sent to Gemini, under legal safety rules (§5.2). No new model, no download.
3. ~~Provence~~ was considered and **dropped** before use: its licence file is more restrictive than expected (D-P2-06, §2).

Pitch for the slides:
> *"IP-SAKTI sends the cloud LLM only the sentences that matter, chosen with a Hugging Face embedding model under legal safety rules, and reuses earlier answers when a question is repeated. Answers keep their page citations, with fewer cloud tokens than a standard RAG chatbot."*

We must prove this with measured numbers on our existing 81-question evaluation set.

---

## 2. About Provence (checked on its Hugging Face model card, 2026-12-15): NOT USED (D-P2-06)

Kept for the record. On 2026-12-15 the pinned revision's `Provence_LICENSE.txt` turned out to be CC BY-NC-ND 4.0 with added conditions (outputs count as Adapted Material; any use outside a virtual test environment counts as commercial advantage). The owner chose embed-mode pruning only.

| Item | Value |
|---|---|
| Model | `naver/provence-reranker-debertav3-v1` (paper: ICLR 2025, arXiv 2501.16214) |
| Size | 430M parameters (DeBERTa-v3-large); about 1.7 GB of memory in fp32 |
| Input limit | 512 tokens per (question + passage), so our ~200-word chunks fit |
| Language | English only; Hindi questions are already translated to English in our pipeline |
| Use | `AutoModel.from_pretrained(..., trust_remote_code=True)`, then `provence.process(question, context)`; needs `nltk` + `punkt_tab` |
| Batch | a list of questions and a list of context lists; `batch_size` defaults to 32 |
| Output | `pruned_context` (irrelevant sentences removed) and `reranking_score` |
| Threshold | 0.1 by default (conservative); 0.5 for more compression |
| CPU speed | **not stated on the card: we must measure it (Day 27)** |
| Licence | **non-commercial** (the card shows CC BY-NC-ND 4.0 / CC BY-NC 4.0 inconsistently; check the LICENSE file). OK for an academic demo; state it in the README; do not modify or redistribute the weights. |
| Multilingual version | `naver/xprovence-reranker-bgem3-v1` is larger; not needed for MVP |

`trust_remote_code=True` runs code from the model repo. **Pin a specific revision (commit hash)** when loading, and read the remote code once before first use.

---

## 3. Decisions

| # | Decision | Reason |
|---|---|---|
| D-P2-01 | Drop the local chat model (Qwen/Ollama) plan | Dropped before testing; judged too heavy for our laptops |
| D-P2-02 | Add context pruning before Gemini: modes `off`, `embed` | Professor asked for fewer tokens + Hugging Face models; `embed` uses bge-small (Hugging Face, MIT) |
| D-P2-03 | Add a legal-aware semantic cache | Zero-token answers for repeats, without mixing up different sections |
| D-P2-04 | Everything behind flags, default off (`PRUNE_MODE=off`, `SEMCACHE=false`) | Day-25 results and all tests (403 Python, 46 frontend) stay valid |
| D-P2-05 | No new dependencies (no `nltk`): sentences are split with our own regex splitter | `embed` mode needs only sentence-transformers, already installed |
| D-P2-06 | Provence dropped: licence restrictive. Embed-mode pruning only (bge-small-en-v1.5, already used for retrieval, MIT, from Hugging Face) | No new download, no licence risk (owner, 2026-12-15) |

---

## 4. Before starting

1. Commit the uncommitted branch `feature/category-carousel-login` (Day 26 extras), or ask the user what to do with it.
2. Create a branch: `feature/pruning`.
3. Day 26 (deployment, demo video, slides) is still pending; Phase 2 does not replace it.

---

## 5. Design

### 5.1 Flow
```
Question (+ jurisdiction, category, language)
  → [1] Semantic cache ─ hit → return cached answer (route="cache", 0 tokens)
  → retrieval (unchanged: hybrid TF-IDF + bge, relevance gate)
  → [2] Pruner (PRUNE_MODE=off|embed): keep only useful sentences of each passage
        - each passage keeps its doc_id, page, section
        - a passage pruned to nothing is dropped
  → Gemini with the SAME system prompt, but pruned passages
  → citation post-check (unchanged). Allowed pages = pages of the passages actually sent.
  → store in the semantic cache (only answers that passed the post-check)
```

### 5.2 Pruner: `src/rag/prune.py`
One function used by the pipeline: `prune(question, passages, mode) -> (passages, stats)`.
- `off`: return passages unchanged (Day-25 behaviour).
- `embed`: split each passage into sentences (regex splitter: on ". ", "; " and line breaks, not after "Sec.", "No.", "e.g.", "i.e.", "viz.", "cl.", "r.", "s.", inside numbers like "3.1", or after clause labels like "(a)"); score each with bge-small cosine similarity to the question; keep sentences above a threshold, plus the best sentence of each passage. No new model.
- **Legal safety rules (our own twist, applied in all modes):**
  - Never remove a sentence that starts or contains a proviso or exception: "Provided that", "provided further", "subject to", "except", "unless", "notwithstanding", "Explanation". These carry the conditions our Day-25 review found being dropped.
  - Keep the section/rule heading line of a passage.
  - Keep sentences with numbers that match numbers in the question.
  - If pruning removes more than a set share (e.g. 90%) of all text for a question, send the unpruned passages instead (a safety valve).
  - Added 2026-12-15: keep list items "(b) …; (c) …" that follow a kept sentence (cutting the conditions of EU-001 Article 16a made Gemini refuse Q36).
- Keep sentence order inside a passage. Join kept sentences with " … " so the model can see text was cut.
- `stats`: tokens before, tokens after, sentences kept/removed, pruning time in ms.
- The bge-small model is the one the retriever already loaded (no second copy).

### 5.3 "Prune then widen" — MEASURED ONLY (2026-12-15, `scripts/widen_check.py`), not in the app; see PROJECT_LOG
Pruning frees up space. Try retrieving **more** passages (e.g. top-10 instead of top-5) and pruning them, so Gemini sees **more pages for the same or fewer tokens**. This targets our Day-25 weakness: most false refusals came from retrieval misses and missing neighbouring pages. Setting: `PRUNE_WIDEN_K` (default = current top_k).

### 5.4 Semantic cache: `src/rag/semantic_cache.py`
- Key: bge embedding of the question (reuse the existing model).
- A hit needs ALL of:
  - cosine ≥ threshold (start at 0.92; tune on a paraphrase set);
  - identical **legal references** found by regex (`Section 3(p)`, `Rule 158B`, `Article 17`, `Schedule T`, Form numbers);
  - identical numbers in the question;
  - same jurisdiction, category, language, mode and PRUNE_MODE.
- Store the index version with each entry; clear the cache on rebuild.
- In memory, size limit, extends the existing exact-match cache.
- Never cache LLM failures (503) or answers that failed the post-check.

### 5.5 Token counting
Use the real numbers Gemini reports (prompt and output token counts in the response's usage metadata: check the exact field names in `google-genai`). For pruning stats before the call, use Gemini's token-count call, or a fixed estimate method used the same way for all settings. State which in the results.

### 5.6 Config (`.env.example`)
```
PRUNE_MODE=off             # off | embed
PRUNE_EMBED_THRESHOLD=0.7  # chosen 2026-12-15: 0.3-0.5 cut almost nothing, 0.75 lost an answer (Q36)
PRUNE_MAX_CUT=0.9          # safety valve: send everything if more would be cut
SEMCACHE=false
SEMCACHE_THRESHOLD=0.92
SEMCACHE_MAX=500
```

### 5.7 API and UI (additive only; update SRS to v2.1 first)
- Built (SRS v2.1, D-107): `/ask` has `tokens` `{prompt, prompt_before_pruning}` only when pruning ran, and `cache` `{kind: "semantic", similarity}` only on a semantic-cache hit; both are absent otherwise, so the Day-25 response is unchanged. (`route` and `prune_mode` were not added.)
- Citation objects may add `kept_sentences` (the text Gemini actually saw).
- UI:
  - A small line under each answer: "Context reduced 1,840 → 610 tokens (−67%)" or "From cache: 0 tokens".
  - In the source panel, show the sentences that were **sent** in normal text and the **removed** ones greyed out. This makes pruning visible in the demo and keeps it honest.
  - A session counter: "Cloud tokens saved so far".

---

## 6. Day plan

| Day | Work | Done when |
|---|---|---|
| **27 — Trial of embed pruning** | `scripts/prune_spike.py`: take 15 eval questions (mixed categories, 2 unanswerable); run real retrieval; prune with `embed` at several thresholds; print per question: tokens before/after, pruning time. Then send unpruned and pruned passages to Gemini for those 15 and run the existing post-check. | A table recorded in §11: seconds per question, % tokens cut, answers still valid. **Go / no-go made (§7).** |
| **28 — Pruner module** | `src/rag/prune.py` with modes, legal safety rules, safety valve and fallback; wire into the pipeline behind `PRUNE_MODE`. Tests with a **fake** encoder (no model, no Gemini in tests): provisos are kept; empty passages are dropped; allowed citation pages = sent pages; the valve works; `off` = unchanged. | All old and new tests pass; `PRUNE_MODE=off` reproduces Day 25. |
| **29 — Semantic cache** | `src/rag/semantic_cache.py` + tests: paraphrase hits; different section number misses; different jurisdiction misses; clears on rebuild. Write ~30 paraphrase pairs from eval questions ourselves (not with an LLM). | Tests pass; threshold chosen and justified in §10. |
| **30 — Evaluation** | `scripts/eval_pruning.py` runs all 81 questions in each setting (§8) and a paraphrase pass for the cache. Re-read the same 27 answers from the Day-25 manual check under the best setting. Mind the Gemini free-tier quota (500 requests/day/model): spread runs over two days or use the backup model as on Day 25. | Results saved to `docs/RESULTS.md` (new section) and `data/eval/results_pruning.json`. |
| **31 — UI, docs, demo** | Token line, source-panel greyed-out sentences, saved-tokens counter; SRS v2.1; README (bge-small credit and how to switch pruning on); slides with the results table. | Demo shows one cached answer and one pruned answer with visible removed sentences. |

---

## 7. Go / no-go (end of Day 27)

- **Embed pruning is GO** if it cuts at least 25% of prompt tokens and the trial answers are no worse than Day 25 (same refusals, valid citations).
- Otherwise use a more conservative threshold, and log the result.

---

## 8. Results table to produce (Day 30)

| Setting | Prompt tokens / question (median) | Change vs Day 25 | Answerable answered (/71) | Unanswerable refused (/10) | Invalid citations | Manual check (/27) | Median time |
|---|---|---|---|---|---|---|---|
| Day 25 (no pruning, backup model, as recorded) | not recorded | — | 64 | 10 | 0 | 15 correct, 6 partly, 3 wrong, 3 wrongly refused | 2.4–2.6 s |
| off, main model, re-run 2026-12-15 | 2,398 | baseline | 59 | 10 | 4 first answers (regenerated) | not done | 2.9 s |
| `embed` pruning, threshold 0.7 | 2,088 | −15.4% per request (−18.1% total) | 61 (Q04 new and wrong, Q63 new and right) | 10 | 1 first answer | not done | 5.1 s |
| `embed` 0.75 / 0.8 at top-5 | not run on 81 (0.75 lost Q36 in the trial) | | | | | | |
| best + widen (top-10, 0.8) | 3,067 | +26.5% per request (+24.4% total) | 65 (Q32 outdated, Q04 still refused) | **9** (Q12 answered) | 3 first answers, 1 citation removed | not done | 7.8 s |
| + semantic cache (paraphrase pass) | 0 on hits | | not run (paraphrases not written) | | | | |

Full results and notes: docs/RESULTS.md section 9.

Also report: the cache hit rate on paraphrases and wrong hits (target 0); how often the safety valve fired; how often a proviso was kept that the model would otherwise have removed.
**Report what we measure, even if a setting is worse.** Do not quote numbers from papers or repos as our results.

---

## 9. Rules (in addition to CLAUDE.md)

1. Pruning must never change `doc_id`, page or section of a passage. Citations still point to real pages.
2. The prompt, the citation post-check and the refusal rules stay the same; only the passage text is shorter.
3. Do not cache failed or 503 answers.
4. Tests must not load models or call Gemini (use fakes, like the existing fake LLM).
5. No Provence anywhere (D-P2-06); no new model downloads.
6. Credit bge-small-en-v1.5 (BAAI, MIT licence) in the README and the slides.
7. Update `docs/PROJECT_LOG.md` and §10 at the end of every session.

---

## 10. Risks

| Risk | Mitigation |
|---|---|
| Pruning removes a condition or exception | Proviso protection rule; safety valve; compare the 27 manual answers |
| Removing text makes Gemini refuse more often | Measure refusals per setting; try a conservative threshold first; "widen" option |
| Cache returns an answer to a different legal question | Exact match on legal references, numbers, jurisdiction, language; tests |
| Gemini quota during evaluation | Spread over two days; backup model; reuse cached retrieval |
| Tuning on the same 81 questions inflates results | Tune on ~40, report on the rest, or say clearly that it was tuned on the same set |

---

## 11. Log (fill in as you go)

### Status
| Item | Value |
|---|---|
| Phase 2 | reduced scope done 2026-12-15 (pruning, token line, semantic cache); full evaluation, widen, greyed-out sentences not done |
| Branch | feature/pruning |
| Embed pruning go / no-go | NO-GO on the 25% target (15.6% per request); kept as an option at the conservative threshold (§7) |
| Main pruning mode | `embed` (D-P2-06), off by default |
| Embed threshold / s per question | 0.7 / about 1.0–1.6 s of pruning on a laptop CPU |
| Median prompt tokens: off → embed (20-question check) | 2,458 → 2,072 (Gemini's count) |
| Cache threshold / paraphrase hit rate | 0.92 / not measured (paraphrases not yet written by the team) |

### Daily entries
```
### Day N — YYYY-MM-DD — <theme>
Done:
Not done / slipped:
Numbers:
Problems and fixes:
Decisions:
Next first task:
```

### Differences between the brief and the repository (checked 2026-12-15)
| Brief | Repository | What we do |
|---|---|---|
| Token counts from Gemini | `generate()` returns text only; Day 25 recorded no token numbers | Record `usage_metadata.prompt_token_count`, `candidates_token_count`, `thoughts_token_count`, `total_token_count` (google-genai 3.6.1) per call; measure the Day-25 baseline again with `PRUNE_MODE=off` |
| Day 25 = 2.4–2.6 s | All Day 25 answers came from the backup model `gemini-3.1-flash-lite`; 2.4 s is the main-model live check | Label the baseline accordingly |
| Allowed pages = pages sent | `citations.check(text, retrieved)` allows the pages of the list it is given; `citation_objects()` takes the snippet from `r["text"]` | Pass only the passages sent; keep the original text and put the kept sentences in a separate field |
| Keep the heading line | Chunk text is one line (cleaning joins lines); the section is metadata printed in the passage header, which pruning never touches | Header covers it |
| — | Companion passages (D-090) are added for a condition | Exempt them from pruning |
| Semantic cache keyed on mode | Exact answer cache keys on request fields only | Add `PRUNE_MODE` to the semantic-cache context |
| `eval_pruning.py` | Day 25 answers came from `scripts/eval_confidence.py` | New script as in the brief |
| `nltk` | Not installed | Not needed: own regex sentence splitter (D-P2-05) |
| route `cache` \| `llm` | Relevance-gate refusals use no model | Decide on Day 28 |

### Day 27 (first start) — 2026-12-15 — Provence review, stopped before any download
Done:
- Branch `feature/pruning` from `8fb0ba4`; old Qwen/Ollama work left only on the local branch `feature/local-first`.
- Provence pinned to revision `ef49e233e3c6e50efc476c68f1390f8a63add4d4` (last changed 2025-09-26; weights `model.safetensors` 1,740 MB, fp32).
- `Provence_LICENSE.txt` and `modeling_provence.py` read at that revision.
Findings (stop conditions):
- **Licence differs from the brief.** The model is under CC BY-NC-ND 4.0 with two added conditions: (A) "Adapted Material" includes any output produced using Provence; (B) "commercial advantage" includes any use other than in a virtual test environment, e.g. in any system or service, even with no money involved. The file also names CC BY-NC-SA in two places. The brief assumed "OK for an academic demo".
- **Remote code:** no shell commands, no file writes, no direct network calls, no `nltk.download`. But `Provence.__init__` loads its tokenizer with `AutoTokenizer.from_pretrained(config._name_or_path)`, i.e. from the Hub by repository name **without our pinned revision** (a network call to the latest version). Fix if used: load from a local snapshot of the pinned revision with `HF_HUB_OFFLINE=1`.
Numbers:
- Gemini calls: 0. Nothing downloaded except four small text files (licence, code, config, card).

### 2026-12-15 — Reduced scope: embed pruning, quick check, token line, semantic cache
Done (details and all numbers in docs/PROJECT_LOG.md, two Phase 2 entries of 2026-12-15):
- `src/rag/prune.py` with the regex splitter and the safety rules of §5.2 (plus list items), in the pipeline behind `PRUNE_MODE`; `scripts/measure_pruning.py` (81 questions, local estimate); `scripts/quick_check_pruning.py` (20 questions with Gemini).
- `tokens` in `/ask` and the "Context: X → Y tokens (−Z%)" line; "tokens saved this session" in the Ask page.
- `src/rag/semantic_cache.py` behind `SEMCACHE`; `scripts/tune_semcache.py`.
Numbers:
- Estimate, 81 questions: median cut 0.0% / 0.0% / 2.7% / 8.7% / 16.2% / 19.0% at 0.3 / 0.4 / 0.5 / 0.6 / 0.7 / 0.75; valve fired once (Q37).
- Gemini, 20 questions, off vs 0.7: same answered/refused (14/16, 4/4); invalid first citations 2 vs 0; prompt tokens −15.6% per request (−22.8% in total, regenerations included); median time 5.6 s vs 6.9 s.
- Cache: 0 false hits from 0.90 on 3,240 pairs of different questions; "Section 3(j)" vs "3(p)" scored 0.954 and missed only because legal references must match.
Not done: full 81-question Gemini evaluation and §8 table, "prune then widen", greyed-out removed sentences, paraphrase hit rate (team to write `data/eval/paraphrases.csv`), manual re-read of the 27 Day-25 answers, slides.
