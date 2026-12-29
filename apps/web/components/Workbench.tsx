"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { ENTRIES, PLANNED } from "@/lib/registry";
import { GROUPS } from "@/lib/site";
import { call, watchProgress } from "@/lib/engine";
import type { Entry, Failure, Outcome, Params, Planned, View } from "@/lib/types";
import { safeParams } from "@/lib/suggest";
import type { Lang } from "@/lib/easy";
import DataCheck from "./DataCheck";
import Easy, { type Told } from "./Easy";
import Tour, { TourButton } from "./Tour";
import Example from "./Example";
import Helper from "./Helper";
import ParamForm, { defaults } from "./ParamForm";
import Results from "./Results";

const NONE: View["columns"] = [];
const LIMIT = 25 * 1024 * 1024;
type Loaded = { name: string; size: number; demo: boolean; raw: View; view: View };

export default function Workbench() {
  const [file, setFile] = useState<Loaded | null>(null);
  const [sheets, setSheets] = useState<{ names: string[]; bytes: Uint8Array; name: string } | null>(null);
  const [entry, setEntry] = useState<Entry | null>(null);
  const [plan, setPlan] = useState<Planned | null>(null);
  const [params, setParams] = useState<Params>({});
  const [style, setStyle] = useState("journal");
  const [out, setOut] = useState<{ entry: Entry; params: Params; outcome: Outcome; run: number; told?: Told } | null>(null);
  const [mode, setMode] = useState<"easy" | "all">("easy");
  const [lang, setLang] = useState<Lang>("en");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [query, setQuery] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const tour = useRef<HTMLVideoElement>(null);
  const setup = useRef<HTMLElement>(null);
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
  const open = (list: File[]) => guard("Reading your file", async () => {
    if (list.length > 1) {
      if (![/\.xvg$/i, /\.(docx|txt)$/i].some((kind) => list.every((f) => kind.test(f.name)))) throw new Error("Only .xvg files, or only Word and text documents, can be opened together. Please choose one table at a time.");
      const size = list.reduce((n, f) => n + f.size, 0);
      if (size > LIMIT) throw new Error("These files are larger than 25 MB together. Please choose fewer or shorter files.");
      const files = await Promise.all(list.map(async (f) => new Uint8Array(await f.arrayBuffer())));
      const r = await call<({ ok: true } & View) | Failure>("loadMany", { files, names: list.map((f) => f.name) });
      if (!r.ok) throw new Error(r.message);
      setSheets(null); setOut(null);
      setFile({ name: list.map((f) => f.name).join(", "), size, demo: false, raw: r, view: r });
      if (entry) setParams(defaults(entry, r));
      return;
    }
    const f = list[0];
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
  function choose(e: Entry, p: Params) {
    pick(e);
    setParams({ ...defaults(e, file?.view), ...safeParams(e, p, file?.view.columns ?? []) });
    setTimeout(() => setup.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
  }
  async function execute(e: Entry, p: Params, look: string, demo: boolean, size: number, keep = false, told?: Told) {
    const t = performance.now();
    const r = await call<Outcome | Failure>("run", { analysis: e.id, params: p, packages: e.packages, style: look });
    fetch("/api/track", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ kind: "run", analysis: e.id, ok: r.ok, code: r.ok ? null : r.code, ms: Math.round(performance.now() - t), bytes: size, demo }) }).catch(() => {});
    if (!r.ok) { setOut(null); throw new Error(r.message); }
    setOut((o) => ({ entry: e, params: p, outcome: r, run: keep && o ? o.run : (o?.run ?? 0) + 1, told: keep ? o?.told : told }));
    return r;
  }
  const run = () => entry && guard("Running the analysis", () => execute(entry, params, style, file?.demo ?? false, file?.size ?? 0));
  /** Same analysis in another figure style: the names and colours already edited are kept. */
  const restyle = (look: string) => { setStyle(look); if (out) guard("Redrawing the figures", () => execute(out.entry, out.params, look, file?.demo ?? false, file?.size ?? 0, true)); };
  const clean = async (actions: { kind: string; column?: string }[]) => {
    const r = await call<({ ok: true } & View) | Failure>("qc", { actions });
    if (!r.ok) throw new Error(r.message);
    setFile((f) => f && { ...f, view: r });
    return r;
  };
  const sample = () => guard("Opening the example", async () => {
    setSheets(null);
    await load(new Uint8Array(await (await fetch("/engine/demo/plants.csv")).arrayBuffer()), "Example: plants.csv", true);
  });
  const change = (m: "easy" | "all") => { setMode(m); setOut(null); setError(""); setEntry(null); setPlan(null); };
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
    <>
    <div className="modes">
      <div role="group" aria-label="How to work"><button aria-pressed={mode === "easy"} disabled={!!busy} onClick={() => mode !== "easy" && change("easy")}>{lang === "bn" && mode === "easy" ? "সহজ মোড" : "Easy mode"}</button><button aria-pressed={mode === "all"} disabled={!!busy} onClick={() => mode !== "all" && change("all")}>{lang === "bn" && mode === "easy" ? `সব ${ENTRIES.length}টি বিশ্লেষণ` : `All ${ENTRIES.length} analyses`}</button></div>
      {mode === "easy" && <div role="group" aria-label="Language"><button aria-pressed={lang === "en"} onClick={() => setLang("en")}>English</button><button aria-pressed={lang === "bn"} lang="bn" onClick={() => setLang("bn")}>বাংলা</button></div>}
    </div>
    <div className={mode === "easy" ? "bench easy" : "bench"}>
      {mode === "all" && <aside aria-label="Analyses">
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
      </aside>}
      <div className="work">
        {!file && (mode === "easy" && lang === "bn"
          ? <div className="intro" lang="bn"><h1>ফাইল দিন, প্রশ্ন বাছুন, ফল দেখুন</h1><p>আপনার ফাইল এই ব্রাউজারেই থাকে, কোথাও আপলোড হয় না। লগইন লাগে না।</p><TourButton lang="bn" video={tour} /></div>
          : <div className="intro"><h1>{mode === "easy" ? "Add your file, pick a question, see the answer" : "Statistics for your research data, free and without a login"}</h1><p>Your file stays in this browser. {mode === "easy" ? "It is free, and there is no login." : "Every result shows its steps, its versions and the code that produced it."}</p>{mode === "easy" && <TourButton lang="en" video={tour} />}</div>)}
        <section className="panel">
          <div className={file ? "drop small" : "drop"} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const l = [...e.dataTransfer.files]; if (l.length && !busy) open(l); }}>
            <div>{file ? <><strong>{file.name}</strong><span className="muted"> {file.view.rows} rows, {file.view.columns.length} columns</span></> : <><strong>Drop a data file here</strong><p className="muted">CSV, TSV, Excel or GROMACS .xvg, up to 25 MB. The first row of a table should hold column names. For text analysis, Word (.docx) and .txt files also work. Several .xvg files or several documents can be opened together.</p></>}</div>
            <button className={file ? "" : "main"} disabled={!!busy} onClick={() => input.current?.click()}>{file ? "Open another file" : "Choose a file"}</button>
            <input ref={input} type="file" hidden multiple accept=".csv,.tsv,.txt,.docx,.xlsx,.xlsm,.xls,.xvg" aria-label="Data file" onChange={(e) => { const l = [...(e.target.files ?? [])]; if (l.length) open(l); e.target.value = ""; }} />
          </div>
          {sheets && <label className="field inline"><span>Sheet</span><select disabled={!!busy} onChange={(e) => { const i = Number(e.target.value); guard("Reading the sheet", async () => { const v = await load(sheets.bytes, sheets.name, false, i); if (entry) setParams(defaults(entry, v)); }); }}>{sheets.names.map((n, i) => <option key={n} value={i}>{n}</option>)}</select></label>}
          {mode === "all" && file && <DataCheck key={file.name + file.raw.rows + file.raw.columns.map((c) => c.name).join()} raw={file.raw} view={file.view} busy={!!busy} apply={(actions) => guard("Applying your choices", async () => { await clean(actions); setOut(null); })} />}
        </section>
        {mode === "easy" && <Easy key={file ? file.name + file.raw.rows + file.raw.columns.map((c) => c.name).join() : ""} view={file?.raw ?? null} lang={lang} busy={!!busy} guard={guard} clean={clean} sample={sample} other={() => change("all")} start={() => setOut(null)}
          run={(e, p, told) => execute(e, p, style, file?.demo ?? false, file?.size ?? 0, false, told)} last={out?.told ? out : null} />}
        {mode === "easy" && !file && <Tour lang={lang} ref={tour} />}
        {mode === "all" && <Helper columns={file?.view.columns ?? NONE} choose={choose} />}
        {mode === "easy" ? null : entry ? (
          <section className="panel" ref={setup}>
            <h2>{entry.name}</h2>
            <p className="muted">{entry.when} {entry.shape}</p>
            {ready && <ParamForm entry={entry} columns={file?.view.columns ?? []} params={params} set={(p) => setParams(p)} />}
            <div className="row">
              {ready ? <button className="main" disabled={!!busy} onClick={() => run()}>Run analysis</button> : <p>Open a data file above to run this, or try the example.</p>}
              <button disabled={!!busy} onClick={() => demo(entry)}>Run with example data</button>
            </div>
            {entry.demo.dataset && <p className="sample">Sample data, to see how to arrange yours: <a href={`/engine/demo/${entry.demo.dataset}.xlsx`} download={`sample_${entry.demo.dataset}.xlsx`}>Excel</a> <a href={`/engine/demo/${entry.demo.dataset}.csv`} download={`sample_${entry.demo.dataset}.csv`}>CSV</a></p>}
          </section>
        ) : plan ? (
          <section className="panel">
            <h2>{plan.name}</h2>
            <p><strong>Coming soon.</strong> This analysis is not available yet. Each one is released only after its results have been checked against established software.</p>
            <p className="muted">{plan.tier === "free" ? "It will be free and run in your browser." : <>It will be part of the <Link href="/upgrade">upgrade plan</Link> and run on our cloud servers.{(plan.group === "MD" || plan.group === "G") && " Everyone will be able to try it on example data."}</>}</p>
            {plan.group === "MD" && <p className="muted">Input: a finished trajectory (.xtc, .trr, .dcd, .nc) with its topology (.gro, .pdb, .prmtop, .psf, .tpr). To draw RMSD, Rg or SASA values you already have, use the free graphs at the end of this list.</p>}
            {plan.group === "G" && <p className="muted">Input: a raw count matrix with genes in rows and samples in columns, plus a list of sample groups. Not FASTQ files.</p>}
          </section>
        ) : <p className="hint">Choose an analysis from the list to set it up, or to see it run on example data.</p>}
        <div role="status" className={busy ? "busy" : ""}>{busy}</div>
        {entry && !out && <Example key={entry.id} entry={entry} />}
        {error && <p role="alert" className="error">{error}</p>}
        <div ref={results}>{out && <Results key={out.run} told={out.told} lang={lang} entry={out.entry} params={out.params} outcome={out.outcome} style={style} busy={!!busy} restyle={restyle} />}</div>
      </div>
    </div>
    </>
  );
}
