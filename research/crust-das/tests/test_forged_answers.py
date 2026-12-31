"""What a lying server can try. Each forgery has a correct digest, so only the proofs can refuse it."""
from __future__ import annotations

import copy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import random
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from crust_das.audit import AuditError, audit_checkpoint
from crust_das.index_store import DasIndexStore, IndexConflictError
from crust_das.merkle import SortedMerkleTree, verify_inclusion, verify_nonmembership, verify_prefix_range
from crust_das.rpc_server import DasRpcHandler
from crust_das.schema import (
    SPL_TOKEN_PROGRAM_ID,
    SYSTEM_PROGRAM_ID,
    AccountChangeEvent,
    canonical_json_bytes,
    pubkey_to_base58,
    sha256_hex,
)
from crust_das.sdk_client import CrustDasClient
from crust_das.verifier import TrustedCheckpointPolicy, verify_receipt

import base64

U64 = 2**64 - 1


def raw_key(tag: str) -> bytes:
    return hashlib.sha256(tag.encode()).digest()


def key(tag: str) -> str:
    return pubkey_to_base58(raw_key(tag))


def token_bytes(mint: str, owner: str, amount: int, delegate: str | None = None, state: int = 1) -> bytes:
    """A token account as SPL packs it, by hand and not with the package's own code."""
    given = struct.pack("<I", 1) + raw_key(delegate) if delegate else bytes(36)
    return raw_key(mint) + raw_key(owner) + struct.pack("<Q", amount) + given + bytes([state]) + bytes(12) + struct.pack("<Q", 3 if delegate else 0) + bytes(36)


def mint_bytes(supply: int, decimals: int = 6) -> bytes:
    return bytes(36) + struct.pack("<QBB", supply, decimals, 1) + bytes(36)


class Index:
    """A sealed index with a client and a policy that was made outside of it."""

    def __init__(self, test: unittest.TestCase) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.dir = Path(tmp.name)
        self.genesis, self.version = key("genesis"), 0
        self.store = self.open()
        test.addCleanup(tmp.cleanup)
        test.addCleanup(self.store.close)

    def open(self, **changed) -> DasIndexStore:
        given = {"genesis_hash": self.genesis, "cluster": "localnet", "trust_level": "fixture_replay", **changed}
        return DasIndexStore(self.dir / "index.sqlite", self.dir / "events.jsonl", **given)

    def event(self, slot: int, account: str, data: bytes, owner: str = SPL_TOKEN_PROGRAM_ID, lamports: int = 1, **changed) -> AccountChangeEvent:
        self.version += 1
        given = dict(
            genesis_hash=self.genesis, slot=slot, blockhash=key(f"block {slot}"), parent_blockhash=key(f"block {slot - 1}"),
            session_id="s", write_version=self.version, pubkey=key(account), owner=owner, lamports=lamports,
            executable=False, rent_epoch=0, data_b64=base64.b64encode(data).decode(), data_sha256=sha256_hex(data),
        )
        return AccountChangeEvent(**{**given, **changed})

    def put(self, *args, **changed) -> None:
        self.store.ingest_event(self.event(*args, **changed))

    def close(self, slot: int, account: str) -> None:
        self.put(slot, account, b"", SYSTEM_PROGRAM_ID, 0, is_tombstone=True)

    def seal(self) -> "Index":
        self.checkpoint = self.store.seal_checkpoint()
        self.policy = TrustedCheckpointPolicy.for_checkpoint(self.checkpoint, "localnet")
        self.handler = DasRpcHandler(self.store)
        self.client = CrustDasClient(handler=self.handler)
        return self

    def ask(self, method: str, params: dict) -> tuple:
        got = self.handler.handle_single(
            {"jsonrpc": "2.0", "id": 1, "method": "getCrustAssetEvidence", "params": {"method": method, "params": params}}
        )["result"]
        return got["result"], json.loads(json.dumps(got["receipt"]))


def world(test: unittest.TestCase) -> Index:
    index = Index(test)
    index.put(10, "mint", mint_bytes(U64))
    index.put(10, "other mint", mint_bytes(0, 0))
    for at in range(5):
        index.put(11 + at, f"alice {at}", token_bytes("mint", "alice", [0, 1, U64, 7, 9][at], "helper" if at == 1 else None))
    index.put(20, "bob 0", token_bytes("other mint", "bob", 5, state=2))
    index.put(21, "gone", token_bytes("mint", "carol", 5))
    index.close(22, "gone")
    index.put(23, "multisig", bytes(355))
    index.put(24, "program", b"code", SYSTEM_PROGRAM_ID)
    return index.seal()


