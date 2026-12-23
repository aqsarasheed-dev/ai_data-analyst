"use client";

import { useEffect, useState } from "react";

const API_URL = "http://127.0.0.1:8000";

// markdown ke ** aur * hatao
function cleanText(text) {
  if (!text) return "";
  return text.replace(/\*\*/g, "").replace(/\*/g, "");
}

// chart ka poora URL banao
function chartSrc(url) {
  if (!url) return "";
  return `${API_URL}${url.startsWith("/") ? "" : "/"}${url}`;
}

// naya session id banao
function newSessionId() {
  return "s_" + Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
}

const TOOL_COLORS = {
  SQL: "bg-blue-600",
  PYTHON: "bg-purple-600",
  CHART: "bg-green-600",
  TREND: "bg-orange-500",
};

export default function ChatBox() {
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [sessionId, setSessionId] = useState("");

  // 1) Mount pe: session_id localStorage se lo (warna naya bana ke save karo)
  useEffect(() => {
    let sid = localStorage.getItem("session_id");
    if (!sid) {
      sid = newSessionId();
      localStorage.setItem("session_id", sid);
    }
    setSessionId(sid);
  }, []);

  // 2) Session ready hote hi: purani chat backend se load karo
  useEffect(() => {
    if (!sessionId) return;

    async function loadOldChat() {
      try {
        const res = await fetch(`${API_URL}/history/${sessionId}`);
        if (!res.ok) return;
        const data = await res.json();
        const base = Date.now();
        const old = (data.messages || []).map((m, i) => ({
          id: base + i,
          role: m.role,
          text: m.content || "",
          tool: m.tool || "",
          chartUrl: m.chart_url ? chartSrc(m.chart_url) : "",
          old: true, // purana message — LATEST badge nahi lagega
        }));
        setMessages(old);
      } catch {
        // history load fail ho to bhi chat chalne do
      }
    }

    loadOldChat();
  }, [sessionId]);

  // 3) New Chat: naya session banao, screen saaf karo
  const handleNewChat = () => {
    const sid = newSessionId();
    localStorage.setItem("session_id", sid);
    setSessionId(sid);
    setMessages([]);
    setQuestion("");
  };

  const handleAsk = async (e) => {
    e.preventDefault();
    const q = question.trim();
    if (!q || !sessionId) return;

    // FIX: sirf EK Date.now() call — ids kabhi collide nahi honge
    const userId = Date.now();
    const aiId = userId + 1;

    setMessages((prev) => [
      ...prev,
      { id: userId, role: "user", text: q },
      { id: aiId, role: "assistant", text: "", isLoading: true },
    ]);
    setQuestion("");

    try {
      const res = await fetch(`${API_URL}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: q, session_id: sessionId }),
      });
      const data = await res.json();

      setMessages((prev) =>
        prev.map((m) =>
          m.id === aiId
            ? {
                ...m,
                text: data.answer ?? data.detail ?? "Koi jawab nahi mila",
                tool: data.tool || "",
                chartUrl: data.chart_url ? chartSrc(data.chart_url) : "",
                attempts: data.attempts,
                isLoading: false,
              }
            : m
        )
      );
    } catch {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === aiId
            ? {
                ...m,
                text: "Server se connection fail. Backend chal raha hai? (python -m uvicorn main:app --reload)",
                isLoading: false,
              }
            : m
        )
      );
    }
  };

  const userMsgs = messages.filter((m) => m.role === "user");
  const aiMsgs = messages.filter((m) => m.role === "assistant");
  const latestAiId = aiMsgs.length ? aiMsgs[aiMsgs.length - 1].id : null;

  return (
    <div className="mt-6">
      {/* Top bar: New Chat button */}
      <div className="flex justify-between items-center mb-3">
        <h2 className="text-lg font-bold text-black">AI Data Analyst</h2>
        <button
          onClick={handleNewChat}
          className="bg-[#D9541E] text-white px-4 py-2 rounded-lg text-sm hover:bg-[#b8431a]"
        >
          + New Chat
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* LEFT: sirf questions */}
        <div className="bg-white rounded-xl shadow p-4 flex flex-col">
          <h3 className="font-bold text-black mb-3">💬 Chat</h3>
          <div className="flex-1 space-y-2 overflow-y-auto max-h-96 mb-3">
            {userMsgs.length === 0 && (
              <p className="text-sm text-gray-500">
                Chat with your Data!
              </p>
            )}
            {userMsgs.map((m) => (
              <div key={m.id} className="flex justify-end">
                <div className="bg-[#D9541E] text-white px-3 py-2 rounded-lg max-w-[85%] text-sm">
                  {m.text}
                </div>
              </div>
            ))}
          </div>
          <form onSubmit={handleAsk} className="flex gap-2">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask your question..."
              className="flex-1 border border-gray-300 rounded-lg px-3 py-2 text-black text-sm"
            />
            <button
              type="submit"
              className="bg-[#D9541E] text-white px-4 py-2 rounded-lg text-sm hover:bg-[#b8431a]"
            >
              Send
            </button>
          </form>
        </div>

        {/* RIGHT: answers + charts */}
        <div className="bg-white rounded-xl shadow p-4">
          <h3 className="font-bold text-black mb-3">📊 Answers & Charts</h3>
          <div className="space-y-4 overflow-y-auto max-h-[28rem]">
            {aiMsgs.length === 0 && (
              <p className="text-sm text-gray-500">Agent Response </p>
            )}
            {aiMsgs.map((m) => (
              <div key={m.id} className="border border-gray-200 rounded-lg p-3">
                <div className="flex items-center gap-2 mb-1 flex-wrap">
                  {m.tool && (
                    <span
                      className={`${
                        TOOL_COLORS[m.tool] || "bg-gray-600"
                      } text-white text-xs px-2 py-0.5 rounded`}
                    >
                      {m.tool}
                    </span>
                  )}
                  {m.id === latestAiId && !m.old && (
                    <span className="bg-black text-white text-xs px-2 py-0.5 rounded">
                      LATEST
                    </span>
                  )}
                  {m.attempts > 1 && (
                    <span className="text-xs text-gray-500">
                      ({m.attempts}  fix in tries  )
                    </span>
                  )}
                </div>
                {m.isLoading ? (
                  <p className="text-sm text-gray-500 italic">Agents is Thinking...</p>
                ) : (
                  <p className="text-sm text-black whitespace-pre-wrap">{cleanText(m.text)}</p>
                )}
                {m.chartUrl && (
                  <img src={m.chartUrl} alt="Chart" className="mt-2 rounded border max-w-full" />
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}