import { redirect } from "next/navigation";
import { cookies, headers } from "next/headers";
import SendButton from "@/components/SendButton";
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
export default async function Page({ searchParams }: { searchParams: Promise<{ sent?: string; failed?: string }> }) {
  // Opening a used link again, or this page, should not hide the admin page from someone already signed in.
  if (await isAdmin()) redirect("/admin");
  const { sent, failed } = await searchParams;
  return (
    <section className="panel" style={{ maxWidth: 420 }}>
      <h1>Admin sign-in</h1>
      {!configured ? <p>The admin area is not connected yet. Add the environment variables listed in .env.example.</p>
        : sent ? <p>If that is the owner’s address, a sign-in link is on its way. Open it in this browser. Only a few emails can be sent per hour, so if nothing arrives, check spam and try again in an hour.</p>
        : <form action={send}>{failed && <p className="error" role="alert">That link did not work. Links open once, in the browser that asked for them. Please request a new one.</p>}<label className="field"><span>Email</span><input name="email" type="email" required autoComplete="email" /></label><p /><SendButton /></form>}
    </section>
  );
}
