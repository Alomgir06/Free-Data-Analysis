# Free Data Analysis

Statistics for research data, in the browser, without a login. Working name: Pvalio.

- `packages/registry/analyses/<id>/`: one folder per analysis (`entry.json` and `run.py`)
- `packages/engine-py/`: shared Python and the browser worker
- `apps/web/`: the Next.js site and admin area
- `validation/`: datasets, reference values from R, and the comparison
- `supabase/migrations/`: database schema
- `docs/PLAN.md`: layout, schema and build order

## Run locally

    cd apps/web
    npm install
    npm run dev

The analyses work without any keys. Visitor counts and the admin area need the
variables in `.env.example`, placed in `apps/web/.env.local`.

## Check the numbers

    node scripts/pyodide-node.mjs validation/compare.py
    node scripts/pyodide-node.mjs validation/edits.py      # editing a figure never changes its data
    node --test validation/assist.test.mts                 # the AI cannot state numbers of its own
    node --test validation/easy.test.mts                   # which test the easy mode chooses, texts in both languages
    node scripts/pyodide-node.mjs validation/easy.py       # its data checks and the Word report

After changing an analysis or the engine, rebuild the ready-made example results
with `node scripts/examples.mjs`. The site does not build while one is out of date.

To recompute the R values: `npm install` in `validation`, then `npm run reference`.

Copyright (c) 2026 Alomgir Hossain. All rights reserved.

## Deploy

The live site is https://pvalio.vercel.app (Vercel project `pvalio`, root directory `apps/web`).
Vercel's free plan only builds commits whose author is the account owner, so the
owner's GitHub login must be connected to their Vercel account.
