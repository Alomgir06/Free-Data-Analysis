import "server-only";
import { headers } from "next/headers";
import { db } from "./db";
import { ipHash } from "./visitor";
/** Counts one use of `what` for this address today and says whether it is still within `max`. */
export async function allow(what: string, max: number) {
  const day = new Date().toISOString().slice(0, 10);
  const ip = ((await headers()).get("x-forwarded-for") ?? "local").split(",")[0].trim();
  const [use] = await db!`insert into rda.ip_usage (day, ip_hash, events) values (${day}, ${ipHash(`${what}|${ip}`, day)}, 1)
    on conflict (day, ip_hash) do update set events = rda.ip_usage.events + 1 returning events`;
  return use.events <= max;
}
