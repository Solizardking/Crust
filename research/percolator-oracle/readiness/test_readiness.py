import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import readiness  # noqa: E402
from evidence import CHAINLINK_STORE, DEVNET, MAINNET, PYTH_STORE, Refused, typed  # noqa: E402
from sources_model import chainlink, pyth  # noqa: E402

PYTH, CHAINLINK, DEVNET_FEED = ("7UVimffxr9ow1uXYxsr4LHAcV58mLzhmwaeKvJ1pjLiE", "CH31Xns5z3M1cTAbKW34jcxPPciazARpijcHj9rxtemt", "99B2bTijsU6f1GCT73HmdR7HCFFjGMBcPZY6jZ96ynrR")
NOW = 1_800_000_010


class EvidenceTest(unittest.TestCase):
    def test_reads_both_layouts(self):
        a = typed(MAINNET, PYTH, PYTH_STORE, pyth(), 5, NOW)
        self.assertEqual((a.price, a.confidence, a.published, a.age, a.fresh), (7_500_000_000, 3_000_000, 1_800_000_000, 10, True))
        b = typed(MAINNET, CHAINLINK, CHAINLINK_STORE, chainlink(), 5, NOW)
        self.assertEqual((b.price, b.confidence, b.age), (7_510_000_000, None, 7))
        self.assertIsNone(b.record()["confidence"])
        self.assertFalse(b.record()["signatures_checked"] or b.record()["proven_to_be_in_a_block"])

    def test_age_has_exact_ends_and_no_future(self):
        ages = {age: typed(MAINNET, PYTH, PYTH_STORE, pyth(), 5, 1_800_000_000 + age).fresh for age in (-1, 0, 30, 31)}
        self.assertEqual(ages, {-1: False, 0: True, 30: True, 31: False})

    def test_refuses(self):
        good = dict(genesis=MAINNET, account=PYTH, owner=PYTH_STORE, data=pyth(), slot=5, clock=NOW)
        other = dict(good, account=CHAINLINK, owner=CHAINLINK_STORE, data=chainlink())
        cases = {
            "unknown account": [dict(good, account=CHAINLINK[::-1]), dict(good, genesis=DEVNET), dict(good, account=DEVNET_FEED), dict(good, genesis="11111111111111111111111111111111")],
            "another program": [dict(good, owner=CHAINLINK_STORE), dict(good, account=CHAINLINK)],
            "another length": [dict(good, data=pyth()[:-1]), dict(good, data=pyth() + b"\0"), dict(good, data=b"")],
            "another kind": [dict(good, data=pyth(discriminator=bytes(8))), dict(other, data=chainlink(discriminator=bytes(8)))],
            "not fully verified": [dict(good, data=pyth(variant=0))],
            "another price feed": [dict(good, data=pyth(feed_id=bytes(32))), dict(other, data=chainlink(description=b"BTC / USD".ljust(32, b"\0")))],
            "another form": [dict(good, data=pyth(exponent=-6)), dict(good, data=pyth(unused=1)), dict(other, data=chainlink(version=3)), dict(other, data=chainlink(decimals=9))],
            "not positive": [dict(good, data=pyth(price=0)), dict(good, data=pyth(price=-1)), dict(other, data=chainlink(-5)), dict(other, data=chainlink(2**63))],
            "no time": [dict(good, data=pyth(publish_time=0)), dict(other, data=chainlink(timestamp=0))],
            "not complete": [dict(good, slot=0), dict(good, clock=True), dict(good, clock=1.5), dict(good, data="00")],
        }
        for why, calls in cases.items():
            for call in calls:
                with self.subTest(why), self.assertRaisesRegex(Refused, why):
                    typed(**call)


class ReadinessTest(unittest.TestCase):
    def test_saved_result_is_the_one_from_the_files(self):
        self.assertEqual(json.loads((readiness.HERE / "readiness.json").read_text()), json.loads(json.dumps(readiness.build())))

    def changed(self, path, change):
        """The result when one file says something else."""
        real = readiness.ORACLE
        with tempfile.TemporaryDirectory() as new:
            for name in readiness.build()["files"]:
                (Path(new) / name).parent.mkdir(parents=True, exist_ok=True)
                got = json.loads((real / name).read_text())
                if name == path:
                    change(got)
                (Path(new) / name).write_text(json.dumps(got))
            readiness.ORACLE = Path(new)
            try:
                return readiness.build()
            finally:
                readiness.ORACLE = real

    def test_follows_the_files(self):
        live, gate = "readiness/devnet-24h.json", "m30/gate/receipt.json"
        checks = lambda got, n: list(got["markets"][n]["checks"].values())
        base = readiness.build()
        for path, n, at, change in (
            (live, 0, 0, lambda d: d["deployment"]["matches"].update(elf_sha256=False)),
            (live, 0, 1, lambda d: d["market"].update(price_age_limit_seconds=60)),
            (live, 0, 2, lambda d: d["windows"]["24h"].update(missing=1)),
            (live, 0, 3, lambda d: d["windows"]["24h"].update(open=5702)),
            (gate, 1, 0, lambda d: d.update(differences=1))):
            self.assertEqual(checks(base, n)[at], "PASS")
            self.assertEqual(checks(self.changed(path, change), n)[at], "FAIL")

        def older(d):
            d["rows"][7][1] += 300
        self.assertEqual(self.changed("m28/chainlink-devnet.json", older)["sources"][1]["fresh_reads"], 299)

        def another_feed(d):
            raw = bytearray.fromhex(d["rows"][0][2])
            raw[41:73] = bytes(32)
            d["rows"][0][2] = raw.hex()
        with self.assertRaises(Refused):
            self.changed("m28/pyth-mainnet.json", another_feed)

    def test_good_numbers_alone_open_nothing(self):
        """Make every recorded number perfect: what nobody has run still keeps the market shut."""
        def perfect(d):
            d["market_integration"] = True
            d["recorded_mainnet"]["reads_with_both_at_most_30"] = d["recorded_mainnet"]["reads"]
        market = self.changed("m30/gate/receipt.json", perfect)["markets"][1]
        self.assertNotIn("FAIL", market["checks"].values())
        self.assertEqual((market["status"], market["real_money"]), ("UNAVAILABLE", "NO-GO"))

    def test_open_items_cannot_say_pass(self):
        self.assertLessEqual(set(readiness.OPEN.values()), {"NOT RUN", "UNKNOWN"})


if __name__ == "__main__":
    unittest.main()
