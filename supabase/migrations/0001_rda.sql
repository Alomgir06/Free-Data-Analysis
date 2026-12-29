-- Schema for the analysis site, kept apart from MD Lab's "mdlab" schema.
create schema rda;
revoke all on schema rda from public, anon, authenticated;

-- The site's server connects as this role. It cannot log in until the owner sets a password:
--   alter role rda_app with login password '...';
create role rda_app nologin noinherit;
grant usage on schema rda to rda_app;

create table rda.admins (
  user_id    uuid primary key references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);
create table rda.visitors (
  id         uuid primary key,
  user_id    uuid unique references auth.users(id) on delete set null,
  plan       text not null default 'free' check (plan in ('free','upgrade')),
  first_seen timestamptz not null default now(),
  last_seen  timestamptz not null default now()
);
create table rda.plan_limits (
  plan                text primary key check (plan in ('free','upgrade')),
  cloud_runs_month    int    not null,
  max_upload_bytes    bigint not null,
  retention_hours     int    not null,
  runs_per_ip_day     int    not null,
  max_concurrent_jobs int    not null
);
insert into rda.plan_limits values
  ('free',      5,  26214400,  24,  500, 2),
  ('upgrade', 200, 524288000, 168, 2000, 4);
create table rda.page_views (
  id            bigint generated always as identity primary key,
  visitor_id    uuid references rda.visitors(id) on delete set null,
  path          text not null,
  country       text not null default '??' check (length(country) = 2),
  referrer_host text not null default '',
  viewed_at     timestamptz not null default now()
);
create index on rda.page_views (viewed_at);
create table rda.uploads (
  id          uuid primary key default gen_random_uuid(),
  visitor_id  uuid references rda.visitors(id) on delete set null,
  object_key  text not null unique,
  format      text not null,
  size_bytes  bigint not null check (size_bytes > 0),
  created_at  timestamptz not null default now(),
  expires_at  timestamptz not null,
  deleted_at  timestamptz
);
create index on rda.uploads (expires_at) where deleted_at is null;
create table rda.runs (
  id           uuid primary key default gen_random_uuid(),
  visitor_id   uuid references rda.visitors(id) on delete set null,
  analysis_id  text not null,
  tier         text not null check (tier in ('free','paid')),
  runtime      text not null check (runtime in ('browser','cloud')),
  is_demo      boolean not null default false,
  status       text not null check (status in ('queued','running','succeeded','failed')),
  error_code   text,
  input_bytes  bigint,
  duration_ms  int,
  reserved_usd numeric(10,6) not null default 0,
  cost_usd     numeric(10,6),
  created_at   timestamptz not null default now(),
  finished_at  timestamptz
);
create index on rda.runs (created_at);
create index on rda.runs (analysis_id, created_at);
create index on rda.runs (visitor_id, created_at) where runtime = 'cloud';
create index on rda.runs (status) where status in ('queued','running');
create table rda.run_uploads (
  run_id    uuid not null references rda.runs(id) on delete cascade,
  upload_id uuid not null references rda.uploads(id) on delete cascade,
  role      text not null,
  system_no int  not null default 1,
  primary key (run_id, upload_id)
);
create table rda.ip_usage (
  day     date not null,
  ip_hash text not null,
  events  int  not null default 0,
  primary key (day, ip_hash)
);
create table rda.spend (
  month        date not null,
  provider     text not null check (provider in ('modal','gemini')),
  cap_usd      numeric(10,2) not null,
  reserved_usd numeric(10,6) not null default 0,
  spent_usd    numeric(10,6) not null default 0,
  calls        int not null default 0,
  primary key (month, provider)
);
create table rda.funnel_events (
  id         bigint generated always as identity primary key,
  visitor_id uuid references rda.visitors(id) on delete set null,
  kind       text not null check (kind in ('quota_hit','upgrade_viewed','upgraded')),
  created_at timestamptz not null default now()
);

-- Row level security on every table, with access for the server role only.
do $$
declare t text;
begin
  for t in select tablename from pg_tables where schemaname = 'rda' loop
    execute format('alter table rda.%I enable row level security', t);
    execute format('create policy server_only on rda.%I to rda_app using (true) with check (true)', t);
  end loop;
end $$;
grant select, insert, update, delete on all tables in schema rda to rda_app;
grant usage on all sequences in schema rda to rda_app;
revoke insert, update, delete on rda.admins, rda.plan_limits from rda_app;
