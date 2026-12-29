import type { Sql } from "postgres";
export type Row = Record<string, string | number | null>;
export async function stats(q: Sql) {
  const views = (unit: string, back: string) => q<Row[]>`select to_char(date_trunc(${unit}::text, viewed_at), 'YYYY-MM-DD') as period, count(*)::int as views, count(distinct visitor_id)::int as visitors from rda.page_views where viewed_at > now() - ${back}::interval group by 1 order by 1 desc`;
  const [day, week, month, countries, refs, popular, fails, [tot], spend, funnel] = await Promise.all([
    views("day", "14 days"), views("week", "84 days"), views("month", "365 days"),
    q<Row[]>`select country, count(*)::int as views from rda.page_views where viewed_at > now() - interval '30 days' group by 1 order by 2 desc limit 20`,
    q<Row[]>`select case referrer_host when '' then '(direct)' else referrer_host end as source, count(*)::int as views from rda.page_views where viewed_at > now() - interval '30 days' group by 1 order by 2 desc limit 20`,
    q<Row[]>`select analysis_id, count(*)::int as runs, count(*) filter (where is_demo)::int as demo, tier from rda.runs where created_at > now() - interval '30 days' group by analysis_id, tier order by 2 desc limit 30`,
    q<Row[]>`select analysis_id, error_code, count(*)::int as times, to_char(max(created_at), 'YYYY-MM-DD HH24:MI') as latest from rda.runs where status = 'failed' and created_at > now() - interval '30 days' group by 1, 2 order by 3 desc limit 40`,
    q<Row[]>`select count(*)::int as runs, count(*) filter (where status = 'failed')::int as failed, count(*) filter (where tier = 'free')::int as free, count(*) filter (where tier = 'paid')::int as paid from rda.runs where created_at > now() - interval '30 days'`,
    q<Row[]>`select to_char(month, 'YYYY-MM') as month, provider, calls, (spent_usd + reserved_usd)::float8 as used, cap_usd::float8 as cap from rda.spend order by month desc, provider limit 12`,
    q<Row[]>`select kind, count(distinct visitor_id)::int as visitors from rda.funnel_events where created_at > now() - interval '30 days' group by 1`,
  ]);
  return { day, week, month, countries, refs, popular, fails, tot, spend, funnel };
}
