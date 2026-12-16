# ROR Organizations Scraper: Agent Skill (SKILL.md) for coding agents

ROR Organizations Scraper is an Apify Actor that searches the Research Organization Registry (ROR) and returns one structured JSON row per organization. This repository packages it as a portable agent skill (`skills/ror-organizations-scraper/SKILL.md`) so Claude Code, Cursor, Codex, Gemini CLI and other agents that load Agent Skills can look up universities, research institutes, hospitals and funders and return canonical ROR IDs without writing ROR API request code.

The skill explains when to use the Actor, the two input keys it reads, what each run costs, and the limits verified against live runs on 2026-12-16. The bundled Python script uses only the standard library, validates inputs, prints the exact request and charge cap with `--dry-run`, calls the Apify REST API, filters returned rows locally and prints or saves JSON rows.

Last verified: 2026-12-16 against Actor build 1.0.3.

## Install

```bash
npx skills add benthepythondev00/ror-organizations-scraper-skill --skill ror-organizations-scraper -y
```

Requires an Apify API token in `APIFY_TOKEN` (or the Apify CLI sign-in) for live runs. A dry run needs no token. The ROR API needs no key or registration.

## Quick start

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

Filter returned rows locally without extra Actor cost:

```bash
python3 skills/ror-organizations-scraper/scripts/query_ror.py \
  --query "Stanford University" --max-results 20 \
  --country US --type education --has-domain
```

