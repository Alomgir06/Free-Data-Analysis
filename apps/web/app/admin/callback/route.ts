import { NextResponse } from "next/server";
import { auth, configured } from "@/lib/supabase";
export async function GET(req: Request) {
  const code = new URL(req.url).searchParams.get("code");
  if (configured && code) await (await auth()).auth.exchangeCodeForSession(code);
  return NextResponse.redirect(new URL("/admin", req.url));
}
