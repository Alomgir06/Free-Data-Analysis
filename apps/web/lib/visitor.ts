import "server-only";
import { createHmac, randomUUID, timingSafeEqual } from "node:crypto";
const secret = () => {
  const s = process.env.APP_SECRET;
  if (!s || s.length < 32) throw new Error("APP_SECRET must be set to at least 32 characters");
  return s;
};
const mac = (text: string) => createHmac("sha256", secret()).update(text).digest("base64url");
export const COOKIE = "vid";
export function readVisitor(raw?: string) {
  const [id, sig] = (raw ?? "").split(".");
  if (!id || !sig) return null;
  const a = Buffer.from(sig), b = Buffer.from(mac("visitor:" + id));
  return a.length === b.length && timingSafeEqual(a, b) ? id : null;
}
export function newVisitor() { const id = randomUUID(); return { id, cookie: `${id}.${mac("visitor:" + id)}` }; }
/** Changes every day, so an address cannot be followed from one day to the next. */
export const ipHash = (ip: string, day: string) => mac(`ip:${day}:${ip}`).slice(0, 22);
