// Recomputes reference values with real R. Usage: npm run reference
import { WebR } from "webr";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
const here = new URL("./", import.meta.url);
const r = new WebR();
await r.init();
const pkgs = ["outliers", "pwr", "dunn.test", "mvtnorm"];
await r.installPackages(pkgs, { quiet: true });
try {
  await r.evalRVoid(readFileSync(new URL("reference/groups_a_b.R", here), "utf8"));
} catch (e) { console.error("R error:", e.message); process.exit(1); }
const versions = await r.evalRString(`paste(c(R.version.string, sapply(c(${pkgs.map((p) => `"${p}"`)}), function(p) paste(p, packageVersion(p)))), collapse = "; ")`);
mkdirSync(new URL("datasets/", here), { recursive: true });
for (const f of (await r.evalRString('paste(list.files("/tmp/data"), collapse = "|")')).split("|"))
  writeFileSync(new URL("datasets/" + f, here), Buffer.from(await r.FS.readFile("/tmp/data/" + f)));
const lines = await r.evalRString('paste(out, collapse = "\\n")');
writeFileSync(new URL("reference/groups_a_b.tsv", here), `# ${versions}\n${lines}\n`);
console.log(versions, "-", lines.split("\n").length, "values");
process.exit(0);
