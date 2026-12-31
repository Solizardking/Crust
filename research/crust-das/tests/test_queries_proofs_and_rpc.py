"""Required offline tests: queries, pagination, negative/tamper verifier matrix, HTTP quotas & fallback badge."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from crust_das.index_store import DasIndexStore
from crust_das.rpc_server import (
    DasRpcHandler,
    TokenBucketLimiter,
    UNSUPPORTED_OPENRPC_METHODS,
    make_local_http_server,
)
from crust_das.schema import AccountChangeEvent, pubkey_to_base58
from crust_das.sdk_client import CrustDasClient
from crust_das.verifier import TrustedCheckpointPolicy, verify_receipt


def _pk(tag: str) -> str:
    return pubkey_to_base58(hashlib.sha256(tag.encode()).digest())


class TestQueriesProofsAndRpc(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.fx = json.loads((ROOT / "fixtures" / "synthetic_lifecycle.json").read_text(encoding="utf-8"))
        self.genesis = self.fx["source"]["genesis_hash"]
        self.store = DasIndexStore(
            Path(self.tmp.name) / "idx.sqlite",
            Path(self.tmp.name) / "events.jsonl",
            genesis_hash=self.genesis,
            cluster="localnet",
            trust_level="fixture_replay",
            complete_domain=True,
        )
        for e in self.fx["events"]:
            self.store.ingest_event(AccountChangeEvent.from_dict(e))
        self.cp = self.store.seal_checkpoint()
        self.handler = DasRpcHandler(self.store)
        self.client = CrustDasClient(handler=self.handler)
        self.policy = TrustedCheckpointPolicy(
            genesis_hash=self.genesis,
            expected_cluster="localnet",
            checkpoint_slot=self.cp.slot,
            index_root=self.cp.index_root,
            checkpoint_trust_level="fixture_replay",
            checkpoint_complete=True,
            checkpoint_indexes_checked=True,
            min_trust_level="fixture_replay",
            max_slot_lag=10,
            current_reference_slot=self.cp.slot + 2,
            require_complete_coverage=True,
        )

    def tearDown(self) -> None:
        self.store.close()
        self.tmp.cleanup()

    def test_supported_methods_and_verified_receipts(self) -> None:
        accts = self.fx["accounts"]
        # 1. getAsset (existing mint + missing key nonmembership + closed tombstone)
        r1 = self.client.query_verified("getAsset", {"id": accts["mint_legacy"]}, self.policy)
        self.assertTrue(r1.verified, r1.verification_reason)
        self.assertEqual(r1.data["token_info"]["supply"], 2**64 - 1)

        missing_pk = _pk("definitely-missing-key")
        r_miss = self.client.query_verified("getAsset", {"id": missing_pk}, self.policy)
        self.assertTrue(r_miss.verified, r_miss.verification_reason)
        self.assertIsNone(r_miss.data)
        self.assertEqual(r_miss.receipt["proof_type"], "primary_nonmembership")

        # 2. getAssets + Helius compat alias getAssetBatch
        r_batch = self.client.query_verified(
            "getAssetBatch", {"ids": [accts["mint_legacy"], missing_pk, accts["mint_t22"]]}, self.policy
        )
        self.assertTrue(r_batch.verified, r_batch.verification_reason)
        self.assertEqual(len(r_batch.data), 3)
        self.assertIsNone(r_batch.data[1])
        self.assertEqual(r_batch.data[2]["content"]["metadata"]["symbol"], "CST22")

        # 3. getAssetsByOwner with limit=1 cursor pagination (Alice owns 2 accounts: legacy + t22)
        p1 = self.client.query_verified(
            "getAssetsByOwner", {"ownerAddress": accts["owner_alice"], "limit": 1}, self.policy
        )
        self.assertTrue(p1.verified, p1.verification_reason)
        self.assertEqual(p1.data["total"], 2)
        self.assertEqual(len(p1.data["items"]), 1)
        self.assertIsNotNone(p1.data["cursor"])

        p2 = self.client.query_verified(
            "getAssetsByOwner",
            {"ownerAddress": accts["owner_alice"], "limit": 1, "cursor": p1.data["cursor"]},
            self.policy,
        )
        self.assertTrue(p2.verified, p2.verification_reason)
        self.assertEqual(len(p2.data["items"]), 1)
        self.assertIsNone(p2.data["cursor"])
        # No gaps, no duplicates
        ids_seen = [p1.data["items"][0]["id"], p2.data["items"][0]["id"]]
        self.assertEqual(len(set(ids_seen)), 2)

        # 4. getTokenAccounts by mint (t22 mint has Alice normal + Bob confidential)
        t22_res = self.client.query_verified(
            "getTokenAccounts", {"mintAddress": accts["mint_t22"], "limit": 10}, self.policy
        )
        self.assertTrue(t22_res.verified, t22_res.verification_reason)
        self.assertEqual(t22_res.data["total"], 2)
        by_addr = {a["address"]: a for a in t22_res.data["token_accounts"]}
        self.assertEqual(by_addr[accts["acct_alice_t22"]]["amount"], 1_000_000)
        # Confidential transfer account MUST have amount=None (never fabricated)
        self.assertIsNone(by_addr[accts["acct_bob_conf"]]["amount"])

        # Carol closed her account -> owner query returns 0 rows with verified completeness!
        carol_res = self.client.query_verified(
            "getAssetsByOwner", {"ownerAddress": accts["owner_carol"], "limit": 10}, self.policy
        )
        self.assertTrue(carol_res.verified, carol_res.verification_reason)
        self.assertEqual(carol_res.data["total"], 0)
        self.assertEqual(carol_res.data["items"], [])

    def test_unsupported_methods_and_bad_pagination_rejected(self) -> None:
        accts = self.fx["accounts"]
        for m in UNSUPPORTED_OPENRPC_METHODS:
            resp = self.handler.handle_single({"jsonrpc": "2.0", "id": 1, "method": m, "params": {}})
            self.assertIn("error", resp)
            self.assertEqual(resp["error"]["code"], -32051)

        # Bad cursor, mixed cursor+page, before/after, invalid limit, wrong sort
        bad_cases = [
            ("getAssetsByOwner", {"ownerAddress": accts["owner_alice"], "cursor": "!!!not-base64!!!"}),
            ("getAssetsByOwner", {"ownerAddress": accts["owner_alice"], "page": 1, "cursor": "abc"}),
            ("getAssetsByOwner", {"ownerAddress": accts["owner_alice"], "before": "x"}),
            ("getAssetsByOwner", {"ownerAddress": accts["owner_alice"], "limit": 0}),
            ("getAssetsByOwner", {"ownerAddress": accts["owner_alice"], "limit": 101}),
            ("getAssetsByOwner", {"ownerAddress": accts["owner_alice"], "sortBy": {"sortBy": "created"}}),
            ("getTokenAccounts", {}),  # neither owner nor mint
            ("getTokenAccounts", {"ownerAddress": accts["owner_alice"], "mintAddress": accts["mint_legacy"]}),  # composite
        ]
        for method, params in bad_cases:
            resp = self.handler.handle_single({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
            self.assertIn("error", resp, f"Expected error for {method} {params}")

        # Cursor bound to Alice rejected when reused on Bob
        p1 = self.client.get_assets_by_owner(accts["owner_alice"], limit=1)
        resp_wrong_filter = self.handler.handle_single(
            {"jsonrpc": "2.0", "id": 2, "method": "getAssetsByOwner", "params": {"ownerAddress": accts["owner_bob"], "cursor": p1["cursor"]}}
        )
        self.assertEqual(resp_wrong_filter["error"]["code"], -32602)

    def test_receipt_tamper_matrix_all_fail(self) -> None:
        accts = self.fx["accounts"]
        ok_resp = self.client.query_verified(
            "getAssetsByOwner", {"ownerAddress": accts["owner_alice"], "limit": 10}, self.policy
        )
        self.assertTrue(ok_resp.verified)
        base_receipt = ok_resp.receipt
        base_data = ok_resp.data
        assert base_receipt is not None

        def assert_tamper_fails(mut_receipt, mut_data, pol=self.policy, label="") -> None:
            vr = verify_receipt(mut_receipt, mut_data, pol)
            self.assertFalse(vr.ok, f"Tamper '{label}' unexpectedly passed verification!")

        # Tamper index_root
        r = copy.deepcopy(base_receipt); r["index_root"] = "a" * 64
        assert_tamper_fails(r, base_data, label="index_root")
        # Tamper primary_root
        r = copy.deepcopy(base_receipt); r["primary_root"] = "b" * 64
        assert_tamper_fails(r, base_data, label="primary_root")
        # Tamper genesis_hash (cross-cluster)
        r = copy.deepcopy(base_receipt); r["genesis_hash"] = _pk("other-cluster")
        assert_tamper_fails(r, base_data, label="cross_cluster_genesis")
        # Tamper checkpoint_slot (mixed checkpoint)
        r = copy.deepcopy(base_receipt); r["checkpoint_slot"] += 1
        assert_tamper_fails(r, base_data, label="mixed_checkpoint_slot")
        # Tamper filter/ownerAddress
        r = copy.deepcopy(base_receipt); r["normalized_params"]["ownerAddress"] = accts["owner_bob"]
        assert_tamper_fails(r, base_data, label="filter_owner")
        # Tamper cursor
        r = copy.deepcopy(base_receipt); r["cursor"] = "tampered"
        assert_tamper_fails(r, base_data, label="cursor")
        # Tamper source trust below policy
        r = copy.deepcopy(base_receipt); r["source_trust_level"] = "rpc_observed_unauthenticated"
        assert_tamper_fails(r, base_data, label="downgraded_trust")
        # Tamper omitted row in returned data
        d = copy.deepcopy(base_data); d["items"] = d["items"][:1]
        assert_tamper_fails(base_receipt, d, label="omitted_row")
        # Tamper duplicate row in returned data
        d = copy.deepcopy(base_data); d["items"] = [d["items"][0], d["items"][0]]
        assert_tamper_fails(base_receipt, d, label="duplicate_row")
        # Tamper Merkle sibling hash
        r = copy.deepcopy(base_receipt)
        if r["proof"]["inclusions"][0]["siblings"]:
            r["proof"]["inclusions"][0]["siblings"][0]["hash"] = "0" * 64
            assert_tamper_fails(r, base_data, label="merkle_sibling")
        # Stale checkpoint policy
        stale_pol = TrustedCheckpointPolicy(
            genesis_hash=self.genesis,
            expected_cluster="localnet",
            checkpoint_slot=self.cp.slot,
            index_root=self.cp.index_root,
            checkpoint_trust_level="fixture_replay",
            checkpoint_complete=True,
            min_trust_level="fixture_replay",
            max_slot_lag=5,
            current_reference_slot=self.cp.slot + 100,
        )
        assert_tamper_fails(base_receipt, base_data, pol=stale_pol, label="stale_checkpoint")

    def test_gap_fails_closed_and_fallback_never_sets_verified(self) -> None:
        accts = self.fx["accounts"]
        # Record a gap and seal new checkpoint
        self.store.record_gap(105, 110, "simulated missed slots")
        self.store.seal_checkpoint(slot=110)

        # Standard RPC fails closed with -32052
        resp = self.handler.handle_single(
            {"jsonrpc": "2.0", "id": 1, "method": "getAsset", "params": {"id": accts["mint_legacy"]}}
        )
        self.assertEqual(resp["error"]["code"], -32052)

        # SDK fallback NEVER displays verified=True
        fb = self.client.query_verified(
            "getAsset", {"id": accts["mint_legacy"]}, self.policy, allow_unverified_fallback=True
        )
        self.assertFalse(fb.verified)
        self.assertTrue(fb.fallback_used)

    def test_http_harness_oversized_batch_and_rate_limit(self) -> None:
        accts = self.fx["accounts"]
        # Rate limit test
        rl_handler = DasRpcHandler(self.store, rate_limiter=TokenBucketLimiter(rate_per_sec=0.0, burst=1))
        ok1 = rl_handler.handle_single({"jsonrpc": "2.0", "id": 1, "method": "getAsset", "params": {"id": accts["mint_legacy"]}})
        self.assertIn("result", ok1)
        rl2 = rl_handler.handle_single({"jsonrpc": "2.0", "id": 2, "method": "getAsset", "params": {"id": accts["mint_legacy"]}})
        self.assertEqual(rl2["error"]["code"], -32029)

        # Oversized raw request & oversized batch
        huge = b"{" + b" " * 70_000 + b"}"
        out_huge = json.loads(self.handler.handle_raw_bytes(huge).decode())
        self.assertEqual(out_huge["error"]["code"], -32600)
        huge_batch = json.dumps([{"jsonrpc": "2.0", "id": i, "method": "getAsset", "params": {"id": accts["mint_legacy"]}} for i in range(20)]).encode()
        out_batch = json.loads(self.handler.handle_raw_bytes(huge_batch).decode())
        self.assertEqual(out_batch["error"]["code"], -32600)

        # End-to-end loopback HTTP server + SDK client
        srv = make_local_http_server(self.handler, host="127.0.0.1", port=0)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            http_client = CrustDasClient(rpc_url=f"http://127.0.0.1:{port}/")
            res = http_client.query_verified("getAsset", {"id": accts["mint_legacy"]}, self.policy)
            self.assertTrue(res.verified, res.verification_reason)
            self.assertEqual(res.data["id"], accts["mint_legacy"])

            # HTTP 413 on oversized payload
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/",
                data=b"x" * 70_000,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=5)
            self.assertEqual(ctx.exception.code, 413)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
