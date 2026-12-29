import { NextResponse } from "next/server";
import { auth, configured } from "@/lib/supabase";
export async function GET(req: Request) {
  const code = new URL(req.url).searchParams.get("code");
  const { error } = configured && code ? await (await auth()).auth.exchangeCodeForSession(code) : { error: true };
  return NextResponse.redirect(new URL(error ? "/admin/login?failed=1" : "/admin", req.url));
}
