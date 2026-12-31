"""Attacks on the receipt. All local, on made-up damage.

    CRUST_AFTERGLOW_AGAVE=BIN CRUST_AFTERGLOW_LEAN=BIN python3 -m unittest discover -s research/afterglow/tests

Without the two programs only the parts that need none are run, and the others are reported as skipped.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import receipt as r  # noqa: E402

HASH = "4TR1NcA9gfPg4gDCzT2kDxBjYMUiGBHArwCkQ5BeQ4oz"
AGAVE, LEAN = os.environ.get("CRUST_AFTERGLOW_AGAVE"), os.environ.get("CRUST_AFTERGLOW_LEAN")


def evidence() -> r.Evidence:
    return r.Evidence(HERE / "evidence" / "local-node", HASH, Path(AGAVE or "/nowhere"), Path(LEAN or "/nowhere"))


class Offline(unittest.TestCase):
    def test_genesis_gives_what_the_node_said(self) -> None:
        e, node = evidence(), json.loads((HERE / "evidence/local-node/node.json").read_text())
        digest = hashlib.sha256(e.genesis).digest()
        self.assertEqual(r.b58(digest), node["genesis"])
        self.assertEqual(r.shred_version(digest), node["shred_version"])
        g = r.read_genesis(e.genesis)
        self.assertEqual(g["slots_per_epoch"], node["schedule"]["slotsPerEpoch"])
        voter, = node["votes"]["current"]
        row, = r.stake_table(g["accounts"])
        self.assertEqual((row["vote"], row["node"]), (voter["votePubkey"], voter["nodePubkey"]))
        # The node was asked in epoch 3. Rewards had raised the stake by then: genesis is no source for that epoch.
        self.assertEqual(node["epoch"]["epoch"], 3)
        self.assertLess(row["stake"], voter["activatedStake"])

    def test_genesis_that_is_damaged(self) -> None:
        raw = evidence().genesis
        for bad in (raw[:-1], raw + b"\0", raw[:4000], b""):
            with self.assertRaises(r.Refusal):
                r.read_genesis(bad)

    def test_rank_order_and_doubles(self) -> None:
        def vote(node: int, key: int) -> tuple[str, bytes]:
            data = bytearray(200)
            data[0], data[4:36], data[144], data[145:193] = 3, bytes([node]) * 32, 1, bytes([key]) * 48
            return r.VOTE, bytes(data)

        def stake(voter: int, amount: int, activation: int = 2**64 - 1) -> tuple[str, bytes]:
            data = bytearray(200)
            data[0], data[124:156] = 2, bytes([voter]) * 32
            data[156:164], data[164:172] = amount.to_bytes(8, "little"), activation.to_bytes(8, "little")
            return r.STAKE, bytes(data)
        accounts = {bytes([1]) * 32: vote(1, 9), bytes([2]) * 32: vote(2, 8), bytes([3]) * 32: vote(3, 7), bytes([4]) * 32: vote(4, 6),
                    b"a": stake(1, 5), b"b": stake(2, 5), b"c": stake(3, 2), b"d": stake(3, 7)}
        self.assertEqual([(x["bls"][:2], x["stake"]) for x in r.stake_table(accounts)], [("07", 9), ("08", 5), ("09", 5)])  # no stake, no rank
        accounts[bytes([4]) * 32] = vote(4, 7)
        accounts[b"e"] = stake(4, 1)
        self.assertEqual([x["bls"][:2] for x in r.stake_table(accounts)], ["08", "09"])  # both with the same key drop out
        accounts[b"f"] = stake(1, 1, activation=3)
        with self.assertRaisesRegex(r.Refusal, "bootstrap"):
            r.stake_table(accounts)

    def test_strict_json(self) -> None:
        for bad in (b'{"a":1,"a":1}', b'{"a":1.0}', b'{"a":NaN}', b'{"a":1e3}', '{"a":"é"}'.encode(), b"{", b"[" * 100_000):
            with self.assertRaises(r.Refusal):
                r.strict_json(bad)

    def test_bitmap(self) -> None:
        self.assertEqual(r.signers("00030005", 3), [0, 2])
        for bad in ("0003", "01010001", "00040005", "0003000500", "02010001"):
            with self.assertRaises(r.Refusal):
                r.signers(bad, 3)

    def test_files_are_the_listed_ones(self) -> None:
        listed = {}
        for line in (HERE / "SHA256SUMS").read_text().splitlines():
            digest, name = line.split("  ")
            listed[name] = digest
            self.assertEqual(hashlib.sha256((HERE / name).read_bytes()).hexdigest(), digest, name)
        here = {str(p.relative_to(HERE)) for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts and "target" not in p.parts and ".lake" not in p.parts}
        self.assertEqual(set(listed), here - {"SHA256SUMS"})


@unittest.skipUnless(AGAVE and LEAN, "needs the two built programs")
class Checked(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.e = evidence()
        cls.raw = (HERE / "evidence" / "receipt.json").read_bytes()
        cls.good = json.loads(cls.raw)

    def refused(self, value: object, why: str) -> None:
        with self.assertRaisesRegex(r.Refusal, why):
            self.e.verify(value if type(value) is bytes else json.dumps(value).encode())

    def test_the_receipt(self) -> None:
        said = self.e.verify(self.raw)
        self.assertTrue(said["certificate_checked_by_agave"])
        self.assertFalse(said["account_state_verified"] or said["public_network"] or said["checkpoint_advanced"] or said["voting_authorized"])

    def test_every_field_is_bound(self) -> None:
        """Each value in the receipt is changed once; none of the changes is accepted."""
        def leaves(v: object, path: tuple = ()):  # type: ignore[no-untyped-def]
            if isinstance(v, (dict, list)):
                for k in v if isinstance(v, dict) else range(len(v)):
                    yield from leaves(v[k], (*path, k))
            else:
                yield path
        paths = list(leaves(self.good))
        self.assertGreater(len(paths), 30)
        for path in paths:
            bad = copy.deepcopy(self.good)
            at = bad
            for k in path[:-1]:
                at = at[k]
            at[path[-1]] = at[path[-1]] + (1 if type(at[path[-1]]) is int else "0")
            with self.subTest(path=path):
                self.refused(bad, ".")

    def test_added_and_missing_fields(self) -> None:
        for bad in ({**self.good, "verified": True}, {k: v for k, v in self.good.items() if k != "not_shown"}, {**self.good, "not_shown": []}):
            self.refused(bad, "not what the evidence says")
        self.refused({**self.good, "schema": "crust/afterglow/finality/v2"}, "unknown schema")
        self.refused(self.raw.replace(b'"slot": 100', b'"slot": 100, "slot": 100', 1), "twice")

    def test_certificates(self) -> None:
        cert = json.loads(self.e.lines[100])
        other = json.loads(self.e.lines[101])
        for change, why in (({"slot": 101}, "signature"), ({"block_id": other["block_id"]}, "signature"), ({"final": other["final"]}, "signature"),
                            ({"final": {**cert["final"], "bitmap": "00010000"}}, "empty"), ({"final": {**cert["final"], "bitmap": "00020003"}}, "corrupt"),
                            ({"final": {**cert["final"], "bitmap": "01010001"}}, "base"), ({"final": {**cert["final"], "signature": "00" * 96}}, "point"),
                            ({"notar": cert["final"]}, "signature"), ({"slot": 128}, "epoch"), ({"slot": 2**64}, "form"), ({"extra": 1}, "form")):
            with self.subTest(change=change), self.assertRaisesRegex(r.Refusal, why):
                self.e.receipt(100, json.dumps({**cert, **change}).encode())

    def test_another_genesis(self) -> None:
        own = evidence()
        own.hash = "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d"
        with self.assertRaisesRegex(r.Refusal, "not the one you trust"):
            own.verify(self.raw)
        # Double the stake in the file and take the hash of the result: the old signatures belong to another network id.
        amount = (999999997717120).to_bytes(8, "little")
        self.assertEqual(own.genesis.count(amount), 1)
        own.genesis = own.genesis.replace(amount, (2 * 999999997717120).to_bytes(8, "little"))
        own.hash = r.b58(hashlib.sha256(own.genesis).digest())
        with self.assertRaisesRegex(r.Refusal, "signature"):
            own.receipt(100)


if __name__ == "__main__":
    unittest.main()