class TestForgedAnswers(unittest.TestCase):
    def setUp(self) -> None:
        self.index = world(self)

    def refused(self, name: str, result, receipt, request=None, policy=None) -> None:
        receipt["result_digest"] = sha256_hex(canonical_json_bytes(result))
        got = verify_receipt(receipt, result, policy or self.index.policy, request=request)
        self.assertFalse(got.ok, f"forgery accepted: {name}")

    QUERIES = [
        ("getAsset", {"id": key("mint")}),
        ("getAsset", {"id": key("alice 2")}),
        ("getAsset", {"id": key("nobody")}),
        ("getAsset", {"id": key("gone")}),
        ("getAssets", {"ids": [key("alice 1"), key("nobody"), key("mint"), key("gone")]}),
        ("getAssetBatch", {"ids": [key("bob 0")]}),
        ("getAssetsByOwner", {"ownerAddress": key("alice"), "limit": 2, "page": 2}),
        ("getAssetsByOwner", {"ownerAddress": key("nobody")}),
        ("getTokenAccounts", {"ownerAddress": key("alice"), "limit": 3}),
        ("getTokenAccounts", {"mintAddress": key("mint"), "limit": 100}),
    ]

    def test_honest_answers_verify_and_say_why_an_asset_is_null(self) -> None:
        for method, params in self.QUERIES:
            got = self.index.client.query_verified(method, params, self.index.policy)
            self.assertTrue(got.verified, f"{method} {params}: {got.verification_reason}")
        result, receipt = self.index.ask("getAssets", {"ids": [key(x) for x in ("mint", "nobody", "gone", "multisig", "program")]})
        got = verify_receipt(receipt, result, self.index.policy)
        self.assertEqual(list(got.asset_status.values()), ["asset", "absent", "closed", "unsupported_layout", "not_a_token_program_account"])
        self.assertEqual([one is None for one in result], [False, True, True, True, True])

    def test_no_field_of_an_answer_can_be_changed(self) -> None:
        """Change, remove or add every single value of every answer."""
        tried = 0

        def places(value, path=()):
            yield path
            if isinstance(value, (dict, list)):
                for name in value if isinstance(value, dict) else range(len(value)):
                    yield from places(value[name], path + (name,))

        for method, params in self.QUERIES:
            result, receipt = self.index.ask(method, params)
            for path in places(result):
                for change in (lambda v: None if v is not None else 0, lambda v: 7 if v != 7 else 8, lambda v: [], "remove", "add"):
                    root = {"root": copy.deepcopy(result)}
                    at, last = root, "root"
                    for step in path:
                        at, last = at[last], step
                    if change == "remove":
                        del at[last]
                    elif change == "add":
                        if not isinstance(at[last], dict):
                            continue
                        at[last]["extra"] = 1
                    else:
                        at[last] = change(at[last])
                    forged = root.get("root")
                    if canonical_json_bytes(forged) == canonical_json_bytes(result):
                        continue
                    tried += 1
                    self.refused(f"{method} {path}", forged, copy.deepcopy(receipt))
        self.assertGreater(tried, 1000)

    def test_no_word_of_a_receipt_can_be_changed(self) -> None:
        free = {"toolchain_hashes", "freshness", "limitations"}  # the server's own words, see `limitations`
        for method, params in self.QUERIES:
            result, receipt = self.index.ask(method, params)
            for name in receipt:
                if name in free or name == "result_digest":
                    continue
                for value in (None, 1, "x", [], {}, True):
                    if receipt[name] != value or type(receipt[name]) is not type(value):
                        self.refused(f"{method} {name}={value!r}", result, {**copy.deepcopy(receipt), name: value})
                missing = copy.deepcopy(receipt)
                del missing[name]
                if receipt[name] is not None:  # a missing cursor means no cursor
                    self.refused(f"{method} without {name}", result, missing)

    def test_stronger_words_than_the_checkpoint_has(self) -> None:
        result, receipt = self.index.ask("getAsset", {"id": key("mint")})
        for level in ("local_agave_snapshot", "independently_replayed_scoped", "consensus_authenticated"):
            self.refused(level, result, {**copy.deepcopy(receipt), "source_trust_level": level})
        forged = copy.deepcopy(receipt)
        forged["claims"]["solana_bank_hash_bound"] = True
        self.refused("bank hash", result, forged)
        fields = {name: getattr(self.index.policy, name) for name in ("genesis_hash", "expected_cluster", "checkpoint_slot", "index_root")}
        self.refused("nobody vouches for the trust level", result, copy.deepcopy(receipt), policy=TrustedCheckpointPolicy(**fields, checkpoint_complete=True))
        for complete in (None, False):
            policy = TrustedCheckpointPolicy(**fields, checkpoint_trust_level="fixture_replay", checkpoint_complete=complete)
            self.refused("nobody vouches for completeness", result, copy.deepcopy(receipt), policy=policy)

    def test_the_answer_to_another_question(self) -> None:
        asked = ("getTokenAccounts", {"ownerAddress": key("alice"), "limit": 2})
        others = [
            ("getTokenAccounts", {"ownerAddress": key("bob"), "limit": 2}),
            ("getTokenAccounts", {"ownerAddress": key("alice"), "limit": 3}),
            ("getTokenAccounts", {"ownerAddress": key("alice"), "limit": 2, "page": 2}),
            ("getTokenAccounts", {"mintAddress": key("mint"), "limit": 2}),
            ("getAssetsByOwner", {"ownerAddress": key("alice"), "limit": 2}),
        ]
        for method, params in others:
            result, receipt = self.index.ask(method, params)
            self.assertTrue(verify_receipt(receipt, result, self.index.policy).ok)
            self.refused(f"{method} {params}", result, receipt, request=asked)

    def test_rows_of_one_account_do_not_serve_another(self) -> None:
        result, receipt = self.index.ask("getTokenAccounts", {"ownerAddress": key("alice"), "limit": 2})
        first, second = (one["address"] for one in result["token_accounts"])
        for name in ("proof", "data_b64"):
            forged = copy.deepcopy(receipt)
            forged["rows"][first][name] = receipt["rows"][second][name]
            self.refused(f"{name} of another account", result, forged)
        extra = copy.deepcopy(receipt)
        extra["rows"][key("mint")] = self.index.ask("getAsset", {"id": key("mint")})[1]["rows"][key("mint")]
        self.refused("a row that the answer does not use", result, extra)

    def test_index_that_disagrees_with_its_rows_is_refused(self) -> None:
        """The owner index is committed next to the accounts, but may still say something else."""
        entry = json.loads(self.index.store._conn.execute("SELECT entry_json FROM idx_owner_assets WHERE asset_id=?", (key("alice 3"),)).fetchone()[0])
        entry["amount"] = 10**12
        self.index.store._conn.execute("UPDATE idx_owner_assets SET entry_json=? WHERE asset_id=?", (canonical_json_bytes(entry).decode(), key("alice 3")))
        self.index.store._conn.commit()
        with self.assertRaisesRegex(IndexConflictError, "the owner index is not what the accounts say"):
            self.index.seal()
        self.index.store._check_indexes = lambda *_: None           # a server that seals it all the same
        self.index.seal()
        got = self.index.client.query_verified("getTokenAccounts", {"ownerAddress": key("alice")}, self.index.policy)
        self.assertFalse(got.verified)
        self.assertIn("not what its committed row says", got.verification_reason)

    def test_an_account_that_is_in_no_index(self) -> None:
        """The case that no receipt can show: every proof holds, and an account of alice is on no page."""
        rows = self.index.store.primary_rows()
        self.assertEqual(audit_checkpoint(rows, self.index.checkpoint).index_root, self.index.checkpoint.index_root)
        for table, column in (("idx_owner_assets", "asset_id"), ("idx_mint_accounts", "account_pubkey")):
            self.index.store._conn.execute(f"DELETE FROM {table} WHERE {column}=?", (key("alice 3"),))
        self.index.store._conn.commit()
        with self.assertRaises(IndexConflictError):
            self.index.seal()
        self.index.store._check_indexes = lambda *_: None
        self.index.seal()
        with self.assertRaisesRegex(AuditError, "owner_index_root is not the one"):
            audit_checkpoint(rows, self.index.checkpoint)
        for method, params in (("getTokenAccounts", {"ownerAddress": key("alice")}), ("getTokenAccounts", {"mintAddress": key("mint")}),
                               ("getAssetsByOwner", {"ownerAddress": key("alice")})):
            for said in (None, False):
                policy = replace(self.index.policy, checkpoint_indexes_checked=said)
                got = self.index.client.query_verified(method, params, policy)
                self.assertFalse(got.verified)
                self.assertIn("INDEX_NOT_CHECKED", got.verification_reason)
                result, receipt = self.index.ask(method, params)
                loose = verify_receipt(receipt, result, replace(policy, require_complete_coverage=False), request=(method, params))
                self.assertTrue(loose.ok, loose.reason)
                self.assertFalse(loose.verified_claims["query_completeness_verified"])
        one = self.index.client.query_verified("getAsset", {"id": key("alice 3")}, replace(self.index.policy, checkpoint_indexes_checked=None))
        self.assertTrue(one.verified)                               # one account needs no index

    def test_an_audit_believes_no_row(self) -> None:
        rows, checkpoint = self.index.store.primary_rows(), self.index.checkpoint
        at = next(n for n, (row, _) in enumerate(rows) if row["pubkey"] == key("alice 3"))
        for why, changed in (("another amount", ({**rows[at][0], "decoded": {**rows[at][0]["decoded"], "amount": 8}}, rows[at][1])),
                             ("not a token account", ({**rows[at][0], "asset_kind": "unsupported_layout", "decoded": None}, rows[at][1])),
                             ("other bytes", (rows[at][0], rows[at - 1][1]))):
            with self.assertRaises(AuditError, msg=why):
                audit_checkpoint([*rows[:at], changed, *rows[at + 1:]], checkpoint)
        for why, some in (("one left out", rows[:at] + rows[at + 1:]), ("one twice", [*rows, rows[at]])):
            with self.assertRaises(AuditError, msg=why):
                audit_checkpoint(some, checkpoint)
        with self.assertRaises(AuditError):
            audit_checkpoint(rows, replace(checkpoint, slot=checkpoint.slot + 1))

    def test_committed_fields_that_its_bytes_do_not_say(self) -> None:
        """The indexer decoded wrongly, or lied, before it sealed the checkpoint."""
        row = json.loads(self.index.store._conn.execute("SELECT decoded_json FROM accounts WHERE pubkey=?", (key("mint"),)).fetchone()[0])
        row["supply"] = 5
        self.index.store._conn.execute("UPDATE accounts SET decoded_json=? WHERE pubkey=?", (json.dumps(row), key("mint")))
        self.index.store._conn.commit()
        self.index.seal()
        got = self.index.client.query_verified("getAsset", {"id": key("mint")}, self.index.policy)
        self.assertFalse(got.verified)
        self.assertIn("not what its bytes say", got.verification_reason)

    def test_pages_join_to_the_whole_list(self) -> None:
        for limit in range(1, 8):
            seen, cursor = [], None
            while True:
                params = {"ownerAddress": key("alice"), "limit": limit, **({"cursor": cursor} if cursor else {})}
                got = self.index.client.query_verified("getTokenAccounts", params, self.index.policy)
                self.assertTrue(got.verified, got.verification_reason)
                seen += [one["address"] for one in got.data["token_accounts"]]
                cursor = got.data["cursor"]
                if cursor is None:
                    break
            self.assertEqual(seen, sorted(key(f"alice {at}") for at in range(5)))


