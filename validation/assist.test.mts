// Rules of the helper: what the AI may say, and what the built-in suggestions choose. Run: node --test validation/assist.test.mts
import { test } from "node:test";
import assert from "node:assert/strict";
import { onlyGivenNumbers, resultText } from "../apps/web/lib/guard.ts";
const F = "The mean of {{g1}} ({{m1}}) differs ({{p:p}}), {{conf}}% CI. A 2 x 2 table.";
test("result text keeps verified placeholders", () => assert.equal(resultText("{{g1}} averages {{m1}} ({{p:p}}).", F), "{{g1}} averages {{m1}} ({{p:p}})."));
test("result text refuses its own numbers, in any script", () => { for (const t of ["The mean is 4.2.", "গড় ৪.২।", "p < 0.05 here", "{{m1}} and 95%"]) assert.equal(resultText(t, F), null, t); });
test("result text refuses unknown or broken placeholders", () => { for (const t of ["{{secret}}", "{{m1", "{{p:3}}"]) assert.equal(resultText(t, F), null, t); });
test("result text refuses praise", () => { for (const t of ["This is a good result.", "{{g1}} is better.", "ফলাফল ভালো।"]) assert.equal(resultText(t, F), null, t); });
test("a sentence with an invented number is dropped", () => assert.equal(onlyGivenNumbers("Use a t-test. The mean is 7.5. Check [[c12]].", "3 groups"), "Use a t-test. Check [[c12]]."));
test("numbers from the question may be repeated", () => assert.equal(onlyGivenNumbers("You have ৩ groups.", "3 groups"), "You have ৩ groups."));
