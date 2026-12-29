"use client";
type Msg = { id?: number; result?: unknown; error?: string; progress?: string };
let worker: Worker | null = null;
let next = 1;
const waiting = new Map<number, { ok: (v: unknown) => void; no: (e: Error) => void }>();
let onProgress: (t: string) => void = () => {};
export const watchProgress = (f: (t: string) => void) => { onProgress = f; };

function get() {
  if (worker) return worker;
  worker = new Worker("/engine/worker.js", { type: "module" });
  worker.onmessage = ({ data }: MessageEvent<Msg>) => {
    if (data.progress) return onProgress(data.progress);
    const w = waiting.get(data.id!);
    waiting.delete(data.id!);
    if (data.error) w?.no(new Error(data.error));
    else w?.ok(data.result);
  };
  worker.onerror = () => {
    for (const w of waiting.values()) w.no(new Error("The statistics engine could not start. Check your connection and reload the page."));
    waiting.clear();
    worker = null;
  };
  return worker;
}
export function call<T>(cmd: string, args: Record<string, unknown> = {}): Promise<T> {
  return new Promise((ok, no) => {
    const id = next++;
    waiting.set(id, { ok: ok as (v: unknown) => void, no });
    get().postMessage({ id, cmd, ...args });
  });
}
