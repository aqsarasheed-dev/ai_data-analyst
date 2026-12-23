import json
import sqlite3
import numpy as np
import pandas as pd
from typing import TypedDict, Literal
import uuid, os
from langgraph.graph import StateGraph, START, END

from llm import chat_json, chat_text
import charts

DB_PATH = "my_data.db"
TABLE = "cleaned_data"


# ---------- STATE (Memory jo sab nodes share karte hain) ----------
class AgentState(TypedDict):
    question: str
    history: str      # NEW: pichhli conversation
    tool: str
    code: str
    chart_type: str   # NEW: bar / line / pie
    title: str        # NEW: chart ka title
    attempts: int
    rows: list
    py_result: str
    error: str
    report: str       # NEW: final report
    chart_url: str    # NEW: chart image ka path


# ---------- SCHEMA ----------
def get_schema() -> str:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.execute(f"PRAGMA table_info({TABLE})")
    cols = [(row[1], row[2]) for row in cursor.fetchall()]
    sample = pd.read_sql(f"SELECT * FROM {TABLE} LIMIT 3", conn)
    conn.close()
    lines = [f"- {name} ({dtype})" for name, dtype in cols]
    sample_text = sample.replace({np.nan: None}).to_string(index=False)
    return "\n".join(lines) + "\n\nSample rows:\n" + sample_text


# ---------- Shared SQL runner ----------
def run_select(query: str) -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    try:
        return pd.read_sql(query, conn)
    finally:
        conn.close()


# ---------- NODE 1: AGENT (4 tools ab) ----------
def decide_node(state: AgentState) -> dict:
    history = state.get("history") or ""
    history_block = f"Pichhli conversation (context ke liye):\n{history}\n\n" if history else ""

    system = f"""Tum ek data analyst agent ho. Database mein table "{TABLE}" hai.
Uska schema:
{get_schema()}

{history_block}User ke sawal ke liye TOOL choose karo:

1. SQL   - simple jawab (sum, average, count, top-N, filter, group-by).
   Sirf ek SELECT query (SQLite dialect), table "{TABLE}".
   - For "highest / lowest / top / best" questions: always use GROUP BY on the label column with ORDER BY value DESC (or ASC) and LIMIT 1. Always SELECT BOTH the label column and the value column — never SELECT only an aggregate like SUM(Sales) without the name column. Example: SELECT Product, SUM(Sales) AS total_sales FROM cleaned_data GROUP BY Product ORDER BY total_sales DESC LIMIT 1
2. PYTHON - complex math (correlation, forecasting, multi-step).
   Code `df` use kare (pd aur np pehle se available), AAKHRI LINE par `result = ...`.
3. CHART - user KUCH DEKHNA chahta hai (show, draw, chart, graph, visualize, compare).
   Code = EXACTLY 2 columns wali SELECT query, alias ke sath:
   SELECT <category> AS label, <number> AS value FROM "{TABLE}" GROUP BY ...
   Zyada categories hon to LIMIT 10. chart_type: "bar", "line" ya "pie". Short title do.
4. TREND - time/pattern/growth/increase/decrease/over-time/monthly wale sawal.
   Code = SELECT <time_col> AS label, SUM(<metric>) AS value FROM "{TABLE}"
   GROUP BY <time_col> ORDER BY <time_col>
   Agar months TEXT hain (Jan, Feb...) to sahi order ke liye:
   ORDER BY CASE Month WHEN 'Jan' THEN 1 WHEN 'Feb' THEN 2 ... END
   chart_type: "line", title do.

Sirf ye JSON do:
{{"tool": "SQL", "code": "...", "chart_type": "none", "title": ""}}
"""
    decision = chat_json(system=system, user=state["question"])
    if isinstance(decision, list):
        decision = decision[0] if decision else {}
    if not isinstance(decision, dict):
        decision = {}

    tool = str(decision.get("tool", "PYTHON")).upper()
    return {"tool": tool, "code": decision.get("code", ""),
            "chart_type": decision.get("chart_type", "none"),
            "title": decision.get("title", ""),
            "attempts": 1, "error": "", "chart_url": ""}


