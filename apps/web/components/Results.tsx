"use client";
import { useState } from "react";
import { call } from "@/lib/engine";
import { save } from "@/lib/save";
import { ANSWER_BN, TEXT, type Lang } from "@/lib/easy";
import { SITE } from "@/lib/site";
import { cell, methods, render } from "@/lib/text";
import type { Entry, Outcome, Params } from "@/lib/types";
import AskResult from "./AskResult";
import DataTable from "./DataTable";
import type { Told } from "./Easy";
import Figure from "./Figure";

function Draft({ title, text, set }: { title: string; text: string; set: (t: string) => void }) {
  const [done, setDone] = useState(false);
  return (
    <div className="draft"><div className="row between"><strong>{title}</strong><button className="quiet" onClick={async () => { await navigator.clipboard.writeText(text); setDone(true); setTimeout(() => setDone(false), 1500); }}>{done ? "Copied" : "Copy"}</button></div>
      <textarea aria-label={title} value={text} rows={Math.min(12, Math.ceil(text.length / 85) + 1)} onChange={(e) => set(e.target.value)} /></div>);
}
export default function Results({ entry, params, outcome: o, style, restyle, busy, told, lang }: { told?: Told; lang: Lang; entry: Entry; params: Params; outcome: Outcome; style: string; restyle: (s: string) => void; busy: boolean }) {
  const [tables, setTables] = useState(o.tables);
  const [drafts, setDrafts] = useState(() => [render(entry.results, o), methods(entry.methods, o, params)]);
  const titles = ["Results paragraph", "Methods paragraph"];
  const [making, setMaking] = useState(false);
  const [trouble, setTrouble] = useState("");
  const lead = render(entry.interpretation, o), bn = told && lang === "bn" && ANSWER_BN[entry.id];
  async function word() {
    setMaking(true); setTrouble("");
    try {
      const report = {
        title: o.test, lead, why: told && (TEXT.en.reason[told.reason] ?? TEXT.en.whichWhy), notes: o.notes, steps: o.steps, versions: o.versions, renamed: JSON.stringify(tables) !== JSON.stringify(o.tables),
        tables: tables.map((t) => ({ title: t.title, columns: t.columns, rows: t.rows.map((r) => r.map((v, j) => cell(v, t.columns[j]))), right: t.columns.map((_, j) => t.rows.some((r) => typeof r[j] === "number")) })),
        drafts: titles.map((title, i) => ({ title, text: drafts[i] })), made: `Made with ${SITE.name}, ${new Date().toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" })}.`,
      };
      save(await call<Uint8Array<ArrayBuffer>>("word", { report }), `${entry.id}_report.docx`);
    } catch (e) { setTrouble(`The report could not be made. ${(e as Error).message}`); } finally { setMaking(false); }
  }
  return (
    <section className="panel results">
      <div className="row between"><h2>{o.test}</h2><div className="row"><button className="main" disabled={making} onClick={() => void word()}>{making ? "Making the report…" : "Word report"}</button><button onClick={async () => save(await call<Uint8Array<ArrayBuffer>>("excel", { tables, details: true, renamed: JSON.stringify(tables) !== JSON.stringify(o.tables) }), `${entry.id}.xlsx`)}>All tables (Excel)</button><button onClick={async () => save(await call<Uint8Array<ArrayBuffer>>("code"), `${entry.id}_code.zip`)}>Code and data</button></div></div>
      {trouble && <p role="alert" className="error">{trouble}</p>}
      <p className={told ? "lead plain" : "lead"} lang={bn ? "bn" : "en"}>{bn ? render(bn, o) : lead}</p>
      {told && <p className="why" lang={bn ? "bn" : "en"}><strong>{bn ? "কেন এই পরীক্ষা?" : "Why this test?"}</strong> {TEXT[bn ? "bn" : "en"].reason[told.reason] ?? TEXT[bn ? "bn" : "en"].whichWhy}</p>}
      {o.notes.map((n) => <p key={n} className="note">{n}</p>)}
      <AskResult entry={entry} outcome={o} />
      <div className="row between"><h3>Figures</h3><label className="field inline"><span>Style</span><select value={style} disabled={busy} onChange={(e) => restyle(e.target.value)}><option value="journal">Journal</option><option value="prism">Prism-like</option></select></label></div>
      <div className="figures">{o.figures.map((f, i) => <Figure key={f.id} index={i} fig={f} id={entry.id} />)}</div>
      {tables.map((t, i) => <DataTable key={i} t={t} name={`${entry.id}_table${i + 1}`} set={(n) => setTables(tables.map((q, k) => (k === i ? n : q)))} />)}
      <h3>Draft text for your paper</h3>
      <p className="muted">Written from templates using the numbers above. Edit it as you like, and please verify before use.</p>
      {titles.map((title, i) => <Draft key={title} title={title} text={drafts[i]} set={(t) => setDrafts(drafts.map((d, k) => (k === i ? t : d)))} />)}
      <button className="quiet" onClick={() => save(titles.map((t, i) => `${t}\r\n\r\n${drafts[i]}`).join("\r\n\r\n"), `${entry.id}_text.txt`)}>Download text</button>
      <h3>How it was done</h3>
      <dl className="how"><dt>Test</dt><dd>{o.test}</dd><dt>Data steps</dt><dd><ul>{o.steps.map((s) => <li key={s}>{s}</li>)}</ul></dd><dt>Ran in</dt><dd>Your browser</dd><dt>Versions</dt><dd>{Object.entries(o.versions).map(([k, v]) => `${k} ${v}`).join(", ")}</dd><dt>Checked</dt><dd>This analysis is tested against R 4.6.0 on known datasets.</dd></dl>
    </section>
  );
}
