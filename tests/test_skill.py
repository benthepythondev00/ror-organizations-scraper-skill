"""Offline tests for the ROR Organizations Scraper agent skill package."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "ror-organizations-scraper"
SKILL_MD = SKILL_DIR / "SKILL.md"
SCRIPT = SKILL_DIR / "scripts" / "query_ror.py"
ACTOR_URL = "https://apify.com/benthepythondev/ror-organizations-scraper"
SAMPLE = SKILL_DIR / "examples" / "real-sample-output.json"
EXPECTED_FIELDS = {
    "ror_id", "name", "names", "types", "domains", "links",
    "country_code", "source", "search",
}

sys.path.insert(0, str(SKILL_DIR / "scripts"))
import query_ror as q  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
import make_sample  # noqa: E402


class FrontmatterTests(unittest.TestCase):
    def setUp(self):
        self.text = SKILL_MD.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", self.text, re.S)
        self.assertIsNotNone(m, "SKILL.md must start with YAML frontmatter")
        self.meta = {}
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            self.meta[key.strip()] = value.strip()
        self.body = m.group(2)

    def test_name_format(self):
        self.assertEqual(self.meta.get("name"), "ror-organizations-scraper")
        self.assertRegex(self.meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(self.meta["name"]), 64)

    def test_description(self):
        desc = self.meta.get("description", "")
        self.assertTrue(20 <= len(desc) <= 1024, len(desc))
        self.assertNotIn(": ", desc, "unquoted colon-space breaks YAML frontmatter")
        for word in ("ROR", "Research Organization Registry", "universities", "Apify", "JSON", "ror_id"):
            self.assertIn(word.lower(), desc.lower())

    def test_progressive_disclosure(self):
        self.assertLess(len(self.text.splitlines()), 220)
        self.assertIn("references/actor-inputs.md", self.body)
        self.assertIn("references/output-fields.md", self.body)
        self.assertIn("references/ror-api.md", self.body)
        self.assertIn("examples/real-sample-output.json", self.body)

    def test_public_prose_hygiene(self):
        for path in [
            SKILL_MD, ROOT / "README.md", ROOT / "llms.txt",
            SKILL_DIR / "references" / "actor-inputs.md",
            SKILL_DIR / "references" / "output-fields.md",
            SKILL_DIR / "references" / "ror-api.md",
        ]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", text, f"em dash in {path.name}")
            self.assertNotIn("\u2013", text, f"en dash in {path.name}")
            self.assertNotIn("github.io", text)
            self.assertNotIn("stripe.com", text)
            self.assertNotIn("gumroad", text)
            self.assertNotIn("rapidapi", text.lower())
            self.assertNotIn("paypal", text.lower())
            self.assertNotIn("api.market", text.lower())
            self.assertNotIn("whop.com", text.lower())

    def test_attribution_and_cost(self):
        self.assertIn(ACTOR_URL, self.text)
        self.assertIn("0.0025", self.text)
        self.assertIn("0.00005", self.text)
        self.assertIn("0.00255", self.text)
        self.assertIn("0.01255", self.text)
        self.assertIn("0.02505", self.text)
        self.assertIn("0.05005", self.text)
        self.assertIn("maxTotalChargeUsd", self.text)
        self.assertIn("at most 20 rows", self.text)
        self.assertIn("names", self.text)
        self.assertIn("external_ids", self.text)
        self.assertIn("CC0", self.text)

    def test_limits_documented(self):
        for needle in (
            "Leland Stanford Junior University", "Center on Philanthropy and Civil Society",
            "Stanford Medicine", "2,000 requests", "10,000", "3.1 seconds",
            "max-items-must-be-greater-than-zero", "Zenodo",
        ):
            self.assertIn(needle, self.text)

    def test_no_placeholders(self):
        for path in SKILL_DIR.rglob("*"):
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for bad in ("TODO", "TBD", "FIXME", "lorem ipsum"):
                self.assertNotIn(bad, text, f"{bad} in {path.name}")
        self.assertNotIn("example.com", self.text)


class ScriptTests(unittest.TestCase):
    def args(self, **over):
        base = dict(
            query="stanford", max_results=10, country=None, type=None,
            has_domain=False, max_charge_usd=None, timeout=300, token=None,
            dry_run=True, output=None,
        )
        base.update(over)
        return argparse.Namespace(**base)

    def test_payload_defaults_and_bounds(self):
        self.assertEqual(q.build_payload(self.args()),
                         {"query": "stanford", "maxResults": 10})
        self.assertEqual(q.build_payload(self.args(max_results=1000))["maxResults"], 1000)
        self.assertEqual(q.build_payload(self.args(query="  University   of Toronto "))["query"],
                         "University of Toronto")

    def test_payload_rejects_bad_input(self):
        cases = [
            dict(query=""), dict(query="   "),
            dict(max_results=0), dict(max_results=-1), dict(max_results=1001),
        ]
        for over in cases:
            with self.subTest(over=over), self.assertRaises(ValueError):
                q.build_payload(self.args(**over))

    def test_validate_filters(self):
        q.validate_filters(self.args(country="us", type="education"))
        q.validate_filters(self.args(country="CA", type="funder", has_domain=True))
        q.validate_filters(self.args())
        for over, needle in (
            (dict(country="USA"), "two-letter"),
            (dict(country="12"), "two-letter"),
            (dict(type="university"), "one of"),
        ):
            with self.subTest(over=over), self.assertRaisesRegex(ValueError, needle):
                q.validate_filters(self.args(**over))

    def test_cost_cap_table(self):
        for rows, expected in ((1, 0.00255), (5, 0.01255), (10, 0.02505),
                               (20, 0.05005), (1000, 0.05005)):
            payload = {"query": "stanford", "maxResults": rows}
            self.assertEqual(q.estimate_cost(payload), expected)
            self.assertEqual(q.cost_cap(payload, None), expected)
            self.assertEqual(q.billable_rows(payload), min(rows, 20))
        self.assertEqual(q.cost_cap({"maxResults": 5}, 0.02), 0.02)
        for bad in (0, -0.5):
            with self.subTest(max_charge=bad), self.assertRaises(ValueError):
                q.cost_cap({"maxResults": 5}, bad)

    def test_request_url(self):
        url = q.request_url(0.01255, 300)
        self.assertIn("run-sync-get-dataset-items", url)
        self.assertIn("benthepythondev~ror-organizations-scraper", url)
        self.assertIn("maxTotalChargeUsd=0.01255", url)
        self.assertIn("memory=512", url)
        self.assertIn("timeout=300", url)

    def test_local_filters(self):
        rows = [
            {"ror_id": "a", "country_code": "US", "types": ["education", "funder"],
             "domains": ["stanford.edu"]},
            {"ror_id": "b", "country_code": "US", "types": ["healthcare"], "domains": []},
            {"ror_id": "c", "country_code": "CA", "types": ["education"], "domains": None},
            {"ror_id": "d", "country_code": None, "types": ["funder"], "domains": ["x.org"]},
        ]
        self.assertEqual([r["ror_id"] for r in q.local_filters(rows, country="us")], ["a", "b"])
        self.assertEqual([r["ror_id"] for r in q.local_filters(rows, country="ca")], ["c"])
        self.assertEqual([r["ror_id"] for r in q.local_filters(rows, org_type="education")], ["a", "c"])
        self.assertEqual([r["ror_id"] for r in q.local_filters(rows, has_domain=True)], ["a", "d"])
        self.assertEqual([r["ror_id"] for r in q.local_filters(
            rows, country="US", org_type="education", has_domain=True)], ["a"])
        self.assertEqual([r["ror_id"] for r in q.local_filters(rows)], ["a", "b", "c", "d"])

    def test_dry_run_cli(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--dry-run"],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {"query": "stanford", "maxResults": 10})
        self.assertEqual(out["max_total_charge_usd"], 0.02505)
        self.assertEqual(out["estimated_cost_usd"], 0.02505)
        self.assertEqual(out["memory_mb"], 512)
        self.assertEqual(out["effective_row_limit"], 10)
        self.assertNotIn("page_limit_note", out)
        self.assertIn("maxTotalChargeUsd=0.02505", out["url"])
        self.assertIn("memory=512", out["url"])
        self.assertFalse(out["local_filters"]["has_domain"])
        self.assertIsNone(out["local_filters"]["country"])

    def test_dry_run_custom_filters(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--query", "University of Toronto",
             "--max-results", "1000", "--country", "ca", "--type", "education",
             "--has-domain", "--dry-run"],
            text=True, capture_output=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["body"], {"query": "University of Toronto", "maxResults": 1000})
        self.assertEqual(out["max_total_charge_usd"], 0.05005)
        self.assertEqual(out["estimated_cost_usd"], 0.05005)
        self.assertEqual(out["effective_row_limit"], 20)
        self.assertIn("at most 20 rows", out["page_limit_note"])
        self.assertEqual(out["local_filters"], {
            "country": "CA", "type": "education", "has_domain": True,
        })

    def test_dry_run_rejections(self):
        cases = [
            (["--query", "   "], "non-empty"),
            (["--max-results", "0"], "between 1 and 1000"),
            (["--max-results", "1001"], "between 1 and 1000"),
            (["--query", ""], "non-empty"),
            (["--country", "USA"], "two-letter"),
            (["--type", "university"], "one of"),
            (["--max-charge-usd", "0"], "greater than 0"),
        ]
        for flags, needle in cases:
            with self.subTest(flags=flags):
                proc = subprocess.run(
                    [sys.executable, str(SCRIPT), *flags, "--dry-run"],
                    text=True, capture_output=True, check=False,
                )
                self.assertEqual(proc.returncode, 2, proc.stdout)
                self.assertIn(needle, proc.stderr)

    def test_missing_token(self):
        env = {k: v for k, v in os.environ.items() if k != "APIFY_TOKEN"}
        proc = subprocess.run(
            [sys.executable, str(SCRIPT)],
            text=True, capture_output=True, check=False, env=env,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("set APIFY_TOKEN", proc.stderr)


class SnapshotAndSampleTests(unittest.TestCase):
    def test_snapshot_contract(self):
        snap = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snap["actor"], "benthepythondev/ror-organizations-scraper")
        self.assertEqual(snap["actor_id"], "MmwyDVVm0RFpOfflJ")
        self.assertEqual(snap["name"], "ror-organizations-scraper")
        self.assertEqual(snap["title"], "ROR Organizations Scraper - Research Organization Registry")
        self.assertEqual(snap["categories"], ["DEVELOPER_TOOLS", "BUSINESS", "AUTOMATION"])
        self.assertEqual(snap["store_url"], ACTOR_URL)
        self.assertEqual(snap["mcp_url"],
                         "https://mcp.apify.com/?tools=benthepythondev/ror-organizations-scraper")
        events = {e["event"]: e["price_usd"] for e in snap["pricing_events"]}
        self.assertEqual(events, {"apify-actor-start": 0.00005,
                                  "apify-default-dataset-item": 0.0025})

    def test_sample_contract(self):
        row = json.loads(SAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(set(row), EXPECTED_FIELDS)
        self.assertEqual(row["ror_id"], "https://ror.org/00wj9fh42")
        self.assertEqual(row["name"], "Center on Philanthropy and Civil Society")
        self.assertEqual(row["names"], [
            "Center on Philanthropy and Civil Society", "PACS",
            "Stanford Center on Philanthropy and Civil Society", "Stanford PACS",
        ])
        self.assertEqual(row["types"], ["education", "funder"])
        self.assertEqual(row["domains"], ["pacscenter.stanford.edu"])
        self.assertEqual(row["links"], ["https://pacscenter.stanford.edu"])
        self.assertEqual(row["country_code"], "US")
        self.assertEqual(row["source"], "ROR Organizations")
        self.assertEqual(row["search"], "stanford")

    def test_example_input(self):
        data = json.loads((SKILL_DIR / "examples" / "input-default.json").read_text(encoding="utf-8"))
        self.assertEqual(data, {"query": "stanford", "maxResults": 5})

    def test_make_sample_mapping(self):
        item = {
            "id": "https://ror.org/00wj9fh42",
            "names": [
                {"lang": "en", "types": ["alias"], "value": "Alias One"},
                {"lang": "en", "types": ["label", "ror_display"], "value": "Display Name"},
                {"lang": "fr", "types": ["label"], "value": "Nom"},
                {"lang": "en", "types": ["alias"], "value": "Alias Two"},
                {"lang": "en", "types": ["acronym"], "value": "DN"},
                {"lang": "en", "types": ["alias"], "value": "Six"},
                {"lang": "en", "types": ["alias"], "value": "Seven"},
                {"lang": "en", "types": ["alias"], "value": "Eight"},
                {"lang": "en", "types": ["alias"], "value": "Nine dropped"},
            ],
            "types": ["education", "funder"],
            "domains": [],
            "links": [
                {"type": "website", "value": "https://example.org"},
                {"type": "wikipedia", "value": "https://en.wikipedia.org/wiki/Example"},
            ],
            "locations": [
                {"geonames_details": {"country_code": "CH"}},
            ],
        }
        row = make_sample.map_row(item, "stanford")
        self.assertEqual(set(row), EXPECTED_FIELDS)
        self.assertEqual(row["name"], "Alias One")
        self.assertEqual(len(row["names"]), 8)
        self.assertEqual(row["names"][1], "Display Name")
        self.assertEqual(row["country_code"], "CH")
        self.assertEqual(row["links"], [
            "https://example.org", "https://en.wikipedia.org/wiki/Example",
        ])
        self.assertEqual(row["source"], "ROR Organizations")

        item["locations"] = []
        row = make_sample.map_row(item, "stanford")
        self.assertIsNone(row["country_code"])
        item.pop("locations")
        self.assertIsNone(make_sample.map_row(item)["country_code"])

    def test_readme_and_llms_links(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        for text in (readme, llms):
            self.assertIn("npx skills add benthepythondev00/ror-organizations-scraper-skill", text)
            self.assertIn(ACTOR_URL, text)
            self.assertIn("0.0025", text)
        self.assertIn("query_ror.py", readme)
        self.assertIn("references/actor-inputs.md", readme)
        self.assertIn("raw.githubusercontent.com/benthepythondev00/ror-organizations-scraper-skill", llms)

    def test_bundle_has_no_prohibited_links(self):
        for path in ROOT.rglob("*"):
            if not path.is_file() or "tests" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            for bad in ("github.io", "stripe.com", "gumroad.com", "rapidapi.com",
                        "paypal.com", "api.market", "whop.com"):
                self.assertNotIn(bad, text, f"{bad} in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
