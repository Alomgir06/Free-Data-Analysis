"use client";
import { useEffect } from "react";
import { usePathname } from "next/navigation";
export default function Visit() {
  const path = usePathname();
  useEffect(() => {
    if (path.startsWith("/admin")) return;
    let ref = "";
    try { const h = new URL(document.referrer).host; if (h !== location.host) ref = h; } catch {}
    fetch("/api/track", { method: "POST", keepalive: true, headers: { "content-type": "application/json" }, body: JSON.stringify({ kind: "view", path, ref }) }).catch(() => {});
  }, [path]);
  return null;
}
