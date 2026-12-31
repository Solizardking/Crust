"""Focused CV18 decoder tests; Rust differential remains a separate gate."""
import random
import unittest

from crust_sdk.app import address
from research.cv17 import vote_stake_cases as c
from research.cv18 import decoder_correspondence as m


class DecoderCorrespondence(unittest.TestCase):
    def test_strict_accepted_matches(self):
        # Every previously accepted generated case retains exact fields;
        # no CV17 admission source is changed.
        for seed, expected in [(1, (4974, 326, 746)), (2, (5003, 324, 719)), (3, (4989, 336, 721))]:
            strict_count = added = refused = 0
            for _, kind, data in c.cases(3000, seed):
                admitted, _ = c.crust(kind, data)
                projected, _ = m.project(kind, data)
                if admitted is not None:
                    self.assertEqual(projected, admitted)
                    strict_count += 1
                elif projected is not None:
                    added += 1
                else:
                    refused += 1
            # Aggregate match against #1330 owner ARM64 outcome counts.
            # The newly decoded fields require a fresh Rust comparison.
            self.assertEqual((strict_count, added, refused), expected)

    def test_historical_observations(self):
        found = list(m.captured())
        self.assertEqual(len(found), 4)
        for _, kind, key, data, strict in found:
            self.assertIsNotNone(strict[0])
            self.assertEqual(m.project(kind, data, key), strict)

    def test_raw_extensions_do_not_change_admission(self):
        examples = [
            ("vote", c.vote(random.Random(1), commission=65535), "inflation_commission_bps", 65535),
            ("vote", c.vote(random.Random(2), votes=3, confirmations=0), "votes", None),
            ("vote", c.vote(random.Random(3), voters=0), "authorized_voters", []),
            ("stake", c.stake(random.Random(4), flags=255), "flags", 255),
            ("stake", c.stake(random.Random(5), size=197), "flags", None),
        ]
        for kind, data, field, value in examples:
            decoded, why = m.project(kind, data)
            self.assertIsNone(why)
            self.assertIsNone(c.crust(kind, data)[0])
            if value is not None:
                self.assertEqual(decoded[field], value)
        # Empty voters are readable, not authorization.
        self.assertEqual(m.project("vote", examples[2][1])[0]["authorized_voters"], [])

    def test_order_duplicate_and_collection_bounds(self):
        data = c.vote(random.Random(7), voters=4, epochs="falling", votes=0, credits=0)
        state, why = m.project("vote", data)
        self.assertIsNone(why)
        self.assertEqual([v["epoch"] for v in state["authorized_voters"]],
                         sorted(v["epoch"] for v in state["authorized_voters"]))
        data = c.vote(random.Random(8), voters=3, epochs="twice", votes=0, credits=0)
        state, why = m.project("vote", data)
        self.assertIsNone(why)
        self.assertEqual(len(state["authorized_voters"]), 1)
        # Direct decoder cursor locates last encoded voter without assuming
        # an optional BLS or root is present.
        r = m.Reader(data)
        r.take(4 + 128 + 12)
        r.option(lambda: r.take(48))
        r.number("Q")
        r.option(lambda: r.number("Q"))
        self.assertEqual(r.number("Q"), 3)
        entries = [(r.number("Q"), r.key()) for _ in range(3)]
        self.assertEqual(state["authorized_voters"],
                         [{"epoch": entries[-1][0], "pubkey": entries[-1][1]}])
        data = c.vote(random.Random(9), votes=32, credits=0)
        self.assertEqual(len(m.project("vote", data)[0]["votes"]), 32)
        self.assertIsNone(c.crust("vote", data)[0])
        data = c.vote(random.Random(10), vote_count=c.U64)
        self.assertIsNone(m.project("vote", data)[0])

    def test_legacy_conversion(self):
        node, withdrawer, voter = bytes([1])*32, bytes([2])*32, bytes([3])*32
        for version in (1, 2):
            latency = b"" if version == 1 else b"\x07"
            data = b"".join([c.u32(version), node, withdrawer, b"\x14",
                c.u64(1), latency, c.u64(12), c.u32(2), c.option(c.u64(12)),
                c.u64(1), c.u64(5), voter, bytes(m.PRIOR_VOTERS_BYTES),
                c.u64(0), c.u64(20), c.i64(-2)])
            dec, why = m.project("vote", data)
            self.assertIsNone(why)
            self.assertEqual(dec["inflation_rewards_collector"], m.KEY)
            self.assertEqual(dec["block_revenue_collector"], address(node))
            self.assertEqual(dec["inflation_commission_bps"], 2000)
            self.assertEqual(dec["block_commission_bps"], 10000)
            self.assertEqual(dec["votes"], [{"latency": 0 if version == 1 else 7,
                                              "slot": 12, "confirmation_count": 2}])
            self.assertEqual(dec["last_timestamp"], {"slot": 20, "unix_timestamp": -2})
            self.assertIsNone(m.project("vote", data[:-1])[0])

    def test_differential_negative_controls(self):
        data = c.stake(random.Random(20))
        state, _ = m.project("stake", data)
        row = [("case", "stake", m.KEY, data, None)]
        for reply in ({"ok": False}, {"ok": True, "state": {"flags": 200}}):
            self.assertEqual(m.compare(row, [reply])["mismatch_count"], 1)
        self.assertEqual(m.compare(row, [{"ok": True, "state": state}])["mismatch_count"], 0)
        wrong_type = dict(state, bootstrap_epoch_marker=int(state['bootstrap_epoch_marker']))
        self.assertEqual(m.compare(row, [{"ok": True, "state": wrong_type}])["mismatch_count"], 1)
        with self.assertRaises(RuntimeError):
            m.compare(row, [])
        with self.assertRaises(RuntimeError):
            m.compare(row, [{}])

    def test_legacy_cli_cases(self):
        result = []
        for _, kind, key, data, _ in m.legacy_cases():
            result.append(m.project(kind, data, key)[0] is not None)
        self.assertEqual(result, [True, False, True, False])

    def test_malformed_and_truncated(self):
        for kind in ("vote", "stake"):
            for data in (b"", b"\x00\x00\x00\x00", bytes(m.MAX_BYTES + 1)):
                self.assertIsNone(m.project(kind, data)[0])
        data = c.vote(random.Random(11), bls=b"\x02" + bytes(48))
        self.assertIsNone(m.project("vote", data)[0])
        data = c.stake(random.Random(12), size=196)
        self.assertIsNone(m.project("stake", data)[0])


if __name__ == "__main__":
    unittest.main()
