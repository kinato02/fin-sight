# FinSight — Smart Expense & Financial Analyzer

> Understand your money. Control your spending. Reach your goals.

A Python-based personal finance platform that goes beyond expense tracking:
it explains spending patterns, flags unusual transactions, monitors budgets,
tracks savings goals, estimates future expenses, and answers natural-language
questions about your own data.

**Core design principle:** Python calculates every number. The AI layer only
*explains* numbers that have already been calculated — it never invents
figures. The app is **fully functional without any AI API key** (it falls
back to rule-based, templated insights).

## Features

- Manual income/expense entry and full CRUD
- CSV import pipeline (validates columns, parses dates/amounts, removes duplicates, auto-categorizes)
- Rule-based keyword categorizer (Uber → Transportation, Netflix → Entertainment, etc.)
- Dashboard: KPIs, category pie chart, monthly trend, daily spending, payment-method breakdown
- Budget tracking with usage warnings (≥80%) and exceeded alerts (≥100%)
- Anomaly detection using IQR and z-score methods
- Subscription/recurring-payment detection with estimated monthly cost
- Financial goals with contribution tracking and estimated completion date
- Future expense estimation (moving-average baseline + linear regression once enough history exists)
- AI insights panel (3–5 observations) — AI-generated if a key is configured, rule-based otherwise
- Natural-language chat over your own data ("How much did I spend on food this month?")
- Downloadable monthly reports (Markdown)

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.10+ |
| UI | Streamlit |
| Data processing | Pandas |
| Database | SQLite |
| Charts | Plotly |
| Machine learning | Scikit-learn (anomaly detection, forecasting) |
| AI | Gemini API / OpenAI API (optional) |
| Tests | Pytest |

## Step-by-Step: Running This On Your PC

### 1. Get the code
Clone this repo, or download it as a ZIP from GitHub (**Code → Download ZIP**) and extract it.

```bash
git clone https://github.com/<your-username>/fin-sight.git
cd fin-sight
```

### 2. Check Python is installed
```bash
python --version
```
You need **Python 3.10+**. If this fails on Windows, try `py --version`. If Python
isn't installed, get it from [python.org/downloads](https://python.org/downloads)
(on Windows, check "Add Python to PATH" during install).

### 3. Create and activate a virtual environment
This keeps FinSight's packages separate from everything else on your machine.

```bash
python -m venv venv
```

Activate it:
- **Windows (PowerShell):** `venv\Scripts\Activate.ps1`
- **Windows (cmd):** `venv\Scripts\activate.bat`
- **Mac/Linux:** `source venv/bin/activate`

Your terminal prompt should now start with `(venv)`.

### 4. Install dependencies
```bash
pip install -r requirements.txt
```

### 5. (Optional) Configure AI insights
The app is **fully functional without this** — it uses rule-based insights instead. Skip if you just want to try it out.

```bash
cp .env.example .env      # Mac/Linux
copy .env.example .env    # Windows
```
Open `.env` in any text editor, set `AI_PROVIDER=gemini` (or `openai`), and paste
your API key on the matching line.

### 6. Run the app
```bash
streamlit run app.py
```
Your browser should open automatically to `http://localhost:8501`. If not, copy
that URL into your browser manually.

### 7. Explore the app
1. **Sidebar → "Load sample data"** — populates 3 months of realistic sample
   transactions so you can see everything working immediately.
2. **Dashboard** — pick a month, see income/expenses/savings, charts, budget
   bars, AI insights, goals, and flagged unusual transactions.
3. **Transactions** — add entries manually, import your own CSV (needs `date`,
   `description`, `amount` columns), or browse/search/delete existing ones.
4. **Budgets** — set a monthly limit per category (e.g. Food, ₹8000, 2026-08)
   and watch usage bars update.
5. **Goals** — create a savings goal, log contributions, track progress and
   estimated completion.
6. **Subscriptions** — auto-detects recurring merchants (needs 2+ months of
   the same amount).
7. **Forecast** — estimated next month's expenses.
8. **AI Chat** — ask things like *"What was my biggest expense?"* or *"How
   much do I spend on subscriptions?"*
