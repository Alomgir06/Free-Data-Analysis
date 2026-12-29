// Collects the registry and the Python engine for the web app.
// Refuses to publish an analysis that has no comparison with R.
import { readFileSync, writeFileSync, readdirSync, mkdirSync, copyFileSync, rmSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { exampleKey } from "./example-key.mjs";
import { parseCsv, xlsx } from "./xlsx.mjs";
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const reg = path.join(root, "packages/registry/analyses");
const eng = path.join(root, "packages/engine-py/rda");
const out = path.join(root, "apps/web/public/engine");
const cases = Object.values(JSON.parse(readFileSync(path.join(root, "validation/cases.json"), "utf8"))).map((c) => c[0]);
rmSync(out, { recursive: true, force: true });
mkdirSync(path.join(out, "demo"), { recursive: true });
const examples = path.join(root, "packages/registry/examples");
const keys = JSON.parse(readFileSync(path.join(examples, "keys.json"), "utf8"));
const files = {}, entries = [], demos = new Set();
for (const f of readdirSync(eng).filter((f) => f.endsWith(".py"))) files[`rda/${f}`] = readFileSync(path.join(eng, f), "utf8");
for (const id of readdirSync(reg).sort()) {
  const e = JSON.parse(readFileSync(path.join(reg, id, "entry.json"), "utf8"));
  if (e.id !== id) throw new Error(`${id}: entry id does not match its folder`);
  if (!["free", "paid"].includes(e.tier) || !["browser", "cloud"].includes(e.runtime)) throw new Error(`${id}: bad tier or runtime`);
  if (!cases.includes(id)) throw new Error(`${id}: no validation case, so it cannot be published`);
  if (keys[id] !== exampleKey(root, id)) throw new Error(`${id}: its example result is out of date. Run: node scripts/examples.mjs`);
  files[`analyses/${id}/run.py`] = readFileSync(path.join(reg, id, "run.py"), "utf8");
  entries.push(e);
  if (e.demo.dataset) demos.add(e.demo.dataset);
}
entries.sort((a, b) => a.number - b.number);
// The example each analysis runs on is also its sample file, as CSV and Excel.
for (const d of demos) {
  const text = readFileSync(path.join(root, `validation/datasets/${d}.csv`), "utf8");
  writeFileSync(path.join(out, `demo/${d}.csv`), "\ufeff" + text); // the mark lets Excel read ² and Å
  writeFileSync(path.join(out, `demo/${d}.xlsx`), xlsx(parseCsv(text)));
}
mkdirSync(path.join(out, "examples"));
for (const f of readdirSync(examples).filter((f) => f !== "keys.json")) copyFileSync(path.join(examples, f), path.join(out, "examples", f));
writeFileSync(path.join(out, "engine.json"), JSON.stringify(files));
writeFileSync(path.join(root, "apps/web/lib/registry.generated.json"), JSON.stringify(entries));
// The roadmap: planned analyses drop off this list as soon as an entry with their number exists.
const built = new Set(entries.map((e) => e.number));
const planned = JSON.parse(readFileSync(path.join(root, "packages/registry/catalog.json"), "utf8")).filter((c) => !built.has(c.number));
writeFileSync(path.join(root, "apps/web/lib/planned.generated.json"), JSON.stringify(planned));
copyFileSync(path.join(root, "packages/engine-py/worker.js"), path.join(out, "worker.js"));
console.log(`${entries.length} analyses, ${planned.length} planned, ${demos.size} demo datasets`);
