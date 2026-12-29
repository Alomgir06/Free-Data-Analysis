import type { Cell, Outcome, Params, Sentence } from "./types";

export function pText(p: number) {
  return p < 0.001 ? "p < 0.001" : `p = ${p.toFixed(3)}`;
}
export function fmt(v: Cell | undefined): string {
  if (v === null || v === undefined) return "";
  if (typeof v !== "number") return String(v);
  if (Number.isInteger(v) && Math.abs(v) < 1e15) return String(v);
  const a = Math.abs(v);
  if (a !== 0 && (a < 1e-4 || a >= 1e7)) return v.toExponential(2);
  return String(Number(v.toPrecision(a >= 1000 ? 6 : 4)));
}
export const isP = (column: string) => /^(adjusted )?p\b/i.test(column);
export const cell = (v: Cell, column: string) => (isP(column) && typeof v === "number" && v < 0.0001 ? "< 0.0001" : fmt(v));

/** Every number in the prose is looked up in the analysis output. */
export function render(sentences: Sentence[], out: Outcome) {
  return sentences
    .filter((s) => (!s.if || out.flags[s.if]) && (!s.unless || !out.flags[s.unless]))
    .map((s) => s.text.replace(/\{\{(\w+)(?::(\w))?\}\}/g, (_, key: string, how?: string) => {
      const v = out.numbers[key];
      if (typeof v !== "number") return v === null || v === undefined ? "not available" : String(v);
      if (how === "p") return pText(v);
      if (how) return Number.isInteger(v) && how === "1" ? String(v) : v !== 0 && Math.abs(v) < 0.5 * 10 ** -Number(how) ? fmt(v) : v.toFixed(Number(how));
      return fmt(v);
    }))
    .join(" ");
}
export function methods(sentences: Sentence[], out: Outcome, params: Params) {
  const v = out.versions;
  const listed = Object.entries({ scipy: "SciPy", statsmodels: "statsmodels", "scikit-learn": "scikit-learn", pandas: "pandas", numpy: v.scipy ? "" : "NumPy" }).filter(([k, name]) => name && v[k]).map(([k, name]) => `${name} ${v[k]}`);
  const used = listed.length > 1 ? `${listed.slice(0, -1).join(", ")} and ${listed.at(-1)}` : listed[0];
  const alpha = params.alpha !== undefined && out.numbers.alpha === undefined ? ` The significance level was ${params.alpha}.` : "";
  return `${render(sentences, out)} Test performed: ${out.test}.${alpha} Calculations used Python ${v.python}${used ? ` with ${used}` : ""}.`;
}
