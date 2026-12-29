import { byId, PLANNED } from "./registry";
import type { Column, Entry, Params } from "./types";

export type Pick = { id: string; why: string; params: Params };
export type Advice = { text: string; picks: Pick[] };

const has = (q: string, words: string[]) => words.some((w) => (/^[a-z]/i.test(w) ? new RegExp(`(^|[^a-z])${w}`, "i") : new RegExp(w)).test(q));
/** Row numbers and names: every value is different, so they are neither measurements nor groups. */
const isId = (c: Column) => c.levels === c.n && c.n > 2 && (c.kind === "category" || (c.integer && /(^|[^a-z])(id|no|nr|number|serial|sl|index|subject|sample|patient)([^a-z]|$)/i.test(c.name)));
const LATER: [string[], string][] = [
  [["ic50", "ec50", "dose.?response"], "dose-response"], [["surviv", "kaplan"], "kaplan"], [["pca", "principal comp"], "pca (score"], [["cronbach", "reliab"], "cronbach"],
  [["qpcr", "ct value", "ΔΔct"], "qpcr relative"], [["roc", "auc"], "roc curve"], [["cluster"], "clustering"], [["elisa", "standard curve"], "elisa"], [["deseq", "rna-?seq", "differential expression"], "deseq2"], [["rmsf"], "rmsf"], [["hydrogen bond"], "hydrogen"],
];

