import type { Column, Params, Sentence } from "./types";

export type Lang = "en" | "bn";
export type Goal = "compare" | "repeat" | "relate" | "predict" | "describe" | "words";
export type Picked = { a: string; b: string; many: string[] };
export type Facts = { shapes?: { name: string; n: number; p: number | null }[]; shape?: number[]; minExpected?: number | null; bangla?: boolean };
export type Plan = { id: string; params: Params; reason: string };
/** `swap` is a rank-based test to offer before anything is calculated. */
export type Choice = Plan & { swap?: Plan; odd: string[] };

const isId = (c: Column) => c.levels === c.n && c.n > 2 && (c.kind === "category" || (c.integer && /(^|[^a-z])(id|no|nr|number|serial|sl|index|subject|sample|patient|row|plot)([^a-z]|$)/i.test(c.name)));
/** Numbers, or a column that is numbers apart from a little stray text. */
export const isNumber = (c?: Column) => !!c && (c.kind === "numeric" || c.suspectText > 0);
export const isGroup = (c?: Column) => !!c && c.suspectText === 0 && c.levels >= 2 && c.levels <= 20 && (c.kind === "category" || c.integer) && c.levels < c.n;
const isText = (c: Column) => c.kind === "category" && c.suspectText === 0 && c.n > 2 && c.levels > 0.5 * c.n;
const code = (c: Column) => c.kind === "numeric" && c.integer && c.levels <= 6;