class TestTreeSize(unittest.TestCase):
    """The size is not in the root, so a server could claim another one."""

    def test_every_size_and_every_claimed_size(self) -> None:
        for size in range(1, 34):
            tree = SortedMerkleTree([(b"%03d" % (2 * at), b"v") for at in range(size)])
            for claimed in range(1, 70):
                for at in range(size):
                    proof = {**tree.inclusion_proof_at(at), "tree_size": claimed}
                    if claimed == size:
                        self.assertTrue(verify_inclusion(proof, tree.root_hex)[0])
                    elif at == claimed - 1:
                        self.assertFalse(verify_inclusion(proof, tree.root_hex)[0], (size, claimed))
            last = tree.inclusion_proof_at(size - 1)
            self.assertFalse(verify_inclusion({**last, "index": size, "tree_size": size + 1}, tree.root_hex)[0], size)

    def test_present_keys_are_never_absent_and_ranges_never_short(self) -> None:
        for size in range(1, 20):
            tree = SortedMerkleTree([(b"%03d" % at, b"v") for at in range(size)])
            for claimed in range(1, size):
                neighbour = {**tree.inclusion_proof_at(claimed - 1), "tree_size": claimed}
                forged = {
                    "kind": "nonmembership", "root": tree.root_hex, "tree_size": claimed,
                    "target_key_hex": (b"%03d" % claimed).hex(), "left_neighbor": neighbour, "right_neighbor": None,
                }
                self.assertFalse(verify_nonmembership(forged, tree.root_hex, b"%03d" % claimed)[0], (size, claimed))
                page = tree.prove_prefix_range(b"0", 0, 1)
                page.update(tree_size=claimed, prefix_hi_index=claimed, total_matching=claimed)
                for one in [*page["inclusions"], page["last_leaf"]]:
                    one["tree_size"] = claimed
                for last in (page["last_leaf"], None, neighbour):
                    self.assertFalse(verify_prefix_range({**page, "last_leaf": last}, tree.root_hex, b"0", 0, 1)[0], (size, claimed))

    def test_numbers_that_are_not_plain_integers(self) -> None:
        tree = SortedMerkleTree([(b"a", b""), (b"b", b"")])
        for bad in (True, "0", 0.0, -1, None):
            self.assertFalse(verify_inclusion({**tree.inclusion_proof_at(0), "index": bad}, tree.root_hex)[0])
            self.assertFalse(verify_inclusion({**tree.inclusion_proof_at(0), "tree_size": bad}, tree.root_hex)[0])