# ---------- ROUTER (4 branches ab) ----------
def route_by_tool(state: AgentState) -> Literal["sql_tool", "python_tool", "chart_tool", "trend_tool"]:
    return {"SQL": "sql_tool", "PYTHON": "python_tool",
            "CHART": "chart_tool", "TREND": "trend_tool"}.get(state["tool"], "sql_tool")


FORBIDDEN = ["DROP", "DELETE", "INSERT", "UPDATE", "ALTER", "CREATE", "PRAGMA", "ATTACH"]


def _check_query(query: str) -> str:
    q = query.strip().rstrip(";")
    upper = q.upper()
    if not upper.startswith("SELECT") or any(w in upper for w in FORBIDDEN):
        return "Sirf ek SELECT query allowed hai!"
    return q if q else "Query khali hai!"


def _to_rows(df: pd.DataFrame) -> list:
    clean = df.replace({np.nan: None}).astype(object)
    return [list(df.columns)] + clean.values.tolist()


# ---------- NODE 2: SQL TOOL ----------
def sql_tool_node(state: AgentState) -> dict:
    query = _check_query(state["code"])
    if query.startswith("Sirf") or query.startswith("Query"):
        return {"error": query}
    try:
        df = run_select(query)
        return {"rows": _to_rows(df), "error": ""}
    except Exception as e:
        return {"error": str(e)}


# ---------- NODE 3: PYTHON TOOL ----------
def python_tool_node(state) -> dict:
    question = state["question"]

    # 1) Data HUM khud load karte hain
    conn = sqlite3.connect("my_data.db")
    df = pd.read_sql("SELECT * FROM cleaned_data", conn)
    conn.close()

    # 2) LLM ko sirf `df` pe code likhne ka kehna
    system = """You are a Python data analyst.
A pandas DataFrame named `df` is ALREADY loaded in memory with ALL cleaned data.
Columns: OrderID, OrderDate, Month, Product, Category, Region, Sales, Profit, Quantity.

STRICT RULES:
1. Do NOT import sqlite3. Do NOT use pd.read_sql or to_sql. Do NOT connect to any database — `df` already exists.
2. Use only `df`, pandas (pd) and numpy (np) — they are already available, no imports needed.
3. Store the final answer in a variable named `result` (short text or number).
4. Round every number to 2 decimals: round(x, 2).

Reply as JSON with key "code" containing the Python code."""
    plan = chat_json(system, f"Question: {question}")
    code = plan.get("code", "")

    # 3) exec — df, pd, np pehle se mojood honge
    env = {"df": df, "pd": pd, "np": np}
    exec(code, env)

    return {
        "py_result": str(env.get("result", "(koi result nahi bana)")),
        "code": code,
    }

# ---------- NODE 4: CHART TOOL (NEW) ----------
def chart_tool_node(state: AgentState) -> dict:
    query = _check_query(state["code"])
    if query.startswith("Sirf") or query.startswith("Query"):
        return {"error": query}
    try:
        df = run_select(query)
        if df.shape[1] < 2 or len(df) == 0:
            return {"error": "Chart ke liye 2 columns (label, value) ki query chahiye."}
        fname = charts.make_chart(df, state.get("chart_type") or "bar", state.get("title") or "Chart")
        return {"chart_url": f"/charts/{fname}", "rows": _to_rows(df), "error": ""}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


# ---------- NODE 5: TREND TOOL (NEW) ----------
def trend_tool_node(state: AgentState) -> dict:
    query = _check_query(state["code"])
    if query.startswith("Sirf") or query.startswith("Query"):
        return {"error": query}
    try:
        df = run_select(query)
        if df.shape[1] < 2 or len(df) < 2:
            return {"error": "Trend ke liye time column + metric chahiye (kam az kam 2 rows)."}
        df = df.iloc[:, :2]
        df.columns = ["label", "value"]
        df["value"] = pd.to_numeric(df["value"], errors="coerce")
        df["change_pct"] = (df["value"].pct_change() * 100).round(1)

        fname = charts.make_chart(df, "line", state.get("title") or "Trend over time")

        summary = df.replace({np.nan: None}).to_string(index=False)
        insight = chat_text(
            system="Tum data analyst ho. Ye time-period wise numbers hain. 4 lines mein likho: "
                   "sab se zyada kis period mein, sab se kam kis mein, overall growth/decline pattern, "
                   "aur 1 line recommendation. Simple English.",
            user=summary,
        )
        return {"rows": _to_rows(df), "py_result": insight,
                "chart_url": f"/charts/{fname}", "error": ""}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


