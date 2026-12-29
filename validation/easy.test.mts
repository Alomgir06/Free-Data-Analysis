// The easy mode: which test follows from a question and its columns, and that every text exists in both languages.
// Run: node --test validation/easy.test.mts
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { ANSWER_BN, TEXT, decide, goals, needs, type Facts, type Goal, type Picked } from "../apps/web/lib/easy.ts";
const num = (name: string, more = {}) => ({ name, kind: "numeric" as const, missing: 0, levels: 30, n: 30, suspectText: 0, integer: false, ...more });
const cat = (name: string, levels: number, more = {}) => ({ name, kind: "category" as const, missing: 0, levels, n: 30, suspectText: 0, integer: false, ...more });
const cols = [num("y"), num("x"), num("z"), cat("two", 2), cat("five", 5), cat("yes", 2), num("code", { levels: 2, integer: true }), cat("messy", 25, { suspectText: 2 }), num("id", { integer: true })];
const shapes = (n: number, ...p: number[]): Facts => ({ shapes: p.map((v, i) => ({ name: `g${i}`, n, p: v })) });
const pick = (goal: Goal, p: Partial<Picked>, f: Facts = {}) => { const q = { a: "", b: "", many: [], ...p }; return decide(goal, q, needs(goal, q, cols), cols, f); };
const CASES: [string, ReturnType<typeof pick>, string, string?][] = [
  ["two groups", pick("compare", { a: "y", b: "two" }, shapes(10, .5, .5)), "b10_unpaired_t"],
  ["two small odd groups", pick("compare", { a: "y", b: "two" }, shapes(10, .5, .01)), "b10_unpaired_t", "b12_mann_whitney"],
  ["two large odd groups", pick("compare", { a: "y", b: "two" }, shapes(30, .5, .01)), "b10_unpaired_t"],
  ["groups coded as numbers", pick("compare", { a: "y", b: "code" }, shapes(10, .5, .5)), "b10_unpaired_t"],
  ["five groups", pick("compare", { a: "y", b: "five" }, shapes(6, .5, .5, .5, .5, .5)), "b14_one_way_anova"],
  ["five odd groups", pick("compare", { a: "y", b: "five" }, shapes(6, .5, .5, .5, .5, .01)), "b14_one_way_anova", "b20_kruskal"],
  ["before and after", pick("repeat", { many: ["x", "y"] }, shapes(10, .5)), "b11_paired_t"],
  ["before and after, odd", pick("repeat", { many: ["x", "y"] }, shapes(10, .01)), "b11_paired_t", "b13_wilcoxon"],
  ["three times", pick("repeat", { many: ["x", "y", "z"] }, shapes(10, .5, .5, .01)), "b16_rm_anova", "b21_friedman"],
  ["two numbers", pick("relate", { a: "x", b: "y" }, shapes(10, .5, .5)), "c25_pearson"],
  ["two odd numbers", pick("relate", { a: "x", b: "y" }, shapes(10, .5, .01)), "c25_pearson", "c26_spearman_kendall"],
  ["a number and groups", pick("relate", { a: "two", b: "y" }, shapes(10, .5, .5)), "b10_unpaired_t"],
  ["categories", pick("relate", { a: "two", b: "five" }, { shape: [2, 5], minExpected: 2 }), "b23_chi_square"],
  ["2 x 2, enough counts", pick("relate", { a: "two", b: "yes" }, { shape: [2, 2], minExpected: 5 }), "b23_chi_square"],
  ["2 x 2, few counts", pick("relate", { a: "two", b: "yes" }, { shape: [2, 2], minExpected: 4.9 }), "b24_fisher_mcnemar"],
  ["one predictor", pick("predict", { a: "y", many: ["x"] }), "c29_simple_regression"],
  ["a group as predictor", pick("predict", { a: "y", many: ["five"] }), "c30_multiple_regression"],
  ["several predictors", pick("predict", { a: "y", many: ["x", "z"] }), "c30_multiple_regression"],
  ["yes or no", pick("predict", { a: "yes", many: ["x"] }), "c32_logistic"],
  ["describe numbers", pick("describe", { a: "y", b: "two" }), "a01_descriptives"],
  ["describe messy numbers", pick("describe", { a: "messy" }), "a01_descriptives"],
  ["describe categories", pick("describe", { a: "five" }), "a02_frequency"],
  ["Bangla text", pick("words", { a: "messy" }, { bangla: true }), "j119_word_frequency"],
];
const entry = (id: string) => JSON.parse(readFileSync(new URL(`../packages/registry/analyses/${id}/entry.json`, import.meta.url), "utf8"));
for (const [name, c, id, swap] of CASES) test(name, () => {
  assert.equal(c.id, id); assert.equal(c.swap?.id, swap);
  for (const p of [c, ...(c.swap ? [c.swap] : [])]) {
    const e = entry(p.id), keys = e.inputs.map((i: { key: string }) => i.key);
    for (const k of Object.keys(p.params)) assert.ok(keys.includes(k), `${p.id} has no setting ${k}`);
    for (const i of e.inputs) if (i.type.startsWith("column") && !i.optional) assert.ok(p.params[i.key]?.toString(), `${p.id} needs ${i.key}`);
    assert.ok(TEXT.en.reason[p.reason] && TEXT.bn.reason[p.reason] && TEXT.en.test[p.id] && ANSWER_BN[p.id], p.id);
  }
});
test("a word count in Bangla leaves out Bangla words", () => assert.equal(pick("words", { a: "messy" }, { bangla: true }).params.stop, "bn"));
test("a relation puts the number first and the groups second", () => assert.deepEqual(pick("relate", { a: "two", b: "y" }, shapes(9, .5, .5)).params, { value: "y", group: "two" }));
test("Bangla answers use only numbers the analysis gives", () => { for (const [id, list] of Object.entries(ANSWER_BN)) {
  const o = JSON.parse(readFileSync(new URL(`../packages/registry/examples/${id}.json`, import.meta.url), "utf8")), own = JSON.stringify([entry(id).interpretation, entry(id).results]);
  for (const s of list) { for (const m of s.text.matchAll(/\{\{(\w+)/g)) assert.ok(m[1] in o.numbers || own.includes(`{{${m[1]}`), `${id}: ${m[1]}`); for (const f of [s.if, s.unless]) if (f) assert.ok(own.includes(`"${f}"`), `${id}: ${f}`); }
} });
test("both languages have the same texts", () => { for (const k of Object.keys(TEXT.en) as (keyof typeof TEXT.en)[]) if (k !== "test") { assert.equal(typeof TEXT.bn[k], typeof TEXT.en[k], k); if (typeof TEXT.en[k] === "object") assert.deepEqual(Object.keys(TEXT.bn[k]).sort(), Object.keys(TEXT.en[k]).sort(), k); } });
test("questions offered", () => {
  assert.deepEqual(goals([num("weight"), cat("group", 3)]).map((g) => [g.goal, g.picked.a, g.picked.b]), [["compare", "weight", "group"], ["relate", "weight", "group"], ["predict", "", ""], ["describe", "weight", ""]]);
  assert.deepEqual(goals([num("id", { integer: true }), cat("Comment", 30)]).map((g) => g.goal), ["words"]);
  assert.deepEqual(goals([]), []);
  assert.ok(!goals(cols).some((g) => g.picked.a === "id"));
});
test("missing or repeated columns are refused", () => { const n = (g: Goal, p: Partial<Picked>) => needs(g, { a: "", b: "", many: [], ...p }, cols).missing; assert.equal(n("compare", { a: "y" }), "one"); assert.equal(n("repeat", { many: ["y"] }), "two"); assert.equal(n("relate", { a: "y", b: "y" }), "same"); assert.equal(n("predict", { a: "y" }), "one"); });
