# Layout and schema proposal

Status: approved 2026-12-29. Step 1 is built. The SQL that was actually applied is in
`supabase/migrations/`; where it differs from section 4, the migration is right.
The site name is a placeholder; the database schema is called `rda` so that the
name can change without a migration.

## 1. Repository layout

```
apps/web/                      Next.js on Vercel
  app/
    (site)/                    home, privacy, terms, footer with copyright
    analyze/                   upload -> QC -> analysis panel -> results
    admin/                     behind Supabase auth, one allowlisted user
    api/
      runs/                    start a cloud run (calls the gate first)
      runs/[id]/               status and result
      uploads/                 issue a short-lived direct upload URL
      ai/recommend, ai/write   Gemini, server side only
      track/                   counts only
  components/
  lib/
    gate.ts                    THE one place that decides free / paid / quota / cap
    billing/                   PaymentProvider interface, no implementation yet
    ai/                        prompt building, number substitution, rule fallback
    pyodide/                   web worker that runs browser analyses
packages/
  registry/                    one folder per analysis, see section 2
  engine-py/                   shared Python: parsing, QC, theme.py, exporters
  engine-r/                    shared R: theme.R, exporters
workers/modal/                 cloud images (python, R, MD) and one dispatcher
supabase/migrations/
validation/
  datasets/                    small public datasets with source and licence
  reference/                   R scripts and the saved reference values
  test_*.py                    one comparison per analysis, run in CI
.github/workflows/             tests; R runs here, so it is not needed locally
.env.example
LICENSE                        Copyright, all rights reserved
```

## 2. One analysis = one registry entry + one function

```
packages/registry/analyses/b10_unpaired_t/
  entry.json      id, number, name, group, tier, runtime, input shape, params,
                  figures, interpretation template, Methods template,
                  demo dataset, validated: true/false
  run.py | run.R  run(data, params) -> Result
```

- The menu, forms, gate, AI recommendations and tests are generated from the entries.
- CI fails if an entry has no reference test. An entry with `validated: false` is
  hidden in production, which is how "ship nothing that disagrees" is enforced.
- `Result` always has: tables, figures, named numbers, preprocessing log, engine and
  package versions, test name, and the runnable source.
- Templates contain placeholders such as `{{t}}` and `{{p}}`. The AI also returns
  placeholders, never digits; the server fills them from the named numbers and
  rejects any AI text containing a digit that did not come from a placeholder.

Counts taken from the proposal document: 85 free, 77 paid (30 general, 15 RNA-seq,
32 MD).

## 3. Where data lives

| Data | Location | Lifetime |
| --- | --- | --- |
| File for a browser analysis | the user's browser only, never uploaded | until the tab closes |
| File for a cloud analysis | private object storage, direct upload | 24 hours |
| Cloud results | same storage | 24 hours |
| Run counts, sizes, error codes | Postgres, schema `rda` | kept |

An hourly Modal job deletes expired files.

Python and R error messages can quote a user's cell values ("could not convert
'Rahima' to float"). The database therefore stores an error code and our own
message for it, never the raw exception text.

## 4. Supabase schema (inside `md-lab`)

Only the server connects, through a dedicated Postgres role. RLS is on with no
policies, and the API roles get no access, so the publishable key can read nothing.

