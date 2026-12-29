"use client";
import { useEffect, useRef, useState } from "react";
import { call } from "@/lib/engine";
import { byId } from "@/lib/registry";
import { decide, fits, goals, isNumber, needs, testName, TEXT, type Facts, type Goal, type Lang, type Picked, type Plan } from "@/lib/easy";
import { fmt } from "@/lib/text";
import type { Cell, Entry, Failure, Outcome, Params, View } from "@/lib/types";
import { defaults } from "./ParamForm";

/** What the easy mode decided, kept with the result so the page and the report can explain it. */
export type Told = { reason: string };
type Action = { kind: string; column?: string };
type Look = { rows: number; missingRows: number; duplicates: number; stray: Record<string, string[]>; sample: { n: number; cells: Cell[]; bad: boolean[] }[] };
type Texts = (typeof TEXT)[Lang];
/** Texts are functions of the language, so switching it also translates steps already shown. */
type Say = (t: Texts) => string;
type Step = { title: Say; detail?: Say; state: "wait" | "now" | "done" };
type Question = { text: Say; options: { label: Say; value: string }[]; answer: (v: string) => void };
type Props = {
  view: View | null; lang: Lang; busy: boolean; last: { entry: Entry; params: Params; outcome: Outcome } | null;
  guard: <T>(label: string, f: () => Promise<T>) => Promise<T | undefined>; clean: (a: Action[]) => Promise<View>; sample: () => void; other: () => void; start: () => void;
  run: (e: Entry, p: Params, told: Told) => Promise<Outcome>;
};
const TITLES: Say[] = [(t) => t.columns, (t) => t.clean, (t) => t.shape, (t) => t.pick, (t) => t.calc];
const good = <T,>(r: ({ ok: true } & T) | Failure) => { if (!r.ok) throw new Error(r.message); return r; };

