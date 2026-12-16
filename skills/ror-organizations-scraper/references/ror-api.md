# ROR REST API reference

The Actor wraps one public endpoint from the Research Organization Registry (ROR), operated by the nonprofit ROR initiative.

## Endpoint used by the Actor

`GET https://api.ror.org/organizations?query=<url-encoded>&page=1`

ROR documentation also lists `https://api.ror.org/v2/organizations`; the Actor calls the `/organizations` path and received HTTP 200 with the schema 2.1 response on 2026-12-16. The Actor does not send a `filter` or `all_status` parameter.

## Query parameters the Actor does not use

ROR documents three main parameters:

- `query`: name keywords or non-ROR identifiers (GRID, ISNI, Wikidata, Crossref Funder ID). Recommended for user-facing lookup.
- `advanced_query`: matching by creation or modification date, domain, website, Wikipedia page or relationship.
- `affiliation`: matching unstructured affiliation strings to ROR IDs.

Additional parameters: `filter` (location, organization type, record status), `all_status` (include inactive and withdrawn records; active only by default), and `page` (actor always sends `page=1`).

## Response shape (verified 2026-12-16)

Top-level keys of a `query=stanford&page=1` response:

| Key | Type | Meaning |
| --- | --- | --- |
| `number_of_results` | integer | Total matches across all pages (16 for `stanford`, 15,994 for `university`) |
| `time_taken` | integer | Upstream server timing field |
| `items` | array | Organization records on this page, at most 20 |
| `meta` | object | Facets: `types`, `countries`, `continents`, `statuses` with counts |

Each item in schema 2.1 can contain:

- `id`: ROR URI (`https://ror.org/...`)
- `names`: array of `{lang, types, value}`; `types` include `ror_display`, `label`, `alias` and `acronym`
- `types`: array of organization type strings
- `domains`: array of domain strings
- `links`: array of `{type, value}` such as website and Wikipedia
- `locations`: array of `{geonames_details, geonames_id}` with country, subdivision, continent and coordinates
- `external_ids`: array of `{all, preferred, type}` for identifiers such as `fundref`, `grid`, `isni`, `wikidata`
- `established`: integer year or null
- `status`: record status (`active` by default)
- `relationships`: parent, child, predecessor and successor links
- `admin`: `created` and `last_modified` dates and schema version

The Actor maps only `id`, `names[].value`, `types`, `domains`, `links[].value` and the first location's `country_code`; see [output-fields.md](output-fields.md).

## Page size and retrieval limits

- One page returns at most 20 items (verified: `query=university&page=1` returned 20 items with `number_of_results` 15,994).
- The API allows retrieving at most 10,000 records in total; ROR documentation states that the full registry (120,000+ records in the docs) cannot be retrieved through the API alone.
- The full registry is published monthly as a JSON and CSV data dump on Zenodo (DOI `10.5281/zenodo.6347574`).
- The Actor reads page 1 only, so it returns at most 20 rows even when `maxResults` is 1,000.

## Rate limits and registration

No registration or API key is required. ROR documents a maximum of 2,000 requests per 5 minutes per IP address and notes heavier traffic around midnight UTC. If more throughput is needed, ROR recommends running the API locally from its open-source repository.

## License

ROR registry metadata is released under Creative Commons CC0 1.0 Universal Public Domain Dedication. Attribution is not required by the license, but crediting the Research Organization Registry is good practice. This Actor and skill package are independent projects maintained by `benthepythondev`, not products of or endorsed by ROR.
