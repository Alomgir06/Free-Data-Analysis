import { redirect } from "next/navigation";
import { cookies, headers } from "next/headers";
import SendButton from "@/components/SendButton";
import { allow } from "@/lib/limit";
import { auth, configured, isAdmin } from "@/lib/supabase";
export const metadata = { title: "Admin sign-in", robots: { index: false } };
async function send(form: FormData) {
  "use server";
  const email = String(form.get("email") ?? "").trim().toLowerCase();
  if (configured && email === process.env.ADMIN_EMAIL!.toLowerCase()) {
    const h = await headers();
    const origin = process.env.VERCEL_PROJECT_PRODUCTION_URL ? `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}` : `http://${h.get("host")}`;
    const held: NonNullable<Parameters<typeof auth>[0]> = [];
    const { error } = await (await auth(held)).auth.signInWithOtp({ email, options: { emailRedirectTo: `${origin}/admin/callback` } });
    // A refused request must not replace the cookie that the earlier, still valid link needs.
    if (error) console.error("sign-in link not sent", error.code);
    else { const jar = await cookies(); held.forEach((c) => jar.set(...c)); }
  }
  redirect("/admin/login?sent=1");
}
async function enter(form: FormData) {
  "use server";
  const email = String(form.get("email") ?? "").trim().toLowerCase(), password = String(form.get("password") ?? "");
  if (configured && !(await allow("login", 15))) redirect("/admin/login?locked=1");
  if (!configured || !password || email !== process.env.ADMIN_EMAIL!.toLowerCase()) redirect("/admin/login?wrong=1");
  const { error } = await (await auth()).auth.signInWithPassword({ email, password });
  if (error) console.error("password sign-in refused", error.code);
  redirect(error ? "/admin/login?wrong=1" : "/admin");
}
export default async function Page({ searchParams }: { searchParams: Promise<{ sent?: string; failed?: string; wrong?: string; locked?: string }> }) {
  // Opening a used link again, or this page, should not hide the admin page from someone already signed in.
  if (await isAdmin()) redirect("/admin");
  const { sent, failed, wrong, locked } = await searchParams;
  if (!configured) return <section className="panel" style={{ maxWidth: 420 }}><h1>Admin sign-in</h1><p>The admin area is not connected yet. Add the environment variables listed in .env.example.</p></section>;
  return (
    <section className="panel" style={{ maxWidth: 420 }}>
      <h1>Admin sign-in</h1>
      {locked && <p className="error" role="alert">Too many attempts from this connection today. Please try again tomorrow.</p>}
      {wrong && <p className="error" role="alert">That email and password do not match.</p>}
      {failed && <p className="error" role="alert">That link did not work. Links open once, in the browser that asked for them.</p>}
      <form action={enter}>
        <label className="field"><span>Email</span><input name="email" type="email" required autoComplete="username" /></label>
        <label className="field"><span>Password</span><input name="password" type="password" required autoComplete="current-password" /></label>
        <p /><SendButton main label="Sign in" busy="Signing in…" />
      </form>
      <details open={!!sent}><summary>Use an email link instead</summary>
        {sent ? <p>If that is the owner’s address, a sign-in link is on its way. Open it in this browser. Only a few emails can be sent per hour, so if nothing arrives, check spam and try again in an hour.</p>
          : <form action={send}><label className="field"><span>Email</span><input name="email" type="email" required autoComplete="email" /></label><p /><SendButton label="Email me a sign-in link" busy="Sending…" /></form>}
      </details>
    </section>
  );
}
