"use client";
import type { Column, Entry, Input, Params, View } from "@/lib/types";

const fits = (i: Input, c: Column) => i.kind !== "numeric" || c.kind === "numeric";
/** Column fields start empty: guessing could run a test on the wrong column unnoticed. */
export function defaults(e: Entry, view?: View): Params {
  void view;
  return Object.fromEntries(e.inputs.map((i) => [i.key, i.type === "columns" ? [] : i.type === "column" ? "" : (i.default ?? "")]));
}
export default function ParamForm({ entry, columns, params, set }: { entry: Entry; columns: Column[]; params: Params; set: (p: Params) => void }) {
  const put = (k: string, v: Params[string]) => set({ ...params, [k]: v });
  return (
    <div className="form">
      {entry.inputs.filter((i) => !i.showIf || i.showIf.values.includes(String(params[i.showIf.key]))).map((i) => {
        const ok = columns.filter((c) => fits(i, c));
        if (i.type === "columns") {
          const now = (params[i.key] as string[]) ?? [];
          return (
            <fieldset key={i.key} className="field wide"><legend>{i.label}</legend>
              <div className="checks">{ok.map((c) => { const at = now.indexOf(c.name); return (
                <label key={c.name}><input type="checkbox" checked={at >= 0} onChange={() => put(i.key, at >= 0 ? now.filter((n) => n !== c.name) : [...now, c.name])} />{c.name}{at >= 0 && now.length > 1 && <small> ({at + 1})</small>}</label>); })}</div>
              {ok.length === 0 && <small>No numeric columns were found.</small>}
            </fieldset>);
        }
        if (i.type === "checkbox") return <label key={i.key} className="field check"><input type="checkbox" checked={!!params[i.key]} onChange={(e) => put(i.key, e.target.checked)} />{i.label}</label>;
        return (
          <label key={i.key} className="field"><span>{i.label}</span>
            {i.type === "column" && <select value={String(params[i.key] ?? "")} onChange={(e) => put(i.key, e.target.value)}><option value="">{i.optional ? "None" : "Choose a column"}</option>{ok.map((c) => <option key={c.name}>{c.name}</option>)}</select>}
            {i.type === "select" && <select value={String(params[i.key])} onChange={(e) => put(i.key, e.target.value)}>{i.options!.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</select>}
            {i.type === "number" && <input type="number" step="any" min={i.min} max={i.max} value={String(params[i.key])} onChange={(e) => put(i.key, e.target.value === "" ? "" : Number(e.target.value))} />}
            {i.type === "text" && <input type="text" value={String(params[i.key] ?? "")} onChange={(e) => put(i.key, e.target.value)} />}
          </label>);
      })}
    </div>
  );
}
