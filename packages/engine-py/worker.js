// Runs every browser analysis. The user's file is only ever handed to this worker.
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";
let ready;
const say = (text) => postMessage({ progress: text });
async function start() {
  say("Downloading Python (first visit only, about 40 MB)");
  const py = await loadPyodide({ indexURL: "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/" });
  say("Loading the statistics packages");
  await py.loadPackage(["numpy", "scipy", "pandas", "statsmodels", "matplotlib", "xlrd", "micropip"], { messageCallback() {} });
  await py.runPythonAsync('import micropip; await micropip.install("openpyxl==3.1.5")');
  const files = await (await fetch("/engine/engine.json")).json();
  for (const [p, text] of Object.entries(files)) {
    py.FS.mkdirTree("/engine/" + p.slice(0, p.lastIndexOf("/")));
    py.FS.writeFile("/engine/" + p, text);
  }
  say("Starting the statistics engine");
  py.runPython('import sys; sys.path.insert(0, "/engine"); from rda import session, runner; import scipy.stats, statsmodels.formula.api');
  return { py, s: py.globals.get("session"), r: py.globals.get("runner") };
}
const bytes = (p) => { const b = p.toJs(); p.destroy(); return b; };
const commands = {
  init: () => true,
  sheets: ({ s }, m) => JSON.parse(s.sheets(m.bytes, m.name)),
  load: ({ s }, m) => JSON.parse(s.load(m.bytes, m.name, m.sheet ?? 0)),
  loadMany: ({ s }, m) => JSON.parse(s.load_many(m.files, m.names)),
  qc: ({ s }, m) => JSON.parse(s.qc(JSON.stringify(m.actions))),
  run: async ({ py, s, r }, m) => {
    // Large packages that only some analyses use are fetched the first time one of them runs.
    const more = m.packages.filter((p) => !(p in py.loadedPackages));
    if (more.length) { say("Downloading one more package for this analysis (about 5 MB, once)"); await py.loadPackage(more, { messageCallback() {} }); }
    const out = JSON.parse(s.run(m.analysis, JSON.stringify(m.params), JSON.stringify(m.packages), m.style));
    if (out.ok) out.figures = out.figures.map((f, i) => ({ ...f, png: bytes(r.figure_bytes(i, "png", 160)) }));
    return out;
  },
  figure: ({ r }, m) => bytes(r.figure_bytes(m.index, m.format, m.dpi)),
  edit: ({ s, r }, m) => {
    const out = JSON.parse(s.edit_figure(m.index, JSON.stringify(m.state)));
    if (out.ok) out.png = bytes(r.figure_bytes(m.index, "png", 160));
    return out;
  },
  excel: ({ s }, m) => bytes(s.excel(JSON.stringify(m.tables), !!m.renamed, !!m.details)),
  word: ({ s }, m) => bytes(s.word(JSON.stringify(m.report))),
  look: ({ s }, m) => JSON.parse(s.look(JSON.stringify(m.columns), JSON.stringify(m.numeric))),
  facts: ({ s }, m) => JSON.parse(s.facts(m.kind, JSON.stringify(m.columns))),
  code: ({ s }) => bytes(s.code()),
};
onmessage = async ({ data: m }) => {
  try {
    ready ??= start();
    postMessage({ id: m.id, result: await commands[m.cmd](await ready, m) });
  } catch (e) {
    ready = m.cmd === "init" ? undefined : ready;
    postMessage({ id: m.id, error: String(e.message ?? e).split("\n").filter(Boolean).pop() });
  }
};
