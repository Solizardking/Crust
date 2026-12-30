"""Unit tests for read-only MCP evidence tools (studio/evidence_mcp.py)."""
import unittest
import urllib.error

from studio import evidence_mcp, toolchain


class McpEvidenceTests(unittest.TestCase):
    def setUp(self):
        evidence_mcp._CACHE.clear()

    def test_all_five_tools_registered_and_read_only(self):
        by_name = {t["name"]: t for t in toolchain.TOOLS}
        for name in (
            "crust_oracle_status",
            "crust_observer_status",
            "crust_validator_capabilities",
            "crust_launchpad_status",
            "crust_developer_leaderboard",
        ):
            self.assertIn(name, by_name)
            self.assertTrue(by_name[name]["annotations"]["readOnlyHint"], name)

    def test_oracle_status_never_fabricates_price(self):
        out = toolchain.call_tool("crust_oracle_status", {})
        self.assertTrue(out["read_only"])
        self.assertFalse(out["mainnet"])
        self.assertIn(out["state"], ("open", "stale", "refused", "unknown"))
        if out["state"] == "unknown":
            self.assertIsNone(out["price"])

    def test_validator_capabilities_reports_no_go_and_exact_counts(self):
        out = toolchain.call_tool("crust_validator_capabilities", {})
        self.assertEqual(out["voting_status"], "NO-GO")
        self.assertEqual(out["syscalls_supported"], 23)
        self.assertEqual(out["syscalls_total"], 44)
        self.assertEqual(out["scoped_block_replay"]["same"], 168)
        self.assertFalse(out["scoped_block_replay"]["whole_bank_hash_computed"])

    def test_launchpad_status_separates_three_artifacts_and_no_go_mainnet(self):
        out = toolchain.call_tool("crust_launchpad_status", {})
        self.assertEqual(out["mainnet_status"], "NO-GO")
        self.assertFalse(out["audited"])
        self.assertFalse(out["distinct_artifacts"]["live_devnet_site"]["is_crust_research_artifact"])
        self.assertFalse(out["distinct_artifacts"]["crust_research_program"]["public_devnet_deployed"])

    def test_observer_status_handles_degraded_503_honestly(self):
        def fake_fetch(url):
            raise urllib.error.HTTPError(url, 503, "Service Unavailable", {}, None)
        out = evidence_mcp.observer_status(fetcher=fake_fetch)
        self.assertEqual(out["status"], "degraded")
        self.assertEqual(out["health_http_status"], 503)
        self.assertEqual(out["trust_model"], "rpc_observer_not_independent_consensus")

    def test_observer_status_reports_ok_on_200(self):
        def fake_fetch(url):
            if url.endswith("/health"):
                return 200, {"status": "ok"}
            return 200, {"last_stored_block": 123456, "lag_seconds": 2}
        out = evidence_mcp.observer_status(fetcher=fake_fetch)
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["last_stored_block"], 123456)

    def test_leaderboard_live_and_snapshot_fallback_and_bounds(self):
        def ok_fetch(url):
            return 200, {
                "source": "github:Solizardking/Crust@main",
                "last_sync": "2026-12-30T19:00:00Z",
                "contributors": [
                    {"github": "alice", "github_id": 10, "slots": 3, "paid": 0, "accepted": 2, "active": 1, "conditional": 0},
                    {"github": "<bad>", "slots": 99, "paid": 99, "accepted": 0, "active": 0, "conditional": 0},
                ],
            }
        live = evidence_mcp.developer_leaderboard(limit=5, fetcher=ok_fetch)
        self.assertEqual(live["status"], "live")
        self.assertEqual(len(live["contributors"]), 1)
        self.assertEqual(live["contributors"][0]["github"], "alice")

        evidence_mcp._CACHE.clear()
        def fail_fetch(url):
            raise RuntimeError("network offline")
        snap = evidence_mcp.developer_leaderboard(limit=5, fetcher=fail_fetch)
        self.assertEqual(snap["status"], "repository_snapshot")
        self.assertEqual(len(snap["contributors"]), 5)

        with self.assertRaises(ValueError):
            evidence_mcp.developer_leaderboard(limit=0)
        with self.assertRaises(ValueError):
            evidence_mcp.developer_leaderboard(limit=51)

    def test_allowlist_rejects_arbitrary_url(self):
        with self.assertRaises(ValueError):
            evidence_mcp._fetch_json("https://evil.example/secret")


if __name__ == "__main__":
    unittest.main()
