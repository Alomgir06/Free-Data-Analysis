"use client";
/* eslint-disable @next/next/no-img-element */
import { useEffect, useState } from "react";
import { cell, render } from "@/lib/text";
import type { Entry, Outcome, Table } from "@/lib/types";
type Ready = Omit<Outcome, "figures" | "tables"> & { figures: { id: string; title: string; file: string; width: number; height: number }[]; tables: (Table & { total: number })[] };

/** The result of the sample data, calculated beforehand by the same code, so it appears without starting the engine. */
export default function Example({ entry }: { entry: Entry }) {
  const [o, setO] = useState<Ready | null>(null);
  useEffect(() => {
    let live = true;
    fetch(`/engine/examples/${entry.id}.json`).then((r) => (r.ok ? r.json() : null)).then((d) => { if (live) setO(d); }).catch(() => {});
    return () => { live = false; };
  }, [entry.id]);
  if (!o) return null;
  const used = entry.inputs.filter((i) => i.type.startsWith("column") && entry.demo.params[i.key]?.toString()).map((i) => `${i.label}: ${[entry.demo.params[i.key]].flat().join(", ")}`);
  return (
    <section className="panel example" aria-label="Example result">
      <div className="row between"><h2>What the result looks like</h2><span className="badge">Sample data, not yours</span></div>
      <p className="lead">{render(entry.interpretation, o as unknown as Outcome)}</p>
      {used.length > 0 && <p className="muted">Columns used: {used.join("; ")}</p>}
      <div className="figures">{o.figures.map((f) => <figure key={f.id}><img src={`/engine/examples/${f.file}`} width={f.width} height={f.height} alt={`Example: ${f.title}`} loading="lazy" /><figcaption>{f.title}</figcaption></figure>)}</div>
      {o.tables.length > 0 && <details><summary>Tables ({o.tables.length})</summary>{o.tables.map((t, i) => <div key={i} className="result-table"><h3>{t.title}</h3>{t.rows.length === 0 ? <p className="muted">None.</p> : <div className="scroll"><table>
        <thead><tr>{t.columns.map((c, j) => <th key={j} scope="col">{c}</th>)}</tr></thead>
        <tbody>{t.rows.map((r, k) => <tr key={k}>{r.map((v, j) => <td key={j} className={typeof v === "number" ? "n" : ""}>{cell(v, t.columns[j])}</td>)}</tr>)}</tbody></table></div>}{t.total > t.rows.length && <p className="muted">First {t.rows.length} of {t.total} rows.</p>}</div>)}</details>}
      <p className="muted">To edit or download these figures and tables, press “Run with example data”.</p>
    </section>
  );
}
