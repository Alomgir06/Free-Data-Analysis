"use client";
import { useEffect, useState } from "react";
import { aiReady, askWhich, describe, REASONS } from "@/lib/assist";
import { byId } from "@/lib/registry";
import { suggest, type Advice } from "@/lib/suggest";
import type { Column, Entry, Params } from "@/lib/types";

export function useAi() {
  const [ready, setReady] = useState(false);
  const [on, setOn] = useState(true);
  useEffect(() => { let live = true; aiReady().then((r) => { if (!live) return; setReady(r); try { setOn(localStorage.getItem("ai") !== "off"); } catch {} }); return () => { live = false; }; }, []);
  return { ready, on: ready && on, turn: (v: boolean) => { setOn(v); try { localStorage.setItem("ai", v ? "on" : "off"); } catch {} } };
}
export default function Helper({ columns, choose }: { columns: Column[]; choose: (e: Entry, p: Params) => void }) {
  const ai = useAi();
  const [question, setQuestion] = useState("");
  const [hide, setHide] = useState(false);
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<(Advice & { by: "ai" | "rules"; note?: string; about: Column[] }) | null>(null);
  async function ask() {
    const q = question.trim();
    if (!q && columns.length === 0) return;
    if (!ai.on || !q) { setAnswer({ ...suggest(q, columns), by: "rules", about: columns }); return; }
    setBusy(true);
    const r = await askWhich(q, columns, hide);
    setBusy(false);
    if ("ok" in r) setAnswer({ ...suggest(q, columns), by: "rules", about: columns, note: `${REASONS[r.reason] ?? "The AI could not answer just now."} These suggestions come from the site’s built-in rules instead.` });
    else setAnswer({ ...r, by: "ai", about: columns });
  }
  return (
    <section className="panel helper">
      <h2>Not sure which analysis to use?</h2>
      <form className="ask" onSubmit={(e) => { e.preventDefault(); if (!busy) void ask(); }}>
        <label className="field"><span>What do you want to find out? Write in any language.</span><textarea rows={2} maxLength={600} value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Is plant height different between the three fertilisers?" onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); if (!busy) void ask(); } }} /></label>
        <button className="main" disabled={busy || (!question.trim() && columns.length === 0)}>{busy ? "Thinking…" : "Suggest"}</button>
      </form>
      {ai.ready && <div className="row">
        <label className="field check"><input type="checkbox" checked={ai.on} onChange={(e) => ai.turn(e.target.checked)} />Use AI</label>
        {ai.on && columns.length > 0 && <label className="field check"><input type="checkbox" checked={hide} onChange={(e) => setHide(e.target.checked)} />Hide my column names from the AI</label>}
      </div>}
      {ai.on && <details className="sent"><summary>What the AI is sent</summary>
        <p>Your question goes to Google’s Gemini, which may use it to improve its products, so please leave out names and other private details. {columns.length > 0 ? "With it go the type and counts of each column, shown below. No values from your table are sent." : "No file is open, so nothing else is sent."}</p>
        {columns.length > 0 && <pre>{describe(columns, hide).map((c, i) => `${c.name ?? `column ${i + 1}`}: ${c.kind}, ${c.n} values, ${c.levels} different, ${c.missing} missing`).join("\n")}</pre>}
      </details>}
      {/* An answer about another table would point at the wrong columns. */}
      {answer?.about === columns && <div className="answer" aria-live="polite">
        {answer.note && <p className="note">{answer.note}</p>}
        <p><small>{answer.by === "ai" ? "AI draft, please verify" : "From the site’s built-in rules"}</small><br />{answer.text}</p>
        {answer.picks.length > 0 && <ul>{answer.picks.map((p) => { const e = byId(p.id)!; return <li key={p.id}><button onClick={() => choose(e, p.params)}>{e.name}</button><span>{p.why}</span></li>; })}</ul>}
      </div>}
    </section>
  );
}
