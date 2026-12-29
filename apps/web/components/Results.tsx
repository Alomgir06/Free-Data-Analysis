"use client";
import { useEffect, useMemo, useState } from "react";
import { call } from "@/lib/engine";
import { cell, methods, render } from "@/lib/text";
import type { Entry, Outcome, Params, Table } from "@/lib/types";

const FORMATS = [["PNG 300 dpi", "png", 300], ["PNG 600 dpi", "png", 600], ["TIFF 300 dpi", "tiff", 300], ["TIFF 600 dpi", "tiff", 600], ["PDF", "pdf", 300], ["SVG", "svg", 300]] as const;
function save(bytes: Uint8Array<ArrayBuffer>, name: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([bytes]));
  a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function Copy({ text, label = "Copy" }: { text: string; label?: string }) {
  const [done, setDone] = useState(false);
  return <button className="quiet" onClick={async () => { await navigator.clipboard.writeText(text); setDone(true); setTimeout(() => setDone(false), 1500); }}>{done ? "Copied" : label}</button>;
}
function Figure({ i, fig, id }: { i: number; fig: Outcome["figures"][number]; id: string }) {
  const url = useMemo(() => URL.createObjectURL(new Blob([fig.png], { type: "image/png" })), [fig.png]);
  useEffect(() => () => URL.revokeObjectURL(url), [url]);
  const [busy, setBusy] = useState(false);
  return (
    <figure>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={url} alt={fig.title} />
      <figcaption>{fig.title}</figcaption>
      <div className="row">{FORMATS.map(([label, format, dpi]) => <button key={label} className="quiet" disabled={busy} onClick={async () => { setBusy(true); try { save(await call("figure", { index: i, format, dpi }), `${id}_${fig.id}${format === "png" || format === "tiff" ? `_${dpi}dpi` : ""}.${format}`); } finally { setBusy(false); } }}>{label}</button>)}</div>
    </figure>);
}
function DataTable({ t }: { t: Table }) {
  const [all, setAll] = useState(false);
  const rows = all ? t.rows : t.rows.slice(0, 25);
  return (
    <div className="result-table"><div className="row between"><h3>{t.title}</h3><Copy label="Copy for Excel or Prism" text={[t.columns, ...t.rows.map((r) => r.map((v) => v ?? ""))].map((r) => r.join("\t")).join("\n")} /></div>
      {t.rows.length === 0 ? <p className="muted">None.</p> : <div className="scroll"><table><thead><tr>{t.columns.map((c, i) => <th key={i} scope="col">{c}</th>)}</tr></thead><tbody>{rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className={typeof v === "number" ? "n" : ""}>{cell(v, t.columns[j])}</td>)}</tr>)}</tbody></table></div>}
      {t.rows.length > 25 && <button className="quiet" onClick={() => setAll(!all)}>{all ? "Show fewer rows" : `Show all ${t.rows.length} rows`}</button>}
    </div>);
}
export default function Results({ entry, params, outcome: o, style, restyle, busy }: { entry: Entry; params: Params; outcome: Outcome; style: string; restyle: (s: string) => void; busy: boolean }) {
  const prose = [["What this shows", render(entry.interpretation, o)], ["Results paragraph", render(entry.results, o)], ["Methods paragraph", methods(entry.methods, o, params)]];
  return (
    <section className="panel results">
      <div className="row between"><h2>{o.test}</h2><div className="row"><button onClick={async () => save(await call("excel"), `${entry.id}.xlsx`)}>Excel</button><button onClick={async () => save(await call("code"), `${entry.id}_code.zip`)}>Code and data</button></div></div>
      <p className="lead">{prose[0][1]}</p>
      {o.notes.map((n) => <p key={n} className="note">{n}</p>)}
      {o.tables.map((t) => <DataTable key={t.title} t={t} />)}
      <div className="row between"><h3>Figures</h3><label className="field inline"><span>Style</span><select value={style} disabled={busy} onChange={(e) => restyle(e.target.value)}><option value="journal">Journal</option><option value="prism">Prism-like</option></select></label></div>
      <div className="figures">{o.figures.map((f, i) => <Figure key={f.id} i={i} fig={f} id={entry.id} />)}</div>
      <h3>Draft text for your paper</h3>
      <p className="muted">Written from templates using the numbers above. Please verify before use.</p>
      {prose.slice(1).map(([title, text]) => <div key={title} className="draft"><div className="row between"><strong>{title}</strong><Copy text={text} /></div><p>{text}</p></div>)}
      <h3>How it was done</h3>
      <dl className="how"><dt>Test</dt><dd>{o.test}</dd><dt>Data steps</dt><dd><ul>{o.steps.map((s) => <li key={s}>{s}</li>)}</ul></dd><dt>Ran in</dt><dd>Your browser</dd><dt>Versions</dt><dd>{Object.entries(o.versions).map(([k, v]) => `${k} ${v}`).join(", ")}</dd><dt>Checked</dt><dd>This analysis is tested against R 4.6.0 on known datasets.</dd></dl>
    </section>
  );
}
