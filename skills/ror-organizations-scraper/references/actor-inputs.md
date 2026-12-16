# Actor input reference

Runtime keys read by the deployed Actor `benthepythondev/ror-organizations-scraper` (build 1.0.3, checked 2026-12-16). Both keys are optional and empty input `{}` falls back to the defaults.

| Key | Type | Schema default | Prefill | Limits | Meaning |
| --- | --- | --- | --- | --- | --- |
| `query` | string | `"stanford"` | `"stanford"` | none | Keyword sent to the ROR API `query` parameter. ROR matches name keywords, acronyms, aliases and (upstream) non-ROR identifiers such as GRID, ISNI and Crossref Funder IDs. |
| `maxResults` | integer | `25` | `10` | 1 to 1,000 | Row cap applied to page 1 of the ROR API response. The Actor requests one page, so at most 20 rows are returned. |

## Runtime behavior

- The Actor sends `GET https://api.ror.org/organizations?query=<url-encoded>&page=1` with `User-Agent: Mozilla/5.0 (compatible; ApifyDataConnector/1.0)` and `Accept: application/json,*/*`.
- `query` is HTML-cleaned and whitespace-collapsed. An empty string falls back to `"stanford"`; a whitespace-only string cleans to empty, the request gets `query=`, and ROR returns 0 items (verified 2026-12-16).
- `maxResults` slices the items list from page 1 (`items[:maxResults]`). The schema rejects values outside 1 to 1,000 before the run starts with HTTP 400 `invalid-input` (`Field input.maxResults must be <= 1000`). Because the ROR API page holds at most 20 items, values above 20 add nothing.
- Requests use a 60 second timeout and up to 3 attempts with 2, 4 and 6 second backoff. Non-200 responses and request errors are logged as warnings.
- If all attempts fail, the run still finishes successfully with an empty dataset. Check run logs when rows are expected.
- The Actor does not expose ROR API `filter` parameters (country, type, status) or `all_status`. By default ROR returns active records only. Country, type and domain filtering in the bundled script runs locally on the returned page.
- The Actor runs with limited permissions. Only your Apify API token is needed; the ROR API needs no key or registration.

## Placement rules

Put `query` and `maxResults` in the JSON body. Put `timeout`, `maxTotalChargeUsd` and `memory` in the URL query string of `run-sync-get-dataset-items`. The minimum working `maxTotalChargeUsd` on the Free plan is one row plus the start event, `$0.00255`; a lower cap fails before the run with HTTP 400 `max-items-must-be-greater-than-zero`.

## Pricing events (Free plan, 512 MB)

| Event | Price USD | Notes |
| --- | --- | --- |
| `apify-actor-start` | `0.00005` | One event at 512 MB (one event per GB, minimum one) |
| `apify-default-dataset-item` | `0.0025` | Primary event, charged per pushed row |

Paid-plan discounts from the live Actor pricing on 2026-12-16: start event `$0.000045` Bronze, `$0.0000425` Silver, `$0.00004` Gold, Platinum and Diamond; result `$0.00225` Bronze, `$0.002125` Silver, `$0.002` Gold, Platinum and Diamond.
