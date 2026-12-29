"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { ENTRIES, PLANNED } from "@/lib/registry";
import { GROUPS } from "@/lib/site";
import { call, watchProgress } from "@/lib/engine";
import type { Entry, Failure, Outcome, Params, Planned, View } from "@/lib/types";
import DataCheck from "./DataCheck";
import ParamForm, { defaults } from "./ParamForm";
import Results from "./Results";

const LIMIT = 25 * 1024 * 1024;
type Loaded = { name: string; size: number; demo: boolean; raw: View; view: View };

export default function Workbench() {
  const [file, setFile] = useState<Loaded | null>(null);
  const [sheets, setSheets] = useState<{ names: string[]; bytes: Uint8Array; name: string } | null>(null);
  const [entry, setEntry] = useState<Entry | null>(null);
  const [plan, setPlan] = useState<Planned | null>(null);
  const [params, setParams] = useState<Params>({});
  const [style, setStyle] = useState("journal");
  const [out, setOut] = useState<{ entry: Entry; params: Params; outcome: Outcome } | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [query, setQuery] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const results = useRef<HTMLDivElement>(null);
  useEffect(() => { watchProgress(setBusy); }, []);
  useEffect(() => { if (out) results.current?.scrollIntoView({ behavior: "smooth", block: "start" }); }, [out]);

  async function guard<T>(label: string, f: () => Promise<T>) {
    setBusy(label); setError("");
    try { return await f(); } catch (e) { setError((e as Error).message); } finally { setBusy(""); }
  }
  async function load(bytes: Uint8Array, name: string, demo: boolean, sheet = 0) {
    const r = await call<({ ok: true } & View) | Failure>("load", { bytes, name, sheet });
    if (!r.ok) throw new Error(r.message);
    setFile({ name, size: bytes.length, demo, raw: r, view: r });
    setOut(null);
    return r;
  }
  const open = (f: File) => guard("Reading your file", async () => {
    if (f.size > LIMIT) throw new Error("This file is larger than 25 MB. Please upload a smaller table.");
    const bytes = new Uint8Array(await f.arrayBuffer());
    const names = await call<string[]>("sheets", { bytes, name: f.name });
    setSheets(names.length > 1 ? { names, bytes, name: f.name } : null);
    const v = await load(bytes, f.name, false);
    if (entry) setParams(defaults(entry, v));
  });
  function pick(e: Entry) {
    setEntry(e); setPlan(null); setError(""); setOut(null);
    setParams(defaults(e, file?.view));
  }
  async function execute(e: Entry, p: Params, look: string, demo: boolean, size: number) {
    const t = performance.now();
    const r = await call<Outcome | Failure>("run", { analysis: e.id, params: p, packages: e.packages, style: look });
    fetch("/api/track", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ kind: "run", analysis: e.id, ok: r.ok, code: r.ok ? null : r.code, ms: Math.round(performance.now() - t), bytes: size, demo }) }).catch(() => {});
    if (!r.ok) { setOut(null); throw new Error(r.message); }
    setOut({ entry: e, params: p, outcome: r });
  }
  const run = (look = style) => entry && guard("Running the analysis", () => execute(entry, params, look, file?.demo ?? false, file?.size ?? 0));
  const demo = (e: Entry) => guard("Opening the example", async () => {
    setEntry(e);
    let size = 0;
    if (e.demo.dataset) {
      const bytes = new Uint8Array(await (await fetch(`/engine/demo/${e.demo.dataset}.csv`)).arrayBuffer());
      size = bytes.length;
      setSheets(null);
      await load(bytes, `Example: ${e.demo.dataset}.csv`, true);
    }
    const p = { ...defaults(e), ...e.demo.params };
    setParams(p);
    setBusy("Running the analysis");
    await execute(e, p, style, true, size);
  });
  const shown = useMemo(() => ENTRIES.filter((e) => `${e.name} ${e.when} ${GROUPS[e.group]}`.toLowerCase().includes(query.toLowerCase())), [query]);
  const soon = useMemo(() => PLANNED.filter((e) => `${e.name} ${GROUPS[e.group]}`.toLowerCase().includes(query.toLowerCase())), [query]);
  const ready = entry && (!entry.needsData || file);

  return (
    <div className="bench">
      <aside aria-label="Analyses">
        <label className="field"><span>Find an analysis</span><input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="t-test, ANOVA, normality" /></label>
        {Object.entries(GROUPS).map(([g, title]) => {
          const list = shown.filter((e) => e.group === g);
          const later = soon.filter((e) => e.group === g);
          if (list.length + later.length === 0) return null;
          return (
            <details key={g + (query ? "?" : "")} className="group" open={!!query || list.length > 0}>
              <summary>{title}<small>{list.length > 0 ? `${list.length} ready` : "Coming soon"}</small></summary>
              <ul>
                {list.map((e) => <li key={e.id}><button className={entry?.id === e.id ? "item on" : "item"} aria-pressed={entry?.id === e.id} onClick={() => pick(e)}>{e.name}</button></li>)}
                {later.map((e) => <li key={e.number}><button className={plan?.number === e.number ? "item soon on" : "item soon"} aria-pressed={plan?.number === e.number} onClick={() => { setPlan(e); setEntry(null); setOut(null); setError(""); }}>{e.name}</button></li>)}
              </ul>
            </details>);
        })}
        {shown.length + soon.length === 0 && <p className="muted">No analysis matches “{query}”.</p>}
      </aside>
      <div className="work">
        {!file && <div className="intro"><h1>Statistics for your research data, free and without a login</h1><p>Your file stays in this browser. Every result shows its steps, its versions and the code that produced it.</p></div>}
        <section className="panel">
          <div className={file ? "drop small" : "drop"} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const f = e.dataTransfer.files[0]; if (f && !busy) open(f); }}>
            <div>{file ? <><strong>{file.name}</strong><span className="muted"> {file.view.rows} rows, {file.view.columns.length} columns</span></> : <><strong>Drop a data file here</strong><p className="muted">CSV, TSV or Excel, up to 25 MB. The first row should hold column names.</p></>}</div>
            <button className={file ? "" : "main"} disabled={!!busy} onClick={() => input.current?.click()}>{file ? "Open another file" : "Choose a file"}</button>
            <input ref={input} type="file" hidden accept=".csv,.tsv,.txt,.xlsx,.xlsm,.xls" aria-label="Data file" onChange={(e) => { const f = e.target.files?.[0]; if (f) open(f); e.target.value = ""; }} />
          </div>
          {sheets && <label className="field inline"><span>Sheet</span><select disabled={!!busy} onChange={(e) => { const i = Number(e.target.value); guard("Reading the sheet", async () => { const v = await load(sheets.bytes, sheets.name, false, i); if (entry) setParams(defaults(entry, v)); }); }}>{sheets.names.map((n, i) => <option key={n} value={i}>{n}</option>)}</select></label>}
          {file && <DataCheck key={file.name + file.raw.rows + file.raw.columns.map((c) => c.name).join()} raw={file.raw} view={file.view} busy={!!busy} apply={(actions) => guard("Applying your choices", async () => {
            const r = await call<({ ok: true } & View) | Failure>("qc", { actions });
            if (!r.ok) throw new Error(r.message);
            setFile({ ...file, view: r }); setOut(null);
          })} />}
        </section>
        {entry ? (
          <section className="panel">
            <h2>{entry.name}</h2>
            <p className="muted">{entry.when} {entry.shape}</p>
            {ready && <ParamForm entry={entry} columns={file?.view.columns ?? []} params={params} set={(p) => setParams(p)} />}
            <div className="row">
              {ready ? <button className="main" disabled={!!busy} onClick={() => run()}>Run analysis</button> : <p>Open a data file above to run this, or try the example.</p>}
              <button disabled={!!busy} onClick={() => demo(entry)}>Run with example data</button>
            </div>
          </section>
        ) : plan ? (
          <section className="panel">
            <h2>{plan.name}</h2>
            <p><strong>Coming soon.</strong> This analysis is not available yet. Each one is released only after its results have been checked against established software.</p>
            <p className="muted">{plan.tier === "free" ? "It will be free and run in your browser." : <>It will be part of the <Link href="/upgrade">upgrade plan</Link> and run on our cloud servers.{(plan.group === "MD" || plan.group === "G") && " Everyone will be able to try it on example data."}</>}</p>
            {plan.group === "MD" && <p className="muted">Input: a finished trajectory (.xtc, .trr, .dcd, .nc) with its topology (.gro, .pdb, .prmtop, .psf, .tpr), or GROMACS .xvg files.</p>}
            {plan.group === "G" && <p className="muted">Input: a raw count matrix with genes in rows and samples in columns, plus a list of sample groups. Not FASTQ files.</p>}
          </section>
        ) : <p className="hint">Choose an analysis from the list to set it up, or to see it run on example data.</p>}
        <div role="status" className={busy ? "busy" : ""}>{busy}</div>
        {error && <p role="alert" className="error">{error}</p>}
        <div ref={results}>{out && <Results {...out} style={style} busy={!!busy} restyle={(s) => { setStyle(s); run(s); }} />}</div>
      </div>
    </div>
  );
}
