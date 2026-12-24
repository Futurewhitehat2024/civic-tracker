# Feed JSON schema

The static site reads these files. Scrapers should overwrite these files in place. Do not commit API keys or credentials next to them.

Each file is a JSON object:

| Field | Type | Meaning |
| --- | --- | --- |
| `updated` | string or `null` | ISO 8601 timestamp of the last successful write, or `null` if a scraper has never written the file. |
| `items` | array | Records. An empty array is valid and means there is nothing to show. |

Empty files committed in git:

```json
{
  "updated": null,
  "items": []
}
```

Dates inside items are ISO 8601 (`YYYY-MM-DD` or a full timestamp). URLs are absolute `http` or `https` links to the official record. The pages render text with `textContent` and only link URLs whose protocol is `http` or `https`.

## `federal.json`

Government actions: bills, floor votes, executive orders, and Federal Register documents.

Item fields:

| Field | Required | Type | Notes |
| --- | --- | --- | --- |
| `id` | yes | string | Stable id from the source, unique within the file. |
| `kind` | yes | string | One of `bill`, `vote`, `executive_order`, `federal_register`. |
| `title` | yes | string | Official title or short description. |
| `date` | yes | string | Action, vote, signing, or publication date. |
| `url` | yes | string | Official source page. |
| `source` | yes | string | Short source label, such as `Congress.gov` or `Federal Register`. |
| `summary` | no | string or `null` | Plain-text summary. Omit or `null` when the source has none. |
| `identifier` | no | string or `null` | Bill number, vote number, executive-order number, or Federal Register document number. |
| `chamber` | no | string or `null` | `house`, `senate`, or `null` for executive and register items. |
| `documentType` | no | string or `null` | Federal Register label such as `Rule`, `Proposed Rule`, `Notice`, `Executive Order`, or `Proclamation`. `null` for bills and votes. Notices live in `federal-notices.json`, which uses this same item shape. |
| `partyTallies` | no | object | Present on a vote only when the official file breaks the result down by party. Keys are party slugs. Each value counts `yea`, `nay`, `present`, and `notVoting`. Member names are not stored. Omitted when the file has no party breakdown. |
| `tags` | no | array of strings | Tariff topic tags on Federal Register documents and executive orders. Bills and votes stay untagged. |
| `jurisdiction` | no | object | `level` is `federal`, `state`, or `county`. Federal records use `state` and `countyFips` of `null`. |

`manifest.json` lists the versioned packages under `v1/`. Each package has a JSON file and a CSV file. The pipeline writes those files. They are not edited by hand.

## `counties.json`

County meeting records use the federal item shape plus `kind` `meeting` and a county `jurisdiction`. `county-coverage.json` lists Florida counties and whether a live meeting collector is published. These files stay off the public coverage map until a county is marked live.

Example item (not committed as data):

```json
{
  "id": "hr-1-119",
  "kind": "bill",
  "title": "Example Act",
  "date": "2026-01-15",
  "url": "https://www.congress.gov/bill/119th-congress/house-bill/1",
  "source": "Congress.gov",
  "summary": null,
  "identifier": "H.R. 1",
  "chamber": "house"
}
```

## `spending.json`

Treasury Fiscal Data figures. The same envelope (`updated`, `items`) as the other feeds.

| Field | Required | Type | Notes |
| --- | --- | --- | --- |
| `id` | yes | string | Stable id, unique within the file. Treasury rows use the `treasury-` prefix. |
| `kind` | yes | string | `debt`, `treasury-month`, or `reconciliation`. |
| `title` | yes | string | Row label. |
| `date` | yes | string | Statement or record date, `YYYY-MM-DD`. |
| `url` | yes | string | Official dataset page. |
| `source` | yes | string | `Treasury Fiscal Data`. |
| `asOf` | yes | string | Date the source row was current. |
| `amount` | debt | string | Dollars with cents. |
| `unit` | debt | string | `USD`. |
| `fiscalYear` | month, some checks | string | Four-digit fiscal year. |
| `receipts`, `outlays`, `deficit` | month | string | Dollars with cents. A negative deficit is a surplus. |
| `check` | reconciliation | string | `debt-components`, `month-identity`, `year-to-date`, `year-to-date-receipts`, or `year-to-date-deficit`. |
| `matched` | reconciliation | boolean | True when the components are within one dollar of the published total. |
| `expected`, `actual`, `difference` | reconciliation | string | Dollars with cents. Difference is components minus the published total. |
| `summary` | no | string | What the row is comparing. |

