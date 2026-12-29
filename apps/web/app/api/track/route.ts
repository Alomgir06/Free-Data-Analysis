import { cookies, headers } from "next/headers";
import { db } from "@/lib/db";
import { byId } from "@/lib/registry";
import { COOKIE, ipHash, newVisitor, readVisitor } from "@/lib/visitor";

const done = () => new Response(null, { status: 204 });
const int = (v: unknown, max: number) => (typeof v === "number" && Number.isFinite(v) && v >= 0 ? Math.min(Math.round(v), max) : null);

/** Stores counts only. Anything that is not a known shape is ignored, so user text cannot reach the database. */
export async function POST(req: Request) {
  try { return await record(req); } catch (e) { console.error("track failed", (e as Error).message); return done(); }
}
async function record(req: Request) {
  if (!db) return done();
  const h = await headers();
  if (h.get("sec-fetch-site") && h.get("sec-fetch-site") !== "same-origin") return done();
  const text = await req.text();
  if (text.length > 1000) return done();
  let b: Record<string, unknown>;
  try { b = JSON.parse(text); } catch { return done(); }
  if (!b || typeof b !== "object") return done();

  const day = new Date().toISOString().slice(0, 10);
  const ip = (h.get("x-forwarded-for") ?? "local").split(",")[0].trim();
  const [use] = await db`insert into rda.ip_usage (day, ip_hash, events) values (${day}, ${ipHash(ip, day)}, 1)
    on conflict (day, ip_hash) do update set events = rda.ip_usage.events + 1 returning events`;
  const [limit] = await db`select runs_per_ip_day from rda.plan_limits where plan = 'free'`;
  if (use.events > limit.runs_per_ip_day * 2) return done();

  const jar = await cookies();
  let id = readVisitor(jar.get(COOKIE)?.value);
  if (!id) {
    const v = newVisitor();
    id = v.id;
    jar.set(COOKIE, v.cookie, { httpOnly: true, sameSite: "lax", secure: process.env.NODE_ENV === "production", maxAge: 31536000, path: "/" });
  }
  await db`insert into rda.visitors (id) values (${id}) on conflict (id) do update set last_seen = now()`;

  if (b.kind === "view") {
    const path = ["/", "/privacy", "/upgrade"].includes(String(b.path)) ? String(b.path) : "other";
    const ref = /^[a-z0-9.-]{1,100}$/i.test(String(b.ref ?? "")) ? String(b.ref).toLowerCase() : "";
    const c = h.get("x-vercel-ip-country") ?? "";
    await db`insert into rda.page_views (visitor_id, path, country, referrer_host) values (${id}, ${path}, ${/^[A-Z]{2}$/.test(c) ? c : "??"}, ${ref})`;
    if (path === "/upgrade") await db`insert into rda.funnel_events (visitor_id, kind) values (${id}, 'upgrade_viewed')`;
  } else if (b.kind === "run") {
    const e = byId(String(b.analysis));
    if (!e) return done();
    const code = b.ok === true ? null : /^[A-Za-z0-9_]{1,40}$/.test(String(b.code)) ? String(b.code) : "unknown";
    await db`insert into rda.runs (visitor_id, analysis_id, tier, runtime, is_demo, status, error_code, input_bytes, duration_ms, finished_at)
      values (${id}, ${e.id}, ${e.tier}, 'browser', ${b.demo === true}, ${b.ok === true ? "succeeded" : "failed"}, ${code}, ${int(b.bytes, 1e11)}, ${int(b.ms, 1e8)}, now())`;
  }
  return done();
}