# ---------- CHECK: error hai to fix, warna report ----------
def after_tool(state: AgentState) -> Literal["fix", "report"]:
    if state.get("error") and state["attempts"] < 3:
        return "fix"
    return "report"


# ---------- NODE 6: FIX (retry loop) ----------
def fix_node(state: AgentState) -> dict:
    system = f"""Tum data analyst agent ho. Table "{TABLE}" ka schema:
{get_schema()}

Pichhla {state['tool']} code FAIL ho gaya.

Purana code:
{state['code']}

Error:
{state['error']}

Error fix kar ke naya code do. Rules: SQL/CHART/TREND -> sirf SELECT
(CHART/TREND ki query mein 2 columns: AS label, AS value);
PYTHON -> `df` use karo, last line `result = ...`.
Sirf JSON do: {{"tool": "...", "code": "...", "chart_type": "...", "title": "..."}}
"""
    decision = chat_json(system=system, user=state["question"])
    return {"code": decision["code"], "attempts": state["attempts"] + 1, "error": ""}



# ---------- NODE 7: FINAL REPORT ----------
def report_node(state: AgentState) -> dict:
    if state.get("error"):
        return {"report": f"Sorry, answer could not be generated after 3 tries. Last error: {state['error']}"}

    parts = []
    if state.get("rows"):
        parts.append(json.dumps(state["rows"], ensure_ascii=False))
    if state.get("py_result"):
        parts.append(str(state["py_result"]))
    result_text = "\n".join(parts) if parts else "(no data)"

    history = state.get("history") or ""
    hist_block = f"\nPrevious conversation:\n{history}" if history else ""
    chart_line = f"\n(A chart was generated: {state['chart_url']})" if state.get("chart_url") else ""

    try:
        report = chat_text(
            system="You are a data analyst. Write the final report in PLAIN TEXT only. "
                   "NEVER use markdown symbols like ** or * or # or backticks. "
                   "Format: 1-2 line direct answer, then a line 'Insights:' followed by "
                   "2-3 bullet lines starting with '-', then a line 'Recommendation:'. "
                   "STRICT RULES: Use ONLY numbers and names present in the result text. "
                   "NEVER invent product names, numbers or percentages. If result text is "
                   "'(no data)', say that no answer could be found. Simple English.",
            user=f"Question: {state['question']}{hist_block}\n\nTool: {state['tool']}\nResult:\n{result_text}{chart_line}",
        )
    except Exception:
        # LLM fail ho jaye to bhi chart/data user ko dikhe — poora jawab zaya nahi hoga
        report = (f"Question: {state['question']}\n\nResult:\n{result_text}\n\n"
                  "(Note: AI report generation failed — this is the raw result.)")

    return {"report": report}


# ---------- GRAPH ----------
def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("agent", decide_node)
    graph.add_node("sql_tool", sql_tool_node)
    graph.add_node("python_tool", python_tool_node)
    graph.add_node("chart_tool", chart_tool_node)
    graph.add_node("trend_tool", trend_tool_node)
    graph.add_node("fix", fix_node)
    graph.add_node("report", report_node)

    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", route_by_tool)
    graph.add_conditional_edges("sql_tool", after_tool)
    graph.add_conditional_edges("python_tool", after_tool)
    graph.add_conditional_edges("chart_tool", after_tool)
    graph.add_conditional_edges("trend_tool", after_tool)
    graph.add_conditional_edges("fix", route_by_tool)
    graph.add_edge("report", END)

    return graph.compile()


analyst_app = build_graph()