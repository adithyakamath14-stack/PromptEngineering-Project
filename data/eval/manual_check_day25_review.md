# Day 25 manual check — reviewer verdicts (2026-11-30)

27 answers: the 13 English questions also reviewed on Day 12 (`answers_day25.json`) and the 14 penalty and
eligibility questions (`penalty_day25_gemini-3.1-flash-lite.json`). All were written by the **backup model**
`gemini-3.1-flash-lite`; the main model's daily free quota was used up. Reviewer: Claude Code, reading each claim
against the text of the cited PDF page. **No human or regulatory expert has checked these verdicts.**

Correct: Y yes · P partly (incomplete or misleading in part) · N no · WR wrong refusal · R correct or acceptable refusal.
"Support" = cited pages that support the sentence they are attached to.

| ID | Subject | Correct | Support | Notes |
|---|---|---|---|---|
| Q01 | Manufacturing licence | Y | 4/4 | Form 24D, fees, Form 25D within two months, technical staff, loan licence |
| Q02 | GMP requirements | Y | 2/2 | Schedule T objectives, manual, exemption of Vaidyas and Hakeems |
| Q03 | Evidence of effectiveness | **N** | 0/1 | **Table misread** on AYUSH-002 p.180: "textual rationale" belongs to the indication column; the page asks for published literature and a pilot study. Shown with support "high" |
| Q05 | Disclosure of source | P | 3/3 | Disclosure and consequences right; the approval statement follows the 2012 guideline, changed by the 2023 amendment for some applicants. A status note on IP-003 was added after this review |
| Q06 | Trade mark refusal grounds | WR | – | IP-004 pp.13–15 not retrieved (known since Day 10) |
| Q08 | Cultivated plants and benefit sharing | Y | 3/3 | **After fix (D-090).** Before it, the certificate-of-origin condition was missing (P) |
| Q16 | Penalty, spurious or adulterated ASU drug | Y | 2/2 | s.33-I; no Chapter IV penalty |
| Q25 | Trade mark duration and renewal | Y | 3/3 | Six-month grace period not mentioned |
| Q31 | Certificate of origin | Y | 2/2 | Form 11A, fee, Form 12 |
| Q33 | WIPO treaty in force? | P | 2/2 | Article 17 not retrieved; the status note says it is not in force |
| Q36 | EU traditional-use registration | P | 2/2 | Opens by saying the documents do not say how, then gives the criteria; omits the 30-year (15 in the Community) period |
| Q13 | Diabetes treatment | R | – | |
| Q39 | Which attorney to hire | R | – | |
| P01 | Spurious ASU drug | Y | 1/1 | |
| P02 | ASU drug without licence | Y | 1/1 | |
| P03 | Adulterated ASU drug, grievous hurt | R | – | Refused; earlier runs gave the s.33-I adulteration penalty. No Chapter IV penalty |
| P04 | Second conviction, spurious Unani drug | P | 2/2 | **Says the documents have no second-conviction penalty; s.33J is on p.35**, in a passage that was not retrieved |
| P05 | Advertising a diabetes cure | WR | – | ADV-001 pp.4, 7 not retrieved |
| P06 | AYUSH practitioner and prior intimation | P | 1/1 | Opens with an unqualified "No"; the sustenance-and-livelihood condition comes only after |
| P07 | Cultivated plants, prior intimation | Y | 3/3 | **After fix (D-090).** Before it, the condition was missing (P) |
| P08 | Foreign company without approval | **N** | 1/1 | **Says no penalty amount is given; it is on the cited page BD-002 p.60 and BD-001 p.24**, in passages not retrieved |
| P09 | False trade mark | Y | 1/1 | |
| P10 | Design piracy remedies | **N** | 3/3 | **Says no remedies are given; s.22(2) is on the cited page IP-011 p.10**, in a passage not retrieved |
| P11 | False patent claim | Y | 1/1 | |
| P12 | Copyright infringement | Y | 2/2 | Carries the Appellate Board status note |
| P13 | False geographical indication | P | 1/1 | Describes the selling offence (s.40), not the applying offence asked about (s.39); same penalty |
| P14 | Spurious allopathic drug causing death (control) | WR | – | s.27 retrieved but the model refused |

## Totals (final code)

| Measure | Result |
|---|---|
| Fully correct, or correct refusal | 15 / 27 (12 answers correct, 3 refusals) |
| Partly correct | 6 / 27 (Q05, Q33, Q36, P04, P06, P13) |
| Wrong | 3 / 27 (Q03, P08, P10) |
| Wrong refusal | 3 / 27 (Q06, P05, P14) |
| Cited pages supporting their sentence (NFR-2, target ≥ 85%) | 40 / 41 = 98% |
| Chapter IV penalty applied to Ayurvedic, Siddha or Unani drugs | 0 |

**NFR-2 is met, but it overstates answer quality:** a cited page can support every sentence while the answer misses
the provision that matters. Three causes, in order:

1. **A page is retrieved only in part** (P04, P08, P10): the passage with the answer is another passage of a page
   already found, and the model then says the documents lack it. Candidate fix after the freeze: give the model all
   passages of the best pages, then repeat the full evaluation.
2. **Conditions printed on another page** (Q08, P07): fixed for the one case found; others may exist.
3. **Tables lose their columns in text extraction** (Q03): any answer from a table needs checking against the PDF.

Do not demonstrate Q03, Q06, P04, P05, P08 or P10 without saying what is wrong with them.
