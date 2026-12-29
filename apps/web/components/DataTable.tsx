"use client";
import { useState } from "react";
import { call } from "@/lib/engine";
import { save } from "@/lib/save";
import { cell, isP } from "@/lib/text";
import type { Cell, Table } from "@/lib/types";

const quote = (v: Cell) => { const s = v === null ? "" : String(v); return /[",\n\r]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s; };
/** Text can be renamed. Numbers cannot: they are the result. */
export default function DataTable({ t, set, name }: { t: Table; set: (t: Table) => void; name: string }) {
  const [all, setAll] = useState(false);
  const [edit, setEdit] = useState(false);
  const [places, setPlaces] = useState("auto");
  const rows = all ? t.rows : t.rows.slice(0, 25);
  const text = (v: Cell, j: number) => {
    if (typeof v === "number" && places !== "auto" && !Number.isInteger(v)) {
      const d = Number(places), least = 10 ** -d;
      return isP(t.columns[j]) && v < least ? `< ${least.toFixed(d)}` : v !== 0 && Math.abs(v) < least / 2 ? cell(v, t.columns[j]) : v.toFixed(d);
    }
    return cell(v, t.columns[j]);
  };
  return (
    <div className="result-table">
      <h3>{edit ? <input aria-label="Table title" value={t.title} onChange={(e) => set({ ...t, title: e.target.value })} /> : t.title}</h3>
      {t.rows.length === 0 ? <p className="muted">None.</p> : <div className="scroll"><table>
        <thead><tr>{t.columns.map((c, j) => <th key={j} scope="col">{edit ? <input aria-label={`Name of column ${j + 1}`} value={c} onChange={(e) => set({ ...t, columns: t.columns.map((d, k) => (k === j ? e.target.value : d)) })} /> : c}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className={typeof v === "number" ? "n" : ""}>{edit && typeof v === "string" ? <input aria-label={`${t.columns[j]}, row ${i + 1}`} value={v} onChange={(e) => set({ ...t, rows: t.rows.map((q, k) => (k === i ? q.map((w, m) => (m === j ? e.target.value : w)) : q)) })} /> : text(v, j)}</td>)}</tr>)}</tbody>
      </table></div>}
      {t.rows.length > 25 && <button className="quiet" onClick={() => setAll(!all)}>{all ? "Show fewer rows" : `Show all ${t.rows.length} rows`}</button>}
      {t.rows.length > 0 && <div className="row">
        <button className="quiet" onClick={async () => save(await call<Uint8Array<ArrayBuffer>>("excel", { tables: [t] }), `${name}.xlsx`)}>Download Excel</button>
        <button className="quiet" onClick={() => save("\ufeff" + [t.columns, ...t.rows].map((r) => r.map(quote).join(",")).join("\r\n"), `${name}.csv`)}>Download CSV</button>
        <button className="quiet" aria-pressed={edit} onClick={() => setEdit(!edit)}>{edit ? "Done editing" : "Edit names"}</button>
        <label className="field inline"><span>Decimals shown</span><select value={places} onChange={(e) => setPlaces(e.target.value)}><option value="auto">Automatic</option>{[1, 2, 3, 4, 5].map((d) => <option key={d}>{d}</option>)}</select></label>
      </div>}
      {edit && <p className="muted">Only names can be changed, not the calculated numbers. Downloads use your names and keep the full decimals.</p>}
    </div>);
}