export default function Easy({ view, lang, busy, last, guard, clean, sample, other, start, run }: Props) {
  const t = TEXT[lang];
  const columns = view?.columns ?? [];
  const list = goals(columns);
  const [goal, setGoal] = useState<Goal | null>(null);
  const [picked, setPicked] = useState<Picked>({ a: "", b: "", many: [] });
  const [problem, setProblem] = useState<Say | null>(null);
  const [steps, setSteps] = useState<Step[]>([]);
  const [table, setTable] = useState<(Look & { cols: string[] }) | null>(null);
  const [lit, setLit] = useState<string[]>([]);
  const [dropped, setDropped] = useState(false);
  const [question, setQuestion] = useState<Question | null>(null);
  const [working, setWorking] = useState(false);
  /** The answer about repeated rows holds for the whole file, so it is asked once. */
  const copies = useRef("");
  const turn = useRef(0), hurry = useRef(false), wake = useRef<() => void>(() => {});
  const board = useRef<HTMLDivElement>(null), asking = useRef<HTMLDivElement>(null);
  useEffect(() => () => { turn.current++; }, []);
  useEffect(() => { if (working) board.current?.scrollIntoView({ behavior: "smooth", block: "start" }); }, [working]);
  useEffect(() => { if (question) asking.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }); }, [question]);

  function reset() { turn.current++; setSteps([]); setTable(null); setQuestion(null); setWorking(false); setProblem(null); setLit([]); start(); }
  const choose = (g: Goal, p: Picked) => { reset(); setGoal(g); setPicked(p); };
  const put = (p: Partial<Picked>) => { reset(); setPicked({ ...picked, ...p }); };
  /** Time to see a step. The step itself is already calculated or about to be. */
  const pause = () => hurry.current || matchMedia("(prefers-reduced-motion: reduce)").matches ? Promise.resolve() : new Promise<void>((ok) => { const id = setTimeout(ok, 900); wake.current = () => { clearTimeout(id); ok(); }; });
  const ask = (text: Say, options: Question["options"]) => new Promise<string>((ok) => setQuestion({ text, options, answer: (v) => { setQuestion(null); ok(v); } }));

  async function go() {
    if (!goal || !view) return;
    const need = needs(goal, picked, columns);
    if (need.missing) { const m = need.missing; setProblem(() => (x: Texts) => x.missing[m]); return; }
    reset();
    const me = ++turn.current, live = () => me === turn.current;
    hurry.current = false;
    setWorking(true); setDropped(false);
    setSteps([{ title: (x) => x.read(view.rows, view.columns.length), state: "done" }, ...TITLES.map((title) => ({ title, state: "wait" as const }))]);
    const mark = (i: number, state: Step["state"], detail?: Say) => { if (live()) setSteps((s) => s.map((q, k) => (k === i ? { ...q, state, ...(detail ? { detail } : {}) } : q))); };
    const peek = async () => { const r = good(await call<({ ok: true } & Look) | Failure>("look", { columns: need.cols, numeric: need.numeric })); if (live()) setTable({ ...r, cols: need.cols }); return r; };
    const halt = () => { if (live()) { setSteps((s) => s.map((q) => (q.state === "now" ? { ...q, state: "wait", detail: (x) => x.stopped } : q))); setWorking(false); } };
    /** The user said no: earlier choices of this run are undone too. */
    const refuse = async () => { if (!live()) return; await guard("Undoing the changes", () => clean([])); halt(); };

    const seen = await guard("Reading your data", async () => { await clean([]); return peek(); });
    if (!seen || !live()) return halt();
    mark(1, "now"); setLit(need.cols);
    await pause(); if (!live()) return;
    mark(1, "done", (x) => need.cols.map((c) => { const q = columns.find((k) => k.name === c)!; return `${c}: ${need.numeric.includes(c) ? x.number : x.category(q.levels)}`; }).join(", "));

    // Nothing is changed or left out without an answer here.
    mark(2, "now"); setLit([]);
    const actions: Action[] = [], did: Say[] = [];
    let now = seen;
    for (const [c, values] of Object.entries(seen.stray)) {
      if (await ask((x) => x.stray(c, values.map((v) => `“${v}”`).join(", ")), [{ label: (x) => x.strayYes, value: "yes" }, { label: (x) => x.stop, value: "no" }]) !== "yes") return refuse();
      if (!live()) return;
      actions.push({ kind: "to_numeric", column: c });
    }
    if (actions.length) {
      const r = await guard("Applying your choice", async () => { await clean(actions); return peek(); });
      if (!r || !live()) return halt();
      now = r;
    }
    // In a table of one or two columns equal rows are expected, so they are not worth a question.
    if (now.duplicates > 0 && columns.length > 2) {
      const n = now.duplicates, v = copies.current || await ask((x) => x.copies(n), [{ label: (x) => x.copiesKeep, value: "keep" }, { label: (x) => x.copiesDrop, value: "drop" }]);
      if (!live()) return;
      copies.current = v;
      did.push(v === "drop" ? (x) => x.dropped(n) : (x) => x.kept);
      if (v === "drop") {
        actions.push({ kind: "drop_duplicates" });
        const r = await guard("Applying your choice", async () => { await clean(actions); return peek(); });
        if (!r || !live()) return halt();
        now = r;
      }
    }
    if (now.missingRows > 0) {
      const n = now.missingRows, all = now.rows;
      if (n === all) { halt(); setProblem(() => (x: Texts) => x.allEmpty); return; }
      if (await ask((x) => x.gaps(n, all), [{ label: (x) => x.gapsYes, value: "yes" }, { label: (x) => x.stop, value: "no" }]) !== "yes") return refuse();
      if (!live()) return;
      did.push((x) => x.left(n, all));
      actions.push(...need.cols.map((column) => ({ kind: "drop_missing", column })));
      if (!(await guard("Applying your choice", () => clean(actions))) || !live()) return halt();
      setDropped(true);
    } else await pause();
    if (!live()) return;
    mark(2, "done", (x) => `${did.length ? did.map((d) => d(x)).join(x.dot) : x.noGaps}${x.dot}${x.cleaned}`);

    const f: Facts | undefined = need.kind === "none" ? {} : await guard("Checking the values", async () => good(await call<({ ok: true } & Facts) | Failure>("facts", { kind: need.kind, columns: need.cols })));
    if (!f || !live()) return halt();
    const plan = decide(goal, picked, need, columns, f);
    let use: Plan = plan;
    if (f.shapes) {
      mark(3, "now"); setLit(need.numeric);
      await pause(); if (!live()) return;
      const shown = f.shapes.map((s) => `${s.name}: ${s.p === null ? "n = " + s.n : s.p < 0.001 ? "p < 0.001" : "p = " + s.p.toFixed(3)}`).slice(0, 8).join(", ");
      if (plan.swap) {
        const swap = plan.swap;
        if (await ask((x) => x.odd(plan.odd.join(", ")), [{ label: (x) => x.useRank(testName(swap.id)), value: "swap" }, { label: (x) => x.keep(testName(plan.id)), value: "keep" }]) === "swap") use = swap;
        if (!live()) return;
      }
      const verdict: Say = (x) => plan.swap ? "" : f.shapes!.every((s) => s.p === null) ? x.shapeFew : f.shapes!.some((s) => s.p !== null && s.p < 0.05) ? x.shapeBig : x.shapeOk;
      mark(3, "done", (x) => `${verdict(x) ? verdict(x) + x.dot : ""}Shapiro-Wilk ${shown}`);
    } else setSteps((s) => s.filter((_, i) => i !== 3));
    const at = f.shapes ? 4 : 3;
    mark(at, "now"); setLit(need.cols);
    await pause(); if (!live()) return;
    mark(at, "done", (x) => `${testName(use.id)}. ${x.reason[use.reason]}`);
    mark(at + 1, "now");
    await pause(); if (!live()) return;
    await finish(use, me, () => mark(at + 1, "done", (x) => x.done), halt);
  }
  async function finish(use: Plan, me: number, done: () => void, halt: () => void) {
    const e = byId(use.id)!;
    const o = await guard("Running the analysis", () => run(e, { ...defaults(e), ...use.params }, { reason: use.reason }));
    if (me !== turn.current) return;
    if (!o) return halt();
    done(); setLit([]); setWorking(false);
  }
  if (!view) return <p className="hint" lang={lang}><button disabled={busy} onClick={sample}>{t.sample}</button></p>;
  const allow = goal ? fits[goal] : {};
  const label = (k: string) => t.field[`${goal}.${k}`];
  const select = (k: "a" | "b") => allow[k] && <label className="field"><span>{label(k)}</span><select value={picked[k]} disabled={working || busy} onChange={(e) => put({ [k]: e.target.value })}><option value="">{goal === "describe" && k === "b" ? t.none : t.choose}</option>{columns.filter(allow[k]).map((c) => <option key={c.name}>{c.name}</option>)}</select></label>;
  const more = last?.entry.id === "b14_one_way_anova" && last.outcome.flags.significant;
  return (
    <section className="panel" lang={lang}>
      <h2>{t.ask}</h2>
      <div className="goals">
        {list.map((g) => <button key={g.goal} aria-pressed={goal === g.goal} disabled={working || busy} onClick={() => choose(g.goal, g.picked)}>{t.goal[g.goal][0]}<small>{t.goal[g.goal][1]}</small></button>)}
        <button disabled={working || busy} onClick={other}>{t.other[0]}<small>{t.other[1]}</small></button>
      </div>
      {goal && <>
        <div className="form">
          {select("a")}{select("b")}
          {allow.many && <fieldset className="field wide" disabled={working || busy}><legend>{label("many")}</legend><div className="checks">{columns.filter((c) => allow.many!(c) && !(goal === "predict" && c.name === picked.a)).map((c) => <label key={c.name}><input type="checkbox" checked={picked.many.includes(c.name)} onChange={() => put({ many: picked.many.includes(c.name) ? picked.many.filter((n) => n !== c.name) : [...picked.many, c.name] })} />{c.name}{!isNumber(c) && <small> ({t.category(c.levels)})</small>}</label>)}</div></fieldset>}
        </div>
        <div className="row"><button className="main" disabled={working || busy} onClick={() => void go()}>{steps.length ? t.again : t.go}</button>{working && !question && <button onClick={() => { hurry.current = true; wake.current(); }}>{t.skip}</button>}</div>
      </>}
      {problem && <p role="alert" className="error" style={{ marginTop: 14 }}>{problem(t)}</p>}
      {steps.length > 0 && <>
        <h3>{t.steps}</h3>
        <div className="live" ref={board}>
          <div>{table && <><div className="scroll"><table><thead><tr><th scope="col">{t.row}</th>{table.cols.map((c) => <th key={c} scope="col" className={lit.includes(c) ? "hit" : ""}>{c}</th>)}</tr></thead>
            <tbody>{table.sample.map((r) => <tr key={r.n} className={dropped && r.bad.some(Boolean) ? "off" : ""}><td className="n">{r.n}</td>{r.cells.map((v, j) => <td key={j} className={`${typeof v === "number" ? "n" : ""} ${r.bad[j] ? "bad" : lit.includes(table.cols[j]) ? "hit" : ""}`}>{v === null ? <em>{t.empty}</em> : fmt(v).slice(0, 60)}</td>)}</tr>)}</tbody></table></div>
            <p className="muted"><small>{t.shown(table.sample.length, table.rows)}</small></p></>}</div>
          <div>
            <ol className="todo">{steps.map((s, i) => <li key={i} className={s.state}><span>{s.state === "done" ? "✓" : <span className="mark" style={{ display: "block" }} />}</span><div>{s.title(t)}{s.detail && <small>{s.detail(t)}</small>}</div></li>)}</ol>
            <div aria-live="polite" ref={asking}>{question && <div className="question"><p>{question.text(t)}</p><div className="row">{question.options.map((o, i) => <button key={o.value} className={i === 0 ? "main" : ""} onClick={() => question.answer(o.value)}>{o.label(t)}</button>)}</div></div>}</div>
          </div>
        </div>
      </>}
      {more && !working && <p style={{ margin: "14px 0 0" }}><button disabled={busy} onClick={() => { const me = ++turn.current; void finish({ id: "b22_posthoc", params: { value: last.params.value, group: last.params.group, method: "games_howell" }, reason: "which" }, me, () => {}, () => {}); }}>{t.which}</button></p>}
    </section>
  );
}
