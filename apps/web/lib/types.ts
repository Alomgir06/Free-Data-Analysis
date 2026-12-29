export type Cell = string | number | boolean | null;
export type Input = {
  key: string; label: string; type: "column" | "columns" | "number" | "select" | "text" | "checkbox";
  kind?: "numeric" | "any"; optional?: boolean; default?: string | number | boolean; min?: number; max?: number;
  options?: { value: string; label: string }[]; showIf?: { key: string; values: string[] };
};
export type Sentence = { text: string; if?: string; unless?: string };
export type Entry = {
  id: string; number: number; name: string; group: string; tier: "free" | "paid"; runtime: "browser" | "cloud";
  when: string; shape: string; inputs: Input[]; needsData: boolean; figures: string[]; packages: string[];
  demo: { dataset: string | null; params: Params }; interpretation: Sentence[]; results: Sentence[]; methods: Sentence[];
};
export type Planned = { number: number; name: string; group: string; tier: "free" | "paid" };
export type Params = Record<string, string | number | boolean | string[]>;
export type Column = { name: string; kind: "numeric" | "category"; missing: number; levels: number; n: number; suspectText: number; integer: boolean };
export type View = { rows: number; columns: Column[]; head: Cell[][]; duplicates: number; steps: string[] };
export type Failure = { ok: false; code: string; message: string };
export type Table = { title: string; columns: string[]; rows: Cell[][] };
export type Outcome = {
  ok: true; test: string; numbers: Record<string, Cell>; flags: Record<string, boolean>; tables: Table[];
  figures: { id: string; title: string; png: Uint8Array<ArrayBuffer> }[]; notes: string[]; steps: string[]; versions: Record<string, string>;
};
