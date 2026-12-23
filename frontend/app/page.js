"use client";

import { useState } from "react";
import Uploader from "@/components/uploader";
import CleaningReport from "@/components/cleaningreport";
import DataTable from "@/components/datatable";
import ChatBox from "@/components/chatbox";
import { API_URL } from "@/lib/api";

// backend preview (records) ko table rows (matrix) mein badlo
function recordsToRows(records) {
  if (!records?.length) return [];
  const cols = Object.keys(records[0]);
  return [cols, ...records.map((r) => cols.map((c) => r[c]))];
}

export default function Home() {
  const [uploadInfo, setUploadInfo] = useState(null);
  const [cleanReport, setCleanReport] = useState(null);
  const [cleanPreview, setCleanPreview] = useState([]);
  const [cleaning, setCleaning] = useState(false);

  async function cleanData() {
    setCleaning(true);
    try {
      const res = await fetch(`${API_URL}/clean`, { method: "POST" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Clean failed");
      setCleanReport(data);
      setCleanPreview(data.preview_clean_data || []);
    } catch (e) {
      alert(e.message);
    } finally {
      setCleaning(false);
    }
  }

  function reset() {
    setUploadInfo(null);
    setCleanReport(null);
    setCleanPreview([]);
  }

  return (
    <main className="max-w-4xl mx-auto p-6 space-y-6">
      <header>
        <h1 className="text-2xl font-bold">🤖 AI Data Analyst</h1>
        <p className="text-gray-600">Upload  → Clean  → Analyze  → Chat with your data</p>
      </header>

      {!uploadInfo && <Uploader onUpload={setUploadInfo} />}

      {uploadInfo && (
        <section className="rounded-2xl border p-4 space-y-3">
          <div className="flex justify-between items-center">
            <h2 className="font-semibold">✓ File uploaded — {uploadInfo.total_rows} rows</h2>
            <button onClick={reset} className="text-sm text-gray-500 underline">New file</button>
          </div>
          <DataTable rows={recordsToRows(uploadInfo.preview)} title="Raw data (first 5 rows)" />
          {!cleanReport && (
            <button onClick={cleanData} disabled={cleaning}
              className="bg-[#D9541E] hover:bg-[#C2481A] text-white px-4 py-2 rounded-xl disabled:opacity-50 transition">
              {cleaning ? "Cleaning..." : "🧹 Clean Data"}
            </button>
          )}
        </section>
      )}

      {cleanReport && (
        <section className="space-y-3">
          <h2 className="font-semibold">Cleaning Report</h2>
          <CleaningReport report={cleanReport} />
          <DataTable rows={recordsToRows(cleanPreview)} title="Cleaned data (first 5 rows)" />
        </section>
      )}
      {cleanReport && <ChatBox />}
    </main>
  );
}