# SPDX-License-Identifier: Apache-2.0
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE / "python"))
sys.path.insert(0, str(ROOT))

import allowlist
import mcp_catalog
import reference
import subject
from studio import toolchain


class ImperialShowcaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.norm, _ = subject.load("normalize.crust")
        cls.costs, _ = subject.load("costs.crust")

    def test_docs_fee_and_funding_examples(self):
        self.assertEqual(reference.usd_to_micro("10000") * 1 // 10000, 1_000_000)  # pragma: allowlist secret
        self.assertEqual(reference.funding_micro_exact(20_000_000_000, 10_000, 86400), 4_800_000)  # pragma: allowlist secret
        display = subject.display_cost({
            "record_id": "FICT:COST-DOC-FUND",
            "notional_usd": "20000",  # pragma: allowlist secret
            "fee_bps": 1,
            "builder_fee_bps": None,
            "funding_rate_pct_per_hour": "0.001",
            "hold_seconds": 86400,  # pragma: allowlist secret
            "side": "long",
        }, self.costs)
        self.assertEqual(display["funding"]["amount_micro"], 4_800_000)
        self.assertTrue(display["funding"]["position_pays"])

    def test_missing_and_null_stay_distinct(self):
        rec = json.loads(allowlist.strip_allowlist((HERE / "fixtures" / "markets.json").read_text()))["records"][1]
        out = subject.normalize_market(rec, self.norm)
        self.assertEqual(out["fields"]["mark_price"]["state"], "null")
        self.assertEqual(out["fields"]["fill_price"]["state"], "absent")
        self.assertEqual(out["fields"]["mark_price"]["presence_code"], 1)
        self.assertEqual(out["fields"]["fill_price"]["presence_code"], 0)

    def test_mcp_readonly_errors(self):
        self.assertEqual(mcp_catalog.schema_lookup("crust-imp-cost-display/v1")["status"], "ok")
        self.assertEqual(mcp_catalog.schema_lookup("nope")["status"], "not_found")
        self.assertEqual(mcp_catalog.evidence_lookup("NOPE")["status"], "error")
        self.assertEqual(mcp_catalog.refuse_forbidden("wallet_sign")["error"], "forbidden_tool")
        self.assertFalse(mcp_catalog.schema_lookup("crust-imp-market-record/v1")["freshness"]["live_fetch"])

    def test_hosted_tools_are_read_only(self):
        schema = toolchain.call_tool("crust_imp_schema", {"schema_id": "crust-imp-market-record/v1"})
        self.assertEqual(schema["status"], "ok")
        self.assertFalse(schema["live_api_called"])
        with self.assertRaises(ValueError):
            toolchain.call_tool("crust_imp_schema", {"schema_id": "x", "wallet": "no"})
        names = toolchain.TOOL_NAMES
        self.assertIn("crust_imp_schema", names)
        self.assertIn("crust_imp_evidence", names)
        self.assertNotIn("crust_imp_order", names)


if __name__ == "__main__":
    unittest.main()
