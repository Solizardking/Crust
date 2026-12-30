"""Reads the stored results again. No network, validator or ELF is needed."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "m23"), str(HERE.parents[2] / "sdk" / "python"), str(HERE.parents[2])]
import evidence                                                                                                     # noqa: E402  (M23)
_spec = importlib.util.spec_from_file_location("m27_positions", HERE / "positions.py")
positions = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(positions)
BUILD, MODEL, RUN, TESTS = (json.loads((HERE / name).read_text(encoding="utf-8")) for name in ("build.json", "receipt.json", "rehearsal.json", "tests.json"))
SIGNERS = evidence.signer_set(bytes.fromhex(json.loads((HERE.parent / "m23" / "capture.json").read_text())["accounts"]["signers"]["data"]))
PATCH = (HERE / "price-pause.patch").read_text(encoding="utf-8")


class M27(unittest.TestCase):
    def row(self, name, rows=RUN["transactions"]):
        return next(tx for tx in rows if tx["name"] == name)

    def test_all_results_are_about_one_program(self):
        self.assertEqual((MODEL["elf"], RUN["elf"], TESTS["elf"]), (BUILD, BUILD["v3"], BUILD["v0"]["sha256"]))
        self.assertEqual(hashlib.sha256(PATCH.encode()).hexdigest(), TESTS["patch_sha256"])
        for line in (HERE / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
            digest, name = line.split("  ")
            if (HERE / name).exists():
                self.assertEqual(hashlib.sha256((HERE / name).read_bytes()).hexdigest(), digest, name)
            else:
                self.assertEqual((name, digest), ("percolator_prog.so", BUILD["v3"]["sha256"]))

    def test_nothing_happened_on_an_old_price(self):
        story = MODEL["traders"]["steps"]
        first = next(at for at, tx in enumerate(story) if tx["name"].startswith("price 31 seconds old"))
        reopened = next(at for at, tx in enumerate(story) if tx["name"].startswith("new price in force"))
        catching_up = [tx for tx in story[first:reopened] if tx["name"].startswith(("catch-up, crank", "last crank of the keeper"))]
        tried = [tx for tx in story[first:reopened] if tx not in catching_up]
        self.assertGreater(len(tried), 250)
        self.assertTrue(all(tx["error"] is None for tx in catching_up))
        self.assertEqual([tx["name"] for tx in tried if tx["error"] == 22], ["the last piece through an account with a position"])
        self.assertTrue(all(tx["error"] == (21 if "reduce alone" in tx["name"] else 27) for tx in tried if tx["error"] != 22))
        for name in ("buy more", "sell some", "reduce alone", "crank"):
            for when in ("price too old", "price too old, after 60 slots"):
                self.assertEqual(self.row(f"{when}: {name}")["error"], 21 if name == "reduce alone" else 27)
        self.assertEqual(self.row("new price in its account, not yet in the market: buy more")["error"], 27)
        self.assertTrue(all(tx["error"] is None for tx in MODEL["upstream_control"][-2:]))                             # upstream goes on

    def test_a_new_price_reopened_the_market_and_the_money_came_out(self):
        for name in ("new price in force: buy more", "close all", "price too old again: the flat short side leaves"):
            self.assertIsNone(self.row(name)["error"])
        self.assertEqual(RUN["short_side_paid"], 10**9 - max(0, 10 * (RUN["price_at_close_e6"] - RUN["price_at_open_e6"])))
        self.assertEqual(RUN["catch_up_cranks"], sum(int(re.search(r"(\d+) cranks", tx["name"])[1]) for tx in RUN["transactions"] if tx["name"].startswith("catch-up")))
        self.assertTrue(all(tx.get("litesvm") for tx in RUN["transactions"] if tx["name"].startswith(("price", "new price", "catch-up", "close", "open", "set the feed"))))

    def test_the_live_prices_were_signed(self):
        for name, field in (("first", "price_at_open_e6"), ("second", "price_at_close_e6")):
            signed = RUN["signed_prices"][name]
            write, post = (bytes.fromhex(signed[k]) for k in ("write_encoded_vaa", "post_update"))
            _, payload, who = evidence.signed(write, *SIGNERS[:2])
            message = evidence.priced(post, payload)
            self.assertEqual((message["feed"], message["publish_time"], len(who), message["price"] // 100), (evidence.FEED, signed["publish_time"], 3, RUN[field]))
        late = self.row("price too old: buy more")["unix_time"] - RUN["signed_prices"]["first"]["publish_time"]
        fresh = self.row("close all")["unix_time"] - RUN["signed_prices"]["second"]["publish_time"]
        self.assertTrue(late > 30 >= fresh >= 0)

    def test_the_only_difference_from_upstream(self):
        beside = TESTS["beside_upstream"]
        self.assertEqual(beside["different"], 0)
        self.assertEqual(beside["calls"], beside["same_accepted"] + beside["same_refused"] + beside["stopped_for_an_old_price"])
        self.assertTrue(all(TESTS["guards_removed"].values()))                                                        # each one is noticed by a test
        added = [line for line in PATCH.split("diff --git")[1].splitlines() if line.startswith("-") and not line.startswith("---")]
        self.assertEqual([line[1:].strip() for line in added], ["|| hybrid_soft_stale_slots == 0"])                    # one line replaced, the rest is added

    def test_the_recorded_instruction_is_changed_in_two_fields(self):
        recorded = bytes.fromhex(json.loads((HERE.parent / "m12" / "wrapper_abi.json").read_text())["configure_hex"])
        ours = positions.configure(recorded)
        self.assertEqual({at for at in range(len(recorded)) if recorded[at] != ours[at]}, set(range(37, 45)))
        self.assertEqual(positions.configure(recorded, 60, 50), recorded)
        with self.assertRaises(ValueError):
            positions.configure(ours)


if __name__ == "__main__":
    unittest.main()
