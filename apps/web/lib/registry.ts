import data from "./registry.generated.json";
import type { Entry } from "./types";
export const ENTRIES = data as unknown as Entry[];
export const byId = (id: string) => ENTRIES.find((e) => e.id === id);
