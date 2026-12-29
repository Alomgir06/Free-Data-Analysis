// Rebuilds the ready-made example results. Run after changing an analysis or the engine: node scripts/examples.mjs
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { exampleKey } from "./example-key.mjs";
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), ".."), out = path.join(root, "packages/registry/examples");
mkdirSync(out, { recursive: true });
// Only results that are out of date are made again. The key covers the analysis, its data and the engine.
const ids = readdirSync(path.join(root, "packages/registry/analyses")).sort(), keyFile = path.join(out, "keys.json");
const old = existsSync(keyFile) ? JSON.parse(readFileSync(keyFile, "utf8")) : {};
const stale = ids.filter((id) => old[id] !== exampleKey(root, id));
for (const f of readdirSync(out)) if (f !== "keys.json" && (!ids.some((id) => f.startsWith(id)) || stale.some((id) => f.startsWith(id)))) rmSync(path.join(out, f));
const parts = Math.min(4, stale.length);
const codes = await Promise.all(Array.from({ length: parts }, (_, i) => new Promise((done) =>
  spawn(process.execPath, [path.join(root, "scripts/pyodide-node.mjs"), path.join(root, "scripts/examples.py"), `${i + 1}/${parts}/${stale.join(",")}`], { stdio: "inherit" }).on("close", done))));
if (codes.some((c) => c !== 0)) process.exit(1);
writeFileSync(keyFile, JSON.stringify(Object.fromEntries(ids.map((id) => [id, exampleKey(root, id)])), null, 1) + "\n");
console.log(`${ids.length} example results, ${stale.length} made again`);