```sql
create schema rda;
revoke all on schema rda from public, anon, authenticated;

create table rda.admins (
  user_id    uuid primary key references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);

-- Anonymous visitor: a random id in a signed, httpOnly cookie.
-- user_id stays null until paid accounts exist.
create table rda.visitors (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid unique references auth.users(id) on delete set null,
  plan       text not null default 'free' check (plan in ('free','upgrade')),
  first_seen timestamptz not null default now(),
  last_seen  timestamptz not null default now()
);

-- Limits are data, so they change without a deploy.
create table rda.plan_limits (
  plan                text primary key check (plan in ('free','upgrade')),
  cloud_runs_month    int    not null,
  max_upload_bytes    bigint not null,
  retention_hours     int    not null,
  runs_per_ip_day     int    not null,
  max_concurrent_jobs int    not null
);

create table rda.page_views (
  id            bigint generated always as identity primary key,
  visitor_id    uuid references rda.visitors(id) on delete set null,
  path          text not null,
  country       char(2),
  referrer_host text,               -- host only, never the full URL
  viewed_at     timestamptz not null default now()
);
create index on rda.page_views (viewed_at);

-- Later: roll page_views older than 90 days up into a daily_stats table.
create table rda.daily_stats (      -- page_views older than 90 days roll up here
  day      date not null,
  country  char(2) not null default '??',
  referrer_host text not null default '',
  views    int not null,
  visitors int not null,
  primary key (day, country, referrer_host)
);

create table rda.uploads (          -- cloud uploads only; no file names
  id          uuid primary key default gen_random_uuid(),
  visitor_id  uuid references rda.visitors(id) on delete set null,
  object_key  text not null unique, -- random, not derived from the file name
  format      text not null,
  size_bytes  bigint not null check (size_bytes > 0),
  created_at  timestamptz not null default now(),
  expires_at  timestamptz not null,
  deleted_at  timestamptz
);
create index on rda.uploads (expires_at) where deleted_at is null;

create table rda.runs (
  id               uuid primary key default gen_random_uuid(),
  visitor_id       uuid references rda.visitors(id) on delete set null,
  analysis_id      text not null,   -- registry id
  analysis_version text not null,
  tier             text not null check (tier in ('free','paid')),
  runtime          text not null check (runtime in ('browser','cloud')),
  is_demo          boolean not null default false,
  status           text not null check (status in ('queued','running','succeeded','failed')),
  error_code       text,
  input_bytes      bigint,
  duration_ms      int,
  reserved_usd     numeric(10,6) not null default 0,
  cost_usd         numeric(10,6),
  created_at       timestamptz not null default now(),
  finished_at      timestamptz
);
create index on rda.runs (created_at);
create index on rda.runs (analysis_id, created_at);
create index on rda.runs (visitor_id, created_at) where runtime = 'cloud';
create index on rda.runs (status) where status in ('queued','running');

create table rda.run_uploads (      -- many systems per MD comparison
  run_id    uuid not null references rda.runs(id) on delete cascade,
  upload_id uuid not null references rda.uploads(id) on delete cascade,
  role      text not null,          -- table | topology | trajectory | ligand ...
  system_no int  not null default 1,
  primary key (run_id, upload_id)
);

-- ip_hash = HMAC(ip, secret for that day); the address itself is never stored.
create table rda.ip_usage (
  day     date not null,
  ip_hash text not null,
  runs    int  not null default 0,
  primary key (day, ip_hash)
);

create table rda.spend (            -- Modal and Gemini against the cap
  month        date not null,       -- first day of month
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

alter table rda.admins        enable row level security;
alter table rda.visitors      enable row level security;
alter table rda.plan_limits   enable row level security;
alter table rda.page_views    enable row level security;
alter table rda.daily_stats   enable row level security;
alter table rda.uploads       enable row level security;
alter table rda.runs          enable row level security;
alter table rda.run_uploads   enable row level security;
alter table rda.ip_usage      enable row level security;
alter table rda.spend         enable row level security;
alter table rda.funnel_events enable row level security;
```

Starting a cloud run is one transaction: lock the month's `spend` row, check the cap,
quota, IP limit and concurrency, reserve the job's maximum possible cost, insert the
run. Two simultaneous requests therefore cannot both slip under the cap. The unused
reservation is returned when the job ends.

## 5. Changes I recommend to the brief

1. **MD statistics.** The proposal runs ANOVA or Kruskal-Wallis on the last half of
   the frames. Consecutive frames are strongly correlated, so thousands of frames are
   not thousands of observations and almost every difference would look significant.
   Instead: one mean per replicate, test between conditions on those means. With one
   run per condition, show block-averaged errors and give no p-value.
2. **Thematic analysis (126).** AI-proposed codes need the interview text, which
   contradicts "never send raw rows". Ship it as a manual coding tool with keyword
   counts computed by our code.
3. **KEGG (84).** Ship Reactome and GO only. KEGG says its API is for academic use by
   academic users and asks service providers to obtain a licence.
4. **MD list.** The brief omits "Ligand occupancy map" (159 in the proposal). It is
   included here, which is what makes the count 32.
5. **Desmond.** Its native trajectory format is not in the accepted list, so Desmond
   users would be told to convert to .dcd or .xtc first.
6. **AI in the EEA, UK and Switzerland.** Everything works there except Gemini;
   those visitors get rule-based recommendations and template text.
