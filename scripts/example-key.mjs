// A fingerprint of everything an example result depends on. A stale example stops the build.
import { createHash } from "node:crypto";
import { readFileSync, readdirSync } from "node:fs";
import path from "node:path";
const text = (f) => readFileSync(f, "utf8").replaceAll("\r\n", "\n");
// These only serve the page around a result: opening files, the easy mode and the Word report.
const ASIDE = ["easy.py", "report.py", "session.py"];
export function exampleKey(root, id) {
  const eng = path.join(root, "packages/engine-py/rda"), dir = path.join(root, "packages/registry/analyses", id);
  const e = JSON.parse(text(path.join(dir, "entry.json")));
  const h = createHash("sha256");
  for (const f of readdirSync(eng).filter((f) => f.endsWith(".py") && !ASIDE.includes(f)).sort()) h.update(f + "\n" + text(path.join(eng, f)));
  h.update(text(path.join(dir, "run.py")) + JSON.stringify([e.demo, e.inputs, e.packages]));
  if (e.demo.dataset) h.update(text(path.join(root, `validation/datasets/${e.demo.dataset}.csv`)));
  return h.digest("hex").slice(0, 16);
}
