import "server-only";
import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";
import { db } from "./db";
export const configured = !!(process.env.NEXT_PUBLIC_SUPABASE_URL && process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY && process.env.ADMIN_EMAIL && db);
type Jar = Awaited<ReturnType<typeof cookies>>;
/** With `held`, cookies are collected there instead of being written, so the caller can drop them on failure. */
export async function auth(held?: Parameters<Jar["set"]>[]) {
  const jar = await cookies();
  return createServerClient(process.env.NEXT_PUBLIC_SUPABASE_URL!, process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!, {
    cookies: {
      getAll: () => jar.getAll(),
      setAll: (list) => {
        if (held) { list.forEach(({ name, value, options }) => held.push([name, value, options])); return; }
        try { list.forEach(({ name, value, options }) => jar.set(name, value, options)); } catch { /* read-only during page render */ }
      },
    },
  });
}
/** The address alone is not enough: MD Lab shares this auth system, so the account id must also be on the list. */
export async function isAdmin() {
  if (!configured) return false;
  const { data } = await (await auth()).auth.getUser();
  if (!data.user || data.user.email?.toLowerCase() !== process.env.ADMIN_EMAIL!.toLowerCase()) return false;
  return (await db!`select 1 from rda.admins where user_id = ${data.user.id}`).length === 1;
}
