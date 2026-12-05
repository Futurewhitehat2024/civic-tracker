# Intel import contract 1.0.0

`govwatcher-intel-import` / `schema_version` `1.0.0`.

This is the file contract between the Intel daily pipeline and this site. The site name is the single value in `docs/js/config.js`. Intel may write these JSON documents directly. Until that pipeline writes them, `scripts/intel_import` builds the same documents from the current ledger, briefs, and data notes. Every document must validate against the schema of the same name in `content/intel/schemas/`.

The forecast ledger page stays off unless `intelProducts` is `true` in `docs/js/flags.js`. The shipped value is `false`. Aggregate accuracy figures are computed for tests only. The site does not state a track record, a mean score, or a hit rate.

## Rules that apply to every document

- Facts, inferences, forecasts, and world context use different `label` values: `fact`, `inference`, `forecast`, `context`, `auditor`, `summary`, `source_status`.
- The scored probability is the first value saved. Later values belong in `revisions` and are not used for Brier or calibration.
- The Auditor's verdict is the official grade. A Forecaster self-grade may be shown beside it. A disagreement is flagged, not overwritten.
- Prediction windows are `America/New_York` unless the item says otherwise.
- Do not include prediction-market comparisons, buy or sell calls, congressional stock-trade filings, or any mention of a private business.
- A missing later document is not evidence about compliance. Executive-order rows say `no_later_official_item_found` when this feed has no later official item that cites the order.
- Every official record keeps its source link and as-of date. Analysis text is labeled as imported Intel writing, which may include automated drafting. It is not a government record and it is not legal or financial advice.
- Invent nothing. If a source does not contain the fact, leave the field empty.

## Documents

| Schema | What it is |
| --- | --- |
| `ledger` | One row per tracked forecast. `items[].label` is `forecast`. |
| `calibration` | Counts, mean Brier, category means, and five probability buckets, computed from `ledger`. |
| `brief` | One daily or weekly brief. |
| `brief_index` | Archive list for the brief pages and RSS. |
| `digest` | Overnight federal "what changed" note. |
| `lessons` | Auditor lessons for the accuracy page. |
| `bill_watch` | Named bills joined to ledger odds and to Clerk/LIS close-vote and cloture flags. |
| `trade_watch` | Tariffs, sanctions, and international trade orders. Not congressional stock trades. |
| `eo_tracker` | Executive orders and later official documents that cite them. |
| `topics` | Topic pages framed as general information. |
| `world_context` | Context cards. Not official U.S. records. |
| `monthly_reports` | Monthly sourced report archive. No buy or sell calls. |
| `methodology` | How a forecast is scored and resolved. |

## Ledger item

Required: `audit_id`, `claim`, `category`, `probability` (0 to 1), `made_on`, `resolve_by`, `verdict` (`open`, `YES`, `NO`, `void`), `label`.

`brier` is `(outcome - probability)^2` where YES is 1 and NO is 0. Open and void rows have `brier: null`.

`source_ids` may contain Forecaster ids (`F-YYYY-MM-DD-NN`) and connect-the-dots ids (`CTD-YYYY-MM-DD-NN`). Filesystem paths are not public ids.

## Calibration buckets

Lower bound inclusive, upper bound exclusive, except `80-100`, which includes 100. The overall mean for the 4 Dec 2026 ledger is **0.2846** (33 resolved). Category means use half-up rounding to 4 decimals. The tech/AI exact mean is 0.30585, which is 0.3059 under that rule.

## Outside this contract

This stream does not add accounts, an age gate, donor names, a people search, text alerts, prices, or an arbitration clause. Legal pages are owned elsewhere. Congressional stock-trade filings are not read or shown.

## Hooks for other streams

This contract does not send alerts, build a calendar, draw a rates chart, or serve an API.

- WS-3 can read `resolve_by` for a deadline calendar.
- WS-4 can serve the documents above once an API exists. Stock-trade filings are not in these documents.
- WS-5 can subscribe to `forecast.resolved` (`audit_id`, `verdict`, `evidence_url`) and `digest.ready` (`id`). Nothing is sent from this importer.
- WS-7 owns rate and FRED charts. Briefs may quote a figure that was already in the written brief. They do not add a rates dashboard.

## What the current importer reads

- `audit/ledger.json`
- `audit/lessons.md` and `audit/calibration.md` (the numbers are recomputed from the ledger; the markdown is the prose)
- `audit/daily/*.md`
- `briefs/*-brief.md`
- `data/data-*.md`
- The site's `docs/data/federal.json` for official bill, vote, executive-order, and Federal Register joins

`ideas.md` item 8 is dropped. This importer does not read stock-trade filings.
