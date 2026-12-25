# GovWatcher

Nonpartisan civic briefing for federal rules, contracts, bills, and Florida county coverage, drawn from official sources. The public site is [https://govwatcher.pages.dev](https://govwatcher.pages.dev).

The site is plain HTML, CSS, and vanilla JavaScript in `docs/`. Cloudflare Pages publishes that folder at the site root. GitHub Pages, if used, should serve `/docs`.

## Live status

Wave 1 through Wave 12 are on the public site.

Published counts from the current snapshot:

- 79 USAspending awards, including 29 Florida place-of-performance rows and 69 SAM.gov entity links
- 908 Florida county meetings across 61 live counties: Alachua, Bay, Brevard, Broward, Calhoun, Charlotte, Citrus, Clay, Collier, Columbia, DeSoto, Dixie, Duval, Escambia, Flagler, Franklin, Gadsden, Glades, Gulf, Hardee, Hendry, Hernando, Highlands, Hillsborough, Holmes, Indian River, Jackson, Jefferson, Lake, Lee, Leon, Levy, Liberty, Madison, Manatee, Marion, Martin, Miami-Dade, Monroe, Nassau, Okaloosa, Okeechobee, Orange, Osceola, Palm Beach, Pasco, Pinellas, Polk, Putnam, Santa Rosa, Sarasota, Seminole, St. Johns, St. Lucie, Sumter, Suwannee, Taylor, Volusia, Wakulla, Walton, and Washington
- 6 Florida counties listed with statewide and federal coverage only

Congressional stock-trade pages are absent. `/trades`, `/trades.html`, and `/trades/*` redirect to `/`.

## Pages

| File | Page |
| --- | --- |
| `docs/index.html` | Daily briefing |
| `docs/money/awards.html` | Contracts and awards |
| `docs/federal.html` | Rulemaking |
| `docs/bills/index.html` | Legislation |
| `docs/place/index.html` | Florida counties, with a page for each of the 67 counties |
| `docs/coverage.html` | Source coverage and freshness |
| `docs/search.html` | Cross-feed search and saved searches |
| `docs/account.html` | Free account, hosted when configured, otherwise stored in the browser |
| `docs/watch.html` | Watchlists |
| `docs/alerts.html` | Alert preferences for rulemaking, awards, bills, and comment deadlines |
| `docs/plans.html` | Free, Pro, and Business plans based on datasets, jurisdictions, and history |

Primary calls to action: Start monitoring in the header, with search on the homepage.

## Accounts, watchlists, and alerts

Hosted accounts use the Supabase free tier when Pages Functions have `SUPABASE_URL` and `SUPABASE_ANON_KEY`. If those values are missing, the same screens keep a free account, watchlist, saved searches, and alert preferences in the browser.

Email alerts use free-tier delivery. Set `EMAIL_WEBHOOK_URL` to send through an approved free hook. SMS preferences and the provider-agnostic `/api/dispatch` hook are in place. SMS alerts require an approved SMS provider. Live SMS delivery stays off.

This site does not collect payment. Every new account starts on Free.

| Plan | Data, jurisdictions, and history |
| --- | --- |
| Free | Federal feeds plus one state or local feed, 30-day archive, browser watchlists, 3 saved searches |
| Pro | Multiple states and every live Florida county feed, 1-year history, synced watchlists, email alerts |
| Business | Full historical dataset, bulk CSV and JSON export, webhook alerts, multi-seat workspaces |

### Supabase SQL migration checklist

Do not apply migrations from the app. Review, then run these files in order on project `wtxnczjtsmxriwystrtg`:

1. `supabase/migrations/20261205170000_ws5_alerts.sql`
2. `supabase/migrations/20261219050000_ws5_accounts_tiers.sql`
3. `supabase/migrations/20261219120000_account_profiles.sql`
4. `supabase/migrations/20261224053000_wave2_profiles_watchlists.sql`

The Wave 2 file is idempotent. It creates `profiles`, `watchlists`, `saved_searches`, `alert_preferences`, `plan_limits`, workspaces, and row-level security so each signed-in account can read and write only its own rows.

Required Pages environment variables for live hosted auth:

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`

Optional:

- `EMAIL_WEBHOOK_URL` and `EMAIL_WEBHOOK_SECRET` for free-tier email dispatch
- `ALERT_WEBHOOK_URL` for Business webhook alerts

Do not set an SMS provider until one is approved.

## Cloudflare Pages

`wrangler.toml` publishes `docs/` as project `govwatcher` on the free plan, account `93973caaf62dd4d6fd210685e30d668c`. Custom domain DNS is not changed.

- `docs/_headers` sets a strict Content-Security-Policy with `style-src 'self'` and `script-src 'self'`
- `docs/_redirects` keeps `/trades* / 301`
- `functions/api/health.js` reports hosting, flags, and whether the account store is configured
- Account routes: `/api/auth`, `/api/accounts`, `/api/watchlists`, `/api/searches`, `/api/alerts`, `/api/dispatch`, `/api/export`, `/api/tiers`

## Data

Pages fetch relative JSON under `docs/data/`. Field names are in [`docs/data/SCHEMA.md`](docs/data/SCHEMA.md). API keys are not stored in the repository.

## Scrapers

Python 3.12. From the repository root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m scrapers --sources all
```

Congress.gov bills run only when `DATA_GOV_API_KEY` is set. House and Senate trade collectors, if run, write outside `docs/` and are not published.

## Local preview

```bash
python3 -m http.server 8000 --directory docs
```

Then open `http://127.0.0.1:8000/`. Hosted `/api/*` routes need Wrangler Pages or the deployed site.

## Tests

```bash
python3 -m ruff check scrapers tests platform scripts/intel_import
python3 -m pytest -q
node --test docs/search/query.test.js
node --test extension/test/highlight.test.js
node --test tests/js/tiers.test.js
node tests/cloudflare_functions.mjs
node tests/wave5_browser.mjs
node tests/wave6_browser.mjs
node tests/wave7_browser.mjs
node tests/wave10_browser.mjs
node tests/wave11_browser.mjs
node tests/wave12_browser.mjs
```

## Progress

See [`PROGRESS.md`](PROGRESS.md) and [`CHANGELOG.md`](CHANGELOG.md).
