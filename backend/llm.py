import os
import re
import json
from dotenv import load_dotenv
from openai import OpenAI
from langsmith import traceable
load_dotenv()

client = OpenAI(
    api_key=os.getenv("LLM_API_KEY"),
    base_url=os.getenv("LLM_BASE_URL"),
)

MODEL = os.getenv("LLM_MODEL")


def _extract_json(text: str) -> dict:
    """LLM ke text se JSON nikalta hai — fences aur extra text handle karta hai."""
    text = text.strip()

    # ```json ... ``` fences hatao
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # pehle { se last } tak ka block uthao
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise

@traceable(name="chat_json", run_type="llm")   
def chat_json(system: str, user: str) -> dict:
    # Attempt 1: Groq ka JSON mode (best quality jab tak na fail ho)
    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )
        return _extract_json(resp.choices[0].message.content)
    except Exception:
        # JSON mode fail (400 Parsing failed) -> niche fallback chalega
        pass

    # Attempt 2: normal mode, parsing khud karte hain
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": system
                + "\n\nIMPORTANT: Reply with ONLY one valid JSON object. No markdown fences, no explanation.",
            },
            {"role": "user", "content": user},
        ],
        temperature=0,
    )
    data = _extract_json(resp.choices[0].message.content)
    if isinstance(data, list):
        data = data[0] if data else {}
    return data

@traceable(name="chat_text", run_type="llm") 
def chat_text(system: str, user: str) -> str:
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.3,
    )
    return resp.choices[0].message.content.strip()


if __name__ == "__main__":
    # Quick test: backend folder mein "python llm.py" chalao
    result = chat_json(
        "You are a router. Reply as JSON with keys: tool, question.",
        'Question: "show me chart of sales by product". Pick tool from: SQL, PYTHON, CHART, TREND.',
    )
    print("chat_json OK ->", result)