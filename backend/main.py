from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import pandas as pd
import numpy as np
import sqlite3
import os
import shutil

from agent import analyst_app


app = FastAPI()
os.makedirs("charts", exist_ok=True)
app.mount("/charts", StaticFiles(directory="charts"), name="charts")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # local app ke liye theek hai
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------- CHAT MEMORY (SQLite) ----------------

DB_NAME = "my_data.db"   # same file jahan uploaded_data / cleaned_data hain


def init_chat_table():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            tool TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    try:
        conn.execute("ALTER TABLE chat_history ADD COLUMN chart_url TEXT")
    except sqlite3.OperationalError:
        pass  # column pehle se hai
    conn.commit()
    conn.close()


def save_message(session_id, role, content, tool=None, chart_url=None):
    conn = sqlite3.connect(DB_NAME)
    conn.execute(
        "INSERT INTO chat_history (session_id, role, content, tool, chart_url) "
        "VALUES (?, ?, ?, ?, ?)",
        (session_id, role, content, tool, chart_url),
    )
    conn.commit()
    conn.close()


def load_history(session_id, limit=10):
    conn = sqlite3.connect(DB_NAME)
    rows = conn.execute(
        "SELECT role, content, tool, chart_url FROM chat_history "
        "WHERE session_id = ? ORDER BY id DESC LIMIT ?",
        (session_id, limit),
    ).fetchall()
    conn.close()
    return [
        {"role": r, "content": c, "tool": t, "chart_url": u}
        for r, c, t, u in reversed(rows)   # purana -> naya order
    ]


init_chat_table()   # app start hote hi table ready


# ---------------- BASIC ----------------

@app.get("/health")
def health():
    return {"status": "ok"}


# ---------------- UPLOAD ----------------

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    is_csv = file.filename.endswith(".csv")
    is_excel = file.filename.endswith(".xlsx")

    if not (is_csv or is_excel):
        raise HTTPException(status_code=400, detail="Sirf CSV ya Excel (.xlsx) file allowed hai!")

    file_location = f"temp_{file.filename}"
    with open(file_location, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        if is_csv:
            df = pd.read_csv(file_location)
        else:
            df = pd.read_excel(file_location, engine="openpyxl")

        conn = sqlite3.connect(DB_NAME)
        df.to_sql("uploaded_data", conn, if_exists="replace", index=False)
        conn.close()

        preview = df.head(5).replace({np.nan: None}).to_dict(orient="records")
        columns_info = df.dtypes.astype(str).to_dict()

        return {
            "message": "File upload successful!",
            "total_rows": len(df),
            "columns": columns_info,
            "preview": preview,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")
    finally:
        if os.path.exists(file_location):
            os.remove(file_location)


# ---------------- CLEAN ----------------

@app.post("/clean")
def clean_data():
    try:
        conn = sqlite3.connect(DB_NAME)
        df = pd.read_sql("SELECT * FROM uploaded_data", conn)

        original_rows = len(df)

        # duplicates hatao
        df = df.drop_duplicates()
        duplicates_removed = original_rows - len(df)

        # missing values fix karo
        missing_values = df.isnull().sum().sum()
        for col in df.columns:
            if pd.api.types.is_numeric_dtype(df[col]):
                mean_val = round(df[col].mean(), 2)          # CHANGED: 2 decimal round
                df[col] = df[col].fillna(mean_val)
            else:
                df[col] = df[col].fillna("Unknown")

        df.to_sql("cleaned_data", conn, if_exists="replace", index=False)
        conn.close()

        return {
            "message": "Data cleaning successful!",
            "original_rows": original_rows,
            "duplicates_removed": duplicates_removed,
            "missing_values_fixed": int(missing_values),
            "cleaned_rows": len(df),
            "preview_clean_data": df.head(5).replace({np.nan: None}).to_dict(orient="records"),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")


# ---------------- ASK (LangGraph agent) ----------------

class AskRequest(BaseModel):
    question: str
    session_id: str | None = None


@app.post("/ask")
def ask(req: AskRequest):
    try:
        sid = req.session_id or "demo"

        # CHANGED: history TEXT format mein (pehle dicts ki list ja rahi thi)
        msgs = load_history(sid)
        history = "\n".join(
            f"User: {m['content']}" if m["role"] == "user" else f"Analyst: {m['content']}"
            for m in msgs
        )

        state = {
            "question": req.question,
            "history": history,
            "attempts": 0,
        }
        final = analyst_app.invoke(state)

        answer = final.get("report") or "Sorry, is sawal ka jawab data se nahi nikal saka."
        tool_name = final.get("tool", "")
        chart_url = final.get("chart_url")

        # CHANGED: chart_url bhi DB mein save ho raha hai
        save_message(sid, "user", req.question)
        save_message(sid, "assistant", answer, tool=tool_name, chart_url=chart_url)

        return {
            "answer": answer,
            "tool": tool_name,
            "chart_url": chart_url,
            "attempts": final.get("attempts", 1),
        }
    except Exception as e:
        import traceback
        traceback.print_exc()   # terminal mein EXACT file aur line dikhegi
        raise HTTPException(status_code=500, detail=f"Agent error: {e}")


# ---------------- HISTORY (NEW: refresh ke baad purani chat wapis) ----------------

@app.get("/history/{session_id}")
def get_history(session_id: str):
    msgs = load_history(session_id, limit=50)
    return {"messages": msgs}