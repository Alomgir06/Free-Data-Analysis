// Recomputes reference values with real R. Usage: npm run reference
import { WebR } from "webr";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
const here = new URL("./", import.meta.url);
const r = new WebR();
await r.init();
// Give a name (e.g. "md_graphs") to redo only that file.
const sets = { groups_a_b: ["outliers", "pwr", "dunn.test", "mvtnorm"], md_graphs: [], correlation_regression: [], regression_more: ["MASS", "nnet"], laboratory: ["MASS", "drc"], clinical: ["survival", "irr", "vcd", "pROC", "MASS", "psych"], survey: ["psychTools"], multivariate: ["MASS", "cluster", "class", "glmnet", "dbscan", "randomForest", "irr", "pROC"], time_series: ["vars", "urca", "tseries", "forecast", "ARDL"], economics: ["sandwich", "lmtest", "tseries"], text: ["igraph", "ca", "tm", "stopwords"] };
mkdirSync(new URL("datasets/", here), { recursive: true });
for (const [name, pkgs] of Object.entries(sets).filter(([n]) => !process.argv[2] || n === process.argv[2])) {
  if (pkgs.length) await r.installPackages(pkgs, { quiet: true });
  try {
    await r.evalRVoid('unlink("/tmp/data", recursive = TRUE)');
    await r.evalRVoid(readFileSync(new URL(`reference/${name}.R`, here), "utf8"));
  } catch (e) { console.error("R error:", e.message); process.exit(1); }
  const versions = await r.evalRString(`paste(c(R.version.string${pkgs.map((p) => `, paste("${p}", packageVersion("${p}"))`).join("")}), collapse = "; ")`);
  for (const f of (await r.evalRString('paste(list.files("/tmp/data"), collapse = "|")')).split("|"))
    writeFileSync(new URL("datasets/" + f, here), Buffer.from(await r.FS.readFile("/tmp/data/" + f)));
  const lines = await r.evalRString('paste(out, collapse = "\\n")');
  writeFileSync(new URL(`reference/${name}.tsv`, here), `# ${versions}\n${lines}\n`);
  console.log(name, "-", versions, "-", lines.split("\n").length, "values");
}
process.exit(0);
