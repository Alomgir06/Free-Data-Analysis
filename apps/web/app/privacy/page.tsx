import { SITE } from "@/lib/site";
export const metadata = { title: `Privacy: ${SITE.name}` };
export default function Page() {
  return (
    <article className="prose">
      <h1>Privacy</h1>
      <h2>Your data file</h2>
      <p>Every analysis currently on this site runs inside your own browser. Your file is not uploaded, and it is gone when you close the tab.</p>
      <h2>What we record</h2>
      <p>We count page visits with their country and the website you came from. When an analysis runs, we record which one it was, whether it succeeded, how long it took, the file size and, if it failed, an error code. We do not record file names, column names, values or results.</p>
      <p>A random identifier in a cookie lets us count visitors. Your IP address is used to limit abuse and is stored only as a scrambled code that changes every day.</p>
      <h2>What the owner can see</h2>
      <p>The site owner can see those counts and nothing else. Nobody, including the owner, can view your data.</p>
      <h2>Who this site is for</h2>
      <p>This site is for researchers and students aged 18 or over.</p>
    </article>
  );
}
