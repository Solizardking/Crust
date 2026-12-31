"""Tests for Crust MCP 2.0 P0: capability manifest, bounded stack status & OAuth/JSON-RPC guards."""
from __future__ import annotations

import json
import sys
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from studio import mcp2_catalog, mcp_oauth, toolchain
from studio import hub


class P0CatalogToolsTest(unittest.TestCase):
    def test_capabilities_manifest_and_filters(self):
        out = toolchain.call_tool("crust_capabilities", {})
        self.assertEqual(out["schema"], "crust/mcp-capabilities/v1")
        self.assertTrue(out["read_only"])
        self.assertEqual(out["registered_tool_count"], len(toolchain.TOOLS))
        self.assertIn("#1370", out["reconciled_drafts"])
        self.assertEqual(out["reconciled_drafts"]["#1370"]["status"], "merged")

        drafts = toolchain.call_tool("crust_capabilities", {"status": "draft"})
        self.assertTrue(all(c["status"] == "draft" for c in drafts["capabilities"]))

        with self.assertRaises(ValueError):
            toolchain.call_tool("crust_capabilities", {"status": "live_mainnet"})
        with self.assertRaises(ValueError):
            toolchain.call_tool("crust_capabilities", {"unexpected": 1})

    def test_stack_status_offline_and_stale_guard(self):
        offline = toolchain.call_tool("crust_stack_status", {})
        self.assertEqual(offline["schema"], "crust/mcp-stack-status/v1")
        self.assertEqual(offline["observations"]["mode"], "offline_repository_snapshot")
        self.assertEqual(offline["artifacts"]["program-proofs"]["state"], "available")

        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        def overview(age: int) -> dict:  # the shape of /api/market-overview
            return {"checked_at": now, "markets": {"percolator": {"status": "open", "price_age_seconds": age}}}

        # Stale price (>30s) must NEVER be labeled fresh
        def stale_fetcher(url: str) -> dict:
            if "market-overview" in url:
                return {"ok": True, "url": url, "status_code": 200, "observed_at": now, "data": overview(95)}
            return {"ok": False, "url": url, "status_code": 402, "observed_at": "2026-12-31T15:00:00Z", "error": "HTTP 402", "data": None}

        live_stale = mcp2_catalog.stack_status({"include_live": True}, fetcher=stale_fetcher)
        self.assertEqual(live_stale["observations"]["markets"]["status"], "stale_or_unknown")
        self.assertEqual(live_stale["observations"]["observer"]["status"], "degraded_or_unreachable")

        # Fresh price (<=30s)
        def fresh_fetcher(url: str) -> dict:
            return {"ok": True, "url": url, "status_code": 200, "observed_at": now, "data": overview(5)}

        live_fresh = mcp2_catalog.stack_status({"include_live": True}, fetcher=fresh_fetcher)
        self.assertEqual(live_fresh["observations"]["markets"]["status"], "observed_fresh")

    def test_safe_fetch_refuses_non_allowlisted_origins(self):
        with self.assertRaises(ValueError):
            mcp2_catalog.safe_fetch_json("https://evil.example.com/api")
        with self.assertRaises(ValueError):
            mcp2_catalog.safe_fetch_json("http://crust.trade/api")
        with self.assertRaises(ValueError):
            mcp2_catalog.safe_fetch_json("file:///etc/passwd")

    def test_epoch_stakes_and_ecosystem_discovery(self):
        stakes = toolchain.call_tool("crust_epoch_stakes_evidence", {})
        self.assertEqual(stakes["voting_qualification"], "NO-GO")
        self.assertFalse(stakes["live_voting_enabled"])
        self.assertIn("structural_canonical_checks", stakes["structural_vs_runtime_distinction"])

        eco = toolchain.call_tool("crust_ecosystem_discovery", {"component": "privacy-rings"})
        self.assertEqual(eco["count"], 1)
        self.assertEqual(eco["components"][0]["status"], "local_only")
        self.assertTrue(any("NOT zero-knowledge" in c for c in eco["components"][0]["caveats"]))

        with self.assertRaises(ValueError):
            toolchain.call_tool("crust_ecosystem_discovery", {"component": "../../etc/passwd"})

    def test_jsonrpc_initialize_list_call_and_errors(self):
        _, init = hub.mcp_handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init["id"], 1)
        self.assertIn("result", init)

        _, listed = hub.mcp_handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        names = {t["name"] for t in listed["result"]["tools"]}
        for expected in (
            "crust_capabilities",
            "crust_stack_status",
            "crust_epoch_stakes_evidence",
            "crust_ecosystem_discovery",
            "crust_market_overview",
            "crust_amm_build",
        ):
            self.assertIn(expected, names)

        _, called = hub.mcp_handle({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "crust_capabilities", "arguments": {"category": "markets"}},
        })
        self.assertIn("result", called)
        payload = json.loads(called["result"]["content"][0]["text"])
        self.assertEqual(payload["schema"], "crust/mcp-capabilities/v1")

        _, bad = hub.mcp_handle({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "crust_capabilities", "arguments": {"bad": True}}})
        self.assertTrue("error" in bad or bad.get("result", {}).get("isError"))

        _, bad_method = hub.mcp_handle({"jsonrpc": "2.0", "id": 5, "method": "unknown/method", "params": {}})
        self.assertIn("error", bad_method)

    def test_oauth_host_and_synthetic_jwt_checks(self):
        self.assertTrue(mcp_oauth.canonical_host("crust.trade"))
        self.assertFalse(mcp_oauth.canonical_host("evil.crust.trade"))
        self.assertFalse(mcp_oauth.canonical_host("localhost:8040"))

        with self.assertRaises(mcp_oauth.InvalidToken):
            mcp_oauth.verify("not-a-jwt")
        with self.assertRaises(mcp_oauth.InvalidToken):
            mcp_oauth.verify("a." + ("b" * 20000) + ".c")

        try:
            import jwt
            from cryptography.hazmat.primitives.asymmetric import rsa
        except ImportError:
            self.skipTest("PyJWT or cryptography not installed")

        priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pub = priv.public_key()
        now = int(time.time())

        good_tok = jwt.encode(
            {"iss": mcp_oauth.ISSUER, "aud": mcp_oauth.RESOURCE, "sub": "user_test", "exp": now + 300, "iat": now},
            priv,
            algorithm="RS256",
            headers={"typ": "at+jwt", "kid": "k1"},
        )
        with patch.object(mcp_oauth, "_key_for", return_value=pub):
            claims = mcp_oauth.verify(good_tok)
            self.assertEqual(claims["sub"], "user_test")

            # Wrong issuer
            bad_iss = jwt.encode(
                {"iss": "https://evil.example", "aud": mcp_oauth.RESOURCE, "sub": "u", "exp": now + 300, "iat": now},
                priv, algorithm="RS256", headers={"typ": "at+jwt", "kid": "k1"},
            )
            with self.assertRaises(mcp_oauth.InvalidToken):
                mcp_oauth.verify(bad_iss)

            # Wrong audience
            bad_aud = jwt.encode(
                {"iss": mcp_oauth.ISSUER, "aud": "https://other.example/mcp", "sub": "u", "exp": now + 300, "iat": now},
                priv, algorithm="RS256", headers={"typ": "at+jwt", "kid": "k1"},
            )
            with self.assertRaises(mcp_oauth.InvalidToken):
                mcp_oauth.verify(bad_aud)

            # Expired token
            exp_tok = jwt.encode(
                {"iss": mcp_oauth.ISSUER, "aud": mcp_oauth.RESOURCE, "sub": "u", "exp": now - 60, "iat": now - 120},
                priv, algorithm="RS256", headers={"typ": "at+jwt", "kid": "k1"},
            )
            with self.assertRaises(mcp_oauth.InvalidToken):
                mcp_oauth.verify(exp_tok)


if __name__ == "__main__":
    unittest.main()
