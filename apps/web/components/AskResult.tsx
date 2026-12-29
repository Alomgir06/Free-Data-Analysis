"use client";
import { useState } from "react";
import { askResult, REASONS } from "@/lib/assist";
import { render } from "@/lib/text";
import type { Entry, Outcome } from "@/lib/types";
import { useAi } from "./Helper";
const READY = ["Explain this result in simple words", "ফলাফলটা সহজ বাংলায় বুঝিয়ে দিন", "Write a results paragraph for my paper"];
export default function AskResult({ entry, outcome }: { entry: Entry; outcome: Outcome }) {
  const ai = useAi();
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  if (!ai.on) return null;
  async function ask(q: string) {
    if (!q.trim() || busy) return;
    setQuestion(q); setBusy(true); setError("");
    const r = await askResult(q, entry.id, outcome);
    setBusy(false);
    // The AI wrote placeholders; the values come from the analysis output here.
    if (r.ok) setText(render([{ text: r.text }], outcome)); else { setText(""); setError(REASONS[r.reason] ?? "The AI could not answer just now. Please try again later."); }
  }
  return (
    <>
      <h3>Ask about this result</h3>
      <div className="row">{READY.map((q) => <button key={q} className="quiet" disabled={busy} onClick={() => void ask(q)}>{q}</button>)}</div>
      <form className="ask" onSubmit={(e) => { e.preventDefault(); void ask(question); }}>
        <label className="field"><span>Your question. The AI is told which analysis this is and whether each check passed, not your data or the values.</span><input value={question} maxLength={600} onChange={(e) => setQuestion(e.target.value)} /></label>
        <button disabled={busy || !question.trim()}>{busy ? "Thinking…" : "Ask"}</button>
      </form>
      {error && <p className="error" role="alert">{error}</p>}
      {text && <div className="draft"><strong>AI draft, please verify</strong><p aria-live="polite">{text}</p><p className="muted">The AI wrote the words. Every number was filled in from the analysis above.</p></div>}
    </>
  );
}
