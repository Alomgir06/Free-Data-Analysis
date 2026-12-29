import "server-only";
import { db } from "./db";
// Paid price per million tokens, in and out. On Google's free tier nothing is charged, so the recorded spend is an upper bound.
type Model = { id: string; in: number; out: number };
// Prices here are rounded up on purpose, so the cap is never passed.
const SPARE: Model = { id: "gemini-3.1-flash-lite", in: 0.3, out: 2.5 };
const FIRST: Model = process.env.GEMINI_MODEL && process.env.GEMINI_MODEL !== "gemini-3.5-flash-lite" ? { id: process.env.GEMINI_MODEL, in: 1.5, out: 7.5 } : { id: "gemini-3.5-flash-lite", in: 0.3, out: 2.5 };
const CAP = Number(process.env.GEMINI_MONTHLY_CAP_USD || 3);
const MAX_OUT = 1200;
class Busy extends Error {}
// Google's terms allow only paid use for visitors from the EEA, the UK and Switzerland.
const PAID_ONLY = new Set("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE IS LI NO GB CH".split(" "));

export function aiAllowed(country: string | null) {
  if (!process.env.GEMINI_API_KEY || !db) return false;
  if (!country) return process.env.NODE_ENV !== "production";
  return !PAID_ONLY.has(country);
}
type Reply = { status?: string; steps?: { type: string; content?: { type: string; text?: string }[] }[]; usage?: { total_input_tokens?: number; total_output_tokens?: number; total_thought_tokens?: number } };
/** Asks the first model, or the spare one when the first is overloaded. Returns null when neither answers. */
export async function askGemini<T>(system: string, input: string, schema: object): Promise<T | null> {
  for (const m of [FIRST, SPARE]) {
    try { return await once<T>(m, system, input, schema); } catch (e) { if (!(e instanceof Busy)) throw e; }
  }
  return null;
}
/** One call under the monthly cap. */
async function once<T>(m: Model, system: string, input: string, schema: object): Promise<T | null> {
  const most = ((system.length + input.length) / 2) * (m.in / 1e6) + MAX_OUT * (m.out / 1e6);
  const month = new Date().toISOString().slice(0, 7) + "-01";
  if (most > CAP) return null;
  const held = await db!`insert into rda.spend (month, provider, cap_usd, reserved_usd) values (${month}, 'gemini', ${CAP}, ${most})
    on conflict (month, provider) do update set reserved_usd = rda.spend.reserved_usd + ${most}, cap_usd = excluded.cap_usd
    where rda.spend.spent_usd + rda.spend.reserved_usd + ${most} <= excluded.cap_usd returning 1`;
  if (held.length === 0) { console.error("gemini monthly cap reached"); return null; }
  let cost = 0, called = 0;
  try {
    const r = await fetch("https://generativelanguage.googleapis.com/v1beta/interactions", {
      method: "POST", signal: AbortSignal.timeout(12000),
      headers: { "content-type": "application/json", "x-goog-api-key": process.env.GEMINI_API_KEY!, "Api-Revision": "2026-05-20" },
      body: JSON.stringify({ model: m.id, system_instruction: system, input, store: false, generation_config: { max_output_tokens: MAX_OUT, thinking_level: "minimal" }, response_format: { type: "text", mime_type: "application/json", schema } }),
    });
    called = 1;
    if (!r.ok) {
      console.error("gemini refused", m.id, r.status, (await r.text()).slice(0, 300));
      if (r.status === 429 || r.status >= 500) throw new Busy();
      return null;
    }
    const d = (await r.json()) as Reply, u = d.usage ?? {};
    cost = ((u.total_input_tokens ?? 0) * m.in + ((u.total_output_tokens ?? 0) + (u.total_thought_tokens ?? 0)) * m.out) / 1e6;
    if (d.status !== "completed") { console.error("gemini stopped", d.status); return null; }
    const text = (d.steps ?? []).filter((s) => s.type === "model_output").flatMap((s) => s.content ?? []).map((c) => c.text ?? "").join("");
    return JSON.parse(text) as T;
  } catch (e) {
    if (e instanceof Busy) throw e;
    if ((e as Error).name === "TimeoutError") { console.error("gemini too slow", m.id); throw new Busy(); }
    console.error("gemini failed", (e as Error).name);
    return null;
  } finally {
    await db!`update rda.spend set reserved_usd = greatest(reserved_usd - ${most}, 0), spent_usd = spent_usd + ${cost}, calls = calls + ${called} where month = ${month} and provider = 'gemini'`;
  }
}
