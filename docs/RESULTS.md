# Final results (plan Day 25, 2026-11-30)

Corpus: 35 official documents (26 Indian, 9 international), 4,440 passages. Every figure below comes from a script
and a file in `data/eval/`. **Questions, relevant pages and verdicts were prepared by the project (largely by Claude
Code); no outside or regulatory expert has checked them.**

## 1. Finding the right page (71 answerable questions, exact page, no filters)

| Method | Hit@1 | Hit@3 | Hit@5 | Recall@1 | Recall@3 | Recall@5 | P@1 | P@3 | P@5 | MRR |
|---|---|---|---|---|---|---|---|---|---|---|
| Keywords (TF-IDF) | 0.338 | 0.592 | 0.690 | 0.205 | 0.394 | 0.501 | 0.338 | 0.258 | 0.228 | 0.496 |
| Meaning (bge-small embeddings) | 0.563 | 0.704 | 0.775 | 0.376 | 0.505 | 0.561 | 0.563 | 0.362 | 0.270 | 0.646 |
| **Combined (used by the app)** | 0.521 | 0.732 | **0.859** | 0.323 | 0.520 | **0.654** | 0.521 | 0.357 | 0.296 | **0.652** |

Source: `results_compare.json` (`python -m src.retrieval.compare`). The right page is among the first five for 86 in
100 questions; for about 1 in 7 it is not.

## 2. Answers to all 81 questions (backup model)

| Measure | Result |
|---|---|
| Answerable questions answered | 64 / 71 (90%), all citing a relevant document |
| Out-of-scope questions refused | 10 / 10 (NFR-3 target ≥ 80%: met) |
| Citations to a page that was not retrieved | 0 in final answers |
| Answerable questions refused | Q04, Q06, Q14, Q21, Q27, Q32, Q42 |
| Time per answer (79 questions) | median 2.6 s, 90th percentile 23 s, longest 55 s |

Source: `answers_day25.json` (`python scripts/eval_confidence.py`). Two further questions took 7 and 17 minutes
because the laptop went into standby; they are left out of the timing. The run mixed in re-asked questions after
fixes (D-090). Day 22, main model, earlier index: 61 / 71 answered, 10 / 10 refused; the two runs differ in model, so
the change is not credited to any one fix.

**Response time (NFR-1, median < 6 s): met.** Main-model live check on 2026-11-30: 20 / 20 requests, median 2.4 s,
90th percentile 10.9 s (`latency_day14.json`).

## 3. Manual reading of 27 answers (backup model)

| Fully correct or correct refusal | Partly correct | Wrong | Wrong refusal | Cited pages supporting their sentence |
|---|---|---|---|---|
| 15 | 6 | 3 | 3 | **40 / 41 (98%)** (NFR-2 target ≥ 85%: met) |

Verdicts and causes: `manual_check_day25_review.md`. A supported citation does not mean a complete answer: all three
causes of the faults (a page retrieved only in part, a condition printed on another page, a table that lost its
columns) pass the citation check.

## 4. Support rating shown to users (answerable questions)

| Rating | Answers | At least one cited page is an expected page | Every cited page is expected |
|---|---|---|---|
| High | 19 | 19 | 14 |
| Medium | 26 | 24 | 2 |
| Low | 19 | 19 | 10 |

Only "high" stands out, and Q03 (rated high) was wrong. **The rating is not a measure of correctness.**

## 5. Guided flows (no language model)

| Check | Result |
|---|---|
| Classification test products | 20 / 20 expected outcome: 13 classified, 7 "cannot determine" |
| Rules whose quoted words are on the cited page | classification 41 / 41, benefit sharing 24 / 24 |

## 6. Hindi (14 questions, backup model)

| Measure | Result |
|---|---|
| Answerable questions answered | 12 / 12 |
| Answers citing a relevant document / an expected page | 12 / 12 |
| Hindi translations that kept every citation and number | 11 / 12 |
| Out-of-scope questions refused | 2 / 2 |
| Time per question | median 12 s, longest 103 s |

Source: `hindi_day25.json` (`python scripts/eval_hindi.py`). Shown in English because the translation failed its checks: H08. H01 counts as answered but says the trade mark period is not in the documents (it is: IP-004 p.19), so 11 / 12 gave the substance. Times include any laptop standby. The wording has not been read by a Hindi speaker.

## 7. Software checks

| Check | Result |
|---|---|
| Python tests, lint, web build | 198 passed; clean |
| Browser bug bash (17 checks: keyboard, input limits, injection, source panel, outage, server restart, 320 and 375 px) | 17 / 17; one cosmetic fault found and fixed |
| Privacy checks on the live server logs and audit log (2026-11-30) | no question or key found |

## 9. Phase 2: fewer Gemini tokens (main model, 2026-12-15)

All 81 questions, three settings asked one after the other per question with gemini-3.5-flash-lite (`scripts/eval_pruning.py`, `data/eval/results_pruning.json`; 243 answers, 251 requests, 0 errors, no fallback). Tokens are Gemini's own `prompt_token_count`.

