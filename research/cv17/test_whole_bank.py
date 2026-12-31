"""The whole-bank replay: right against Agave's log, and wrong as soon as one rule or one input is wrong."""
import copy
import json
from pathlib import Path
import struct
import unittest

from research.cv17 import whole_bank as wb
from research.cv_state_01 import pilot

TIMES = json.loads(wb.TIMES.read_text())
RECEIPT = json.loads((Path(__file__).resolve().parent / "whole-bank-receipt.json").read_text())


def first_wrong(times=TIMES):
    """The first slot whose hash is not Agave's, or what stopped the replay."""
    try:
        for slot, _, mine, theirs, _ in wb.run(times):
            if mine["bank_hash"] != theirs["bank_hash"]:
                return slot
    except wb.Different as why:
        return str(why)
    return None


class WholeBank(unittest.TestCase):
    def test_the_receipt_comes_out_again(self):
        self.assertEqual(wb.receipt(TIMES), RECEIPT)
        self.assertEqual((RECEIPT["blocks"], RECEIPT["different"], RECEIPT["accounts_at_the_end_same"]), (68, 0, 385))
        self.assertFalse(RECEIPT["claims"]["times_independent_of_agave"] or RECEIPT["claims"]["public_cluster_readiness"])

    def test_the_last_time_is_the_one_in_the_snapshot(self):
        """The snapshots hold the time of two blocks. The search never looks there, and finds the later one."""
        held = pilot.Evidence().snapshot("after").accounts[wb.NANOSECONDS].data
        self.assertEqual(struct.unpack("<q", held)[0], TIMES["72"])

    def test_every_time_lies_shortly_before_its_log_line_and_after_the_one_before(self):
        log, last = wb.logged(pilot.Evidence()), 0
        self.assertEqual(list(TIMES), [str(n) for n in range(5, 73)])
        for slot, time in TIMES.items():
            self.assertTrue(last < time < log[int(slot)]["at"] < time + wb.REACH)
            last = time

    def test_the_search_tries_every_nanosecond_once(self):
        """An early version lost one piece of 33, and slot 48 was in it."""
        evidence, tried = pilot.Evidence(), []

        class Pool:
            def map(self, _, batch, size):
                tried.extend(times for *_, times in batch)
                return [None] * len(batch)

        bank, log = wb.WholeBank(evidence.snapshot("before")), wb.logged(evidence)[5]
        with self.assertRaisesRegex(wb.Different, "no time"):
            wb.find_time(bank, 5, log, 300_000_000, Pool())
        self.assertGreater(len(tried), 1000)
        self.assertEqual((tried[0].start, tried[-1].stop), (log["at"], log["at"] - wb.REACH))
        self.assertTrue(all(a.stop == b.start for a, b in zip(tried, tried[1:])))

    def test_one_nanosecond_is_noticed(self):
        for slot in ("5", "40", "72"):
            self.assertEqual(first_wrong({**TIMES, slot: TIMES[slot] + 1}), int(slot))

    def test_a_wrong_rule_is_noticed(self):
        """Each account that a block changes by itself, left out or changed in a slightly wrong way."""
        right = {name: getattr(wb, name) for name in ("slot_hashes", "blockhashes", "slot_history", "clock", "voted", "FEE")}
        wrong = {
            "slot_hashes": lambda data, parent, parent_hash: data,
            "blockhashes": lambda data, newest, price: right["blockhashes"](data, newest, price + 1),
            "slot_history": lambda data, slot: data[:-8] + struct.pack("<Q", slot + 1),
            "clock": lambda data, slot, time: right["clock"](data, slot - 1, time),
            "voted": lambda data, slot, time: data,
            "FEE": 2 * wb.FEE,
        }
        for name, other in wrong.items():
            with self.subTest(name):
                setattr(wb, name, other)
                try:
                    self.assertEqual(first_wrong(), 7 if name == "FEE" else 5)          # the first block with a transaction is 7
                finally:
                    setattr(wb, name, right[name])

    def test_transactions_left_out_or_in_another_order_are_noticed(self):
        events = pilot.Evidence().events()
        first = next(n for n, e in enumerate(events) if "transaction" in e)

        class Other(pilot.Evidence):
            def events(self):
                return changed

        changed = events[:first] + events[first + 1:]
        slot = next(e["slot"] for e in events[first:] if "slot" in e)
        for found, _, mine, theirs, _ in wb.run(TIMES, evidence=Other()):
            if found == slot:
                self.assertNotEqual(mine["bank_hash"], theirs["bank_hash"])
                break
        blockhash = copy.deepcopy(events)
        blockhash[0]["blockhash"] = "11111111111111111111111111111112"
        changed = blockhash
        _, _, mine, theirs, _ = next(iter(wb.run(TIMES, evidence=Other())))
        self.assertNotEqual(mine["bank_hash"], theirs["bank_hash"])

    def test_lists_that_are_full_drop_the_oldest(self):
        row = b"\1" * 40
        data = struct.pack("<Q", 512) + row * 511 + b"\2" * 40
        out = wb.slot_hashes(data, 7, b"\3" * 32)
        self.assertEqual((len(out), out[:8], out[8:48], out[-40:]), (len(data), data[:8], struct.pack("<Q", 7) + b"\3" * 32, row))
        data = struct.pack("<Q", 150) + row * 149 + b"\2" * 40
        out = wb.blockhashes(data, b"\4" * 32, 9)
        self.assertEqual((len(out), out[:8], out[8:48], out[-40:]), (len(data), data[:8], b"\4" * 32 + struct.pack("<Q", 9), row))


if __name__ == "__main__":
    unittest.main()
