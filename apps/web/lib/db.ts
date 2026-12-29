import "server-only";
import postgres from "postgres";
// prepare: false because Supabase's transaction pooler does not support prepared statements.
const url = process.env.DATABASE_URL;
export const db = url ? postgres(url, { prepare: false, max: 3, idle_timeout: 20 }) : null;