9. **Reports** — download a Markdown summary for any month.

### 8. Stop / restart the app
Press `Ctrl+C` in the terminal to stop it. To run it again later, you only need
to repeat step 3 (activate the venv) and step 6 (`streamlit run app.py`) — no
need to reinstall anything.

## Running Tests

```bash
pip install pytest
pytest tests/ -v
```

Tests cover the analytics engine (metrics, anomaly detection) and the CSV
import pipeline (categorization, amount/date normalization, deduplication).

## Project Structure

```
fin-sight/
├── app.py                     # Streamlit entry point
├── requirements.txt
├── README.md
├── .env.example
│
├── data/
│   └── sample_transactions.csv
│
├── database/
│   ├── db.py                  # SQLite connection helpers
│   └── schema.sql
│
├── services/
│   ├── transaction_service.py # CRUD + CSV import pipeline + categorization
│   ├── budget_service.py
│   ├── goal_service.py
│   └── subscription_service.py
│
├── analytics/
│   ├── metrics.py             # income/expense/savings/category calculations
│   ├── anomaly.py             # IQR + z-score anomaly detection
│   └── forecasting.py         # moving average + linear regression
│
├── ai/
│   ├── assistant.py           # provider-agnostic Gemini/OpenAI client
│   ├── prompts.py
│   └── insights.py            # builds summaries, generates insights/chat answers
│
├── ui/
│   ├── dashboard.py
│   ├── transactions.py
│   ├── budgets.py
│   ├── goals.py
│   ├── subscriptions.py
│   ├── forecast.py
│   ├── chat.py
│   └── reports.py
│
└── tests/
    ├── test_metrics.py
    ├── test_importer.py
    └── test_anomaly.py
```

## How Key Features Work

**CSV import pipeline:** upload → validate required columns (`date`,
`description`, `amount`) → parse multiple date formats → normalize amounts
(strips currency symbols/commas, handles parenthesized negatives) → drop
invalid rows → remove duplicates within the file → skip rows already in the
database → auto-categorize → insert.

**Categorization:** a keyword-rule engine matches transaction descriptions
against category dictionaries (see `CATEGORY_RULES` in
`services/transaction_service.py`). Anything unmatched falls into "Other" —
a natural place to later plug in an AI/NLP classifier.

**Anomaly detection:** per category, IQR flags amounts outside
`Q1 − 1.5×IQR` to `Q3 + 1.5×IQR`; z-score flags amounts more than a
threshold number of standard deviations from the category mean. Categories
need a minimum transaction count before either method runs, since a small
sample can't establish what's "normal." These are statistical alerts, not
proof of fraud.

**Forecasting:** starts with a simple moving-average baseline (always
available), and switches to a scikit-learn linear regression trend once at
least 4 months of history exist. Always shown as an estimate.

**AI layer:** `ai/insights.py` builds a structured JSON summary using only
values from `analytics/metrics.py`, `budget_service`, and `anomaly.py`. If
an AI provider is configured (`ai/assistant.py`), that JSON is sent to
Gemini or OpenAI with a system prompt instructing it to explain — not
invent — numbers. If no provider is configured, or the API call fails, the
app falls back to deterministic, templated observations built from the same
JSON, so the feature never breaks.

## Security & Privacy

- API keys are read from environment variables (`.env`, gitignored) — never hard-coded.
- All SQL uses parameterized queries.
- CSV uploads are validated for required columns and a row-count limit.
- No AI-generated output is presented as professional financial, tax, or investment advice.
- If you deploy this publicly, add authentication before exposing anyone's transaction data.

## Roadmap

| Version | Focus |
|---|---|
| v1 | Manual transactions + SQLite + basic totals |
| v2 | Dashboard + charts + categories + budgets |
| v3 | CSV import + anomaly detection + subscriptions |
| v4 | AI insights + AI chat + reports |
| v5 | Forecasting + goals + tests + polish *(this build)* |

## License

Personal / portfolio project — use freely.
