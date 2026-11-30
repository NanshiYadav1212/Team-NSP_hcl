# Team-NSP_hcl: IT Companies Annual Report Comparator

HCLTech AI Hackathon | NIT Kurukshetra | 30 November 2026 | Use Case 2: IT Companies in India

Compare the FY 2025–26 annual reports of three NSE-listed IT companies (**TCS, Infosys, HCLTech**) with:

- **R1: a comparison chart** in which every value carries the report page it came from, and
- **R2: a question box** that answers only from the reports, cites company, report and page, and replies **"Not found in the reports."** instead of guessing.

---

## Contents
1. [Quick start](#quick-start)
2. [Source register](#source-register)
3. [Architecture](#architecture)
4. [R1: comparison chart](#r1-comparison-chart)
5. [R2: question answering](#r2-question-answering)
6. [FastAPI backend](#fastapi-backend)
7. [Evaluation](#evaluation)
8. [Project structure](#project-structure)
9. [Assumptions](#assumptions)
10. [Known limitations](#known-limitations)
11. [Failed attempts](#failed-attempts)
12. [AI-assistant use](#ai-assistant-use)
13. [Team contributions](#team-contributions)

---

## Quick start

Requires Python 3.10+ (tested on 3.13, Windows).

```powershell
git clone https://github.com/NanshiYadav1212/Team-NSP_hcl.git
cd Team-NSP_hcl
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

1. **PDFs:** download the three reports (links below) into `data/raw/` as `tcs_ar_fy26.pdf`, `infosys_ar_fy26.pdf`, `hcltech_ar_fy26.pdf`. They are needed for R1's evidence viewer and `verify_metrics.py`; R2 runs from the committed `data/chunks.jsonl`.
2. **LLM key (optional):** `copy .env.example .env`, then fill in:
   ```
   LLM_API_KEY=<your Groq key>
   LLM_MODEL=openai/gpt-oss-120b
   LLM_BASE_URL=https://api.groq.com/openai/v1
   ```
   Without a key, R2 runs in extractive mode (shows the best-matching passage with its citation).
3. **Run:**

| What | Command |
|---|---|
| Main app (R1 + R2) | `streamlit run app.py` |
| R1 chart only | `streamlit run chart/demo_chart.py` |
| Re-check chart values against the PDFs | `python chart/verify_metrics.py` |
| R2 test questions | `python -m qa.test_questions` |
| FastAPI backend | `uvicorn api.main:app --reload` → http://127.0.0.1:8000 (docs at `/docs`) |
| Rebuild chunks from the PDFs | `python qa/ingest.py` |

The first R2 run downloads the embedding and re-ranking models and builds the search index in `chroma_db/` (a few minutes). Later runs reuse it.

---

## Source register

| # | Company | NSE Symbol | Annual Report | Financial Year | Source | Download Date |
|---|---|---|---|---|---|---|
| 1 | Tata Consultancy Services | TCS | TCS Integrated Annual Report 2025–26 | FY 2025–26 | Company investor-relations page | 30-Nov-2026 |
| 2 | Infosys | INFY | Infosys Integrated Annual Report 2025–26 | FY 2025–26 | Company investor-relations page | 30-Nov-2026 |
| 3 | HCL Technologies | HCLTECH | HCLTech Annual Report 2025–26 | FY 2025–26 | Company investor-relations page | 30-Nov-2026 |

### Official report links
- **TCS:** https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2025-26/ar/annual-report-2025-2026.pdf
- **Infosys:** https://www.infosys.com/investors/reports-filings/annual-report/annual/documents/infosys-ar-26.pdf
- **HCLTech:** https://www.hcltech.com/hcl-annual-report-2026/pdfs/Annual-Report-2025-26.pdf

### Report details
The PDFs are not committed (about 47 MB in total).

| Company | File | Size | Pages | Text extraction |
|---|---|---:|---:|---|
| TCS | `tcs_ar_fy26.pdf` | 22.1 MB | 360 | Text-based |
| Infosys | `infosys_ar_fy26.pdf` | 8.9 MB | 383 | Text-based |
| HCLTech | `hcltech_ar_fy26.pdf` | 16.0 MB | 462 | Text-based |
| **Total** | | **47.0 MB** | **1,205** | No OCR needed |

### Data and comparison methodology
- All three reports cover FY 2025–26 (1 April 2025 – 31 March 2026) under Ind AS.
- They include the Board's Report, Management Discussion and Analysis, BRSR, and standalone and consolidated financial statements.
- **Consolidated** figures are used for comparison unless stated otherwise.
- Financial values are in **₹ crore**.
- PyMuPDF is used for text extraction; no OCR is required.
- Extracted text keeps company, report and page-number metadata.
- Page numbers are **PDF page numbers** (the page you jump to in a PDF viewer), not the numbers printed on the page.

---

## Architecture

```
                 ┌──────────────── offline, once ────────────────┐
 3 annual        │ PyMuPDF: text page by page                     │
 report PDFs ──► │ 250-word chunks, 50-word overlap               │──► data/chunks.jsonl (3,372 chunks)
                 │ embeddings: all-MiniLM-L6-v2 → ChromaDB        │──► chroma_db/
                 └────────────────────────────────────────────────┘

 R1  chart/metrics.csv (verified values + page) ──► Plotly chart ──► hover / caption / source table
                                                └─► evidence viewer: cited page, value highlighted, live re-check

 R2  question
      ① scope guard (share-price prediction, investment advice, other companies) ──► Not found
      ② company filter (a TCS question searches only the TCS report)
      ③ hybrid retrieval: semantic (ChromaDB) + keyword (IDF overlap + number-near-keyword boost)
      ④ re-rank: cross-encoder ms-marco-MiniLM-L-6-v2 → top 8
      ⑤ semantic score < 0.40 ──► Not found
      ⑥ LLM (Groq openai/gpt-oss-120b, temperature 0): answer only from excerpts, cite [n], else NOT_FOUND
      ⑦ verify: model said NOT_FOUND / no excerpt cited / a number not in the cited text ──► Not found
      ──► answer + [Company, p.X] + source passages

 UI: Streamlit (app.py)        API: FastAPI (api/main.py)
```

### Models and libraries
| Purpose | Choice | Why |
|---|---|---|
| PDF text | PyMuPDF | Fast, keeps page numbers |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` | Small, runs on a laptop CPU, free and local |
| Vector store | ChromaDB (persistent, cosine) | Saved to disk, no re-indexing on restart |
| Keyword search | Own code: IDF-weighted overlap + number proximity | Finds rare exact terms ("attrition") and figures |
| Re-ranker | `cross-encoder/ms-marco-MiniLM-L-6-v2` | Reads question and passage together; better ordering |
| LLM | Groq `openai/gpt-oss-120b`, temperature 0 | Largest chat model available to our key; stable answers |
| Chart | Plotly | Hover tooltips show the source page |
| UI / API | Streamlit, FastAPI + Pydantic | Demo app and a documented API |

---

## R1: comparison chart

**Metric: consolidated revenue from operations, FY 2025–26 (₹ crore)**, plus FY 2024–25 vs FY 2025–26 to show growth.

| Company | FY 2025–26 | FY 2024–25 | Source (PDF page) |
|---|---:|---:|---|
| TCS | 2,67,021 | 2,55,324 | `tcs_ar_fy26.pdf`, p.167 |
| Infosys | 1,78,650 | 1,62,990 | `infosys_ar_fy26.pdf`, p.287 |
| HCLTech | 1,30,144 | 1,17,055 | `hcltech_ar_fy26.pdf`, p.375 |

All values come from each company's **Consolidated Statement of Profit and Loss**, and were cross-checked on a second page (TCS p.69, Infosys p.10, HCLTech p.13).

**Why revenue:** it is the one metric all three companies report on the same basis. Operating margin was left out because the definitions differ (TCS "operating margin", Infosys "adjusted operating margin", HCLTech "EBIT margin" excluding one-time items).

**How values are verified**
1. Candidate pages are located by searching the extracted text.
2. Each value is checked on the PDF page: number, consolidated vs standalone, fiscal-year column, unit.
3. Values go into `chart/metrics.csv` with report, page, section and a `verified` flag; the chart shows only verified rows.
4. `chart/verify_metrics.py` re-opens each cited page, finds the metric's row, reads the numbers by their position on the page and checks the right fiscal-year column. Result: **6/6**. Negative tests (a wrong number, a FY26 value labelled FY25, the standalone page) all fail as expected.
5. In the app, the evidence viewer shows the cited page with the value highlighted and re-runs the check live.

**Citations appear in three places:** the hover tooltip, the caption under the chart, and the source table.

---

## R2: question answering

`qa/answer.py` → `ask(question)` returns an answer with `[Company, p.X]` citations, or **"Not found in the reports."** with a reason.

**Refusal layers**
1. **Scope guard:** share-price prediction, investment advice (out of scope in the brief), and companies whose reports we did not ingest (e.g. Wipro).
2. **Retrieval threshold:** best semantic score below 0.40. Only the semantic score is used, so a stray keyword match cannot force an answer.
3. **Model says NOT_FOUND.**
4. **No excerpt cited:** the answer must be tied to an excerpt.
5. **Number check:** every number in the answer (3+ digits, years excluded) must appear in the cited excerpts.

If the LLM is unavailable (no key, rate limit, no internet), the app shows the best-matching passage with its citation instead of failing.

**Why a cross-encoder:** the embedding model encodes question and passage separately, so it only knows they share a topic. The cross-encoder reads them together, so it can tell "3,28,594 Employees" (an answer) from "salaries paid to employees" (same topic, no answer). It is too slow for all 3,372 chunks, so it re-ranks only the ~40 candidates from hybrid search.

---

## FastAPI backend

`uvicorn api.main:app --reload`

| Endpoint | Purpose |
|---|---|
| `GET /` | Search-box page that calls `/ask` |
| `POST /ask` | `{"question": "..."}` → answer, citations, status, reason |
| `GET /search?q=...&k=5` | Raw retrieval results with company, page and score |
| `GET /metrics?fiscal_year=FY2025-26` | R1's verified values |
| `GET /health` | Service status and chunk count |
| `GET /docs` | Auto-generated API documentation |

---

## Evaluation

`python -m qa.test_questions` (results saved in `qa/last_test_run.txt`). Latest run: **8/8**.

| Question | Expected | Result |
|---|---|---|
| TCS consolidated revenue from operations FY2026 | Answer | ₹267,021 crore [TCS, p.58] |
| How many employees does Infosys have? | Answer | 3,28,594 [Infosys, p.10] |
| HCLTech attrition rate | Answer | 12.5% [HCLTech, p.94, p.135] |
| Infosys total revenue fiscal 2026 | Answer | ₹1,78,650 crore [Infosys, p.10] |
| How many employees does TCS have? | Answer | 6,17,437 [TCS, p.108] |
| TCS share price next year | Not found | Not found (out of scope) |
| Who won the IPL in 2025? | Not found | Not found (score 0.37 < 0.40) |
| What is Wipro's revenue? | Not found | Not found (not in our sources) |

How the score changed while we built it:

| Version | Score |
|---|---|
| Semantic search only, threshold 0.35, extractive answers | 3/6 |
| + scope guard, threshold 0.40, keyword search | 6/6 on status, but weak answer text |
| + Groq LLM | 5/6 (Infosys employee count not retrieved) |
| + number-near-keyword boost, cross-encoder re-rank, top-k 8 (2 questions added) | **8/8** |

---

## Project structure

```
Team-NSP_hcl/
├── app.py                  Streamlit app: R1 chart + evidence viewer + R2 question box
├── requirements.txt
├── .env.example            template for the LLM key (.env is gitignored)
├── data/
│   ├── raw/                the three PDFs (gitignored)
│   └── chunks.jsonl        3,372 page-level chunks
├── chart/                  R1
│   ├── metrics.csv         verified values with page, section and verified flag
│   ├── make_chart.py       show_chart(), show_evidence()
│   ├── verify_metrics.py   re-checks every value against its PDF page
│   └── demo_chart.py       runs R1 on its own
├── qa/                     R2
│   ├── ingest.py           PDFs → page-level chunks
│   ├── retrieve.py         hybrid retrieval + cross-encoder re-rank
│   ├── answer.py           ask(): refusal layers, LLM, citation and number checks
│   ├── ui.py               Streamlit question box
│   ├── test_questions.py   evaluation questions
│   └── last_test_run.txt   latest evaluation output
└── api/
    └── main.py             FastAPI: /ask, /search, /metrics, /health, /
```

---

## Assumptions
1. The reports are machine-readable PDFs (verified: all three are text-based).
2. All three cover the same fiscal year (FY 2025–26) under Ind AS, so headline figures are comparable.
3. An LLM is available through Groq; if not, R2 still answers extractively with citations.
4. Choosing HCLTech as one of the companies carries no advantage or penalty.
5. Page numbers refer to PDF pages, not printed page numbers.

---

## Known limitations
- **Small evaluation set:** 8 questions. More, and more varied, questions are needed to measure accuracy properly.
- **One metric in R1:** other metrics (margin, headcount, attrition) need definitions aligned before they can be compared fairly.
- **Headcount scope:** reports give different employee figures for the parent company and the group (e.g. TCS p.43 vs p.108). Answers cite the page, but the scope should be checked.
- **Text artefacts:** some TCS headings extract with broken letter spacing, and the rupee sign sometimes extracts as "H".
- **Verification script:** assumes the current year is the first numeric column and the previous year the second, which holds for the three P&L pages used.
- **Thresholds were tuned on our own test questions**, so they may need adjusting for other questions.

**With more time:** smaller chunks or table-aware extraction, a retrieval model trained for finance, more R1 metrics with aligned definitions, a larger evaluation set.

---

## Failed attempts

| # | What we tried | What went wrong | What we did instead |
|---|---|---|---|
| 1 | Automated download of the Infosys report | The file did not save | Downloaded it manually from the same official URL |
| 2 | Reading revenue from the extracted text chunks | TCS p.35 put standalone and consolidated figures on one line, so the columns could not be told apart | Took values from the Consolidated P&L pages and verified them on the page; added `verify_metrics.py` |
| 3 | Comparing operating margin | TCS, Infosys and HCLTech define it differently | Charted consolidated revenue from operations |
| 4 | Semantic search only | HCLTech attrition cited the wrong page (p.186) | Added IDF keyword search; it now cites p.135 |
| 5 | A score threshold (0.35) as the only refusal check | "TCS share price next year" and "Wipro's revenue" were answered | Added a scope guard and raised the threshold to 0.40 |
| 6 | Extractive answers split into sentences | Report text has few full stops, so answers were headings | Switched to a 35-word sliding window; then added an LLM |
| 7 | Groq model `llama-3.3-70b-versatile` | 404: not available for our key | Listed the key's models and switched to `openai/gpt-oss-120b` |
| 8 | Requiring citations in `[n]` format | `gpt-oss` writes `【n】`, so correct answers were rejected | Accept several citation styles |
| 9 | Infosys employee count | A common word ("employees"), so the right page never reached the model | Number-near-keyword boost, cross-encoder re-rank, top-k 5 → 8 |
| 10 | Two members editing `app.py` at once | Merge conflict on PR #4 | Merged `main` into the branch and kept both changes |

---

## AI-assistant use
We used an AI assistant (Claude) to locate candidate pages in the reports, draft code
(ingestion, chart, verification, retrieval, answering, API) and documentation, and
suggest fixes during testing. The team chose the companies and metric, decided which
design changes to keep, and ran every check: `verify_metrics.py` against the PDFs
(6/6, plus negative tests), the R2 test questions (8/8), and the app and API end to end.
We verified the three chart values ourselves on the cited PDF pages.
---


#Team member contribution :
### 1. Priyanka Garhwal: Problem, Data and Architecture
- Problem: compare long annual reports, with every fact traceable to a page
- Data: TCS, Infosys, HCLTech FY 2025–26 reports from official sources
- Ingestion: 3,372 page-level chunks with company and page
- Architecture: R1 and R2 flow, Streamlit app and FastAPI

### 2. Sanjana Singh: R1 Chart and R2 Retrieval
- Revenue chart with the source page on hover and a highlighted evidence page
- Consolidated revenue chosen; margin left out (definitions differ)
- Values verified on Consolidated P&L pages; `verify_metrics.py` 6/6
- Hybrid search (semantic + keyword) with cross-encoder re-ranking

### 3. Nanshi Yadav: R2 Answers, Refusals and Evaluation
- Answers with `[Company, p.X]` citations
- "Not found" for out-of-scope and unrelated questions
- Five refusal checks, from scope guard to number check
- Evaluation 3/6 → 8/8, and key failed attempts