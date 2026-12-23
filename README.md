# AI Data Analyst

Chat with your data in plain English. Upload a CSV or Excel file, let the AI clean it, then ask questions like *"Which product has the highest sales?"* — a LangGraph agent picks the right tool (SQL, Python, Chart or Trend), verifies its own work, and answers with charts and insights.

**Stack:** LangGraph · FastAPI · Groq (LLaMA 3.3 70B) · Next.js · Tailwind CSS · SQLite · matplotlib · LangSmith

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-multi--tool%20agent-1C3C3C)
![Next.js](https://img.shields.io/badge/Next.js-000000?logo=nextdotjs&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

<!-- Add a screenshot of the app here once you have one:
![AI Data Analyst demo](screenshots/demo.png)
-->

## Features

- **Upload CSV / Excel** — data is stored in SQLite instantly with a live preview
- **One-click AI cleaning** — duplicate rows removed, missing values filled (numeric columns → rounded mean, text columns → "Unknown"), with a full cleaning report
- **Natural-language Q&A** — ask anything in plain English, no SQL knowledge needed
- **4 specialized tools** — the agent routes every question to SQL, Python, Chart or Trend automatically
- **Self-healing agent** — if generated code fails, the agent reads the error, rewrites the code and retries (up to 3 attempts)
- **Charts** — bar, line and pie charts rendered with matplotlib and shown next to the answer
- **Split-screen chat UI** — your questions on the left; answers, tool badges (SQL / PYTHON / CHART / TREND) and charts on the right
- **Persistent chat memory** — every Q&A is stored in SQLite; refresh the browser and the whole conversation (including charts) comes back
- **Follow-up aware** — the agent sees the last 10 turns of conversation, so "what about profit?" works
- **Full observability** — every LLM call is traced in LangSmith

## How it works

```
CSV / Excel ──▶ /upload ──▶ uploaded_data table ──▶ /clean ──▶ cleaned_data table
                                                                             │
question ──▶ /ask ──▶ LangGraph agent (SQL | Python | Chart | Trend) ────────┘
                          │
                          ▼
              answer + chart + insights ──▶ chat_history ──▶ UI
```

### The LangGraph agent

One agent, seven nodes. On every question the LLM reads the table schema (column names, types and sample rows) plus the recent conversation, then chooses a tool and writes the code itself:

```mermaid
flowchart TD
    A[User question] --> B[agent node<br/>reads schema + chat history<br/>picks a tool and writes code]
    B --> R{router}
    R -->|SQL| S[sql_tool<br/>SELECT-only query]
    R -->|PYTHON| P[python_tool<br/>sandboxed pandas code]
    R -->|CHART| C[chart_tool<br/>label + value query<br/>to PNG chart]
    R -->|TREND| T[trend_tool<br/>time series, pct change<br/>and line chart]
    S --> Q{failed and<br/>retries left?}
    P --> Q
    C --> Q
    T --> Q
    Q -->|yes| F[fix node<br/>LLM sees the error<br/>and rewrites the code]
    F --> R
    Q -->|no| W[report node<br/>writes the final answer<br/>using only real numbers]
    W --> Z[answer + chart + insights<br/>saved to chat history]
```

**Anti-hallucination guardrails**

- The report node may only use names and numbers that appear in the actual tool output — it never invents values
- For "highest / lowest / top" questions the SQL tool must return both the label and the value, so the answer always names the winner along with the number
- All numbers are rounded to 2 decimals end-to-end (cleaning, SQL results, trends and the final report)

## Safety design

- **SQL tool** — single `SELECT` statement only; `DROP`, `DELETE`, `INSERT`, `UPDATE`, `ALTER`, `CREATE`, `PRAGMA` and `ATTACH` are rejected before execution
- **Python tool** — runs with a preloaded `df` DataFrame and only `pandas` / `numpy` in scope; no database connection is available to generated code
- **Charts tool** — queries must return exactly two columns (`label`, `value`), one row per category

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | Next.js (App Router), Tailwind CSS |
| Backend | FastAPI, Uvicorn |
| Agent framework | LangGraph (StateGraph + conditional edges) |
| LLM | LLaMA 3.3 70B via the Groq API |
| Charts | matplotlib (bar / line / pie) |
| Database | SQLite — `uploaded_data`, `cleaned_data`, `chat_history` |
| Tracing | LangSmith |

## Project structure

```
ai-data-analyst/
├── backend/
│   ├── main.py           # FastAPI app: /upload, /clean, /ask, /history + SQLite chat memory
│   ├── agent.py          # LangGraph agent: 7 nodes, 4 tools, self-healing retry loop
│   ├── llm.py            # Groq client (JSON + text calls) with LangSmith tracing
│   ├── charts.py         # matplotlib chart generator
│   ├── requirements.txt
│   ├── .env              # API keys — never commit this file
│   ├── my_data.db        # SQLite database (auto-created)
│   └── charts/           # generated chart PNGs (auto-created)
└── frontend/
    ├── app/
    │   └── page.js       # upload → preview → clean → chat
    ├── components/
    │   └── ChatBox.jsx   # two-column chat: questions | answers & charts
    └── ...               # standard Next.js scaffolding
```

## Getting started

### 1. Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate         # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
```

Create `backend/.env`:

```env
LLM_API_KEY=your_groq_api_key
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=llama-3.3-70b-versatile

# optional — LLM tracing
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your_langsmith_api_key
LANGSMITH_PROJECT=AI-Data-Analyst
```

Start the API:

```bash
python -m uvicorn main:app --reload
```

The API runs at http://127.0.0.1:8000 (interactive docs at http://127.0.0.1:8000/docs).

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000, upload a CSV/Excel file, press **Clean**, and start asking questions. Both servers must be running at the same time.

## API reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Health check |
| `POST` | `/upload` | Upload CSV/XLSX → stored as `uploaded_data`; returns row count, column types and a 5-row preview |
| `POST` | `/clean` | Dedupe + fill missing values → `cleaned_data`; returns a cleaning report |
| `POST` | `/ask` | `{question, session_id}` → `{answer, tool, chart_url, attempts}` |
| `GET` | `/history/{session_id}` | Last 50 messages of a chat session |
| `GET` | `/charts/{filename}` | Generated chart images (static files) |

## Example questions

- Which product has the highest sales and profit?
- Show me sales by region as a pie chart
- What is the monthly sales trend?
- What is the correlation between sales and profit?
- Which category sells the most in the West region?
- Compare quantity sold per product

## Author

Aqsa Rasheed— portfolio project demonstrating multi-tool AI agents with LangGraph, FastAPI and Next.js.

## License

MIT
