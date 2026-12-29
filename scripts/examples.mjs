// Rebuilds the ready-made example results. Run after changing an analysis or the engine: node scripts/examples.mjs
import { spawn } from "node:child_process";
import { mkdirSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { exampleKey } from "./example-key.mjs";
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), ".."), out = path.join(root, "packages/registry/examples");
rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });
const parts = 4;
const codes = await Promise.all(Array.from({ length: parts }, (_, i) => new Promise((done) =>
  spawn(process.execPath, [path.join(root, "scripts/pyodide-node.mjs"), path.join(root, "scripts/examples.py"), `${i + 1}/${parts}`], { stdio: "inherit" }).on("close", done))));
if (codes.some((c) => c !== 0)) process.exit(1);
const ids = readdirSync(path.join(root, "packages/registry/analyses")).sort();
writeFileSync(path.join(out, "keys.json"), JSON.stringify(Object.fromEntries(ids.map((id) => [id, exampleKey(root, id)])), null, 1) + "\n");
console.log(`${ids.length} example results`);
