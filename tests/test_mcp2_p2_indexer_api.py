"""Tests for Crust MCP 2.0 P2: I3 Typed SDK/MCP Indexer Queries & Section 5 Portal Preview."""
from __future__ import annotations

import base64
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "sdk" / "python"))

from crust_sdk.chain_index import ChainIndexClient, decode_cursor, encode_cursor
from studio import toolchain


class IndexerMcpAndSdkTests(unittest.TestCase):
    def test_status_checkpoint_and_block_72_witness(self):
        st = toolchain.call_tool("crust_index_status", {})
        self.assertEqual(st["schema"], "crust/chain-index/v1")
        self.assertEqual(st["commitment"], "confirmed-local")
        self.assertEqual(st["block_count"], 68)
        self.assertEqual(st["transaction_count"], 162)
        self.assertEqual(st["excluded_events"]["simulation_refusal"], 6)
        self.assertFalse(st["evidence_layers"]["cryptographic_consensus"])

        cp = toolchain.call_tool("crust_index_get_checkpoint", {})
        self.assertEqual(cp["dataset_root"], st["dataset_root"])
        self.assertEqual(cp["checkpoint"]["max_slot"], 72)

        b72 = toolchain.call_tool("crust_index_get_block", {"slot": 72})
        self.assertEqual(b72["status"], "indexed")
        witness = b72["inclusion_witness"]
        self.assertTrue(witness["verified_locally"])

        # Independently verify the inclusion proof via crust_index_verify_query
        ver = toolchain.call_tool("crust_index_verify_query", {
            "leaf_hash": witness["leaf_hash"],
            "proof": witness["proof"],
            "dataset_root": witness["dataset_root"],
        })
        self.assertTrue(ver["verified"])
        self.assertTrue(ver["matches_current_dataset_root"])

        # Tampered leaf hash MUST fail verification
        bad_ver = toolchain.call_tool("crust_index_verify_query", {
            "leaf_hash": "0" * 64,
            "proof": witness["proof"],
            "dataset_root": witness["dataset_root"],
        })
        self.assertFalse(bad_ver["verified"])

        # Outside-range slot honestly labeled
        b999 = toolchain.call_tool("crust_index_get_block", {"slot": 999})
        self.assertEqual(b999["status"], "outside_covered_range")

    def test_transaction_lookup_and_simulation_exclusion(self):
        b5 = toolchain.call_tool("crust_index_get_block", {"slot": 5})
        if b5["transactions"]:
            sig = b5["transactions"][0]["signature"]
            tx = toolchain.call_tool("crust_index_get_transaction", {"signature": sig})
            self.assertEqual(tx["status"], "indexed")
            self.assertEqual(tx["transaction"]["slot"], 5)

        missing = toolchain.call_tool("crust_index_get_transaction", {"signature": "ff" * 64})
        self.assertEqual(missing["status"], "missing_in_covered_range")

        with self.assertRaises(ValueError):
            toolchain.call_tool("crust_index_get_transaction", {"signature": "not-hex"})

    def test_program_activity_pagination_and_cursor_binding(self):
        prog = "11111111111111111111111111111111"
        res = toolchain.call_tool("crust_index_get_program_activity", {"program_id": prog, "limit": 10})
        self.assertEqual(res["status"], "ok")
        self.assertEqual(res["limit"], 10)

        # Valid cursor round-trip
        root = res["dataset_root"]
        scope = f"program_activity:{prog}"
        cur = encode_cursor(dataset_root=root, scope=scope, offset=0)
        self.assertEqual(decode_cursor(cur, expected_root=root, expected_scope=scope), 0)

        # Tampered dataset_root cursor MUST be refused
        bad_root_cur = encode_cursor(dataset_root="0" * 64, scope=scope, offset=0)
        with self.assertRaises(ValueError):
            toolchain.call_tool("crust_index_get_program_activity", {"program_id": prog, "cursor": bad_root_cur})

        # Cross-scope cursor MUST be refused
        bad_scope_cur = encode_cursor(dataset_root=root, scope="program_activity:OtherProgram", offset=0)
        with self.assertRaises(ValueError):
            toolchain.call_tool("crust_index_get_program_activity", {"program_id": prog, "cursor": bad_scope_cur})

        # Limit out of bounds refused
        with self.assertRaises(ValueError):
            toolchain.call_tool("crust_index_get_program_activity", {"program_id": prog, "limit": 500})

    def test_portal_preview_links_and_honest_disclaimers(self):
        html = (ROOT / "site" / "mcp2-portal-preview.html").read_text(encoding="utf-8")
        for url in (
            "https://crust.trade/mcp",
            "https://studio.crust.trade",
            "https://benchmarks.crust.trade",
            "https://observer.crust.trade",
            "https://percolator.crust.trade",
            "https://amm.crust.trade",
            "https://crust.trade/perps",
            "https://launch.crust.trade",
        ):
            self.assertIn(url, html)
        self.assertIn("not Solana consensus", html)
        self.assertIn("Degraded", html)


if __name__ == "__main__":
    unittest.main()