class TestStoreAndSource(unittest.TestCase):
    def test_refused_event_leaves_journal_and_index_alone(self) -> None:
        index = world(self)
        before, offset = index.store.snapshot_state_dict(), index.store.event_log.offset
        conflict = index.event(24, "program", b"other", SYSTEM_PROGRAM_ID, write_version=index.version)
        for name, event in {
            "conflicting update": conflict,
            "second block of a slot": index.event(24, "x", b"", blockhash=key("fork")),
            "parent in a later slot": index.event(9, "x", b"", parent_blockhash=key("block 15")),
            "block under two slots": index.event(30, "x", b"", blockhash=key("block 24")),
            "a chain that skips a rooted slot": index.event(25, "x", b"", parent_blockhash=key("block 20")),
            "two sessions in one slot": index.event(24, "program", b"more", SYSTEM_PROGRAM_ID, session_id="t"),
        }.items():
            with self.assertRaises(RuntimeError, msg=name):
                index.store.ingest_event(event)
            self.assertEqual(index.store.event_log.offset, offset, name)
        self.assertEqual(index.store.snapshot_state_dict(), before)
        self.assertEqual(index.store.rebuild_from_log().primary_root, index.checkpoint.primary_root)

    def test_checkpoint_slots(self) -> None:
        index = world(self)
        with self.assertRaises(RuntimeError):
            index.store.seal_checkpoint(slot=23)  # it holds accounts of slot 24
        index.store.seal_checkpoint(slot=30)
        with self.assertRaises(RuntimeError):
            index.store.seal_checkpoint(slot=29)

    def test_restart_after_a_crash_between_journal_and_index(self) -> None:
        index = world(self)
        with self.assertRaises(RuntimeError):
            index.store.ingest_event(index.event(25, "late", token_bytes("mint", "alice", 1)), inject_crash_before_commit=True)
        self.assertIsNone(index.store.get_account_row(key("late")))
        index.store.close()
        index.store = index.open()
        self.assertIsNotNone(index.store.get_account_row(key("late")))
        self.addCleanup(index.store.close)

    def test_an_index_keeps_its_name(self) -> None:
        index = world(self)
        index.store.close()
        for changed in ({"trust_level": "independently_replayed_scoped"}, {"cluster": "mainnet"}, {"genesis_hash": key("x")}, {"complete_domain": False}):
            with self.assertRaises(RuntimeError, msg=changed):
                index.open(**changed)

    def test_random_histories_against_a_plain_dictionary(self) -> None:
        """Random transfers, closes and reopens. The expected answers use no code of the package."""
        for seed in range(12):
            random_, index, accounts = random.Random(seed), Index(self), {}
            index.put(0, "m0", mint_bytes(1)); index.put(0, "m1", mint_bytes(U64))
            for slot in range(1, 40):
                name = f"account {random_.randrange(12)}"
                if name in accounts and random_.random() < 0.3:
                    del accounts[name]
                    index.close(slot, name)
                else:
                    accounts[name] = (f"m{random_.randrange(2)}", f"owner {random_.randrange(3)}", random_.choice([0, 1, U64, random_.randrange(U64)]))
                    index.put(slot, name, token_bytes(*accounts[name]))
            index.seal()
            for at, side in ((0, "mint"), (1, "owner")):
                for who in [f"m{x}" for x in range(3)] if side == "mint" else [f"owner {x}" for x in range(4)]:
                    want = sorted((key(name), account[2]) for name, account in accounts.items() if account[at] == who)
                    for limit in (1, 3, 100):
                        for page in range(1, len(want) // limit + 3):
                            got = index.client.query_verified("getTokenAccounts", {f"{side}Address": key(who), "limit": limit, "page": page}, index.policy)
                            self.assertTrue(got.verified, got.verification_reason)
                            self.assertEqual(got.data["total"], len(want))
                            self.assertEqual([(one["address"], one["amount"]) for one in got.data["token_accounts"]], want[(page - 1) * limit:page * limit])


if __name__ == "__main__":
    unittest.main()
