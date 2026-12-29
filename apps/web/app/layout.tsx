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
          <Link href="/" className="brand">{SITE.name}</Link>
          <nav><Link href="/">Analyse</Link><Link href="/upgrade">Upgrade</Link><Link href="/privacy">Privacy</Link><AdminLink /></nav>
        </header>
        <main>{children}</main>
        <footer className="foot">© {SITE.year} <a href={SITE.ownerUrl} target="_blank" rel="noopener">{SITE.owner}</a>. All rights reserved.</footer>
        <Visit />
      </body>
    </html>
  );
}