/** Which columns each field of a question may take. */
export const fits: Record<Goal, { a?: (c: Column) => boolean; b?: (c: Column) => boolean; many?: (c: Column) => boolean }> = {
  compare: { a: isNumber, b: isGroup },
  repeat: { many: isNumber },
  relate: { a: (c) => isNumber(c) || isGroup(c), b: (c) => isNumber(c) || isGroup(c) },
  predict: { a: (c) => (isNumber(c) || c.levels === 2) && c.levels > 1, many: (c) => isNumber(c) || isGroup(c) },
  describe: { a: (c) => isNumber(c) || isGroup(c), b: isGroup },
  words: { a: (c) => c.kind === "category" && c.suspectText === 0 },
};
/** The questions these columns can answer, with a first guess at the columns, which the user sees and can change. */
export function goals(columns: Column[]): { goal: Goal; picked: Picked }[] {
  const real = columns.filter((c) => !isId(c) && c.levels > 1);
  const nums = real.filter((c) => isNumber(c) && !code(c)), values = nums.length ? nums : real.filter(isNumber);
  const groups = [...real.filter((c) => isGroup(c) && c.kind === "category"), ...real.filter((c) => isGroup(c) && c.kind === "numeric")];
  const y = values[0]?.name ?? "", g = groups.find((c) => c.name !== y)?.name ?? "";
  const out: { goal: Goal; picked: Picked }[] = [];
  const add = (goal: Goal, p: Partial<Picked>) => out.push({ goal, picked: { a: "", b: "", many: [], ...p } });
  if (y && g) add("compare", { a: y, b: g });
  if (values.length > 1) add("repeat", { many: values.length === 2 ? values.map((c) => c.name) : [] });
  if (real.filter(fits.relate.a!).length > 1) add("relate", values.length > 1 ? { a: values[0].name, b: values[1].name } : { a: y || groups[0].name, b: groups.find((c) => c.name !== (y || groups[0].name))?.name ?? "" });
  if (real.some(fits.predict.a!) && real.filter(fits.predict.many!).length > 1) add("predict", {});
  if (y || g) add("describe", { a: y || g });
  const text = columns.filter(isText).find((c) => !/(^|[^a-z])(id|name|file)([^a-z]|$)/i.test(c.name));
  if (text) add("words", { a: text.name });
  return out;
}
/** Columns in use, those that must be numbers, and what to look at before choosing the test. */
export function needs(goal: Goal, p: Picked, columns: Column[]): { cols: string[]; numeric: string[]; kind: string; missing?: "one" | "two" | "same" } {
  const of = (n: string) => columns.find((c) => c.name === n);
  const both = [p.a, p.b].filter(Boolean);
  const r = (cols: string[], numeric: string[], kind: string) => ({ cols, numeric, kind, ...(new Set(cols).size < cols.length ? { missing: "same" as const } : {}) });
  if (goal === "repeat") return p.many.length < 2 ? { cols: [], numeric: [], kind: "", missing: "two" } : r(p.many, p.many, "paired");
  if (goal === "describe" || goal === "words") return !p.a ? { cols: [], numeric: [], kind: "", missing: "one" } : r(goal === "words" ? [p.a] : both, goal === "describe" && isNumber(of(p.a)) ? [p.a] : [], goal === "words" ? "text" : "none");
  if (goal === "predict") return !p.a || !p.many.length ? { cols: [], numeric: [], kind: "", missing: "one" } : r([p.a, ...p.many], [p.a, ...p.many].filter((n) => isNumber(of(n))), "none");
  if (both.length < 2) return { cols: [], numeric: [], kind: "", missing: "one" };
  if (goal === "compare") return r(both, [p.a], "groups");
  const A = of(p.a), B = of(p.b), na = isNumber(A) && !(isGroup(A) && code(A!)), nb = isNumber(B) && !(isGroup(B) && code(B!));
  if (na && nb) return r(both, both, "numbers");
  // One measurement and one set of groups: relating them is comparing the groups.
  if (na && isGroup(B)) return r([p.a, p.b], [p.a], "groups");
  if (nb && isGroup(A)) return r([p.b, p.a], [p.b], "groups");
  return isGroup(A) && isGroup(B) ? r(both, [], "counts") : r(both, both, "numbers");
}
/** The test follows from the question, the columns and the shape of the values. No p-value of the comparison exists yet. */
export function decide(goal: Goal, p: Picked, need: ReturnType<typeof needs>, columns: Column[], f: Facts): Choice {
  const [a, b] = need.cols;
  const shapes = f.shapes ?? [];
  const odd = shapes.filter((s) => s.n < 30 && s.p !== null && s.p < 0.05).map((s) => s.name);
  const ask = (main: Plan, swap: Plan): Choice => ({ ...main, odd, ...(odd.length ? { swap } : {}) });
  const col = (n: string) => columns.find((c) => c.name === n);
  switch (need.kind) {
    case "groups": {
      const params = { value: a, group: b };
      return shapes.length === 2 ? ask({ id: "b10_unpaired_t", params, reason: "two" }, { id: "b12_mann_whitney", params, reason: "twoRank" })
        : ask({ id: "b14_one_way_anova", params: { ...params, variant: "welch" }, reason: "many" }, { id: "b20_kruskal", params, reason: "manyRank" });
    }
    case "paired": {
      if (need.cols.length > 2) return ask({ id: "b16_rm_anova", params: { measures: need.cols }, reason: "times" }, { id: "b21_friedman", params: { measures: need.cols }, reason: "timesRank" });
      const params = { first: a, second: b };
      return ask({ id: "b11_paired_t", params, reason: "pair" }, { id: "b13_wilcoxon", params, reason: "pairRank" });
    }
    case "numbers": return ask({ id: "c25_pearson", params: { x: a, y: b }, reason: "line" }, { id: "c26_spearman_kendall", params: { x: a, y: b }, reason: "rank" });
    case "counts": {
      const params = { row: a, column: b };
      const small = f.shape?.[0] === 2 && f.shape[1] === 2 && (f.minExpected ?? 9) < 5;
      return { odd: [], ...(small ? { id: "b24_fisher_mcnemar", params, reason: "small" } : { id: "b23_chi_square", params, reason: "counts" }) };
    }
    case "text": return { odd: [], id: "j119_word_frequency", params: { text: a, stop: f.bangla ? "bn" : "en" }, reason: "words" };
  }
  if (goal === "describe") return { odd: [], ...(isNumber(col(p.a)) ? { id: "a01_descriptives", params: { values: [p.a], ...(p.b ? { group: p.b } : {}) }, reason: "describe" } : { id: "a02_frequency", params: { row: p.a, ...(p.b ? { column: p.b } : {}) }, reason: "count" }) };
  if (col(p.a)!.levels === 2) return { odd: [], id: "c32_logistic", params: { y: p.a, predictors: p.many }, reason: "yesno" };
  if (p.many.length === 1 && isNumber(col(p.many[0]))) return { odd: [], id: "c29_simple_regression", params: { y: p.a, x: p.many[0] }, reason: "one" };
  return { odd: [], id: "c30_multiple_regression", params: { y: p.a, predictors: p.many }, reason: "several" };
}

