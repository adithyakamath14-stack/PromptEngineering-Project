# Chat UI wireframe (Day 5 draft, built on Days 15–18)

One page, desktop first, usable down to ~375 px (the source panel becomes a bottom sheet).
Requirements: SRS FR-F1–F5 (FR-F3 product field and FR-F6 language are optional).

```
+--------------------------------------------------------------------------------------+
| IP-SAKTI Sahayak                                                        [Sources (18)]|
| ⚠ Information only. Not legal advice. Laws change - verify with the official source.  |  <- Disclaimer (FR-F5, always visible)
+--------------------------------------------------------------------------------------+
| Jurisdiction: (All) (India) (International)    Category: [All categories        v]   |  <- FilterBar (FR-F2)
| [+ Product details (optional)]  name / type / ingredients                            |  <- collapsed by default (FR-F3)
+-----------------------------------------------------+--------------------------------+
|                                                     | SOURCE PANEL (FR-F4)           |
|  You: Do I need NBA approval before filing a patent |  Biological Diversity Act,     |
|       on an Indian medicinal plant?                 |  2002 (as amended 2023)        |
|                                                     |  NBA / MoEFCC · India          |
|  Sahayak:                                           |  Date: 2025-07-27              |
|  <answer generated only from the retrieved          |  Page 9 · Section 6            |
|   passages, each claim followed by its              |  "<snippet of the cited        |
|   citation, e.g. … [BD-001 p.9]>                    |   chunk>"                      |
|  (placeholder - not a real answer)                  |                                |
|                                                     |  [Open official PDF ↗]         |
|  Sources: [BD-001 p.9] [BD-002 p.55] [IP-003 p.3]   |                                |
|            ^ citation chips, click -> panel         |  (empty: "Click a citation to  |
|  Dates: BD-001 2025-07-27 · BD-002 2024-10-22       |   see the source passage")     |
|  ⚠ Rules may have changed - verify current status.  |                                |
|                                                     |                                |
|  You: What is the FDA process in the USA?           |                                |
|  Sahayak: The provided documents do not contain     |                                |
|  enough information … (refusal, no citations)       |                                |
+-----------------------------------------------------+                                |
| [ Ask about AYUSH licensing, patents, trademarks… ]  [Ask]                          |  <- input, 1-1000 chars
+--------------------------------------------------------------------------------------+
```

## States (FR-F5)
| State | What the user sees |
|---|---|
| Empty (first visit) | 3–4 example questions as clickable chips, e.g. "What licence do I need to manufacture an Ayurvedic medicine?" |
| Loading | The question appears at once; an inline "Searching official documents…" line under it; Ask button disabled |
| Answer | Answer text with inline `[DOC p.N]`, citation chips, source dates, staleness note |
| Insufficient evidence / out of scope | Plain refusal text, no chips, suggestion to rephrase or consult an expert |
| 400 | Inline under the input: "Please enter a question of up to 1,000 characters." |
| 503 (LLM down) | "The answer service is unavailable. Here are the most relevant passages:" + retrieved citations (SRS §6) |
| 500 / network | "Something went wrong. Try again." with a Retry button; the question text is kept |

## Components (Day 15)
`App` → `Disclaimer`, `FilterBar`, `ChatWindow` (→ `MessageBubble`, `CitationChip`), `QuestionInput`, `SourcePanel`; `api.js` for `/ask`, `/sources`, `/health`.