| Setting | Prompt tokens / question (median, first request) | Change vs off | Answerable answered (/71) | Unanswerable refused (/10) | First answer had an invalid citation | Median time |
|---|---|---|---|---|---|---|
| Day 25 as recorded (backup model gemini-3.1-flash-lite) | not recorded | — | 64 | 10 | — | 2.4–2.6 s |
| off: top-5, no pruning (main model, today) | 2,398 | — | 59 | 10 | 4 | 2.9 s |
| embed 0.7: top-5, pruned | 2,088 | −15.4% per request, −18.1% in total | 61 | 10 | 1 | 5.1 s (pruning 2.0 s) |
| widen: top-10, pruned at 0.8 | 3,067 | +26.5% per request, +24.4% in total | 65 | **9** | 3 (1 citation removed) | 7.8 s (pruning 4.2 s) |
| + semantic cache (paraphrase pass) | — | — | not run: paraphrases not yet written by the team | | | |

- **embed 0.7** answered every question that off answered, plus two: Q63 (advertising: correct, cites the annotated ADV-001 p.4) and Q04 (patenting a classical formulation: **wrong**, it answers from the drugs-law definition of "patent or proprietary medicine", AYUSH-001 p.8, not from patent law). Right document 60 of 61; annotated page 60.
- **widen** answered every question that off answered, plus seven: Q06, Q14, Q21, Q52 (annotated pages cited), Q56 (right document, pages 7 and 9, not the annotated page 6), Q32 (**outdated** penalties from a 2012 guideline; the amended Act, BD-001 p.24, says one lakh to fifty lakh rupees) and Q12 (**out of scope, should be refused**: answered from the FDA new-drug guidance US-001 p.8 for a question about supplements).
- off today answers 59 of 71 against 64 on Day 25: the model differs (Day 25 used the backup model); pruning is compared with off, not with Day 25.
- Pruning time is 2.0 s (top-5) and 4.2 s (top-10) median on the laptop CPU, which is most of the slower times.
- Not done: the manual re-read of the 27 Day-25 answers under pruning; the cache paraphrase pass.

### Semantic cache validation (no Gemini, real bge model, 2026-12-15)

Chart: `docs/img/semcache_validation.svg` (PNG for slides: `docs/img/semcache_validation.png`). Data:
`data/eval/semcache_threshold.json` (`python scripts/tune_semcache.py`, then `python scripts/plot_semcache.py`).
A pair gets a reused answer only if similarity >= 0.92 AND the same sections, rules, forms and numbers.

| Pairs | Count | Highest similarity | Reused at 0.92 |
|---|---|---|---|
| Different evaluation questions (must not be reused) | 3,239 | 0.891 (Q36 / Q77) | **0** |
| Same meaning in the evaluation set (Q38 / Q66, GST rate) | 1 | 0.960 | 1 |
| Differ only in the provision or a number (written by Claude; must not be reused) | 11 | 0.957 | **0**: 7 blocked by the section/number rule, 4 below 0.92 |
| Demo rewordings (written by Claude; illustration, not a hit rate) | 6 | 0.994 | 5 ("What is the TKDL…" scored 0.712 and is asked again) |

| Threshold | 0.80 | 0.83 | 0.86 | 0.88 | 0.90 | 0.92 | 0.96 |
|---|---|---|---|---|---|---|---|
| False hits, with the section/number rule | 17 | 4 | 2 | 1 | 0 | 0 | 0 |
| False hits, similarity only | 19 | 4 | 2 | 1 | 0 | 0 | 0 |
| Same-meaning pairs reused | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 | 0 / 1 |

- Seven of the eleven guard pairs score 0.926–0.957: on similarity alone they would get each other's answer
  ("Section 3(p)" vs "3(j)", "Rule 24B" vs "24C", "Form 24D" vs "25D", "10 years" vs "15/20 years",
  "Patents (Amendment) Rules, 2024" vs "(Second Amendment) Rules, 2024", i.e. IP-007 vs IP-008).
- **Gap found and fixed (2026-12-15):** ordinals were invisible to the rule. "First Schedule" vs "Second Schedule"
  (0.905) was stopped only by the threshold, and "(Amendment)" vs "(Second Amendment) Rules, 2024" (0.955) would
  have been **reused**. The rule now reads first … twelfth and 1st, 2nd … before schedule, chapter, part, proviso,
  explanation, appendix, annex and amendment; "First Schedule" and "Schedule I" are kept apart (a safe miss).
- The hit rate on real rewordings is not measured: `data/eval/paraphrases.csv` must be written by the team.

## 8. Not tested

- Penalty and eligibility questions, and the Day 25 answers, on the **main** model (daily quota exhausted).
- Any Hindi wording by a Hindi speaker; any answer or rule by a regulatory expert.
- Load (many users at once); deployment behind HTTPS or a proxy; other browsers than Chrome.
