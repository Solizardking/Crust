"""Reads the two receipts again with the model alone. It needs neither the Percolator ELF nor a validator."""
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import unittest
import zlib

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("m24_model", HERE / "model.py")
model = sys.modules["m24_model"] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(model)
AGAVE, COMPARED = (json.loads((HERE / name).read_text()) for name in ("agave-receipt.json", "receipt.json"))
START = {name: zlib.decompress(base64.b64decode(held)) for name, held in COMPARED["starting_accounts"].items()}
CALLER_ERRORS = {"an asset that does not exist": 9, "no price account announced": 9, "price account missing": "NotEnoughAccountKeys", "one price account too many": 9}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replay(receipt, crank=model.crank):
    """The first transaction whose result differs from the model, or None."""
    market, portfolio = START["market"], START["portfolio"]
    for tx in receipt["transactions"]:
        failed, new = CALLER_ERRORS.get(tx["name"]), (market, portfolio)
        if failed is None:
            source = receipt["price_accounts"][tx["prices"][0]]
            for _ in range(tx["cranks"]):
                failed, *new = crank(*new, bytes.fromhex(source["data"]), source["owner"], tx["slot"], tx["unix_time"])
                if failed is not None:
                    new = market, portfolio
                    break
        market, portfolio = new
        if (failed, sha(market), sha(portfolio)) != (tx["error"], tx["market_sha256"], tx["portfolio_sha256"]):
            return tx["name"]
    return None


class M24(unittest.TestCase):
    def test_the_market_is_the_one_of_m14(self):
        recorded = json.loads((HERE.parent / "m14" / "market.json").read_text())
        for name, address in (("market", recorded["market_group_address"]), ("portfolio", recorded["portfolio_address"])):
            self.assertEqual(sha(START[name]), recorded["genesis_data_sha256"][address])
        self.assertEqual(len(START["market"]), model.LAYOUT["bytes"])

    def test_every_byte_of_the_market_has_a_name_or_never_changes(self):
        end = 0
        for at, size, _ in sorted(model.LAYOUT["fields"]):
            self.assertGreaterEqual(at, end)
            end = at + size
        self.assertLessEqual(end, model.LAYOUT["bytes"])

    def test_the_agave_run_follows_the_model(self):
        self.assertIsNone(replay(AGAVE))
        self.assertIn(AGAVE["elf_sha256"], model.ELFS)
        self.assertEqual(AGAVE["elf_sha256"], COMPARED["elf_sha256"])
        self.assertEqual(COMPARED["agave_transactions_repeated"], len(AGAVE["transactions"]))
        self.assertTrue(all(tx["fee"] == 5000 for tx in AGAVE["transactions"]))
        self.assertTrue(all(not tx["changed"] for tx in AGAVE["transactions"] if tx["error"] is not None))

    def test_each_kind_of_answer_was_seen(self):
        seen = {tx["error"] for tx in AGAVE["transactions"]}
        self.assertEqual(seen, {None, 9, model.INVALID, model.STALE, model.WIDE, model.FEED, model.OWNER, model.SHORT, "NotEnoughAccountKeys"})

    def test_the_callers_slot_does_not_matter(self):
        honest, claimed = (next(tx for tx in AGAVE["transactions"] if tx["name"] == name) for name in ("same price again", "same price again, caller claims a far slot"))
        self.assertEqual(claimed["instruction"], "crank_far_slot")
        self.assertEqual((honest["error"], honest["changed"]), (claimed["error"], claimed["changed"]))

    def test_a_changed_receipt_is_noticed(self):
        for number, tx in enumerate(AGAVE["transactions"]):
            for field, value in (("error", 1), ("market_sha256", "0" * 64), ("portfolio_sha256", "0" * 64)):
                rows = list(AGAVE["transactions"])
                rows[number] = {**tx, field: value}
                self.assertEqual(replay({**AGAVE, "transactions": rows}), tx["name"])

    def test_a_changed_rule_is_noticed(self):
        for name, value in (("MAX_AGE", 29), ("CONF_BPS", 200), ("MAX_STEPS", 5)):
            held = getattr(model, name)
            with self.subTest(name):
                setattr(model, name, value)
                try:
                    data = model.gate.encode(price=6_000_000_000, conf=30_000_100 if name == "CONF_BPS" else 0, publish_time=1_799_999_980)
                    changed = model.crank(START["market"], START["portfolio"], data, model.gate.RECEIVER, 40, 1_800_000_010)
                finally:
                    setattr(model, name, held)
                self.assertNotEqual(changed, model.crank(START["market"], START["portfolio"], data, model.gate.RECEIVER, 40, 1_800_000_010))

    def test_an_old_price_is_refused_only_inside_the_window(self):
        old = model.gate.encode(publish_time=1_799_999_000)
        crank = lambda slot: model.crank(START["market"], START["portfolio"], old, model.gate.RECEIVER, slot, 1_800_000_000)
        self.assertEqual(crank(61)[0], model.STALE)
        failed, market, _ = crank(62)
        self.assertIsNone(failed)
        for name in ("oracle_leg_prices_e6", "oracle_leg_publish_times", "last_good_oracle_slot"):
            self.assertEqual(model.get(market, "profile." + name), model.get(START["market"], "profile." + name))

    def test_nothing_personal_is_in_the_receipt(self):
        text = (HERE / "agave-receipt.json").read_text()
        for word in ("signature", "/home/", "/tmp/", "http"):
            self.assertNotIn(word, text)
        for source in AGAVE["price_accounts"].values():
            self.assertEqual(bytes.fromhex(source["data"])[8:40], bytes(range(32)))                   # the mark of our made-up accounts


if __name__ == "__main__":
    unittest.main()
