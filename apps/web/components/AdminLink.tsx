"use client";
import { useEffect, useSyncExternalStore } from "react";
import Link from "next/link";
const KEY = "owner-browser";
const read = () => { try { return localStorage.getItem(KEY) === "1"; } catch { return false; } };
const watch = (f: () => void) => { window.addEventListener(KEY, f); return () => window.removeEventListener(KEY, f); };
/** Shown only in a browser where the owner has signed in before. It is a shortcut; the server still checks every visit. */
export default function AdminLink() {
  return useSyncExternalStore(watch, read, () => false) ? <Link href="/admin">Admin</Link> : null;
}
export function RememberOwner() {
  useEffect(() => { try { localStorage.setItem(KEY, "1"); window.dispatchEvent(new Event(KEY)); } catch {} }, []);
  return null;
}
