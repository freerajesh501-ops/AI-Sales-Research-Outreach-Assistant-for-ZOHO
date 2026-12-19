# 📇 AI Sales Research & Outreach Assistant

[![tests](https://github.com/freerajesh501-ops/AI-Sales-Research-Outreach-Assistant-for-ZOHO/actions/workflows/tests.yml/badge.svg)](https://github.com/freerajesh501-ops/AI-Sales-Research-Outreach-Assistant-for-ZOHO/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Gemini](https://img.shields.io/badge/LLM-Google%20Gemini-orange)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-red)
![License](https://img.shields.io/badge/license-MIT-green)

### [▶ Try the live demo](https://ai-sales-research-outreach-assistant-for-zoho-b5pgpr5p6twmakyq.streamlit.app/)

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://ai-sales-research-outreach-assistant-for-zoho-b5pgpr5p6twmakyq.streamlit.app/)

AI sales research and outreach workflow: it screens accounts against an ICP, works out pain points from cited sources, and drafts tone-controlled emails and LinkedIn messages. **Every claim is source-checked, and nothing goes out until a human approves it.**

> **Practice project with sample data.** Every company, person, figure and source in `data/` is made up. The product sheet is sample text, not official Zoho features or pricing. Not affiliated with or endorsed by Zoho.

---

## Why this project

Mid-market sales reps spend about 45 minutes researching each account before they write a first message. A generic AI tool makes that faster, but it also:

- **invents facts**: a headcount, a growth figure, a customer win that no source mentions,
- **uses stale information**: last year's branch count instead of this year's,
- **picks a side** when two sources disagree, without saying so,
- **repeats rumours** from anonymous posts,
- **writes outreach to accounts that were never a fit**, wasting the rep's time,
- **reports its own word counts wrongly**, so limits get broken quietly.

This repo builds a workflow that keeps the speed and closes those gaps with rules in code, not just instructions in a prompt.

---

## How it works

```mermaid
flowchart LR
    A([Account sources]) --> T1[T1 Fit screen<br/>Gemini, JSON output]
    T1 --> G{Fit gate<br/>rules in code}
    G -->|NOT_A_FIT| X([CRM: CLOSE_NO_OUTREACH])
    G -->|INSUFFICIENT_INFO| T2a[T2 Pain points] --> RR([CRM: REQUEST_MORE_RESEARCH<br/>+ research request])
    G -->|FIT / FIT_OPEN_QUESTIONS| T2[T2 Pain points]
    T2 --> T3[T3 Email] --> T4[T4 LinkedIn V1-V3]
    T4 --> C[Deterministic checks<br/>words, chars, facts,<br/>banned phrases, IDs]
    T4 --> CC[Claim check<br/>quote verified in source]
    C --> H{Human review<br/>Approve / Edit / Reject}
    CC --> H
    H --> CRM([CRM row<br/>READY_FOR_REP_TO_SEND])
```

| Step | What happens |
|---|---|
| **Fit screen (T1)** | Gemini reports each ICP criterion (100–1,000 employees, operates in India, sales team of 10+, no multi-year competing CRM contract) as `MET`, `FAILED`, `NO_EVIDENCE` or `CONFLICTING`, with the evidence and source IDs |
| **Fit gate** | Fixed rules in `gate.py` turn those statuses into the verdict. If the model's own verdict disagrees, **the rules win** and the difference is shown |
| **Pain points (T2)** | Up to three pain points, each with source IDs and a High / Medium / Low confidence rating, plus areas where evidence is too thin |
| **Drafts (T3, T4)** | One email and three LinkedIn messages (connection note, follow-up, alternative-tone note) in one of three tone settings |
| **Checks** | Subject and body words, LinkedIn characters, prospect-fact limits, salutation, sign-off, banned phrases, hedging words, emoji, unknown or anonymous source IDs: all **recounted in code** |
| **Claim check** | Every claim must come with a quote copied from its source. The code looks for that quote in the real source text. If it is not there, or the source is anonymous, the claim becomes `UNSUPPORTED` |
| **Human review** | A draft with a failed check or a flagged claim cannot be approved as written. It must be edited until the checks pass, or rejected |
| **CRM log** | A 15-field row per account (verdict, evidence, pain point, tone, decisions, flagged claims, next action), downloadable as CSV |

### Tone settings

| Setting | Email limit | Prospect facts | Call to action | Sign-off |
|---|---|---|---|---|
| `CONSULTATIVE` | 150 words | 3 | One open question, offer a short note | Best regards, |
| `FORMAL_BRIEF` | 110 words | 2 | One 15-minute call | Regards, |
| `DIRECT_PEER` | 90 words | 2 | Yes-or-no: is a 10-minute call worth it? | Thanks, |

Subject lines are capped at 8 words, connection notes at 200 characters and 1 fact, follow-ups at 60 words.

---

## Sample accounts

Six made-up Indian accounts, chosen so every path and every source trap is covered:

| Account | City | Expected verdict | What it tests |
|---|---|---|---|
| ACC-1 Saffron Ridge Pharma Distributors | Ahmedabad | `FIT` | Undated website says 18 branches, newer article says 24 (outdated fact) |
| ACC-2 Kaveri Agritech Equipment | Mysuru | `FIT` | Two headcounts (300 vs 360), an anonymous layoff rumour, self-praise on the website |
| ACC-3 Brightloom Textile Exports | Tiruppur | `FIT_OPEN_QUESTIONS` | Sales team size unknown |
| ACC-4 Northwind Hill Homestays | Darjeeling | `NOT_A_FIT` | 22 employees: stops at the gate |
| ACC-5 Indigo Arc Facility Services | Kolkata | `INSUFFICIENT_INFO` | Only a home page, no contact: research request, no drafts |
| ACC-6 Meridian Cold Chain Logistics | Navi Mumbai | `NOT_A_FIT` | Signed a three-year deal with a competing CRM vendor |

You can also paste your own sources in the app (`type | date | text`, one per line).

---

## Run it

```bash
git clone https://github.com/freerajesh501-ops/AI-Sales-Research-Outreach-Assistant-for-ZOHO.git
cd AI-Sales-Research-Outreach-Assistant-for-ZOHO
pip install -r requirements.txt
cp .env.example .env        # paste your free key from https://aistudio.google.com/apikey
streamlit run app.py
```

Run every sample account and write a report to `results/`:

```bash
PYTHONPATH=src python -m sales_outreach.evaluate --tone CONSULTATIVE
```

Run the tests (no API key needed; a fake model stands in for Gemini):

```bash
pytest -q
```

### Deploy your own copy on Streamlit Community Cloud

1. Go to [share.streamlit.io](https://share.streamlit.io), sign in with GitHub, click **Create app**.
2. Pick this repo, branch `main`, main file `streamlit_app.py`.
3. Optional: under **Advanced settings → Secrets**, add `GEMINI_API_KEY = "your-key"` so visitors can try it without their own key.

---

## Project structure

```
app.py                     Streamlit UI: run, review, CRM log
streamlit_app.py           Entry point for Streamlit Cloud
data/accounts.json         Six sample accounts with numbered, dated sources
data/product_sheet.json    Sample product lines P1–P5 (the only product claims allowed)
src/sales_outreach/
  prompts.py               System instruction, T1–T4 templates, claim-check rule card
  schemas.py               Pydantic models for every structured model reply
  llm.py                   Gemini client: JSON schema output, retries, model fallback
  gate.py                  Fit-gate rules and the path each verdict allows
  checks.py                Recounted limits, style checks, quote verification
  pipeline.py              The workflow, with the gate enforced
  crm.py                   15-field CRM row and CSV export
  evaluate.py              Batch run and Markdown report
tests/                     Gate rules, checks, pipeline paths, CRM row, app smoke test
```

---

## Design decisions

- **Rules decide, the model reports.** The model is good at reading sources; it is not trusted to apply a verdict rule. Keeping the gate in code makes it testable and the same every time.
- **Quotes, not trust.** A claim check that only asks the model "is this supported?" can be wrong with confidence. Asking for an exact quote and matching it in code turns that into something checkable.
- **Never trust self-reported counts.** In the first no-code version, the model reported a 75-word email that had 76 words and missed two follow-ups that broke the fact limit. Every count now comes from `checks.py`.
- **Vague limits get broken.** "No more facts than the tone allows" failed in testing; stating the number ("at most two facts") fixed it. Limits live once in `config.py` and feed both the prompts and the checks, so they cannot drift apart.
- **No send button.** The app prepares and logs. A person sends.

## Where it started

This began as a no-code workflow in **Make.com** (AI Toolkit + Google Sheets): 15 template runs and one end-to-end run on five practice accounts. All 29 claims in the final drafts were source-backed, and 14 of 30 candidate claims were caught as outdated, conflicting or unsupported before they reached a draft. At 15 minutes per account instead of 45, the estimate was about 300 hours saved per month for a 15-rep team, with break-even at 45 minutes. This repo is the code version, with its own sample data.

## License

MIT
