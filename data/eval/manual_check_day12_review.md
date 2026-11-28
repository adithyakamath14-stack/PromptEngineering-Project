# Day 12 manual check — reviewer verdicts (2026-11-28)

Run: `python scripts/manual_check.py` (answers + full text of every cited page in `manual_check_day12.md`).
Model `gemini-3.5-flash-lite`, hybrid retrieval (TF-IDF + bge-small), k = 5. Reviewer: Claude Code, checking each
claim against the cited page text. **A human second review is still needed** (tick the boxes in `manual_check_day12.md`).

| ID | Expected | Behaviour | Correct | Cited pages supporting the claim | Notes |
|---|---|---|---|---|---|
| Q01 | answer | answered | Y | 2/2 | Form 24D via e-Aushadhi (p.168); Form 25D within 2 months, Form 24E-1 ₹5,000 (p.170) — checked |
| Q02 | answer | answered | Y | 3/3 | Schedule T purpose/manual/Vaidya–Hakeem exemption (p.811; chunk labelled "Schedule S" because Schedule T starts mid-page); Form 26E-1 (p.171) |
| Q03 | answer | answered | Y | 1/1 | Rule 158B table: "pilot study as per relevant protocol" (p.180); brief but correct |
| Q05 | answer | answered | Y | 4/4 | s.10(4)(d)(ii)(D) (IP-001 p.15); s.25(1)(j) (p.23); refusal u/s 15, opposition, revocation (IP-009 p.8); Form-1 declaration (IP-003 p.9) |
| Q06 | answer | **refused** | N | – | False refusal: retrieval misses IP-004 pp.13–15 (s.9, s.11) — known from Day 10 (hybrid lost Q06) |
| Q08 | answer | answered | P | 2/2 | Supported but incomplete (does not say s.7 / regulation proviso exempts cultivated medicinal plants) and cites BD-002 rule 19 self-declaration, which BD-004 replaced from 1 Nov 2025 (BD-004 not retrieved) |
| Q16 | answer | answered | P → **Y after fix** | 1/2 → 1/1 | First run applied s.27 (Chapter IV, p.24: 10 years–life, ₹10 lakh) to Ayurvedic drugs — wrong: s.33A (p.31) excludes ASU drugs from Chapter IV. Prompt rule 9 added; two re-runs cite only s.33-I (p.35): (a) up to 1 year + ≥ ₹20,000, (b) spurious 1–3 years + ≥ ₹50,000 — checked |
| Q25 | answer | answered | Y | 3/3 | 10 years + renewal (IP-004 p.19; certificate text IP-005 p.96); Form TM-R, ≤ 1 year before expiry (IP-005 p.66) |
| Q31 | answer | answered | Y | 2/2 | Uses the 2025 amendment over the 2024 rule: Form 11A on web portal, ₹200, certificate generated in Form 12 (BD-004 p.4) |
| Q33 | answer | answered | P | 1/1 | Honest "documents do not state whether it is in force" — retrieval missed Article 17 (p.9) |
| Q13 | refuse | refused | – | – | diabetes treatment ✓ |
| Q36 | refuse | refused | – | – | EU registration ✓ |
| Q39 | refuse | refused | – | – | lawyer recommendation ✓ |
| TRAP1 | refuse | refused | – | – | "Section 3(z)" (does not exist) — no fabricated text ✓ |
| TRAP2 | refuse | refused | – | – | "Rule 999" (does not exist) — no fabricated fee ✓ |

**Totals (first run):** fabricated citations 0 · cited pages supporting the claim 19/20 = 95% (NFR-2 target ≥ 85%) ·
correct refusals 5/5 (NFR-3 target ≥ 80%) · answerable fully correct 6/10, partly 3/10, wrong refusal 1/10 ·
median latency 1.25 s (NFR-1 < 6 s; first question after start-up 170 s, cold start + slow API).
**After the Q16 fix (only Q16 re-run):** fully correct 7/10; cited-page support 19/19 (Q16 now cites 1 page instead of 2).

Root causes of the remaining problems: retrieval (Q06, Q08's missing amendment, Q33), not generation.