type Texts = {
  goal: Record<Goal, [string, string]>; field: Record<string, string>; other: [string, string]; reason: Record<string, string>; test: Record<string, string>;
  ask: string; choose: string; none: string; go: string; again: string; skip: string; sample: string; dot: string; steps: string; row: string; empty: string; shown: (n: number, all: number) => string;
  missing: Record<"one" | "two" | "same", string>;
  read: (r: number, c: number) => string; columns: string; number: string; category: (n: number) => string; clean: string; cleaned: string;
  stray: (c: string, v: string) => string; strayYes: string; stop: string; stopped: string;
  gaps: (n: number, all: number) => string; gapsYes: string; noGaps: string; left: (n: number, all: number) => string; allEmpty: string;
  copies: (n: number) => string; copiesKeep: string; copiesDrop: string; kept: string; dropped: (n: number) => string;
  shape: string; shapeOk: string; shapeBig: string; shapeFew: string; odd: (g: string) => string; useRank: (t: string) => string; keep: (t: string) => string;
  pick: string; calc: string; done: string; which: string; whichWhy: string;
};
export const TEXT: Record<Lang, Texts> = {
  en: {
    goal: {
      compare: ["Compare separate groups", "Does yield differ between fertilisers?"], repeat: ["Compare repeated measurements", "The same subjects before and after"],
      relate: ["See if two things are related", "Does weight go with height?"], predict: ["Predict one thing from others", "Which factors explain the yield?"],
      describe: ["Describe my data", "Averages, spread and counts"], words: ["See which words are used most", "Comments and open answers"],
    },
    other: ["Something else", "Ask, or choose from every analysis"],
    field: { "compare.a": "Compare", "compare.b": "between the groups in", "repeat.many": "Columns with the measurements, one column per time", "relate.a": "Is", "relate.b": "related to", "predict.a": "Predict", "predict.many": "from", "describe.a": "Describe", "describe.b": "separately for each", "words.a": "Column with the text" },
    reason: {
      two: "You are comparing the average of two separate groups. This version of the t-test does not need the groups to be equally spread out.", twoRank: "You are comparing two separate groups, and this test uses the order of the values, so they need not be normally distributed.",
      many: "You are comparing the averages of three or more separate groups. This version does not need them to be equally spread out.", manyRank: "You are comparing three or more separate groups, and this test uses the order of the values, so they need not be normally distributed.",
      pair: "The same subjects were measured twice, so each one is compared with itself.", pairRank: "The same subjects were measured twice, and this test ranks the differences, so they need not be normally distributed.",
      times: "The same subjects were measured three or more times.", timesRank: "The same subjects were measured three or more times, and this test uses the order of the values.",
      line: "Both columns are numbers, so this measures how closely they follow a straight line together.", rank: "Both columns are numbers, and this uses their order, so they need not be normally distributed.",
      counts: "Both columns are categories, so this compares the counts with those expected if they were unrelated.", small: "Both columns have two categories and some expected counts are below 5, where a chi-square test is unreliable.",
      describe: "This column holds numbers, so it is summarised by its average and spread.", count: "This column holds categories, so they are counted.",
      yesno: "The outcome has two possible values.", one: "The outcome is a number and there is one numeric predictor.", several: "The outcome is a number, and the predictors are studied together.", words: "This column holds text, so its words are counted. Very common words are left out.",
    },
    test: { b10_unpaired_t: "Welch's t-test", b12_mann_whitney: "Mann-Whitney U test", b14_one_way_anova: "Welch's ANOVA", b20_kruskal: "Kruskal-Wallis test", b11_paired_t: "Paired t-test", b13_wilcoxon: "Wilcoxon signed-rank test", b16_rm_anova: "Repeated-measures ANOVA", b21_friedman: "Friedman test", c25_pearson: "Pearson correlation", c26_spearman_kendall: "Spearman correlation", b23_chi_square: "Chi-square test", b24_fisher_mcnemar: "Fisher's exact test", a01_descriptives: "Descriptive statistics", a02_frequency: "Frequency table", c32_logistic: "Logistic regression", c29_simple_regression: "Simple linear regression", c30_multiple_regression: "Multiple linear regression", j119_word_frequency: "Word frequency", b22_posthoc: "Games-Howell comparisons" },
    ask: "What do you want to know?", choose: "Choose a column", none: "nothing", go: "Analyse", again: "Analyse again", skip: "Skip the animation", sample: "Try with sample data", dot: ". ", steps: "What is happening to your data", row: "Row", empty: "empty", shown: (n, all) => `${n} of ${all} rows shown, including any with a problem.`,
    missing: { one: "Choose a column in every box first.", two: "Choose at least two columns first.", same: "Choose a different column in each box." },
    read: (r, c) => `Read ${r} rows and ${c} columns`, columns: "Recognise the chosen columns", number: "numbers", category: (n) => `${n} categories`, clean: "Look for empty cells and stray text", cleaned: "Your original file is not changed.",
    stray: (c, v) => `${c} should hold numbers but also contains text: ${v}. Treat that text as empty?`, strayYes: "Yes, treat it as empty", stop: "Stop, I will fix my file", stopped: "Stopped. Nothing was changed.",
    gaps: (n, all) => `${n} of ${all} rows have an empty cell in the chosen columns. Leave ${n === 1 ? "this row" : "these rows"} out of this analysis?`, gapsYes: "Yes, leave out", noGaps: "None found", left: (n, all) => `${n} of ${all} rows left out, as you agreed`, allEmpty: "Every row has an empty cell in the chosen columns, so there is nothing left to analyse.",
    copies: (n) => `${n} ${n === 1 ? "row is an exact copy" : "rows are exact copies"} of an earlier row. This can be real data or a copying mistake. Which is it?`, copiesKeep: "Real data, keep", copiesDrop: "A mistake, remove", kept: "Repeated rows kept, as you chose", dropped: (n) => `${n} repeated rows removed, as you chose`,
    shape: "Check the shape of the values", shapeOk: "No clear departure from a normal distribution", shapeBig: "30 or more values in the groups that are not normal, so averages can still be compared", shapeFew: "Too few values to check", odd: (g) => `The values do not look normally distributed (${g}). A test based on ranks does not need that. Which one should be used?`, useRank: (t) => `${t} (suggested)`, keep: (t) => `Keep ${t}`,
    pick: "Choose the test", calc: "Calculate", done: "Finished", which: "Which groups differ?", whichWhy: "The first test showed a difference somewhere among the groups. This compares them two by two, corrected for the number of comparisons.",
  },
  bn: {
    goal: {
      compare: ["আলাদা দলের তুলনা", "সারভেদে ফলন কি আলাদা?"], repeat: ["একই জনের বারবার মাপের তুলনা", "একই ব্যক্তি বা নমুনা, আগে ও পরে"],
      relate: ["দুটি বিষয়ের সম্পর্ক দেখা", "উচ্চতার সাথে ওজনের সম্পর্ক আছে?"], predict: ["একটি বিষয় অন্যগুলো থেকে অনুমান", "কোন কোন কারণ ফলন ব্যাখ্যা করে?"],
      describe: ["ডেটার সারাংশ", "গড়, বিস্তার ও গণনা"], words: ["কোন শব্দ বেশি ব্যবহৃত", "মন্তব্য ও খোলা উত্তর"],
    },
    other: ["অন্য কিছু", "প্রশ্ন করুন, বা সব বিশ্লেষণ থেকে বাছুন"],
    field: { "compare.a": "যা তুলনা করবেন", "compare.b": "যে কলামে দল আছে", "repeat.many": "মাপের কলামগুলো, প্রতিবারের জন্য একটি কলাম", "relate.a": "প্রথম বিষয়", "relate.b": "দ্বিতীয় বিষয়", "predict.a": "যা অনুমান করবেন", "predict.many": "যেগুলো থেকে", "describe.a": "যার সারাংশ চান", "describe.b": "আলাদা করে দেখাবে", "words.a": "লেখার কলাম" },
    reason: {
      two: "দুটি আলাদা দলের গড় তুলনা করছেন। এই ধরনের t-test-এ দুই দলের বিস্তার সমান হওয়া লাগে না।", twoRank: "দুটি আলাদা দল তুলনা করছেন। এই পরীক্ষা মানের ক্রম ব্যবহার করে, তাই মানগুলো normal হওয়া লাগে না।",
      many: "তিন বা তার বেশি আলাদা দলের গড় তুলনা করছেন। এই পরীক্ষায় দলগুলোর বিস্তার সমান হওয়া লাগে না।", manyRank: "তিন বা তার বেশি আলাদা দল তুলনা করছেন। এই পরীক্ষা মানের ক্রম ব্যবহার করে, তাই মানগুলো normal হওয়া লাগে না।",
      pair: "একই জনকে দুবার মাপা হয়েছে, তাই প্রত্যেককে তার নিজের সাথে তুলনা করা হয়।", pairRank: "একই জনকে দুবার মাপা হয়েছে। এই পরীক্ষা পার্থক্যের ক্রম ব্যবহার করে, তাই সেগুলো normal হওয়া লাগে না।",
      times: "একই জনকে তিন বা তার বেশি বার মাপা হয়েছে।", timesRank: "একই জনকে তিন বা তার বেশি বার মাপা হয়েছে, আর এই পরীক্ষা মানের ক্রম ব্যবহার করে।",
      line: "দুটি কলামই সংখ্যা, তাই দেখা হয় তারা একসাথে কতটা সরলরেখায় চলে।", rank: "দুটি কলামই সংখ্যা। এখানে তাদের ক্রম ব্যবহার হয়, তাই মানগুলো normal হওয়া লাগে না।",
      counts: "দুটি কলামেই শ্রেণি আছে, তাই সম্পর্ক না থাকলে যে গণনা আশা করা যেত তার সাথে মেলানো হয়।", small: "দুটি কলামেই দুটি করে শ্রেণি, আর কিছু প্রত্যাশিত গণনা ৫-এর কম। এ অবস্থায় chi-square test নির্ভরযোগ্য নয়।",
      describe: "এই কলামে সংখ্যা আছে, তাই গড় ও বিস্তার দেখানো হয়।", count: "এই কলামে শ্রেণি আছে, তাই সেগুলো গোনা হয়।",
      yesno: "ফলাফলের কলামে মাত্র দুটি মান সম্ভব।", one: "ফলাফলটি সংখ্যা, আর একটি সংখ্যার কলাম থেকে অনুমান করা হচ্ছে।", several: "ফলাফলটি সংখ্যা, আর কারণগুলো একসাথে দেখা হচ্ছে।", words: "এই কলামে লেখা আছে, তাই শব্দ গোনা হয়। খুব সাধারণ শব্দ বাদ থাকে।",
    },
    test: {},
    ask: "আপনি কী জানতে চান?", choose: "কলাম বাছুন", none: "কিছু না", go: "বিশ্লেষণ করুন", again: "আবার বিশ্লেষণ করুন", skip: "অ্যানিমেশন বাদ দিন", sample: "নমুনা ডেটা দিয়ে দেখুন", dot: "। ", steps: "আপনার ডেটায় যা হচ্ছে", row: "সারি", empty: "ফাঁকা", shown: (n, all) => `${all} সারির মধ্যে ${n}টি দেখানো হচ্ছে, সমস্যা থাকা সারিসহ।`,
    missing: { one: "আগে প্রতিটি ঘরে কলাম বাছুন।", two: "আগে অন্তত দুটি কলাম বাছুন।", same: "প্রতিটি ঘরে আলাদা কলাম বাছুন।" },
    read: (r, c) => `${r}টি সারি ও ${c}টি কলাম পড়া হয়েছে`, columns: "বাছাই করা কলাম চেনা", number: "সংখ্যা", category: (n) => `${n}টি শ্রেণি`, clean: "ফাঁকা ঘর ও ভুল লেখা খোঁজা", cleaned: "আপনার মূল ফাইল বদলায় না।",
    stray: (c, v) => `${c} কলামে সংখ্যা থাকার কথা, কিন্তু লেখাও আছে: ${v}। এগুলোকে ফাঁকা ধরব?`, strayYes: "হ্যাঁ, ফাঁকা ধরুন", stop: "থামুন, ফাইল ঠিক করব", stopped: "থামানো হয়েছে। কিছু বদলানো হয়নি।",
    gaps: (n, all) => `বাছাই করা কলামে ${all}টির মধ্যে ${n}টি সারিতে ফাঁকা ঘর আছে। এই বিশ্লেষণ থেকে সেগুলো বাদ দেব?`, gapsYes: "হ্যাঁ, বাদ দিন", noGaps: "কিছু পাওয়া যায়নি", left: (n, all) => `আপনার সম্মতিতে ${all}টির মধ্যে ${n}টি সারি বাদ`, allEmpty: "বাছাই করা কলামে প্রতিটি সারিতেই ফাঁকা ঘর আছে, তাই বিশ্লেষণের মতো কিছু থাকে না।",
    copies: (n) => `${n}টি সারি আগের কোনো সারির হুবহু নকল। এটা আসল ডেটা হতে পারে, আবার কপি করার ভুলও হতে পারে। কোনটা?`, copiesKeep: "আসল ডেটা, থাকুক", copiesDrop: "ভুল, বাদ দিন", kept: "আপনার পছন্দে একই রকম সারি রাখা হয়েছে", dropped: (n) => `আপনার পছন্দে ${n}টি নকল সারি বাদ`,
    shape: "মানগুলোর ধরন যাচাই", shapeOk: "Normal distribution থেকে স্পষ্ট বিচ্যুতি নেই", shapeBig: "যে দলের মান normal নয় সেখানে ৩০ বা তার বেশি মান আছে, তাই গড় তুলনা করা যায়", shapeFew: "যাচাই করার মতো যথেষ্ট মান নেই", odd: (g) => `মানগুলো normal distribution-এর মতো নয় (${g})। ক্রমভিত্তিক পরীক্ষায় সেটা লাগে না। কোনটি ব্যবহার করব?`, useRank: (t) => `${t} (প্রস্তাবিত)`, keep: (t) => `${t} রাখুন`,
    pick: "পরীক্ষা বাছাই", calc: "হিসাব", done: "শেষ", which: "কোন দলগুলো আলাদা?", whichWhy: "প্রথম পরীক্ষায় দলগুলোর মধ্যে কোথাও পার্থক্য দেখা গেছে। এখানে দুটি করে দল তুলনা হয়, তুলনার সংখ্যা অনুযায়ী সংশোধনসহ।",
  },
};
export const testName = (id: string) => TEXT.en.test[id];

