// Runs Python in the same Pyodide build the browser uses.
// node scripts/pyodide-node.mjs file.py [shard, e.g. 1/2]
import { readFileSync, mkdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const { loadPyodide } = await import(pathToFileURL(path.join(root, "apps/web/node_modules/pyodide/pyodide.mjs")).href);
const cache = path.join(root, ".pyodide-cache");
mkdirSync(cache, { recursive: true });
const py = await loadPyodide({ packageCacheDir: cache });
await py.loadPackage(["numpy", "scipy", "pandas", "statsmodels", "matplotlib", "scikit-learn", "networkx", "micropip"], { messageCallback() {} });
await py.runPythonAsync('import micropip; await micropip.install("openpyxl==3.1.5")');
py.mountNodeFS("/repo", root);
py.runPython('import sys; sys.path.insert(0, "/repo/packages/engine-py"); sys.dont_write_bytecode = True');
py.globals.set("SHARD", process.argv[3] ?? "1/1");
try { await py.runPythonAsync(readFileSync(process.argv[2], "utf8")); }
catch (e) { console.error(e.type === "SystemExit" ? "stopped with failures" : e.message); process.exit(1); }
