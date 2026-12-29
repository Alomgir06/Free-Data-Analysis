import type { Column, Outcome, Params } from "./types";
import type { Advice } from "./suggest";
let known: Promise<boolean> | null = null;
export const aiReady = () => (known ??= fetch("/api/assist").then((r) => r.json()).then((d) => d.ai === true).catch(() => false));
type No = { ok: false; reason: string };
const post = async <T>(body: object): Promise<T | No> => {
  try { return await (await fetch("/api/assist", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) })).json(); } catch { return { ok: false, reason: "failed" }; }
};
/** Column types and counts only. No cell of the table is sent, and names are left out when hidden. */
export const describe = (columns: Column[], hide: boolean) => columns.slice(0, 80).map((c) => ({ ...(hide ? {} : { name: c.name }), kind: c.kind, levels: c.levels, n: c.n, missing: c.missing }));
export async function askWhich(question: string, columns: Column[], hide: boolean): Promise<Advice | No> {
  const r = await post<{ ok: true; reply: string; picks: { id: string; why: string; inputs: { key: string; columns: number[] }[] }[] }>({ task: "recommend", question, columns: describe(columns, hide) });
  if (!r.ok) return r;
  const names = (s: string) => s.replace(/\[\[c(\d+)\]\]/g, (_, n) => columns[Number(n) - 1]?.name ?? "that column");
  const params = (i: { key: string; columns: number[] }[]): Params => Object.fromEntries(i.map((x) => [x.key, x.columns.map((n) => columns[n].name)]));
  return { text: names(r.reply) || "These analyses fit your question.", picks: r.picks.map((p) => ({ id: p.id, why: names(p.why), params: params(p.inputs) })) };
}
export const askResult = (question: string, analysis: string, o: Outcome) => post<{ ok: true; text: string }>({ task: "explain", question, analysis, flags: o.flags });
export const REASONS: Record<string, string> = {
  limit: "You have reached today’s limit for AI questions.", rejected: "The AI’s answer broke this site’s rules on numbers, so it is not shown. Try asking in another way.",
};
