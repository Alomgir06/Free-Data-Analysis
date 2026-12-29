import { SITE } from "@/lib/site";
export const metadata = { title: `Upgrade: ${SITE.name}` };
const ROWS = [
  ["Analyses that run in your browser", "Unlimited", "Unlimited"],
  ["Cloud analyses, such as mixed models and SEM", "A few runs each month", "Many more runs"],
  ["RMSD, Rg and SASA graphs from your own .xvg files", "Unlimited", "Unlimited"],
  ["RNA-seq, and molecular dynamics from trajectories", "Example data only", "Your own data"],
  ["Upload size for cloud analyses", "Up to 25 MB", "Larger files"],
  ["How long cloud files are kept", "24 hours", "Longer"],
  ["Figure and table downloads", "All formats", "All formats"],
  ["Login", "Not needed", "Needed"],
];
export default function Page() {
  return (
    <>
      <h1>Upgrade</h1>
      <p><strong>The upgrade plan is not open yet, and nothing on this site costs money today.</strong> This is what we plan to offer once the cloud analyses are ready. Details may change before launch.</p>
      <section className="panel"><div className="scroll"><table className="plans">
        <thead><tr><th scope="col">What you get</th><th scope="col">Free</th><th scope="col">Upgrade</th></tr></thead>
        <tbody>{ROWS.map(([a, b, c]) => <tr key={a}><th scope="row">{a}</th><td>{b}</td><td>{c}</td></tr>)}</tbody>
      </table></div><p /><button disabled>Upgrade (coming soon)</button></section>
    </>
  );
}
