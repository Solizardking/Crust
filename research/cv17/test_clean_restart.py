"""Clean restarts: the same hashes as Agave, and no start from a checkpoint that is not whole."""
from base64 import b64decode, b64encode
import copy
import json
from pathlib import Path
import struct
import tempfile
import unittest

from research.cv16 import sysvars
from research.cv17 import clean_restart as cr, whole_bank as wb
from research.cv_state_01 import pilot

EVIDENCE, TIMES = pilot.Evidence(), json.loads(wb.TIMES.read_text())
RECEIPT = json.loads((Path(__file__).resolve().parent / "clean-restart-receipt.json").read_text())


def saved_at(slot):
    with cr.start(EVIDENCE) as node:
        for n, events in cr.blocks(EVIDENCE).items():
            node.block(events, TIMES[str(n)])
            if n == slot:
                return json.loads(json.dumps(node.save()))


SAVED = saved_at(40)


class CleanRestart(unittest.TestCase):
    def test_the_receipt_comes_out_again(self):
        self.assertEqual(cr.receipt(), RECEIPT)
        self.assertEqual((RECEIPT["blocks"], RECEIPT["processes"], RECEIPT["processes_that_read_a_snapshot"], RECEIPT["different"]), (68, 68, 1, 0))
        self.assertFalse(RECEIPT["claims"]["voting_authorized"] or RECEIPT["claims"]["crash_or_power_loss"] or RECEIPT["claims"]["public_cluster_readiness"])

    def test_other_places_to_stop_give_the_same_state(self):
        ends = []
        for every in (11, 68):
            with self.subTest(every), tempfile.TemporaryDirectory() as folder:
                said, saved = cr.restarts(folder, every)
                self.assertEqual(len(said), -(-68 // every))
                ends.append(saved)
        self.assertEqual(*ends)
        self.assertEqual(ends[0]["bank_hash"], RECEIPT["last_bank_hash"])

    def test_programs_see_this_slot_and_the_time_of_the_last_block(self):
        """No transaction here reads the clock, so the hashes would not show a wrong one."""
        todo, seen = cr.blocks(EVIDENCE), {}
        with cr.start(EVIDENCE, SAVED) as node:
            kept = node.txs.apply
            node.txs.apply = lambda event: (seen.setdefault(node.bank.slot + 1, struct.unpack("<QqQQq", node.txs.bank.sysvars[sysvars.CLOCK])), kept(event))[1]
            for slot in range(41, 73):
                node.block(todo[slot], TIMES[str(slot)])
        for slot, (own, _, epoch, _, time) in seen.items():
            self.assertEqual((own, epoch, time), (slot, 0, TIMES[str(slot - 1)] // wb.SECOND))
        self.assertEqual(len(seen), 32)

    def refused(self, change, why):
        broken = copy.deepcopy(SAVED)
        change(broken)
        with self.assertRaisesRegex(ValueError, why), cr.start(EVIDENCE, broken):
            pass

    def test_a_checkpoint_that_is_not_whole_does_not_start(self):
        payer = next(k for k in SAVED["transactions"]["scope"] if k in SAVED["accounts"] and not k.startswith("Sysvar"))
        other = "11111111111111111111111111111112"

        def data(key, at, new):
            def change(s):
                raw = bytearray(b64decode(s["accounts"][key][1]))
                raw[at:at + len(new)] = new
                s["accounts"][key][1] = b64encode(raw).decode()
            return change
        for name, change, why in (
            ("one lamport", lambda s: s["accounts"][payer].__setitem__(0, s["accounts"][payer][0] + 1), "do not give the bank hash"),
            ("an account is gone", lambda s: s["accounts"].pop(payer), "do not give the bank hash"),
            ("another parent", lambda s: s.update(parent=other), "do not give the bank hash"),
            ("another blockhash", lambda s: s.update(blockhash=other), "do not give the bank hash"),
            ("one signature more", lambda s: s.update(signatures=s["signatures"] + 1), "do not give the bank hash"),
            ("another hash", lambda s: s.update(bank_hash=other), "do not give the bank hash"),
            ("the clock", data(sysvars.CLOCK, 0, b"\x29"), "do not give the bank hash"),
            ("another sum", lambda s: s.update(capitalization=s["capitalization"] - 1), "do not add up"),
            ("another price", lambda s: s.update(price=s["price"] + 1), "another blockhash or price"),
            ("another slot", lambda s: s.update(slot=41), "another parent"),
            ("another kind", lambda s: s.update(schema="x"), "not a checkpoint"),
            ("a field more", lambda s: s.update(verified=True), "not a checkpoint"),
            ("a field less", lambda s: s.pop("price"), "not a checkpoint"),
            ("a balance in the other bank", lambda s: s["transactions"]["bank"]["accounts"][payer].update(lamports="1"), "does not match its digest"),
            ("the count of events", lambda s: s["transactions"].update(done=1), "does not match its digest"),
        ):
            with self.subTest(name):
                self.refused(change, why)

    def test_two_banks_that_are_whole_but_not_of_the_same_block(self):
        self.refused(lambda s: s.update(transactions=saved_at(39)["transactions"]), "stopped at different places")

    def test_a_process_takes_only_the_bank_that_the_last_one_left(self):
        with tempfile.TemporaryDirectory() as folder:
            checkpoint = Path(folder) / "state.json"
            with self.assertRaisesRegex(cr.Refused, "no checkpoint"):
                cr.process(checkpoint, 1, RECEIPT["last_bank_hash"])
            tip = cr.process(checkpoint, 1, None)["blocks"][-1][1]
            before = checkpoint.read_bytes()
            for wrong in (None, RECEIPT["last_bank_hash"]):
                with self.assertRaisesRegex(cr.Refused, "not the bank"):
                    cr.process(checkpoint, 1, wrong)
            self.assertEqual(checkpoint.read_bytes(), before)
            self.assertEqual(cr.process(checkpoint, 1, tip)["blocks"][0][0], 6)


if __name__ == "__main__":
    unittest.main()
