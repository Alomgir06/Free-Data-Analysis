"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { call } from "@/lib/engine";
import { save } from "@/lib/save";
import type { Failure, FigureEdit, Outcome, Panel } from "@/lib/types";

type Fig = Outcome["figures"][number];
const PLACES = [["best", "Best place inside"], ["upper right", "Top right"], ["upper left", "Top left"], ["lower right", "Bottom right"], ["lower left", "Bottom left"], ["outside", "Outside, right"], ["none", "Hidden"]];
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
/** Moves the user's changes onto a redrawn version of the same figure, leaving the new style's own defaults alone. */
function carry(old: FigureEdit, mine: FigureEdit, fresh: FigureEdit): FigureEdit {
  const over = <T extends object>(o: T, m: T, f: T) => Object.fromEntries(Object.keys(f).map((k) => { const key = k as keyof T; return [k, same(o[key], m[key]) ? f[key] : m[key]]; })) as T;
  return { ...over(old, mine, fresh), panels: fresh.panels.map((p, i) => over(old.panels[i], mine.panels[i], p)), colors: fresh.colors.map((c, i) => over(old.colors[i], mine.colors[i], c)) };
}
function Picture({ png, alt }: { png: Uint8Array<ArrayBuffer>; alt: string }) {
  const show = useCallback((img: HTMLImageElement | null) => {
    if (!img) return;
    const url = URL.createObjectURL(new Blob([png], { type: "image/png" }));
    img.src = url;
    return () => URL.revokeObjectURL(url);
  }, [png]);
  // eslint-disable-next-line @next/next/no-img-element
  return <img ref={show} alt={alt} />;
}
/** A number box that may be empty or half-typed; only finished numbers are passed on. */
function Num({ value, set, step = "any", placeholder, label }: { value: number | null; set: (v: number | null) => void; step?: string | number; placeholder?: string; label: string }) {
  const [text, setText] = useState<string | null>(null);
  return <input type="number" step={step} aria-label={label} placeholder={placeholder} value={text ?? (value === null ? "" : String(value))} onBlur={() => setText(null)}
    onChange={(e) => { setText(e.target.value); if (e.target.value !== "") set(Number(e.target.value)); else if (placeholder) set(null); }} />;
}

