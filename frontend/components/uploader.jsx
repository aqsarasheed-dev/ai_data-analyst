"use client";

import { useState, useRef } from "react";
import { API_URL } from "@/lib/api";

export default function Uploader({ onUpload }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function upload(file) {
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await fetch(`${API_URL}/upload`, { method: "POST", body: fd });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Upload failed");
      onUpload(data);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      onClick={() => inputRef.current?.click()}
      onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => { e.preventDefault(); setDragging(false); upload(e.dataTransfer.files[0]); }}
      className={`border-2 border-dashed rounded-2xl p-10 text-center cursor-pointer transition
         ${dragging ? "border-[#D9541E] bg-[#F7EBE0]" : "border-gray-300 hover:border-[#D9541E]/60 hover:bg-[#FAF6ED]"}`}
    >
      <input ref={inputRef} type="file" accept=".csv,.xlsx" className="hidden"
        onChange={(e) => upload(e.target.files[0])} />
      {busy ? (
        <p className="text-[#D9541E] font-medium">Uploading...</p>
      ) : (
        <>
          <p className="text-4xl">📂</p>
          <p className="mt-2 font-medium">Drop your CSV or Excel file</p>
          <p className="text-sm text-gray-500">or click to choose a file (.csv, .xlsx)</p>
        </>
      )}
      {error && <p className="mt-3 text-red-600 text-sm">{error}</p>}
    </div>
  );
}