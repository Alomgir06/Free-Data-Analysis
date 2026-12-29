"use client";
import { useState } from "react";
import { fmt } from "@/lib/text";
import type { View } from "@/lib/types";

type Action = { kind: string; column?: string };
export default function DataCheck({ raw, view, busy, apply }: { raw: View; view: View; busy: boolean; apply: (a: Action[]) => void }) {
  const [convert, setConvert] = useState<Record<string, boolean>>({});
  const [missing, setMissing] = useState<Record<string, string>>({});
  const [dup, setDup] = useState(false);
  const texty = raw.columns.filter((c) => c.suspectText > 0);
  const gaps = raw.columns.map((c, i) => ({ ...c, now: view.columns[i] })).filter((c) => c.missing > 0 || c.now.missing > 0 || missing[c.name]);
  const issues = texty.length + gaps.length + (raw.duplicates > 0 ? 1 : 0);
  const send = () => apply([
    ...Object.keys(convert).filter((c) => convert[c]).map((column) => ({ kind: "to_numeric", column })),
    ...(dup ? [{ kind: "drop_duplicates" }] : []),
    ...Object.entries(missing).filter(([, k]) => k).sort(([, a]) => (a === "drop_missing" ? -1 : 1)).map(([column, kind]) => ({ kind, column })),
  ]);
  return (
    <>
      <div className="scroll preview"><table>
        <thead><tr>{view.columns.map((c) => <th key={c.name} scope="col">{c.name}<small>{c.kind === "numeric" ? "number" : `${c.levels} categories`}{c.missing > 0 && `, ${c.missing} missing`}</small></th>)}</tr></thead>
        <tbody>{view.head.slice(0, 8).map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className={typeof v === "number" ? "n" : ""}>{v === null ? <em>empty</em> : fmt(v)}</td>)}</tr>)}</tbody>
      </table></div>
      <details className="checkbox" open={issues > 0}>
        <summary>{issues ? `Data check: ${issues} thing${issues > 1 ? "s" : ""} to look at` : "Data check: no missing values, duplicates or stray text found"}</summary>
        {issues > 0 && <>
          <p className="muted">Nothing is changed unless you choose it here and press Apply.</p>
          {texty.map((c) => <label key={c.name} className="field check"><input type="checkbox" checked={!!convert[c.name]} onChange={(e) => setConvert({ ...convert, [c.name]: e.target.checked })} />{c.name} is mostly numbers but has {c.suspectText} text {c.suspectText === 1 ? "entry" : "entries"}. Convert the column to numbers and treat the text as missing.</label>)}
          {raw.duplicates > 0 && <label className="field check"><input type="checkbox" checked={dup} onChange={(e) => setDup(e.target.checked)} />Remove {raw.duplicates} {raw.duplicates === 1 ? "row that exactly repeats" : "rows that exactly repeat"} an earlier row.</label>}
          {gaps.map((c) => <label key={c.name} className="field inline"><span>{c.name}: {Math.max(c.missing, c.now.missing)} missing</span><select value={missing[c.name] ?? ""} onChange={(e) => setMissing({ ...missing, [c.name]: e.target.value })}><option value="">Leave as they are</option><option value="drop_missing">Remove those rows</option>{c.now.kind === "numeric" && <><option value="impute_mean">Fill with the column mean</option><option value="impute_median">Fill with the column median</option></>}</select></label>)}
          <button disabled={busy} onClick={send}>Apply</button>
          {view.steps.length > 0 && <div className="after"><p><strong>Before:</strong> {raw.rows} rows. <strong>After:</strong> {view.rows} rows.</p><ul>{view.steps.map((s) => <li key={s}>{s}</li>)}</ul></div>}
        </>}
      </details>
    </>
  );
}
