import data from "./registry.generated.json";
import planned from "./planned.generated.json";
import type { Entry, Planned } from "./types";
export const ENTRIES = data as unknown as Entry[];
export const PLANNED = planned as Planned[];
export const byId = (id: string) => ENTRIES.find((e) => e.id === id);
