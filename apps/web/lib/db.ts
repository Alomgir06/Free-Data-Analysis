import "server-only";
import postgres from "postgres";
// prepare: false because Supabase's transaction pooler does not support prepared statements.
// max_pipeline: 1 because the pooler never answers when several queries share a connection at once.
const url = process.env.DATABASE_URL;
export const db = url ? postgres(url, { prepare: false, max: 3, max_pipeline: 1, idle_timeout: 20, connect_timeout: 10 }) : null;
