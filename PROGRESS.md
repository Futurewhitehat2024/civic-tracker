# Progress

## Done

- Florida county live feeds Batch 4 adds 10 verified meeting collectors. The public map now shows 61 live-meeting counties and 6 statewide-only counties, with 908 published meeting records.
- Florida county live feeds Batch 3 adds 16 verified meeting collectors. The public map now shows 51 live-meeting counties and 16 statewide-only counties, with 872 published meeting records.
- Wave 12 elevates the editorial briefing: homepage duplicate stats are gone, Activity Velocity has padded legends and hover tooltips, legislation opens on the full bill index, category pages share headers, KPI strips, and freshness stamps, and primary navigation uses grouped dropdowns instead of a crowded link row. `/api/health` reports wave 12.
- Wave 11 raises the public briefing with standardized titles, a tighter homepage hero, a paginated Congress.gov bill index, official-date activity bars, unified collector freshness, and a fast `/rules` first paint. `/api/health` reports wave 11.
- Wave 10 polishes `/account`, `/place`, `/coverage`, and `/money/spending` to the same executive briefing bar, with full-width account fields, a county export toolbar, selected-county CTAs, and 2×2 mobile KPI grids. `/api/health` reports wave 10.
- Wave 9 rebuilds rulemaking and legislation briefing cards, rounded filter panels, and a single live legislation count. `/api/health` reports wave 9.
- Wave 8 keeps category KPI cards in a 2×2 grid at 390px, polishes all 67 Florida county briefings, styles category cross-links as pills, tightens the homepage briefing hierarchy, and raises light/dark contrast. `/api/health` reports wave 8.
- Wave 7 polishes the civic briefing layout, category headers, awards mobile rows, Florida county briefings, map preview, and Eastern Time freshness. `/api/health` reports wave 7.
- Wave 6 frames the Florida map above the 900px desktop fold, polishes the awards table and search summary, shortens the 390px LIVE ACTIONS labels, adds Activity Velocity date ticks, and rewrites `/account` copy. `/api/health` reports wave 6.
- Wave 5 upgrades the awards table, Florida 67-county lookup and SVG coverage map, 390px LIVE ACTIONS headline, single-icon theme toggle, Eastern Time freshness, homepage proof metrics, and the `/account` two-column layout. `/api/health` reports wave 5.
- Wave 4 tightens the 390px header, single-section nav underlines, executive search cards, account and county forms, the briefings RSS feed, and `/api/health` wave metadata.
- Wave 3 unifies navigation, footer, breadcrumbs, county pages, exports, and pre-rendered public lists on top of Wave 1 and Wave 2.
- Wave 1 shipped the Concept B civic briefing design, unified navigation, live award and county counts, CSP-safe pages, and Cloudflare Pages config. Pull request: https://github.com/Futurewhitehat2024/civic-tracker/pull/72
- Public snapshot: 79 USAspending awards, 29 Florida place-of-performance rows, 69 SAM.gov entity links, 908 Florida county meetings across 61 live counties, and 6 counties with statewide and federal coverage only.
- Wave 2 adds free accounts, watchlists, saved searches, and alert preferences. Hosted Supabase auth runs when Pages env vars are set. Otherwise the same screens store the account in the browser.
- Idempotent Wave 2 SQL is in `supabase/migrations/20261224053000_wave2_profiles_watchlists.sql` with row-level security for `profiles`, `watchlists`, `saved_searches`, `alert_preferences`, and `plan` / `tier`.
- Free, Pro, and Business plans gate datasets, jurisdictions, history, synced watchlists, email alerts, export, and workspaces. Payment is not collected.
- Email alerts use free-tier delivery hooks. SMS preference UI and schema exist. SMS alerts require an approved SMS provider. Live SMS stays off.
- `/trades*` still redirects to `/`. Congressional stock-trade pages stay absent.

## In progress

- Apply the Supabase migration checklist on the hosted project when credentials are available. This branch does not touch a live database.
- Set `SUPABASE_URL` and `SUPABASE_ANON_KEY` on the Cloudflare Pages project to turn on hosted sign-in.

## Next step

- Review and apply `supabase/migrations/20261224053000_wave2_profiles_watchlists.sql` after the earlier alert and profile migrations.
- Approve an SMS provider before any live text delivery.
- Custom domain DNS stays unchanged until a separate cutover.

## Decisions

- Plain HTML, CSS, and vanilla JS. No framework and no paid APIs.
- Account, watchlist, and alert writes go through Pages Functions and Supabase row-level security. The browser falls back to local storage when the store is not configured.
- Plans are based on data, jurisdictions, and history. Billing stays off.
- SMS delivery stays disabled. Email dispatch stays on a free-tier webhook hook.
- Spend stays at $0. No custom domain DNS cutover.

## Open questions

- Hosted migration apply needs Supabase credentials that are not in this environment.
- SMS provider approval is still required before text alerts can send.
