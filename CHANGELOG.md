# Changelog

## 2026-12-25

- Florida county live feeds Batch 4 adds 10 verified meeting collectors. The public map now shows 61 live-meeting counties and 6 statewide-only counties, with 908 published meeting records.
- Florida county live feeds Batch 3 adds 16 verified meeting collectors. The public map now shows 51 live-meeting counties and 16 statewide-only counties, with 872 published meeting records.
- Florida county live feeds Batch 2 adds 14 verified meeting collectors. The public map now shows 35 live-meeting counties and 32 statewide-only counties, with 684 published meeting records.
- Wave 12 removes the duplicate homepage trust strip, pads the Activity Velocity chart, moves the Congress.gov bill index above curated dossiers, and aligns category headers, KPI strips, and Eastern Time freshness. Primary navigation uses Briefing, Federal, Florida, Coverage & Data, and Search dropdowns. Mid-page cross-link pills are gone, and export actions sit in compact Export menus. `/api/health` reports wave 12.
- Florida county live feeds Batch 1 adds 12 verified meeting collectors. The public map now shows 21 live-meeting counties and 46 statewide-only counties, with 400 published meeting records.
- Wave 11 standardizes public page titles, trims the homepage hero, publishes the full Congress.gov bill index, rebuilds Activity Velocity from official record dates, unifies collector freshness, and loads `/rules` from the recent federal feed first. `/api/health` reports wave 11.
- Wave 10 finishes the executive briefing pass on `/account`, `/place`, `/coverage`, and `/money/spending`: full-width account fields, balanced unlocks and plans-at-a-glance cards, a rounded county export toolbar, selected-county briefing CTAs, and matching KPI grids plus pill cross-links. `/api/health` reports wave 10.
- Wave 9 rebuilds rulemaking and legislation as briefing cards, drops the heavy filter left rail, and keeps a single live legislation count. `/api/health` reports wave 9.
- Wave 8 keeps the 390px KPI strip as a 2×2 grid, rebuilds Florida county briefings with compact coverage badges, a single action bar, a two-column meeting grid, and a nearby/statewide navigation panel. Category cross-links become pill navigation, homepage lead signals cover rulemaking, awards, legislation, and Florida counties, and dark-mode contrast is raised to WCAG AA. `/api/health` reports wave 8.
- Wave 7 raises the public briefing to a tighter civic layout: homepage lead signals, category KPI headers, stacked 390px award rows, Verified SAM.gov badges, richer Florida county briefings with Eastern Time stamps, and `/api/health` wave 7.
- Wave 6 frames the Florida county map above the desktop fold with a selected-county summary, adds awards quick-filter tabs and single-line as-of dates, shortens the 390px LIVE ACTIONS labels, draws Activity Velocity date ticks, and replaces account implementation copy. Search shows a result-count summary. `/api/health` reports wave 6.
- Wave 5 upgrades the awards table with a 3-column filter row, sortable columns, SAM.gov pills, and Eastern Time freshness. Florida county lookup covers all 67 counties, cities, and ZIP prefixes, with an inline SVG coverage map. LIVE ACTIONS stays unique and shows the headline on a 390px screen. Theme toggle uses one icon, the homepage proof metrics stay on one desktop row, and `/account` uses a two-column layout. `/api/health` reports wave 5.

## 2026-12-24

- Wave 4 fits the mobile header and freshness bar on a 390px screen, keeps one active nav underline per route, and replaces search lists with source-badged result cards. Account checkboxes, county lookup, `/briefs/feed.xml`, and `/api/health` report the current Wave 4 build.
- Wave 3 unifies the public shell: Briefing, Contracts & Awards, Rulemaking, Legislation, Florida Counties, Coverage, and Search on every page, with Start monitoring, a theme toggle, breadcrumbs, and a universal footer.
- The homepage is a daily briefing with KPI cards, an activity chart, priority actions, a clickable Florida county map, and export links. LIVE ACTIONS lists each record once.
- Florida county pages cover all 67 counties. Nine live counties show meeting records and official portals. The other 58 show statewide and federal coverage. County lookup accepts a name, city, or ZIP.
- Awards, coverage, status, bills, and widget pages pre-render published rows. Script-fallback notices are gone. CSV, JSON, RSS, and ICS links sit on the briefing, awards, counties, and feeds pages.
- Wave 2 adds free accounts, watchlists, saved searches, and alert preferences for rulemaking, awards, bills, and comment deadlines. Hosted sign-in uses Supabase when Pages env vars are set. Otherwise the same screens keep the account in the browser.
- Free, Pro, and Business plans follow datasets, jurisdictions, and history. The Plans page does not collect payment.
- Email alerts use free-tier delivery. SMS preferences can be saved. SMS alerts require an approved SMS provider.
- Wave 1 published 79 USAspending awards, 29 Florida place-of-performance rows, 69 SAM.gov entity links, 97 Florida county meetings across 9 live counties, and 58 counties with statewide and federal coverage only.
- The Wave 2 SQL migration is idempotent and stays unapplied until a reviewer runs it on the hosted project.
- Pretty paths such as `/search` no longer 301 back to `.html`, so Cloudflare Pages does not loop. The awards header stays on one row at 1440px.

## 2026-12-19

