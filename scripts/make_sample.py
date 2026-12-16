#!/usr/bin/env python3
"""Rebuild or check the sample row from the public ROR organizations endpoint."""
from __future__ import annotations

import argparse
import json
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "skills" / "ror-organizations-scraper" / "examples" / "real-sample-output.json"
CORE_FIELDS = (
    "ror_id", "name", "names", "types", "domains", "links",
    "country_code", "source", "search",
)
PROBE_URL = "https://api.ror.org/organizations?query=stanford&page=1"


def fetch_items() -> list[dict]:
    req = urllib.request.Request(
        PROBE_URL,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; ApifyDataConnector/1.0)",
            "Accept": "application/json,*/*",
            "X-IE-Probe": "1",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp).get("items") or []


def dget(value, *keys):
    cur = value
    for key in keys:
        if isinstance(key, int):
            if not isinstance(cur, list) or len(cur) <= key:
                return None
            cur = cur[key]
        else:
            if not isinstance(cur, dict):
                return None
            cur = cur.get(key)
    return cur


def map_row(item: dict, search: str = "stanford") -> dict:
    names = item.get("names") or []
    labels = [n.get("value") for n in names if isinstance(n, dict) and n.get("value")]
    locs = item.get("locations") or []
    return {
        "ror_id": item.get("id"),
        "name": labels[0] if labels else None,
        "names": labels[:8],
        "types": item.get("types"),
        "domains": item.get("domains"),
        "links": [l.get("value") for l in (item.get("links") or []) if isinstance(l, dict)],
        "country_code": dget(locs, 0, "geonames_details", "country_code") if locs else None,
        "source": "ROR Organizations",
        "search": search,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    items = fetch_items()
    if not items:
        print("no organizations returned")
        return 1
    row = map_row(items[0])
    if args.check:
        current = json.loads(SAMPLE.read_text(encoding="utf-8"))
        for field in CORE_FIELDS:
            if current.get(field) != row.get(field):
                print(f"drift in {field}: sample={current.get(field)!r} live={row.get(field)!r}")
                return 1
        print(f"ok: live stanford first row matches sample ({row['ror_id']}, {row['name']})")
        return 0
    if args.write:
        SAMPLE.write_text(json.dumps(row, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {SAMPLE}")
        return 0
    print(json.dumps(row, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
