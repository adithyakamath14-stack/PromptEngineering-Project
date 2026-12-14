# Privacy, audit and security (SRS FR-P1..P3, plan Day 24)

This records what the app does with data and what that rests on. It is a student team's reading of the sources, not
legal advice, and it does **not** claim compliance with any law.

## 1. Data flow

| Data | Goes to | Kept |
|---|---|---|
| Question, product details, retrieved passages | Google Gemini API (answer; Hindi translation). Nothing is sent for a question the relevance gate refuses, except a Hindi question, which is translated first | By Google, see §2. The app cannot delete it |
| Classification and benefit-sharing answers | This server only | Not stored |
| Uploaded product description PDF (FR-D) | This server only; never a language model | Not stored: read from memory and discarded. The usage record notes the time, outcome and official pages shown, not the file, its name or its text |
| Audit entry: time, random id, endpoint, status, outcome, mode, jurisdiction, category, language, cited pages, confidence, cache hit, latency, notice version | `data/audit/audit.jsonl` (gitignored) | `AUDIT_RETENTION_DAYS` (30). Old entries are removed at start-up and on the first write of a day, so an idle server removes them late |
| Question text | Same file, only with the optional consent; emails, PAN-like codes and numbers of 9+ digits masked (names are not) | Same, or until the user deletes it |
| Answers | Server memory (cache) | Until restart; the cache key is a digest, not the question |
| Client network address | Server memory (rate limit) | About a minute. Not written: uvicorn's access log is switched off |
| Consent choice, ids of stored questions | The user's browser (`localStorage`) | Until the user clears it |

## 2. The LLM provider's data terms (read 2026-11-29)