export default function Figure({ index, fig, id }: { index: number; fig: Fig; id: string }) {
  const [state, setState] = useState(fig.edit);
  const [png, setPng] = useState(fig.png);
  const [editing, setEditing] = useState(false);
  const [compare, setCompare] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [format, setFormat] = useState("png");
  const [dpi, setDpi] = useState(300);
  const shown = useRef(fig);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const latest = useRef(0);
  const pending = useRef<Promise<void> | null>(null);
  const todo = useRef<FigureEdit | null>(null);
  useEffect(() => () => clearTimeout(timer.current), []);

  function draw(s: FigureEdit) {
    const n = ++latest.current;
    todo.current = null;
    const job = (async () => {
      try {
        const r = await call<{ ok: true; png: Uint8Array<ArrayBuffer> } | Failure>("edit", { index, state: s });
        if (n !== latest.current) return;
        if (r.ok) { setPng(r.png); setError(""); } else setError(r.message);
      } catch (e) { if (n === latest.current) setError((e as Error).message); }
    })();
    pending.current = job;
    return job;
  }
  function change(s: FigureEdit) {
    setState(s);
    todo.current = s;
    clearTimeout(timer.current);
    timer.current = setTimeout(() => draw(s), 350);
  }
  useEffect(() => {
    if (shown.current === fig) return;
    const next = carry(shown.current.edit, state, fig.edit);
    shown.current = fig;
    clearTimeout(timer.current);
    latest.current++;
    // The same figure came back in another style.
    setState(next); setPng(fig.png); setError("");
    if (!same(next, fig.edit)) draw(next);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fig]);

  async function download() {
    setBusy(true);
    try {
      clearTimeout(timer.current);
      if (todo.current) draw(todo.current);
      await pending.current;
      save(await call<Uint8Array<ArrayBuffer>>("figure", { index, format, dpi }), `${id}_${fig.id}${raster ? `_${dpi}dpi` : ""}.${format}`);
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const raster = format === "png" || format === "tiff";
  const panel = (i: number, p: Partial<Panel>) => change({ ...state, panels: state.panels.map((q, j) => (j === i ? { ...q, ...p } : q)) });
  const names = (i: number, key: "legend" | "xnames" | "ynames", title: string) => {
    const now = state.panels[i][key];
    if (!now?.length) return null;
    return <>{now.map((n, j) => <label key={key + j} className="field"><span>{title} {now.length > 1 ? j + 1 : ""}</span><input value={n} onChange={(e) => panel(i, { [key]: now.map((v, k) => (k === j ? e.target.value : v)) })} /></label>)}</>;
  };
  const range = (i: number, key: "xlim" | "ylim", title: string) => {
    const now = state.panels[i][key];
    return now && <div className="field"><span>{title}</span><span className="pair"><Num label={`${title}, start`} placeholder="auto" value={now[0]} set={(v) => panel(i, { [key]: [v, now[1]] })} />to<Num label={`${title}, end`} placeholder="auto" value={now[1]} set={(v) => panel(i, { [key]: [now[0], v] })} /></span></div>;
  };
  /** The name beside a colour follows the legend as the user has renamed it. */
  const named = (label: string) => { for (const [i, p] of fig.edit.panels.entries()) { const j = p.legend?.indexOf(label) ?? -1; if (j >= 0) return state.panels[i].legend![j]; } return label; };
  const edited = !same(state, fig.edit);
  const cm = (v: number) => Number((v * 2.54).toFixed(2));

  return (
    <figure className={editing ? "editing" : ""}>
      <div className={editing ? "editor" : ""}>
        <div className={editing ? "pictures" : ""}>
          <Picture png={png} alt={state.panels[0]?.title || fig.title} />
          <figcaption>{fig.title}{edited && " (edited)"}</figcaption>
          {editing && compare && <><Picture png={fig.png} alt={`${fig.title}, original`} /><figcaption>Original</figcaption></>}
        </div>
        {editing && <div className="controls">
          {state.panels.map((p, i) => (
            <section key={i}><h4>{state.panels.length > 1 ? `Names, panel ${i + 1}` : "Names"}</h4><div className="form">
              <label className="field"><span>Title</span><input value={p.title} onChange={(e) => panel(i, { title: e.target.value })} /></label>
              <label className="field"><span>Horizontal axis</span><input value={p.xlabel} onChange={(e) => panel(i, { xlabel: e.target.value })} /></label>
              <label className="field"><span>Vertical axis</span><input value={p.ylabel} onChange={(e) => panel(i, { ylabel: e.target.value })} /></label>
              {p.legend && <label className="field"><span>Legend title</span><input value={p.legendTitle ?? ""} onChange={(e) => panel(i, { legendTitle: e.target.value })} /></label>}
              {names(i, "legend", "Legend name")}{names(i, "xnames", "Horizontal label")}{names(i, "ynames", "Vertical label")}
            </div></section>))}
          <section><h4>Look</h4><div className="form">
            <label className="field"><span>Width (cm)</span><Num label="Width in cm" step={0.5} value={cm(state.width)} set={(v) => change({ ...state, width: v! / 2.54 })} /></label>
            <label className="field"><span>Height (cm)</span><Num label="Height in cm" step={0.5} value={cm(state.height)} set={(v) => change({ ...state, height: v! / 2.54 })} /></label>
            <label className="field"><span>Text size (pt)</span><Num label="Text size in points" step={0.5} value={state.font} set={(v) => change({ ...state, font: v! })} /></label>
            {state.panels.map((p, i) => p.legendPlace && <label key={i} className="field"><span>Legend position</span><select value={p.legendPlace} onChange={(e) => panel(i, { legendPlace: e.target.value })}>{PLACES.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select></label>)}
            {state.panels.map((_, i) => <div key={i} style={{ display: "contents" }}>{range(i, "xlim", state.panels.length > 1 ? `Horizontal range, panel ${i + 1}` : "Horizontal range")}{range(i, "ylim", state.panels.length > 1 ? `Vertical range, panel ${i + 1}` : "Vertical range")}</div>)}
            {state.colors.map((c, i) => <label key={c.from} className="field colour"><input type="color" value={c.to} onChange={(e) => change({ ...state, colors: state.colors.map((d, j) => (j === i ? { ...d, to: e.target.value } : d)) })} /><span>{named(c.label) || `Colour${state.colors.length > 1 ? ` ${i + 1}` : ""}`}</span></label>)}
          </div></section>
        </div>}
      </div>
      {error && <p role="alert" className="error">{error}</p>}
      <div className="row">
        <button className="quiet" aria-expanded={editing} onClick={() => setEditing(!editing)}>{editing ? "Close editor" : "Edit figure"}</button>
        {editing && <button className="quiet" aria-pressed={compare} onClick={() => setCompare(!compare)}>{compare ? "Hide original" : "Compare with original"}</button>}
        {edited && <button className="quiet" onClick={() => change(fig.edit)}>Undo all changes</button>}
      </div>
      <div className="row download">
        <select aria-label="File type" value={format} onChange={(e) => setFormat(e.target.value)}><option value="png">PNG</option><option value="tiff">TIFF</option><option value="pdf">PDF</option><option value="svg">SVG</option></select>
        {raster && <select aria-label="Resolution" value={dpi} onChange={(e) => setDpi(Number(e.target.value))}>{[150, 300, 600, 1200].map((d) => <option key={d} value={d}>{d} dpi</option>)}</select>}
        <button className="main" disabled={busy} onClick={download}>Download figure</button>
        <small>{raster ? `${Math.floor(state.width * dpi)} × ${Math.floor(state.height * dpi)} pixels` : "Sharp at any size"}</small>
      </div>
    </figure>);
}