## `status.json`

One item per scraper.

| Field | Required | Type | Notes |
| --- | --- | --- | --- |
| `id` | yes | string | Stable scraper id, for example `congress-bills`. |
| `name` | yes | string | Short label shown on the status page. |
| `lastRun` | yes | string or `null` | ISO 8601 time the scraper last finished, or `null` if it has never finished. |
| `records` | yes | number | Records collected on the last run. Use `0` when there were none. |
| `errors` | yes | array of strings | Error messages from the last run. Use `[]` when the run was clean. |
| `enabled` | no | boolean | `false` when the source kill switch is off. Omitted means the source is enabled. |
| `stale` | no | boolean | `true` when an enabled source has not completed a run inside `staleAfterHours`. |
| `staleAfterHours` | no | number | Freshness window copied from the source registry. |
| `alarm` | no | string or `null` | Plain-language freshness note. `null` when the source is current or turned off. |
| `latestRecordDate` | no | string or `null` | Newest official record date owned by this source. `null` when no record has a date. |
| `recordCount` | no | number | Records currently owned by this source. |

Example item (not committed as data):

```json
{
  "id": "congress-bills",
  "name": "Congress.gov bills",
  "lastRun": "2026-03-01T12:00:00Z",
  "records": 40,
  "errors": []
}
```

## `coverage.json`

Public freshness map. One `sources` entry per public registry source. Trade-only sources and county-only sources are not listed. `latestRecordDate` is the newest `date` on a record that source owns, or `null` when the feed has no dated record.

| Field | Required | Type | Notes |
| --- | --- | --- | --- |
| `updated` | yes | string or `null` | When this map was written. |
| `sources` | yes | array | One object per public source. |

Each source object copies `id`, `name`, `license`, `attribution`, `termsUrl`, `sourceUrl`, `enabled`, `lastRun`, `lastUpdated`, `latestRecordDate`, `recordCount`, `stale`, `staleAfterHours`, `alarm`, and `kinds` from the registry and the current feeds.

## `revisions/index.json`

Public trust layer for federal records. `items` lists each record that has changed since revision history started. The `path` field points at `revisions/records/<id>.json`, whose `revisions` array has `action` (`added`, `changed`, or `removed`), `hash`, `previousHash`, and `fields` with the previous and next value of each changed field. An identical republish does not add a revision.

## Monthly shards and the feed envelope

`shards/<kind>/<YYYY-MM>.json` uses schema `govwatcher.feed.v1`. The month is the record's official `date`. Kinds are `bill`, `vote`, `executive_order`, and `federal_register`. The envelope is an object with `schema`, `kind`, `updated`, `source` (`id`, `name`, `attribution`, `termsUrl`, `asOf`), and `items`. Each item keeps `id`, `kind`, `title`, `date`, `url`, and `source`. The same envelope is the layout for any later official series file. This pipeline does not fill a series the source did not publish.

## Deadlines

`deadlines.json` uses the same envelope with `kind` `deadlines`. An item exists only when a Federal Register record has an official `commentsCloseOn` (`comment_due`, `dateSource` `comments_close_on`) or `effectiveOn` (`effective`, `dateSource` `effective_on`). `deadlines.ics` is the same list as a calendar. `hooks/deadlines.json` repeats those items for an alerts consumer: `hook` is `official.deadlines`, `version` is `1`, and every item has `official: true`. This file does not send messages. Optional `agencies`, `agencyTags`, and `regulationsGovUrl` are copied from the Register. `regulationsGovUrl` is the Register's regulations.gov URL. A docket id alone is not turned into a link.
