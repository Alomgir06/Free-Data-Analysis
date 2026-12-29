import { redirect } from "next/navigation";
import { headers } from "next/headers";
import { auth, configured } from "@/lib/supabase";
export const metadata = { title: "Admin sign-in", robots: { index: false } };
async function send(form: FormData) {
  "use server";
  const email = String(form.get("email") ?? "").trim().toLowerCase();
  if (configured && email === process.env.ADMIN_EMAIL!.toLowerCase()) {
    const h = await headers();
    const origin = process.env.VERCEL_PROJECT_PRODUCTION_URL ? `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}` : `http://${h.get("host")}`;
    await (await auth()).auth.signInWithOtp({ email, options: { emailRedirectTo: `${origin}/admin/callback` } });
  }
  redirect("/admin/login?sent=1");
}
export default async function Page({ searchParams }: { searchParams: Promise<{ sent?: string }> }) {
  const { sent } = await searchParams;
  return (
    <section className="panel" style={{ maxWidth: 420 }}>
      <h1>Admin sign-in</h1>
      {!configured ? <p>The admin area is not connected yet. Add the environment variables listed in .env.example.</p>
        : sent ? <p>If that is the owner’s address, a sign-in link is on its way. Open it in this browser.</p>
        : <form action={send}><label className="field"><span>Email</span><input name="email" type="email" required autoComplete="email" /></label><p /><button className="main">Email me a sign-in link</button></form>}
    </section>
  );
}
