import type { Metadata } from "next";
import Link from "next/link";
import { SITE } from "@/lib/site";
import AdminLink from "@/components/AdminLink";
import Visit from "@/components/Visit";
import "./globals.css";

export const metadata: Metadata = {
  title: `${SITE.name}: free research data analysis`,
  description: "Run statistical tests on your research data in the browser. No login, and your file stays on your computer.",
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="top">
          <Link href="/" className="brand"><svg width="40" height="28" viewBox="0 0 40 28" aria-hidden="true"><path d="M28 17.5C31 21.5 34 23.5 38 24L28 24Z" fill="#d85a30" /><path d="M2 24C12 23 13 4 20 4S28 23 38 24" fill="none" stroke="#1d9e75" strokeWidth="3" strokeLinecap="round" /></svg>{SITE.name}</Link>
          <nav><Link href="/">Analyse</Link><Link href="/upgrade">Upgrade</Link><Link href="/privacy">Privacy</Link><AdminLink /></nav>
        </header>
        <main>{children}</main>
        <footer className="foot">© {SITE.year} <a href={SITE.ownerUrl} target="_blank" rel="noopener">{SITE.owner}</a>. All rights reserved.</footer>
        <Visit />
      </body>
    </html>
  );
}