const NOT = " পার্থক্য না পাওয়া মানে এই নয় যে পার্থক্য নেই।", NOREL = " সম্পর্ক না পাওয়া মানে এই নয় যে সম্পর্ক নেই।", CAUSE: Sentence = { if: "significant", text: "সম্পর্ক থাকলেই একটি অন্যটির কারণ, এমন নয়।" };
const pairOf = (yes: string, no: string): Sentence[] => [{ if: "significant", text: yes }, { unless: "significant", text: no }];
/** The English answers of the analyses above, in Bangla. The placeholders are filled from the same output. */
export const ANSWER_BN: Record<string, Sentence[]> = {
  b10_unpaired_t: pairOf("{{group1}} দলের গড় {{mean1}}, আর {{group2}} দলের গড় {{mean2}}। পার্থক্য {{diff}}, যা পরিসংখ্যানগতভাবে তাৎপর্যপূর্ণ ({{p:p}})।", "{{group1}} ({{mean1}}) ও {{group2}} ({{mean2}}) দলের গড়ে স্পষ্ট পার্থক্য দেখা যায়নি ({{p:p}})।" + NOT),
  b12_mann_whitney: pairOf("{{group1}} (মধ্যমা {{median1}}) ও {{group2}} (মধ্যমা {{median2}}) দলের মান সাধারণত আলাদা ({{p:p}})।", "{{group1}} (মধ্যমা {{median1}}) ও {{group2}} (মধ্যমা {{median2}}) দলের মধ্যে স্পষ্ট পার্থক্য দেখা যায়নি ({{p:p}})।" + NOT),
  b14_one_way_anova: pairOf("{{k}}টি দলের অন্তত একটির গড় অন্যদের থেকে আলাদা ({{p:p}})। কোনটি আলাদা, তা এই পরীক্ষা বলে না।", "{{k}}টি দলের গড়ে স্পষ্ট পার্থক্য দেখা যায়নি ({{p:p}})।" + NOT),
  b20_kruskal: pairOf("অন্তত একটি দলের মান সাধারণত অন্যদের থেকে আলাদা ({{p:p}})। সংশোধনের পর {{n_pairs}}টি জোড়া তুলনার {{n_sig}}টি তাৎপর্যপূর্ণ।", "{{k}}টি দলের মধ্যে স্পষ্ট পার্থক্য দেখা যায়নি ({{p:p}}), তাই জোড়া তুলনাগুলো থেকে সিদ্ধান্ত নেবেন না।" + NOT),
  b11_paired_t: pairOf("{{name1}} ও {{name2}}-এর মধ্যে গড় পার্থক্য {{diff}} ({{p:p}})।", "{{name1}} ও {{name2}}-এর মধ্যে স্পষ্ট পরিবর্তন দেখা যায়নি ({{p:p}})।" + NOT),
  b13_wilcoxon: pairOf("জোড়া মানগুলোর মধ্যে পার্থক্য আছে (পার্থক্যের মধ্যমা {{median_diff}}, {{p:p}})।", "জোড়া মানগুলোর মধ্যে স্পষ্ট পার্থক্য দেখা যায়নি (পার্থক্যের মধ্যমা {{median_diff}}, {{p:p}})।" + NOT),
  b16_rm_anova: pairOf("{{k}}বারের মাপে গড় বদলেছে ({{p_gg:p}}, Greenhouse-Geisser সংশোধনসহ)।", "{{k}}বারের মাপে স্পষ্ট পরিবর্তন দেখা যায়নি ({{p_gg:p}}, Greenhouse-Geisser সংশোধনসহ)।" + NOT),
  b21_friedman: pairOf("মাপগুলো সাধারণত একে অন্যের থেকে আলাদা ({{p:p}})। {{n_pairs}}টি জোড়া তুলনার {{n_sig}}টি তাৎপর্যপূর্ণ।", "{{k}}টি মাপের মধ্যে স্পষ্ট পার্থক্য দেখা যায়নি ({{p:p}}), তাই জোড়া তুলনাগুলো থেকে সিদ্ধান্ত নেবেন না।" + NOT),
  b22_posthoc: [{ if: "any", text: "সংশোধনের পর {{n_pairs}}টি তুলনার {{n_sig}}টি তাৎপর্যপূর্ণ।" }, { unless: "any", text: "সংশোধনের পর {{n_pairs}}টি তুলনার কোনোটিই তাৎপর্যপূর্ণ নয়।" }, { text: "সবচেয়ে ছোট সংশোধিত p-value {{smallest}} তুলনায় ({{p_min:p}})।" }],
  c25_pearson: [...pairOf("{{x}} ও {{y}}-এর মধ্যে সরলরৈখিক সম্পর্ক আছে (r = {{r:2}}, {{p:p}})। r ধনাত্মক হলে দুটি একসাথে বাড়ে, ঋণাত্মক হলে একটি বাড়লে অন্যটি কমে।", "{{x}} ও {{y}}-এর মধ্যে স্পষ্ট সরলরৈখিক সম্পর্ক দেখা যায়নি (r = {{r:2}}, {{p:p}})।" + NOREL), CAUSE],
  c26_spearman_kendall: [...pairOf("{{x}} ও {{y}}-এর ক্রমের মধ্যে সম্পর্ক আছে ({{symbol}} = {{r:2}}, {{p:p}})। মান ধনাত্মক হলে দুটি একসাথে বাড়ে, ঋণাত্মক হলে একটি বাড়লে অন্যটি কমে।", "{{x}} ও {{y}}-এর ক্রমের মধ্যে স্পষ্ট সম্পর্ক দেখা যায়নি ({{symbol}} = {{r:2}}, {{p:p}})।" + NOREL), CAUSE],
  b23_chi_square: [...pairOf("{{row}} ও {{column}}-এর মধ্যে সম্পর্ক আছে ({{p:p}})।", "{{row}} ও {{column}}-এর মধ্যে স্পষ্ট সম্পর্ক দেখা যায়নি ({{p:p}})।" + NOREL), { if: "sparse", text: "কিছু প্রত্যাশিত গণনা খুব কম (সর্বনিম্ন {{min_expected:1}}), তাই ফলটি পুরো নির্ভরযোগ্য নয়।" }],
  b24_fisher_mcnemar: [...pairOf("{{row}} ও {{column}}-এর মধ্যে সম্পর্ক আছে ({{p:p}})।", "{{row}} ও {{column}}-এর মধ্যে স্পষ্ট সম্পর্ক দেখা যায়নি ({{p:p}})।" + NOREL), { text: "Odds ratio {{odds_ratio:2}} ({{conf}}% CI {{ci_low:2}} থেকে {{ci_high:2}})।" }],
  c29_simple_regression: [...pairOf("{{x}} এক একক বাড়লে {{y}} গড়ে {{slope}} পরিমাণ বদলায় ({{p:p}})। {{y}}-এর ওঠানামার {{r2_pct:1}}% এই রেখা দিয়ে ব্যাখ্যা হয়।", "{{x}} ও {{y}}-এর মধ্যে স্পষ্ট সরলরৈখিক সম্পর্ক দেখা যায়নি (ঢাল {{slope}}, {{p:p}})।" + NOREL), CAUSE],
  c30_multiple_regression: [...pairOf("কারণগুলো একসাথে {{y}}-এর সাথে সম্পর্কিত ({{p:p}}) এবং এর ওঠানামার {{r2_pct:1}}% ব্যাখ্যা করে।", "কারণগুলো একসাথে নিলেও {{y}}-এর সাথে স্পষ্ট সম্পর্ক দেখা যায়নি ({{p:p}})।" + NOREL), { text: "প্রতিটি সহগ দেখায়, অন্যগুলো একই থাকলে ওই একটি কারণের প্রভাব কত।" }, { if: "collinear", text: "কিছু কারণ একে অন্যের সাথে খুব বেশি মেলে (সর্বোচ্চ VIF {{vif_max:1}}), তাই আলাদা সহগগুলো অনিশ্চিত।" }, CAUSE],
  c32_logistic: [...pairOf("{{y}} {{event}} হবে কি না, তার সাথে কারণগুলোর সম্পর্ক আছে ({{p:p}})।", "{{y}} {{event}} হবে কি না, তার সাথে কারণগুলোর স্পষ্ট সম্পর্ক দেখা যায়নি ({{p:p}})।" + NOREL), { text: "Odds ratio ১-এর বেশি মানে, অন্যগুলো একই থাকলে ওই কারণ বাড়ার সাথে {{event}} হওয়ার odds বাড়ে।" }, CAUSE],
  a01_descriptives: [{ text: "{{name}}: মোট {{n}}টি মান, গড় {{mean}}, standard deviation {{sd}}। মাঝের অর্ধেক মান {{q1}} থেকে {{q3}}-এর মধ্যে।" }],
  a02_frequency: [{ text: "{{n}}টি সারির মধ্যে {{row}} কলামে সবচেয়ে বেশি আছে {{top}} ({{top_n}}টি, {{top_pct:1}}%)।" }],
  j119_word_frequency: [{ text: "সবচেয়ে বেশি ব্যবহৃত শব্দ '{{first}}': {{texts}}টি লেখার {{first_docs}}টিতে মোট {{first_n}} বার।" }, { text: "গণনা দেখায় কী বলা হয়েছে, কী বোঝানো হয়েছে তা নয়। সিদ্ধান্তের আগে লেখাগুলো পড়ুন।" }],
};