/** Suggestions from fixed rules, made in the browser. Used when AI is off, and nothing is sent anywhere. */
export function suggest(question: string, columns: Column[]): Advice {
  const q = question.toLowerCase();
  const named = (c: Column) => (c.name.length > 1 && q.includes(c.name.toLowerCase()) ? 0 : 1);
  const usable = columns.filter((c) => !isId(c) && c.levels > 1).sort((a, b) => named(a) - named(b));
  const groups = usable.filter((c) => (c.kind === "category" && c.levels <= 20) || (c.integer && c.levels <= 6));
  const nums = usable.filter((c) => c.kind === "numeric" && !(c.integer && c.levels <= 6));
  const values = nums.length ? nums : usable.filter((c) => c.kind === "numeric");
  const y = values[0], g = groups.find((c) => c !== y), two = groups.filter((c) => c !== y).slice(0, 2);
  const picks: Pick[] = [];
  const add = (id: string, why: string, params: Params = {}) => { if (byId(id) && !picks.some((p) => p.id === id)) picks.push({ id, why, params }); };
  const yg: Params = y && g ? { value: y.name, group: g.name } : {};
  const checks = () => { add("a03_normality", "Checks whether the values look normally distributed, which helps you choose between the tests above.", y ? { value: y.name, ...(g ? { group: g.name } : {}) } : {}); };
  const paired = has(q, ["paired", "before", "after", "pre-?test", "post-?test", "same (subject|patient|person|sample|plant)", "repeated", "আগে", "পরে", "একই"]);
  const compare = has(q, ["compar", "differ", "effect", "versus", "vs", "group", "treatment", "control", "between", "mean", "তুলনা", "পার্থক্য", "প্রভাব", "গ্রুপ", "tulona", "parthokko"]);

  if (has(q, ["rmsd"])) add("md163_rmsd_graph", "Draws RMSD values that your MD program has already calculated.");
  if (has(q, ["gyration", "rg([^a-z]|$)"])) add("md164_rg_graph", "Draws radius of gyration values from your MD program.");
  if (has(q, ["sasa", "solvent.accessible"])) add("md165_sasa_graph", "Draws SASA values from your MD program.");
  if (has(q, ["sample size", "power", "how many (sample|subject|patient|people|repl)", "নমুনার আকার", "কতজন", "কয়টা নমুনা"])) add("a08_power", "Finds how many observations a study needs. It does not use a data file.");
  if (has(q, ["missing", "empty cell", "blank", "ফাঁকা"])) add("a06_missing", "Shows where cells are empty and how many.");
  if (has(q, ["outlier", "extreme", "unusual value"])) add("a05_outliers", "Marks values that need checking against the original record.", y ? { value: y.name } : {});
  if (has(q, ["normal"])) checks();
  if (has(q, ["equal varian", "homogen", "levene"])) add("a04_equal_variance", "Checks whether the groups have a similar spread.", yg);
  if (has(q, ["transform", "log ", "skew", "normali[sz]ation", "z-?score"])) add("a07_transform", "Rescales a column, for example with a logarithm.", y ? { value: y.name } : {});
  const xy: Params = values.length > 1 ? { x: values[0].name, y: values[1].name } : {};
  const isTwo = (c: Column) => c.levels === 2;
  if (has(q, ["logistic", "odds"]) || (has(q, ["regress", "predict", "রিগ্রেশন"]) && usable.some((c) => isTwo(c) && named(c) === 0))) {
    const o = usable.filter(isTwo)[0];
    add("c32_logistic", "Relates a yes/no outcome to one or more predictors.", o ? { y: o.name } : {});
  } else if (has(q, ["regress", "predict", "রিগ্রেশন"])) {
    add("c29_simple_regression", "One numeric outcome and one numeric predictor. Choose which is which.");
    add("c30_multiple_regression", "One numeric outcome and several predictors together.");
    add("c31_hierarchical_regression", "Tests whether extra predictors explain more.");
  }
  if (has(q, ["correlat", "relationship", "association", "সম্পর্ক"]) && !(nums.length === 0 && two.length === 2)) {
    add("c25_pearson", "Measures how closely two numeric columns follow a straight line.", xy);
    add("c26_spearman_kendall", "The same question for ranked or skewed data.", xy);
    if (has(q, ["partial", "controlling", "adjust"])) add("c27_partial", "Correlation after removing what other variables explain.", xy);
    if (values.length > 2) add("c28_corr_matrix", "Shows all the numeric columns at once.", { values: values.slice(0, 12).map((c) => c.name) });
  }
  if (has(q, ["percent", "frequen", "count", "how many", "শতকরা", "কতগুলো"]) && picks.length === 0) add("a02_frequency", "Counts each category, with percentages.", groups[0] ? { row: groups[0].name, ...(groups[1] ? { column: groups[1].name } : {}) } : {});
  if (has(q, ["yes.?no", "categor", "proportion", "chi"]) && two.length === 2) {
    const p = { row: two[0].name, column: two[1].name };
    add("b23_chi_square", `Tests whether ${two[0].name} and ${two[1].name} are related.`, p);
    if (two.every((c) => c.levels === 2)) add("b24_fisher_mcnemar", "The same question when some counts are small.", p);
  }
  if (paired && picks.length === 0) {
    if (values.length > 2 || has(q, ["three", "repeated", "several time", "তিন"])) {
      add("b16_rm_anova", "The same subjects measured three or more times, one column per measurement."); add("b21_friedman", "The same design when repeated-measures ANOVA is not suitable.");
    } else {
      const p: Params = values.length === 2 ? { first: values[0].name, second: values[1].name } : {};
      add("b11_paired_t", "The same subjects measured twice, with the two measurements in separate columns.", p); add("b13_wilcoxon", "The same design when a paired t-test is not suitable.", p);
    }
  }
  const later = LATER.filter(([w]) => has(q, w)).map(([, n]) => PLANNED.find((p) => p.name.toLowerCase().includes(n))).filter((p) => !!p);
  const structure = picks.length === 0 && (later.length ? has(q, ["compare", "group", "তুলনা"]) : compare || !q.trim() || columns.length > 0);
  if (structure) {
    if (compare && two.length === 2 && y && has(q, ["two factor", "interaction", "both", "two-?way", "দুই ফ্যাক্টর"])) add("b15_two_way_anova", `Studies ${two[0].name} and ${two[1].name} together, including their interaction.`, { value: y.name, factor1: two[0].name, factor2: two[1].name });
    if (y && g && g.levels === 2) {
      add("b10_unpaired_t", `Compares the mean of ${y.name} between the two groups in ${g.name}.`, yg); add("b12_mann_whitney", "The same comparison when a t-test is not suitable.", yg); checks();
    } else if (y && g) {
      add("b14_one_way_anova", `Compares the mean of ${y.name} across the groups in ${g.name}.`, yg); add("b20_kruskal", "The same comparison when ANOVA is not suitable.", yg); checks();
    } else if (!y && two.length === 2) {
      const p = { row: two[0].name, column: two[1].name };
      add("b23_chi_square", `Tests whether ${two[0].name} and ${two[1].name} are related.`, p);
      if (two.every((c) => c.levels === 2)) add("b24_fisher_mcnemar", "The same question when some counts are small.", p);
    } else if (compare && columns.length === 0) { add("b10_unpaired_t", "Compares the means of two separate groups."); add("b14_one_way_anova", "Compares the means of three or more groups."); add("b11_paired_t", "The same subjects measured twice."); }
    if (y) add("a01_descriptives", "Mean, SD and other summaries, a sensible first look.", { values: values.slice(0, 6).map((c) => c.name), ...(g ? { group: g.name } : {}) });
  }
  const parts: string[] = [];
  if (later.length) parts.push(`${later.map((p) => p.name).join(" and ")} ${later.length > 1 ? "fit" : "fits"} what you describe but ${later.length > 1 ? "are" : "is"} not available on this site yet.`);
  if (picks.length) parts.push(columns.length ? "These fit your question and the columns in your file. Check that the chosen columns are the ones you mean." : "These fit your question. Open a data file for suggestions that match your columns.");
  else if (!later.length) parts.push("I could not match that to an analysis. Try naming what you measured and what you want to compare, for example “compare plant height between three fertilisers”.");
  return { text: parts.join(" "), picks: picks.slice(0, 4) };
}

/** Keeps only settings that exist for this analysis and columns that exist in this file. */
export function safeParams(e: Entry, params: Params, columns: Column[]): Params {
  const out: Params = {};
  for (const i of e.inputs) {
    const v = params[i.key];
    const fits = (n: unknown) => columns.some((c) => c.name === n && (i.kind !== "numeric" || c.kind === "numeric"));
    const one = Array.isArray(v) ? v[0] : v;
    if (i.type === "column" && one !== undefined && fits(one)) out[i.key] = one;
    if (i.type === "columns" && Array.isArray(v)) out[i.key] = v.filter(fits);
  }
  return out;
}
