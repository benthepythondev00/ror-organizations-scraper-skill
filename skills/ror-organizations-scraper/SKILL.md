---
name: ror-organizations-scraper
description: Search the Research Organization Registry (ROR) for universities, research institutes, hospitals, funders and other research organizations through the ROR Organizations Scraper Apify Actor. Returns structured JSON rows with ror_id, name, names, types, domains, links, country_code, source and search for affiliation normalization, academic CRM enrichment, institution lookup and directory building. No ROR API key is required.
---

# ROR Organizations Scraper

## What this skill does

ROR Organizations Scraper reads the public [ROR REST API](https://api.ror.org/organizations?query=stanford&page=1) through the [ROR Organizations Scraper Apify Actor](https://apify.com/benthepythondev/ror-organizations-scraper) and returns one structured JSON row per organization: canonical ROR ID, names, organization types, web domains, links and ISO country code. The registry covers universities, research institutes, hospitals, funders, facilities, nonprofits, government bodies and companies.

Use this skill when a task asks for an organization's ROR ID, a keyword list of universities or research institutes, or a clean join key for affiliation records across Crossref, OpenAlex, ORCID and grant data. The Actor sends one ROR API query per call and reads page 1 only, so one run returns at most 20 rows. Read [Verified limits and traps](#verified-limits-and-traps) before treating a result as complete.

## Output fields

| Field | Type | Meaning | Example |
| --- | --- | --- | --- |
| `ror_id` | string | Canonical ROR identifier URI | `"https://ror.org/00f54p054"` |
| `name` | string | First value in the upstream `names` list | `"Leland Stanford Junior University"` |
| `names` | string list | Up to 8 names, acronyms, aliases and labels in upstream order | `["Leland Stanford Junior University", "SU", "Stanford University", "Universidad Stanford"]` |
| `types` | string list | ROR organization types | `["education", "funder"]` |
| `domains` | string list | Official web domains, empty array when none | `["stanford.edu"]` |
| `links` | string list | Website and Wikipedia URLs | `["https://www.stanford.edu", "http://en.wikipedia.org/wiki/Stanford_University"]` |
| `country_code` | string or null | Two-letter ISO 3166-1 country code from the first location | `"US"` |
| `source` | string | Always `ROR Organizations` | `"ROR Organizations"` |
| `search` | string | Query submitted to the Actor | `"stanford"` |

Full field mapping, upstream paths and unmapped fields are in [references/output-fields.md](references/output-fields.md).

## Setup

1. Get an Apify API token from [Apify Console](https://console.apify.com/account/integrations) and export it as `APIFY_TOKEN`, or sign in with the Apify CLI (`apify login`).
2. Install this skill:

```bash
npx skills add benthepythondev00/ror-organizations-scraper-skill --skill ror-organizations-scraper -y
```

3. Or connect to the Actor directly through the Apify MCP server:

`https://mcp.apify.com/?tools=benthepythondev/ror-organizations-scraper`

No ROR API key or registration is needed. Only your Apify token is required to run the Actor.

## Cost rule

The Actor charges `$0.0025` per row saved to the dataset on the Apify Free plan (`$2.50` per 1,000 results) plus a `$0.00005` Actor Start event at the default 512 MB memory. Paid plans pay less per row: `$0.00225` on Bronze, `$0.002125` on Silver, `$0.002` on Gold, Platinum and Diamond, with start events from `$0.000045` down to `$0.00004`.

Only pushed rows are billed. Because the Actor reads page 1 of the ROR API only, one run returns at most 20 rows. The worst-case Free plan cost is `min(maxResults, 20) * $0.0025 + $0.00005`: `$0.00255` for 1 row, `$0.01255` for 5 rows, `$0.02505` for 10 rows and `$0.05005` for 20 or more. A query with zero matches costs `$0.00005` (start event only). State the worst-case estimate before the first paid run and cap the call with `maxTotalChargeUsd`. The cap must cover at least one row plus the start event on Free (`$0.00255`); a lower cap is rejected with HTTP 400 `max-items-must-be-greater-than-zero`. The bundled script computes the cap automatically and accepts `--max-charge-usd`.

## Verified limits and traps

These behaviors were checked live against the Actor, its runs and `api.ror.org` on 2026-12-16:

1. **One run returns at most 20 rows.** `maxResults` accepts 1 to 1,000 in the input schema, and out-of-range values are rejected before a run starts with HTTP 400 `invalid-input` (field `input.maxResults`). The Actor requests `page=1` only, and the ROR API page holds 20 items. A live run with `{"query":"university","maxResults":1000}` returned 20 rows in 3.1 seconds. The query `stanford` matched 16 organizations, so `maxResults: 25` returns 16 rows. For deeper results use the paginated ROR API or the CC0 data dump; the API caps at 10,000 records across pages.
2. **`name` is the first upstream name, not guaranteed the display label.** In the live `stanford` run, row 1 had `name` `"Center on Philanthropy and Civil Society"` (an alias), while the `ror_display` label `"Stanford Center on Philanthropy and Civil Society"` sat at `names[2]`. The Stanford University row had `name` `"Leland Stanford Junior University"` with `"Stanford University"` as a separate entry in `names`. Match on `ror_id` or inspect every entry in `names`.
3. **`names` keeps upstream order, is capped at 8 entries and drops types.** Aliases, acronyms, localized labels and the display label are mixed together as plain strings, so you cannot tell `ror_display` from `alias` in the row.
4. **No external identifiers are returned.** The Store description mentions external identifiers, but rows contain no `external_ids`; GRID, ISNI, Wikidata and FundRef IDs from the upstream record are not mapped. Also unmapped: `status`, `established`, `admin`, detailed location fields (city, subdivision, latitude, longitude) and `relationships`.
5. **`domains` can be empty and `links` mixes websites and Wikipedia.** The live `Stanford Medicine` row had `domains: []` and `links: ["https://med.stanford.edu", "https://en.wikipedia.org/wiki/Stanford_University_Medical_Center"]`. `country_code` comes from the first location and can be null when upstream has no location.
6. **Query handling.** The schema default and Actor fallback query is `stanford`. A whitespace-only query cleans to empty, the Actor sends an empty `query`, and the live run returned 0 rows. A query with no matches (`zzzznotarealorg`) returned an empty dataset and a successful run.
7. **Upstream failures still finish as empty runs.** The Actor retries a request up to 3 times with 2, 4 and 6 second backoff. If every attempt fails, it logs a warning and finishes with an empty dataset instead of failing the run. If rows are expected but none arrive, check the run log before concluding there are no matches.
8. **ROR API limits and license.** No registration or API key; rate limit is 2,000 requests per 5 minutes per IP address. ROR registry metadata is released under Creative Commons CC0 1.0 Universal. The full registry is published monthly as a Zenodo data dump; the API alone cannot retrieve all records.

## Quick start with the bundled script

The script uses only the Python standard library.

```bash
export APIFY_TOKEN=...
python3 skills/ror-organizations-scraper/scripts/query_ror.py \
  --query "University of Toronto" --max-results 5
```

Preview the exact request and cost cap without spending:

```bash
python3 skills/ror-organizations-scraper/scripts/query_ror.py \
  --query "University of Toronto" --max-results 5 --dry-run
```

Filter returned rows locally with no extra Actor cost:

```bash
python3 skills/ror-organizations-scraper/scripts/query_ror.py \
  --query "Stanford University" --max-results 20 \
  --country US --type education --has-domain
```

Useful flags: `--query` (default `stanford`), `--max-results` (1 to 1000, default 10; the Actor returns at most 20), `--country` (ISO 3166-1 alpha-2 local filter), `--type` (`education`, `healthcare`, `facility`, `funder`, `nonprofit`, `government`, `company`), `--has-domain`, `--dry-run`, `--max-charge-usd`, `--timeout 300`, `--output rows.json`, `--token`. Run `--help` for the full list. Local filters only inspect the rows returned by the paid call and cannot recover rows the single page did not fetch.

## Actor inputs

The Actor reads two optional keys (see [references/actor-inputs.md](references/actor-inputs.md)):

| Key | Type | Default | Notes |
| --- | --- | --- | --- |
| `query` | string | `"stanford"` | Keyword sent to ROR `query`; matches names, aliases and acronyms. Whitespace-only input returns no rows. |
| `maxResults` | integer | `25` | 1 to 1,000; slices page 1 and returns at most 20 rows per run |

Direct synchronous API example:

```bash
curl -sS -X POST \
  "https://api.apify.com/v2/acts/benthepythondev~ror-organizations-scraper/run-sync-get-dataset-items?timeout=300&maxTotalChargeUsd=0.01255&memory=512" \
  -H "Authorization: Bearer $APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query":"University of Toronto","maxResults":5}'
```

The `maxTotalChargeUsd` and `memory` values go in the URL query string, never in the JSON body. See [references/ror-api.md](references/ror-api.md) for the upstream endpoint, response shape and licensing.

## Workflow

1. Pick a short, distinctive `query` (official name or acronym). The ROR API search matches names, aliases and acronyms, not addresses or arbitrary profile text.
2. Decide how many rows you need, remembering one run returns at most 20. Run with `--dry-run`, then run with the cap set.
3. Join and deduplicate on `ror_id`. Check `names` (not only `name`) when matching a person or paper affiliation.
4. Apply country, type or domain filters in the bundled script when needed, and note that filters apply to the returned page only.
5. For monitoring, save an Apify Task with the same input and compare rows by `ror_id`. If the row count drops unexpectedly to zero, check the run log for the upstream warning.

## References

- [references/actor-inputs.md](references/actor-inputs.md): input keys, defaults, validation, retries, permissions and cost caps.
- [references/output-fields.md](references/output-fields.md): all 9 output fields with upstream paths, a live sample row and unmapped upstream fields.
- [references/ror-api.md](references/ror-api.md): the ROR REST API endpoint, page size, rate limit, license, data dump and reuse notes.
- [examples/input-default.json](examples/input-default.json): runnable Actor input.
- [examples/real-sample-output.json](examples/real-sample-output.json): the first row returned by a live Actor run on 2026-12-16.

## Attribution

Built by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Live Actor, pricing and input schema: [ROR Organizations Scraper on Apify](https://apify.com/benthepythondev/ror-organizations-scraper). Related Apify Actors: [OpenAlex Institutions Scraper](https://apify.com/benthepythondev/openalex-institutions-scraper), [OpenAlex Authors Scraper](https://apify.com/benthepythondev/openalex-authors-scraper), [Crossref Papers Scraper](https://apify.com/benthepythondev/crossref-papers-scraper), [ORCID Researchers Scraper](https://apify.com/benthepythondev/orcid-researchers-scraper), [PubMed Scraper](https://apify.com/benthepythondev/pubmed-scraper).
