import { redirect } from "next/navigation";
import { db } from "@/lib/db";
import { stats, type Row } from "@/lib/stats";
import { byId } from "@/lib/registry";
import { RememberOwner } from "@/components/AdminLink";
import { isAdmin } from "@/lib/supabase";
export const dynamic = "force-dynamic";
export const maxDuration = 30;
export const metadata = { title: "Admin", robots: { index: false } };
function T({ title, rows, heads }: { title: string; rows: Row[]; heads: string[] }) {
  return <section className="panel"><h2>{title}</h2>{rows.length === 0 ? <p className="muted">Nothing recorded yet.</p> : <div className="scroll"><table><thead><tr>{heads.map((h) => <th key={h} scope="col">{h}</th>)}</tr></thead><tbody>{rows.map((r, i) => <tr key={i}>{Object.values(r).map((v, j) => <td key={j} className={typeof v === "number" ? "n" : ""}>{v}</td>)}</tr>)}</tbody></table></div>}</section>;
}
const name = (r: Row) => ({ ...r, analysis_id: byId(String(r.analysis_id))?.name ?? r.analysis_id });
export default async function Page() {
  if (!(await isAdmin())) redirect("/admin/login");
  const { day, week, month, countries, refs, popular, fails, tot, spend, funnel } = await stats(db!);
  return (
    <>
      <RememberOwner /><h1>Admin</h1><p className="muted">Counts and file sizes only. Uploaded data is never stored or shown. Totals cover the last 30 days.</p>
      <div className="stats">{[["Runs", tot.runs], ["Failed", tot.failed], ["Free", tot.free], ["Paid", tot.paid]].map(([k, v]) => <div key={k}><b>{v}</b>{k}</div>)}</div>
      <T title="Visits by day" rows={day} heads={["Day", "Views", "Visitors"]} />
      <T title="Visits by week" rows={week} heads={["Week starting", "Views", "Visitors"]} />
      <T title="Visits by month" rows={month} heads={["Month starting", "Views", "Visitors"]} />
      <T title="Countries" rows={countries} heads={["Country", "Views"]} />
      <T title="Where visitors came from" rows={refs} heads={["Source", "Views"]} />
      <T title="Most used analyses" rows={popular.map(name)} heads={["Analysis", "Runs", "On example data", "Tier"]} />
      <T title="Failures" rows={fails.map(name)} heads={["Analysis", "Error code", "Times", "Latest (UTC)"]} />
      <T title="Modal and Gemini spend (USD)" rows={spend} heads={["Month", "Service", "Calls", "Used", "Cap"]} />
      <T title="Quota and upgrades" rows={funnel} heads={["Event", "Visitors"]} />
    </>
  );
}
