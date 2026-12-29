"""Checks of the block replay. They need no Agave: the receipt holds one hash over everything that Agave 4.5.2 answered."""
import hashlib
import json
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from crust_sdk.app import address
from research.cv14.m1.bank import Account, Transaction, Unsupported
from research.cv14.m1.replay import A, B, PAYER, SOL, transfer
from research.cv14.m4 import bank as m4, ledger, replay

RECEIPT = json.loads((Path(__file__).parent / "receipt.json").read_text(encoding="utf-8"))
LEDGER = ledger.build()
CHILD = """
import json, os, sys
from research.cv14.m4 import ledger, replay
from research.cv14.m4.bank import Chain
genesis, programs, blocks = ledger.build()
chain = Chain(genesis, replay.CONFIG, programs, ledger.LEADER, ledger.blockhash(0))
for n in range(1, len(blocks)):
    replay.run(chain, blocks[:n + 1])
    with open(sys.argv[1] + ".new", "w") as f:
        json.dump(chain.snapshot(), f); f.flush(); os.fsync(f.fileno())
    os.replace(sys.argv[1] + ".new", sys.argv[1])
    print(n, flush=True)
"""


def chain(accounts=None, programs=None, leader=ledger.LEADER):
    accounts = {ledger.LEADER: Account(SOL), PAYER: Account(SOL), A: Account(SOL), B: Account(SOL)} if accounts is None else accounts
    return m4.Chain(accounts, replay.CONFIG, programs or {}, leader, ledger.blockhash(0))


def pay(lamports, payer=PAYER):
    return Transaction(payer, (transfer(A, B, lamports),))


class BlockReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = replay.report()

    def test_the_receipt_is_current(self):
        fixed = {k: v for k, v in RECEIPT.items() if k not in ("agave", "platform")}
        self.assertEqual({k: v for k, v in self.report.items() if k != "platform"}, fixed)

    def test_the_bank_agrees_with_what_agave_answered(self):
        self.assertEqual(self.report["bank"]["facts_sha256"], RECEIPT["agave"]["facts_sha256"])

    def test_wrong_banks_do_not_agree(self):
        """Each of these changes one rule. None of them may lead to the hash of Agave's answers."""
        def altered(old, new):
            source = Path(m4.__file__).read_text(encoding="utf-8")
            self.assertEqual(source.count(old), 1, old)
            space = {"__name__": "altered"}
            exec(compile(source.replace(old, new), "altered", "exec"), space)       # our own file with one change
            return space["Chain"]
        for old, new in (("MAX_AGE = 150", "MAX_AGE = 149"), ("MAX_AGE = 150", "MAX_AGE = 151"),
                         ("if name in self.seen:", "if False:"),
                         ("self.fees - self.fees // 2", "self.fees // 2 * 0"), ("self.fees - self.fees // 2", "self.fees"),
                         ('Outcome("failed", outcome.error, 0, min(units, 1_400_000))', "outcome"),
                         ("        self.seen[name] = blockhash\n", "        if outcome.status == 'processed':\n            self.seen[name] = blockhash\n"),
                         ("        self.seen[name] = blockhash\n", "        if outcome.fee:\n            self.seen[name] = blockhash\n"),
                         ("+ blockhash + bytes([len(tx.ins", "+ bytes(32) + bytes([len(tx.ins")):
            with self.subTest(old=old, new=new):
                genesis, programs, blocks = LEDGER
                made = altered(old, new)(genesis, replay.CONFIG, programs, ledger.LEADER, ledger.blockhash(0))
                self.assertNotEqual(replay.facts_sha256(replay.run(made, blocks)), RECEIPT["agave"]["facts_sha256"])

    def test_a_killed_replay_continues_from_its_last_block(self):
        genesis, programs, blocks = LEDGER
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "state.json"
            child = subprocess.Popen([sys.executable, "-B", "-c", CHILD, str(file)], stdout=subprocess.PIPE, text=True)
            try:
                for line in child.stdout:
                    if int(line) == 40:
                        time.sleep(0.01)
                        break
            finally:
                child.kill()
                child.stdout.close()
                self.assertEqual(child.wait(), -signal.SIGKILL)
            restored = m4.Chain.restore(json.loads(file.read_text(encoding="utf-8")))
        self.assertTrue(40 <= restored.height < ledger.BLOCKS, restored.height)
        replay.run(restored, blocks)
        self.assertEqual(restored.digest(), RECEIPT["bank"]["final_state_sha256"])

    def test_messages_are_those_of_solana(self):
        try:
            from solders.hash import Hash
            from solders.instruction import AccountMeta, Instruction
            from solders.message import Message
            from solders.pubkey import Pubkey
        except ImportError:
            self.skipTest("solders is not installed")
        genesis, programs, blocks = LEDGER
        bank = chain(genesis, programs).bank
        count = 0
        for block in blocks:
            for title, tx, blockhash in block:
                want = Message.new_with_blockhash(
                    [Instruction(Pubkey.from_string(i.program_id), i.data, [AccountMeta(Pubkey.from_string(a.address), a.signer, a.writable) for a in i.accounts])
                     for i in tx.instructions], Pubkey.from_string(tx.payer), Hash.from_bytes(blockhash))
                self.assertEqual(m4.message(bank, tx, blockhash), bytes(want), title)
                count += 1
        self.assertEqual(count, RECEIPT["ledger"]["offered"])

    def test_a_changed_snapshot_is_refused(self):
        made = chain()
        made.execute(pay(1), ledger.blockhash(0))
        with self.assertRaises(ValueError):         # fees are not paid out yet
            made.snapshot()
        made.end_block(ledger.blockhash(1))
        good = made.snapshot()
        self.assertEqual(m4.Chain.restore(good).digest(), made.digest())
        changes = {"height": 2, "leader": A, "hashes": good["hashes"][:1], "seen": {}, "schema": "other"}
        for field, value in changes.items():
            with self.subTest(field=field), self.assertRaises(ValueError):
                m4.Chain.restore({**good, field: value})

    def test_refused_blocks_and_leaders(self):
        made = chain()
        for bad in (ledger.blockhash(0), b"short"):
            with self.assertRaises(ValueError):
                made.end_block(bad)
        self.assertEqual(made.height, 0)
        owned = address(hashlib.sha256(b"owner").digest())
        for leader in (Account(0), Account(SOL, b"x"), Account(SOL, owner=owned)):
            made = chain({ledger.LEADER: leader, PAYER: Account(SOL), A: Account(SOL), B: Account(SOL)} if leader.lamports else
                         {PAYER: Account(SOL), A: Account(SOL), B: Account(SOL)})
            made.execute(pay(1), ledger.blockhash(0))
            with self.subTest(leader=leader), self.assertRaises(Unsupported):
                made.end_block(ledger.blockhash(1))

    def test_an_odd_fee_favours_the_leader(self):
        made = chain()
        made.fees = 5001
        made.end_block(ledger.blockhash(1))
        self.assertEqual(made.bank.get(ledger.LEADER).lamports, SOL + 2501)


if __name__ == "__main__":
    unittest.main()
