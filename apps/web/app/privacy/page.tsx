import { SITE } from "@/lib/site";
export const metadata = { title: `Privacy: ${SITE.name}` };
export default function Page() {
  return (
    <article className="prose">
      <h1>Privacy</h1>
      <h2>Your data file</h2>
      <p>Every analysis currently on this site runs inside your own browser. Your file is not uploaded, and it is gone when you close the tab.</p>
      <h2>AI help</h2>
      <p>The AI helper is optional, and you can turn it off. When you ask which analysis to use, your question goes to Google’s Gemini service together with the name, type and counts of each column. You can hide the column names. No values from your table are sent. When you ask about a result, Gemini is told which analysis it was and whether each check passed, not the values.</p>
      <p>Google may use what it receives to improve its products, and people at Google may read it, so do not put names or other private details in your question. We do not store your questions or the answers. AI help is not offered to visitors in the European Economic Area, the United Kingdom or Switzerland; they get suggestions from the site’s own rules, which send nothing.</p>
      <h2>What we record</h2>
      <p>We count page visits with their country and the website you came from. When an analysis runs, we record which one it was, whether it succeeded, how long it took, the file size and, if it failed, an error code. We do not record file names, column names, values or results.</p>
      <p>A random identifier in a cookie lets us count visitors. We also count how often the AI is used. Your IP address is used to limit abuse and is stored only as a scrambled code that changes every day.</p>
      <h2>What the owner can see</h2>
      <p>The site owner can see those counts and nothing else. Nobody, including the owner, can view your data.</p>
      <h2>Who this site is for</h2>
      <p>This site is for researchers and students aged 18 or over.</p>
    </article>
  );
}
