/** Checks on AI text. The AI may not state a number that it was not given, nor praise a result. */
const DIGITS = /\p{Nd}+(?:[.,]\p{Nd}+)*/gu;
const PRAISE = /\b(good|better|best|excellent|great|impressive)\b|ভালো|উত্তম|সেরা/iu;
const latin = (s: string) => s.replace(/[০-৯]/g, (d) => String(d.charCodeAt(0) - 0x9e6));
const numbers = (s: string) => (s.match(DIGITS) ?? []).map(latin);
const strip = (s: string) => s.replace(/\{\{\w+(?::\w)?\}\}|\[\[c\d+\]\]/g, " ");

/** Drops each sentence that holds a number not found in `given`. */
export function onlyGivenNumbers(text: string, given: string) {
  const ok = new Set(numbers(strip(given)));
  return text.split(/(?<=[.!?।])\s+|\n+/).filter((s) => numbers(strip(s)).every((n) => ok.has(n))).join(" ").trim();
}
/** Text about a result: every value must be a placeholder from the verified output. Returns null if any rule is broken. */
export function resultText(text: string, given: string) {
  const known = new Set(given.match(/\{\{\w+(?::\w)?\}\}/g) ?? []);
  if (/\{\{|\}\}/.test(text.replace(/\{\{\w+(?::\w)?\}\}/g, ""))) return null;
  if ((text.match(/\{\{\w+(?::\w)?\}\}/g) ?? []).some((t) => !known.has(t))) return null;
  const ok = new Set(numbers(strip(given)));
  if (numbers(strip(text)).some((n) => !ok.has(n)) || PRAISE.test(text)) return null;
  return text.trim() || null;
}
