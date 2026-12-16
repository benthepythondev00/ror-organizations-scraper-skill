#!/usr/bin/env python3
"""Run the ROR Organizations Scraper Apify Actor from the command line.

Standard library only. Prints dataset rows as JSON. Use --dry-run to see the
exact request and cost cap without making a paid call.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request

ACTOR = "benthepythondev~ror-organizations-scraper"
API_BASE = "https://api.apify.com/v2"
PRICE_PER_RESULT_USD = 0.0025
PRICE_START_USD = 0.00005
API_PAGE_LIMIT = 20
ORG_TYPES = ("education", "healthcare", "facility", "funder", "nonprofit", "government", "company")


def build_payload(args: argparse.Namespace) -> dict:
    query = " ".join((args.query or "").split())
    if not query:
        raise ValueError("--query must be non-empty")
    if not 1 <= args.max_results <= 1000:
        raise ValueError("--max-results must be between 1 and 1000")
    return {"query": query, "maxResults": args.max_results}


def validate_filters(args: argparse.Namespace) -> None:
    if args.country:
        code = args.country.strip().upper()
        if len(code) != 2 or not code.isalpha():
            raise ValueError("--country must be a two-letter ISO 3166-1 code such as US")
    if args.type and args.type not in ORG_TYPES:
        raise ValueError(f"--type must be one of: {', '.join(ORG_TYPES)}")


def billable_rows(payload: dict) -> int:
    return min(payload["maxResults"], API_PAGE_LIMIT)


def estimate_cost(payload: dict) -> float:
    return round(billable_rows(payload) * PRICE_PER_RESULT_USD + PRICE_START_USD, 5)


def cost_cap(payload: dict, max_charge_usd: float | None) -> float:
    if max_charge_usd is not None:
        if max_charge_usd <= 0:
            raise ValueError("--max-charge-usd must be greater than 0")
        return round(max_charge_usd, 5)
    return estimate_cost(payload)


def request_url(cap: float, timeout: int) -> str:
    query = urllib.parse.urlencode(
        {"timeout": timeout, "maxTotalChargeUsd": cap, "memory": 512}
    )
    return f"{API_BASE}/acts/{ACTOR}/run-sync-get-dataset-items?{query}"


def run_request(payload: dict, cap: float, timeout: int, token: str, base: str = API_BASE) -> list:
    url = request_url(cap, timeout).replace(f"{API_BASE}/acts/", f"{base}/acts/", 1)
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "ror-organizations-scraper-skill/1.0",
            "X-IE-Probe": "1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout + 30) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:600]
        raise RuntimeError(f"Apify API HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify API request failed: {exc.reason}") from exc
    data = json.loads(body) if body.strip() else []
    if not isinstance(data, list):
        raise RuntimeError(f"unexpected Apify response: {body[:400]}")
    return data


def local_filters(rows: list[dict], country: str | None = None, org_type: str | None = None,
                  has_domain: bool = False) -> list[dict]:
    out = rows
    if country:
        code = country.strip().upper()
        out = [r for r in out if (r.get("country_code") or "").upper() == code]
    if org_type:
        out = [r for r in out if org_type in (r.get("types") or [])]
    if has_domain:
        out = [r for r in out if r.get("domains")]
    return out


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Run the ROR Organizations Scraper Apify Actor and print JSON rows.",
        epilog=(
            "Cost: $0.0025 per returned row plus $0.00005 Actor Start on the Apify Free plan; "
            "one run returns at most 20 rows."
        ),
    )
    p.add_argument("--query", default="stanford", help="ROR search term (default: stanford).")
    p.add_argument("--max-results", type=int, default=10,
                   help="Row limit sent to the Actor, 1 to 1000 (default: 10; the Actor returns at most 20).")
    p.add_argument("--country", help="Local filter: two-letter ISO country code such as US.")
    p.add_argument("--type", help="Local filter: organization type such as education or funder.")
    p.add_argument("--has-domain", action="store_true", help="Local filter: keep rows with a non-empty domains list.")
    p.add_argument("--max-charge-usd", type=float)
    p.add_argument("--timeout", type=int, default=300)
    p.add_argument("--token")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--output", help="Write rows to this path instead of stdout (still prints a summary).")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        payload = build_payload(args)
        validate_filters(args)
        cap = cost_cap(payload, args.max_charge_usd)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        out = {
            "dry_run": True,
            "method": "POST",
            "url": request_url(cap, args.timeout),
            "headers": {"Authorization": "Bearer <APIFY_TOKEN>", "Content-Type": "application/json"},
            "body": payload,
            "estimated_cost_usd": estimate_cost(payload),
            "max_total_charge_usd": cap,
            "memory_mb": 512,
            "effective_row_limit": billable_rows(payload),
            "local_filters": {
                "country": args.country.strip().upper() if args.country else None,
                "type": args.type,
                "has_domain": bool(args.has_domain),
            },
        }
        if payload["maxResults"] > API_PAGE_LIMIT:
            out["page_limit_note"] = (
                "The Actor requests page 1 of the ROR API only, which holds at most 20 items, "
                "so one run returns at most 20 rows."
            )
        print(json.dumps(out, indent=2))
        return 0

    token = args.token or os.environ.get("APIFY_TOKEN")
    if not token:
        print("error: set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2
    try:
        rows = run_request(payload, cap, args.timeout, token)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    rows = local_filters(rows, args.country, args.type, args.has_domain)

    text = json.dumps(rows, indent=2)
    if args.output:
        pathlib.Path(args.output).write_text(text, encoding="utf-8")
        print(json.dumps({"rows": len(rows), "output": args.output, "max_total_charge_usd": cap}))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