Source: [Gemini API Additional Terms of Service](https://ai.google.dev/gemini-api/terms), "Effective March 23, 2026",
and the [abuse monitoring page](https://ai.google.dev/gemini-api/docs/usage-policies). The project uses the **free
(unpaid) tier**. Quoted:

- "To help with quality and improve our products, human reviewers may read, annotate, and process your API input and
  output."
- "**Do not submit sensitive, confidential, or personal information to the Unpaid Services.**"
- "You must be 18 years of age or older to use the APIs." The API must also not be used in an application "directed
  towards or is likely to be accessed by individuals under the age of 18".
- "Use of Google AI Studio and Gemini API is for developers building with Google AI models for professional or
  business purposes, not for consumer use."
- "You may use only Paid Services when making API Clients available to users in the European Economic Area,
  Switzerland, or the United Kingdom."
- Abuse monitoring: "Google retains the following data for fifty-five (55) days" (prompts, contextual information,
  output). The page does not say whether this differs between tiers.

On the paid tier Google states it does not use prompts or responses to improve its products. Moving to it changes the
notice text in `backend/app/privacy.py`.

**What this means for the team:** an inventor who types an unpublished formulation into the free tier discloses it to
a third party whose staff may read it. The app warns beside the question box and in the notice; it cannot prevent it.
Check how such a disclosure affects patentability before inviting real users (to_verify).

## 3. Digital Personal Data Protection Act, 2023

Text checked on the Gazette copy (21 pages) published by TRAI:
<https://www.trai.gov.in/sites/default/files/2024-09/DPDT_11082024.pdf> (SHA-256 starts `4deb23981d3010c8`).
meity.gov.in, pib.gov.in and India Code refused automated access. The Act is not part of the answer corpus.

| Provision (PDF page) | Asks for | What the app does | Open |
|---|---|---|---|
| s.5(1) (p.4) | Notice with the data and purpose, how to exercise rights under s.6(4) and s.13, how to complain to the Board | Notice before the first question | The manner of notice and of complaint is "as may be prescribed": **to_verify** against the Rules |
| s.5(3), s.6(3) (pp.5) | Option of English or an Eighth Schedule language; clear language; contact details | English and Hindi | **No contact until `PRIVACY_CONTACT` is set** |
| s.6(1) (p.5) | Free, specific, informed, unambiguous consent by clear affirmative action, limited to what is necessary | Two unticked boxes; storing the question is separate and optional; the server refuses `/ask` without the current notice version | — |
| s.6(4), s.6(6) (p.5) | Withdrawal as easy as consent; processing stops | One button; no question can be sent afterwards | Data already at Google stays under its terms |
| s.8(5) (p.7) | Reasonable security safeguards | §4 | HTTPS and file permissions are deployment tasks (Day 26). No breach process (s.8(6)) |
| s.8(7) (pp.7–8) | Erasure on withdrawal or when the purpose is served | Retention limit; delete button | Withdrawal does not delete stored questions by itself; the delete button does |
| s.8(9), s.8(10), s.13 (pp.8, 10) | Published contact, grievance redressal | Named in the notice | No contact, no grievance process yet |
| s.9 (p.8) | Verifiable parental consent for a child (under 18) | Under-18s are excluded by the notice | **Self-declaration only**, no age check |
| ss.11–14 (pp.9–10) | Access, correction, erasure, nomination | Stated in the notice; erasure of stored questions is built | Other requests need the contact |

**to_verify:** which provisions are in force and from when (s.1(2), p.1, leaves this to notification), and the
Digital Personal Data Protection Rules made under the Act. No official copy of either was reachable on 2026-11-29;
download them in a browser from MeitY or the e-Gazette and review this table.

## 4. Security (FR-P3)

| Measure | Where |
|---|---|
| Question ≤ 1000 characters; ingredient ≤ 100, at most 30; flow answers ≤ 40 characters; POST body ≤ 16 KB | `backend/app/schemas.py`, `main.py` |
| Rate limit per client address per minute: `/ask` 20, other POSTs 60 (429 with `Retry-After`) | `backend/app/ratelimit.py` |
| CORS allow-list (`FRONTEND_ORIGINS`); `nosniff` and `no-store` headers | `main.py` |
| PDF upload: 25 MB, 100 pages, 1,000,000 characters, 10 a minute per address, consent required; password-protected and unreadable files refused | `src/ingestion/upload.py`, `main.py` |
| API key only in `.env`; removed from LLM error messages; never sent to the browser | `src/rag/generate.py` |
| Server log: no question text, no client address; an unexpected error is logged by type and code path | `main.py` |
| ChromaDB telemetry off | `src/retrieval/vector_store.py` |

Limits: one server process (cache, rate limit and audit lock are in memory). Behind a reverse proxy every client
shares one address unless uvicorn is started with `--proxy-headers --forwarded-allow-ips <proxy>`. No
authentication; anyone who knows a random 128-bit audit id can delete that question's text. The rate limit does not
protect the shared Gemini daily quota from many clients. A review against a named AI-application standard (FR-P4) was
not done.

The PDF is parsed by PyMuPDF inside the API process. The limits above bound size, not every way a crafted file could slow or crash a parser; isolate the parsing before offering uploads to the public.

## 5. Before anyone outside the team uses it

1. Set `PRIVACY_CONTACT` in `.env` to a real person who has agreed to answer, and restart.
2. Verify the DPDP Rules and commencement dates (§3).
3. Decide on the paid tier. Without it, do not offer the app in the EEA, Switzerland or the UK (nothing blocks them
   technically).
4. Have the Hindi notice read by a Hindi speaker.
5. Serve over HTTPS and restrict who can read `data/audit/`.

## 5a. Optional accounts (SRS FR-U; off unless `AUTH_ENABLED=1`)

| Data | Where | Kept |
|---|---|---|
| Email (lower case), argon2id password hash, creation time | `data/auth/users.db` (SQLite, gitignored) | Until the user deletes the account |
| SHA-256 of each session token, expiry | same file | `SESSION_DAYS` (7); expired rows are removed at the next sign-in |
| Session token | `ipsakti_session` cookie: httpOnly, SameSite=Lax, path `/api`, Secure over HTTPS | Same |

Nothing links an account to a question or to the usage log. The notice gains an "Accounts" section (English; Hindi draft in `TODO-hindi-privacy.md`), so switching accounts on asks every visitor to accept the notice again. The contact is the placeholder "[privacy contact: to be confirmed by the team]" until `PRIVACY_CONTACT` is set. No claim is made about the Digital Personal Data Protection Act or its Rules.

Known limits: no email verification (anyone can register someone else's address) and no password reset; the registration reply shows that an email is already registered; attempts are limited per network address only; stored email addresses are not encrypted at rest.

## 6. How it was checked

`tests/test_privacy.py` (consent, audit contents, masking, erasure, retention, limits, redaction);
`scripts/live_check.py` (real servers and model: audit and server log contain no question or key); a headless-browser
run of notice, consent, storing, deletion, withdrawal, changed notice and rate limit (PROJECT_LOG Day 24).
