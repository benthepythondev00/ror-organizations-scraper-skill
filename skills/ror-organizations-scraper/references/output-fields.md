# Output fields

The Actor pushes one flat JSON object per organization to the default dataset. Field set and order come from `parse()` in the deployed Actor source (build 1.0.3, checked live on 2026-12-16).

| Field | Type | Upstream source | Notes |
| --- | --- | --- | --- |
| `ror_id` | string | `item.id` | Canonical ROR identifier URI, for example `https://ror.org/00f54p054` |
| `name` | string or null | `item.names[0].value` | First name in upstream order. Not guaranteed to be the `ror_display` label. |
| `names` | string list | `item.names[*].value` | Up to 8 entries in upstream order; type tags (`ror_display`, `label`, `alias`, `acronym`) are dropped |
| `types` | string list or null | `item.types` | Values observed: `education`, `healthcare`, `facility`, `funder`, `nonprofit`, `government`, `company`; records can have several |
| `domains` | string list or null | `item.domains` | Usually an array; empty array `[]` when ROR lists no domain |
| `links` | string list | `item.links[*].value` | Website and Wikipedia URLs; the upstream `type` field is dropped |
| `country_code` | string or null | `item.locations[0].geonames_details.country_code` | Uppercase ISO 3166-1 alpha-2 code from the first location; null when `locations` is empty or missing |
| `source` | string | constant | Always `ROR Organizations` |
| `search` | string | Actor input | The query string after cleaning, for example `stanford` |

## Live sample row

First row of a live `{"query":"stanford","maxResults":5}` run on 2026-12-16 (also stored in `examples/real-sample-output.json`):

```json
{
  "ror_id": "https://ror.org/00wj9fh42",
  "name": "Center on Philanthropy and Civil Society",
  "names": [
    "Center on Philanthropy and Civil Society",
    "PACS",
    "Stanford Center on Philanthropy and Civil Society",
    "Stanford PACS"
  ],
  "types": ["education", "funder"],
  "domains": ["pacscenter.stanford.edu"],
  "links": ["https://pacscenter.stanford.edu"],
  "country_code": "US",
  "source": "ROR Organizations",
  "search": "stanford"
}
```

The same run returned Stanford University as `ror_id` `https://ror.org/00f54p054` with `name` `"Leland Stanford Junior University"`, `names` `["Leland Stanford Junior University", "SU", "Stanford University", "Universidad Stanford"]`, `types` `["education", "funder"]`, `domains` `["stanford.edu"]` and `links` `["https://www.stanford.edu", "http://en.wikipedia.org/wiki/Stanford_University"]`.

The `Stanford Medicine` row in that run (`https://ror.org/03mtd9a03`) had `domains: []` and two links (the hospital website and a Wikipedia URL), which shows that an empty `domains` list does not mean the organization has no website.

## Value quirks

- `name` follows upstream order. The first `stanford` result had an alias first and the `ror_display` label third, so code that matches on `name` alone can miss the organization's official name. Match on `ror_id` or scan all `names`.
- `names` holds at most 8 entries. Organizations with many localized names or aliases lose the remainder.
- `name` is null if upstream has no usable name value, though ROR records normally carry at least one.
- `domains` and `links` values are returned exactly as upstream lists them, without scheme normalization or deduplication.
- `country_code` comes from `locations[0]` only. Multi-location organizations expose one country in the row.
- There is no `scraped_at`, `search` timestamp or run ID in the row. Store the Apify run ID or dataset ID yourself when freshness matters.
- No `external_ids` field exists in the row even though the Store description mentions external identifiers. GRID, ISNI, Wikidata and FundRef IDs present in the upstream record are not extracted.

## Upstream fields not mapped

The ROR API v2 record carries more data than the Actor writes: `admin` (created and last modified dates, schema version), `established`, `external_ids`, `locations` details (city, subdivision, continent, latitude, longitude, GeoNames ID), `relationships`, `status` and the per-name `lang` and `types` arrays. Read the upstream API or the CC0 data dump if you need any of these.