- Record pages already opened can be read offline, and the site can be installed from the browser.
- A browser extension highlights bill numbers and current officials and opens their record pages. It is packaged as a download, not published to a store.
- RSS, JSON Feed, and a comment-deadline calendar list the newest public federal records and link to each record page.
- Votes, rules, and open comment deadlines can be embedded, and each widget credits this site.
- Story pages count votes, bills, and official comment deadlines in the public feed. They do not predict outcomes.
- The home page shows a record-count grid, feed cards, and the newest federal actions, and record pages format timestamps and draw a vote bar when the source published the totals.
- Public pages now show a description and a canonical address, and unpublished forecast pages stay out of search results.
- Search finds a public bill, vote, executive order, or Federal Register document and opens its record page.
- Federal Register records can carry tariff tags and a jurisdiction, and the pipeline writes versioned CSV and JSON packages under `docs/data/v1/`.
- Collier and Lee County meeting collectors can be run on request. They stay out of the default scrape and off the public coverage map.
- Collier and Lee address lookup shows the county and Census legislative districts for a street address.
- Record pages for each federal bill, vote, executive order, and Federal Register document, with the source, the time recorded, and a link to the official document.
- Account signup stays off. The local account mock accepts only people 18 or older, and the site config names the hosted project.
- Saved access rules reject individual donor files and PACER, and a deletion removes the account while keeping an anonymous terms receipt. Text alerts are not sent.
- Signed-in search, saved searches, and API keys stay off. Donor names and private individuals are not indexed, and prices are not shown.
- Hosted account and tier adapters read the project URL and publishable key from the environment. Signup stays off, and the schema is not applied from the app.

## 2026-12-05

- The header name is GovWatcher, read from one site setting, and a federal spending page shows Treasury receipts, outlays, deficit, and debt, flagging when those components do not add up to the published totals.
- Contract and grant awards can be filtered by organization, agency, or NAICS sector, using USAspending totals. Individual recipients are not listed.
- A followed bill, agency, or keyword can be matched to an official change, with a plain-English line quoting what changed. The public pages are unchanged.
- Daily and weekly digests can list those changes. Forecast lines stay off, and no score or track record is published.
- Text alerts, once a provider exists, stay within 8 a.m. to 8 p.m. Eastern and local time and stop after three a day. Signup requires an 18+ confirmation. No messages are sent.
- Four federal and Florida bill records now keep a source link on every statement, status event, vote, and sponsor.
- Each official source now has a public license, attribution line, terms link, and a kill switch. Turning a source off removes its records from the published feeds.
- Legal page shells and footer slots are on the site. The counsel text is not published. An empty feed says "No records in this feed."
- Home, federal, status, and about have a skip link, and the corrections page keeps a prefilled report link. About no longer says a summary may be added later.
- Award pages name NAICS sectors, money pages carry the same footer slots as the other pages, and the old trades address is gone.
- Draft legal pages carry the Dec 5 counsel text and a DRAFT banner. The drafts are not in effect.
- A follow on a bill now matches the roll call that names that bill, and a special rule is no longer treated as the bill passing. The public pages are unchanged.
- Public pages use the light civic publication design: serif headlines, paper and ink colors, a ledger mark, and clearer cards, tables, and filters.
- Roll 339 and H.J.Res. 210 have record cards with the official source, an as-of date, a vote-total bar or bill path, and a light or dark embed skin.

## 2026-12-19

- Spending and awards pages keep their wide tables and check borders under the publication styles.
- Links in column headers stay light on the navy header so they remain readable.
- Skip links, the draft banner, and legal footer links keep their layout under the publication styles.
- Spending checks and award names stay full width, and row headers are no longer styled as column headers.
- Printed table header links stay black on white.
- The H.J.Res. 210 card shows the Dec 8 2026 Congress.gov action, plus the House and Senate votes those official rolls record. Vote bars keep a visible gap between totals.
- The alert database script can be run again without failing, and a signed-in account is limited to 25 follows. No messages are sent.
- The status page names a source that has not completed a run within its freshness window, and a coverage page lists each public source with its terms link and latest record date.
- When a federal record changes, or a kill switch removes it, the old and new field values are kept in a public revision history.
- Bill pages list federal and Florida bills with a plain-language summary, status, sponsors, votes, and a link to the official record. H.R. 997 shows the Congress.gov sponsor, House vote, and Senate action.
- Interest rates page shows the published Treasury average rates, SOFR, and the effective federal funds rate for the date on each row.
- Federal records are also filed by kind and month, using each record's official date. A record with no valid date is left out of those files.
- House and Senate roll-call pages show the official yea, nay, present, and not-voting counts for each party when the vote file includes that breakdown.
- Repository-only: added a versioned contract for Intel briefs and forecasts. The public site is unchanged.
- Repository-only: Intel briefs, the overnight federal digest, and the Auditor's lessons can be imported. They are not on the public site yet.
- Repository-only: named-bill odds, tariff and sanctions records, executive-order follow-ups, and topic notes can be imported. They are not on the public site yet.
- Briefs, the forecast ledger, trade orders, and executive-order pages are on the site and stay blank. The intel products flag is off. The site does not state a forecast track record.
- Federal Register items show the issuing agencies, the official comment and effective dates, and a Regulations.gov link when the Register publishes them. The deadline calendar uses those dates only, and the site name comes from the site config.
- No visible change. The trade-policy filter no longer uses a banned word.