The Actor charges `$0.0025` per row saved plus a `$0.00005` Actor Start event on the Apify Free plan at 512 MB (`$2.50` per 1,000 results; paid plans go lower, to `$0.002` per row on Gold and above). Because one run reads page 1 of the ROR API only, it returns at most 20 rows. The worst-case Free cap is `min(maxResults, 20) * $0.0025 + $0.00005`: `$0.01255` for 5 rows, `$0.02505` for 10 rows and `$0.05005` for 20 or more. State the estimate before the first paid run and keep the `maxTotalChargeUsd` cap. Full pricing is on the [ROR Organizations Scraper Actor page](https://apify.com/benthepythondev/ror-organizations-scraper).

## What is inside

| File | Contents |
| --- | --- |
| [skills/ror-organizations-scraper/SKILL.md](skills/ror-organizations-scraper/SKILL.md) | Skill instructions with YAML frontmatter (`name`, `description`) and progressive disclosure to references. |
| [skills/ror-organizations-scraper/scripts/query_ror.py](skills/ror-organizations-scraper/scripts/query_ror.py) | Standard-library CLI: validates `query` and `maxResults`, estimates cost, enforces a charge cap, calls the Apify REST API and applies local country, type and domain filters. |
| [skills/ror-organizations-scraper/references/actor-inputs.md](skills/ror-organizations-scraper/references/actor-inputs.md) | Input keys, defaults, platform validation, retries, failure behavior and tiered pricing events. |
| [skills/ror-organizations-scraper/references/output-fields.md](skills/ror-organizations-scraper/references/output-fields.md) | All 9 output fields with upstream paths, live sample rows, value quirks and unmapped fields. |
| [skills/ror-organizations-scraper/references/ror-api.md](skills/ror-organizations-scraper/references/ror-api.md) | ROR REST API endpoint, parameters, schema 2.1 fields, page size, rate limit, license and data dump. |
| [skills/ror-organizations-scraper/examples/input-default.json](skills/ror-organizations-scraper/examples/input-default.json) | Runnable Actor input. |
| [skills/ror-organizations-scraper/examples/real-sample-output.json](skills/ror-organizations-scraper/examples/real-sample-output.json) | The first row returned by a live Actor run on 2026-12-16. |
| [scripts/generate_snapshot.py](scripts/generate_snapshot.py) | Refreshes `data/actor.json` from the public Apify Store API and fails on drift with `--check`. |
| [scripts/make_sample.py](scripts/make_sample.py) | Rebuilds or checks the sample row from the public ROR endpoint. |
| [tests/test_skill.py](tests/test_skill.py) | Offline checks for frontmatter, prose hygiene, documented limits, script validation, cost caps, local filters, dry-run CLI, snapshot consistency, sample mapping and prohibited links. |

## Data source and limits

The Actor calls the public ROR endpoint `https://api.ror.org/organizations?query={query}&page=1`. ROR requires no registration or API key and documents a rate limit of 2,000 requests per 5 minutes per IP address. ROR registry metadata is released under Creative Commons CC0 1.0 Universal.

Behaviors worth knowing before you rely on a result:

- **One run returns at most 20 rows.** The input schema accepts `maxResults` from 1 to 1,000, but the Actor reads page 1 of the ROR API only and one page holds 20 items. A live `{"query":"university","maxResults":1000}` run on 2026-12-16 returned 20 rows in 3.1 seconds. A `stanford` query matched 16 organizations, so the schema default of 25 returns 16 rows. For more, use the paginated ROR API (capped at 10,000 records) or the monthly CC0 data dump on Zenodo.
- **`name` is the first upstream name, not guaranteed the display label.** In the live `stanford` run, the first row had `name` `"Center on Philanthropy and Civil Society"` (an alias) while its `ror_display` label `"Stanford Center on Philanthropy and Civil Society"` sat at `names[2]`. The Stanford University row had `name` `"Leland Stanford Junior University"` with `"Stanford University"` in `names`. Match on `ror_id` or scan every entry in `names`.
- **`names` keeps upstream order, is capped at 8 entries and drops type tags.** Aliases, acronyms and labels are plain strings in one list.
- **External identifiers are not returned.** The Store description mentions external identifiers, but rows have no `external_ids`; GRID, ISNI, Wikidata and FundRef IDs from the upstream record are unmapped. `status`, `established`, `admin`, full location data and `relationships` are also not mapped.
- **`domains` can be empty and `links` mixes websites and Wikipedia.** The `Stanford Medicine` row in the live run had `domains: []` and two links (hospital website and Wikipedia). `country_code` comes from the first location and can be null.
- **Query handling.** An empty string falls back to the default `stanford`; a whitespace-only query cleans to empty and returned 0 rows in a live test. A query with no matches returns an empty dataset and a successful run.
- **Upstream failures finish as empty runs.** The Actor retries up to 3 times and then logs a warning and writes an empty dataset instead of failing the run. Check run logs if rows are expected.
- **Invalid input stops before running.** `maxResults` 0 or 1,001 returns HTTP 400 before any charge. A `maxTotalChargeUsd` below one row plus the start event (`$0.00255` on Free) is also rejected with HTTP 400 `max-items-must-be-greater-than-zero`.

## FAQ

### What does the ROR Organizations Scraper return?

One JSON row per matching organization with 9 fields: `ror_id`, `name`, `names`, `types`, `domains`, `links`, `country_code`, `source` and `search`. `ror_id` is the canonical persistent identifier URI such as `https://ror.org/00f54p054`. `types` holds one or more ROR organization types, and `country_code` is the two-letter ISO 3166-1 code from the first location. The skill includes a real row from a live run in `examples/real-sample-output.json`.

### How do I find the ROR ID for a university?

Run the bundled script with the university name as `--query`, for example:

```bash
python3 skills/ror-organizations-scraper/scripts/query_ror.py \
  --query "Stanford University" --max-results 5
```

Then pick the row whose `names` list or official display name matches, and keep its `ror_id`. Do not match on `name` alone, because upstream order can put an alias first. For example, the live `stanford` run returned Stanford University as `https://ror.org/00f54p054` with `name` `"Leland Stanford Junior University"` and `"Stanford University"` in `names`.

### Does ROR Organizations Scraper return GRID, ISNI or Wikidata IDs?

No. The Store description mentions external identifiers, but the deployed Actor maps only `ror_id`, `name`, `names`, `types`, `domains`, `links`, `country_code`, `source` and `search`. ROR records carry `external_ids` upstream, but the Actor does not extract them. Query the ROR API directly or use the CC0 data dump when you need those identifiers.

### How many organizations can one run return?

At most 20, regardless of `maxResults`. The Actor requests page 1 only, and the ROR API page size is 20 items. Use the paginated ROR API for up to 10,000 records or the monthly Zenodo data dump for the full registry.

### What does a run cost?

On the Apify Free plan, `$0.0025` per pushed row plus a `$0.00005` Actor Start event at 512 MB. Five rows cost `$0.01255`, 10 rows cost `$0.02505`, and 20 rows cost `$0.05005`. A query with zero matches costs `$0.00005`. Paid plans pay less per row and per start event. The bundled script computes a `maxTotalChargeUsd` cap from the requested row count.

### Does the ROR API require an API key or registration?

No. The ROR API is public and keyless, with a documented limit of 2,000 requests per 5 minutes per IP address. You only need an Apify API token to run the Actor. ROR registry data is CC0 1.0 Universal.

### What happens when a query matches no organization?

The run finishes successfully with 0 dataset rows and is charged the `$0.00005` start event only. The same happens if every upstream request fails, because the Actor logs a warning and writes an empty dataset rather than failing the run, so check run logs when rows are expected.

## Verify locally

```bash
python3 -m unittest discover -s tests -v
python3 scripts/generate_snapshot.py --check
python3 scripts/make_sample.py --check
```

The test suite is offline. `generate_snapshot.py --check` calls the public Apify Store API and confirms the committed metadata still matches the live Actor. `make_sample.py --check` calls the public ROR endpoint and confirms the sample row still matches the first `stanford` result.

## Attribution and live product

Built and maintained by Ben ([benthepythondev on Apify](https://apify.com/benthepythondev)). Run the Actor, read pricing, or connect it through MCP:

- Actor page: https://apify.com/benthepythondev/ror-organizations-scraper
- MCP endpoint: https://mcp.apify.com/?tools=benthepythondev/ror-organizations-scraper
- Markdown twin: https://apify.com/benthepythondev/ror-organizations-scraper.md

Related Apify Actors: [OpenAlex Institutions Scraper](https://apify.com/benthepythondev/openalex-institutions-scraper), [OpenAlex Authors Scraper](https://apify.com/benthepythondev/openalex-authors-scraper), [Crossref Papers Scraper](https://apify.com/benthepythondev/crossref-papers-scraper), [ORCID Researchers Scraper](https://apify.com/benthepythondev/orcid-researchers-scraper), [PubMed Scraper](https://apify.com/benthepythondev/pubmed-scraper).

## License

MIT for the skill package and scripts. ROR registry metadata is public under Creative Commons CC0 1.0 Universal. This Actor and skill package are independent projects maintained by `benthepythondev`, not products of or endorsed by the Research Organization Registry.
