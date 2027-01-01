# SPDX-License-Identifier: Apache-2.0
"""DEFAI-06 Read-Only MCP Contracts, Provenance Cards, and Independent Conformance Tests."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

from studio import farm_preview, toolchain

ROOT = Path(__file__).resolve().parents[1]
CONFORMANCE_DIR = ROOT / "research" / "defai" / "mcp-conformance"
FIXTURES_PATH = CONFORMANCE_DIR / "fixtures" / "local_fixtures.json"
RUNNER_PATH = CONFORMANCE_DIR / "independent_runner.py"
PINNED_CLOCK = "2026-12-28T00:00:00Z"


class DefaiMcpConformanceTests(unittest.TestCase):
    def test_all_four_tools_expose_closed_readonly_schemas(self):
        tools = farm_preview.tools()
        self.assertEqual(len(tools), 4)
        for tool in tools:
            self.assertTrue(tool["annotations"]["readOnlyHint"])
            self.assertFalse(tool["annotations"]["openWorldHint"])
            self.assertFalse(tool["inputSchema"]["additionalProperties"])
        schema_doc = json.loads((CONFORMANCE_DIR / "schemas" / "tool-contracts.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(tools, schema_doc["tools"])

    def test_distinct_freshness_behavior_docs_vs_fixtures(self):
        # Documentation mode: advisory freshness label while keeping curated docs readable
        docs_stale = toolchain.call_tool("crust_farm_discover", {"as_of_utc": "2026-12-30T00:00:00Z"})
        self.assertEqual(docs_stale["mode"], "documentation_only")
        self.assertEqual(docs_stale["provenance"]["freshness"], "stale")
        self.assertTrue(len(docs_stale["providers"]) == 2)
        self.assertIn("not fetched upstream documentation bytes", docs_stale["provenance"]["scope_limitations"])

        # Local fixture mode: fail-closed refusal when stale
        fx_stale = toolchain.call_tool(
            "crust_farm_evidence",
            {
                "provider": "raydium",
                "cluster": "local_fixture",
                "fixture_id": "stale_raydium",
                "as_of_utc": PINNED_CLOCK,
            },
        )
        self.assertEqual(fx_stale["status"], "refused_stale")
        self.assertEqual(fx_stale["error_code"], "STALE_EVIDENCE")
        self.assertEqual(fx_stale["evidence"], [])

    def test_every_tool_returns_complete_provenance_card(self):
        calls = [
            ("crust_farm_discover", {}),
            ("crust_farm_permissions", {"provider": "raydium"}),
            ("crust_farm_evidence", {"provider": "raydium"}),
            ("crust_farm_simulate", {"position": "100", "amount": "25", "operation": "deposit"}),
        ]
        required_keys = {
            "contract", "source", "provider", "cluster", "captured_at_utc",
            "as_of_utc", "max_age_seconds", "freshness", "evidence_sha256",
            "proof_status", "live_network_called", "scope_limitations",
        }
        for name, args in calls:
            res = toolchain.call_tool(name, args)
            self.assertEqual(res["contract"], "crust-defai-farm-preview/v2")
            prov = res["provenance"]
            self.assertEqual(set(prov.keys()), required_keys)
            self.assertEqual(prov["contract"], "crust-defai-provenance/v1")
            self.assertFalse(prov["live_network_called"])

    def test_stale_data_and_clock_skew_refused(self):
        stale = toolchain.call_tool(
            "crust_farm_evidence",
            {
                "provider": "raydium",
                "cluster": "local_fixture",
                "fixture_id": "stale_raydium",
                "as_of_utc": PINNED_CLOCK,
            },
        )
        self.assertEqual(stale["status"], "refused_stale")
        self.assertEqual(stale["error_code"], "STALE_EVIDENCE")
        self.assertEqual(stale["provenance"]["freshness"], "stale")
        self.assertEqual(stale["evidence"], [])

        skew = toolchain.call_tool(
            "crust_farm_evidence",
            {
                "provider": "orca",
                "cluster": "local_fixture",
                "fixture_id": "clock_skew_orca",
                "as_of_utc": PINNED_CLOCK,
            },
        )
        self.assertEqual(skew["status"], "refused_clock_skew")
        self.assertEqual(skew["error_code"], "CLOCK_SKEW")
        self.assertEqual(skew["provenance"]["freshness"], "clock_skew")

    def test_missing_altered_and_offline_fixtures_fail_closed(self):
        missing = toolchain.call_tool(
            "crust_farm_evidence",
            {
                "provider": "raydium",
                "cluster": "local_fixture",
                "fixture_id": "missing_evidence_raydium",
                "as_of_utc": PINNED_CLOCK,
            },
        )
        self.assertEqual(missing["status"], "missing_evidence")
        self.assertEqual(missing["error_code"], "MISSING_EVIDENCE")
        self.assertEqual(missing["provenance"]["evidence_sha256"], "unknown")
        self.assertEqual(missing["provenance"]["captured_at_utc"], "unknown")
        self.assertEqual(missing["provenance"]["freshness"], "unknown")

        altered = toolchain.call_tool(
            "crust_farm_evidence",
            {
                "provider": "orca",
                "cluster": "local_fixture",
                "fixture_id": "altered_evidence_orca",
                "as_of_utc": PINNED_CLOCK,
            },
        )
        self.assertEqual(altered["status"], "refused_altered_evidence")
        self.assertEqual(altered["error_code"], "ALTERED_EVIDENCE")
        self.assertEqual(altered["provenance"]["evidence_sha256"], "unknown")

        offline = toolchain.call_tool(
            "crust_farm_evidence",
            {
                "provider": "raydium",
                "cluster": "local_fixture",
                "fixture_id": "offline_provider_raydium",
                "as_of_utc": PINNED_CLOCK,
            },
        )
        self.assertEqual(offline["status"], "offline_unavailable")
        self.assertEqual(offline["error_code"], "OFFLINE_FAILURE")
        self.assertFalse(offline["provenance"]["live_network_called"])

    def test_unknown_provider_cluster_and_forbidden_ops_refused(self):
        with self.assertRaises(farm_preview.FarmPreviewError) as ctx_p:
            toolchain.call_tool("crust_farm_permissions", {"provider": "meteora"})
        self.assertEqual(ctx_p.exception.code, "UNKNOWN_PROVIDER")

        with self.assertRaises(farm_preview.FarmPreviewError) as ctx_c:
            toolchain.call_tool("crust_farm_discover", {"cluster": "mainnet-beta"})
        self.assertEqual(ctx_c.exception.code, "UNKNOWN_CLUSTER")

        with self.assertRaises(farm_preview.FarmPreviewError) as ctx_f:
            farm_preview.call("crust_farm_place_order", {})
        self.assertEqual(ctx_f.exception.code, "FORBIDDEN_OPERATION")

    def test_cross_call_isolation_no_provenance_leak(self):
        # Call a fresh fixture first, then a missing fixture in the same process.
        fresh = toolchain.call_tool(
            "crust_farm_evidence",
            {
                "provider": "raydium",
                "cluster": "local_fixture",
                "fixture_id": "fresh_raydium",
                "as_of_utc": PINNED_CLOCK,
            },
        )
        missing_after = toolchain.call_tool(
            "crust_farm_evidence",
            {
                "provider": "raydium",
                "cluster": "local_fixture",
                "fixture_id": "missing_evidence_raydium",
                "as_of_utc": PINNED_CLOCK,
            },
        )
        self.assertEqual(fresh["status"], "ok")
        self.assertEqual(missing_after["provenance"]["evidence_sha256"], "unknown")
        self.assertNotEqual(
            missing_after["provenance"]["evidence_sha256"],
            fresh["provenance"]["evidence_sha256"],
        )

    def test_independent_stdio_runner_and_negative_controls(self):
        proc = subprocess.run(
            [sys.executable, str(RUNNER_PATH), "--with-negative-controls"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=f"stderr={proc.stderr}\nstdout={proc.stdout}")
        report = json.loads(proc.stdout)
        self.assertTrue(report["target_server"]["passed"])
        self.assertTrue(report["negative_controls"]["all_broken_servers_caught"])
        expected_sha = hashlib.sha256(FIXTURES_PATH.read_bytes()).hexdigest()
        self.assertEqual(report["evidence_hashes"]["local_fixtures.json"], expected_sha)


if __name__ == "__main__":
    unittest.main()
