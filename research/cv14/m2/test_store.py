import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock

from crust_sdk.app import TOKEN_PROGRAM, Instruction
from research.cv14.m1.bank import Config, Transaction, Unsupported, describe
from research.cv14.m1.replay import A, B, PAYER, START, transfer
from . import agave
from .bank import Bank
from .replay import HERE, report
from .store import Damaged, Store

CONFIG = Config(5000, 6960)
PAY = Transaction(PAYER, (transfer(A, B, 5),))
OTHER = Transaction(PAYER, (Instruction(TOKEN_PROGRAM, PAY.instructions[0].accounts, b"\x03" + bytes(8)),))


class StoreTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "blocks.db"

    def filled(self):
        store = Store.create(self.path, START, CONFIG)
        self.addCleanup(store.close)
        store.append([PAY, PAY])
        store.append([PAY])
        return store

    def test_every_forced_exit_matches_the_receipt(self):
        self.assertEqual(report(), json.loads((HERE / "receipt.json").read_text(encoding="utf-8")))

    def test_an_unsupported_transaction_stops_the_block(self):
        store = self.filled()
        before = store.digests(), dict(store.bank.accounts)
        with self.assertRaises(Unsupported):
            store.append([PAY, OTHER, PAY])
        self.assertEqual((store.digests(), store.bank.accounts, store.n), (*before, 2))
        store.close()
        again = Store.open(self.path)
        self.addCleanup(again.close)
        self.assertEqual(again.digests(), before[0])

    def test_an_error_while_writing_leaves_no_block(self):
        store = self.filled()
        before = store.digests()

        def fail(point, n):
            if point == "while writing":
                raise OSError("disk full")
        store.checkpoint = fail
        with self.assertRaises(OSError):
            store.append([PAY])
        self.assertEqual((store.digests(), store.n), (before, 2))
        store.checkpoint = lambda point, n: None
        store.append([PAY])
        store.replay()

    def test_an_empty_block_and_the_state_of_each_block(self):
        store = self.filled()
        store.append([])
        self.assertEqual([store.state(n).get(B).lamports - START[B].lamports for n in range(4)], [0, 10, 15, 15])
        with self.assertRaises(KeyError):
            store.state(4)

    def test_a_changed_file_is_refused(self):
        self.filled().close()
        good = self.path.read_bytes()
        for title, change in {
            "a balance": "UPDATE accounts SET lamports = '7' WHERE n = 1",
            "a lost account": "DELETE FROM accounts WHERE n = 2",
            "a transaction": "UPDATE blocks SET body = replace(body, 'processed', 'failed') WHERE n = 1",
            "a lost block": "DELETE FROM blocks WHERE n = 1",
            "a chain digest": "UPDATE blocks SET chain = '00' WHERE n = 2",
            "a setting": "UPDATE meta SET rent = 1",
            "the schema": "UPDATE meta SET schema = 'x'",
            "no blocks": "DELETE FROM blocks",
            "no table": "DROP TABLE accounts",
        }.items():
            self.path.write_bytes(good)
            db = sqlite3.connect(self.path)
            db.execute(change)
            db.commit()
            db.close()
            with self.subTest(title), self.assertRaises(Damaged):
                Store.open(self.path).close()
        self.path.write_bytes(good[:len(good) // 2])
        with self.assertRaises(Damaged):
            Store.open(self.path)

    def test_replay_catches_an_outcome_the_rules_do_not_give(self):
        store = self.filled()
        with mock.patch.object(Bank, "_rent_ok", lambda *_: False), self.assertRaises(Damaged):
            store.replay()

    def test_an_existing_file_is_not_overwritten(self):
        self.filled().close()
        before = self.path.read_bytes()
        with self.assertRaises(FileNotFoundError):
            Store.open(self.path.with_name("other.db"))
        with self.assertRaises(sqlite3.OperationalError):
            Store.create(self.path, START, CONFIG)
        self.assertEqual(self.path.read_bytes(), before)


class AgaveReceiptTest(unittest.TestCase):
    """The bank still gives what Agave 4.5.2 gave. Agave itself is not needed here."""

    def test_named_cases(self):
        receipt = json.loads((HERE / "agave-receipt.json").read_text(encoding="utf-8"))
        todo = list(agave.cases())
        self.assertEqual(len(todo), receipt["transactions"])
        ours = {title: describe(Bank(accounts, CONFIG).execute(tx)) for title, accounts, tx in todo if not title.startswith("step ")}
        self.assertEqual(ours, receipt["named_cases"])
        for file, digest in receipt["source_sha256"].items():
            self.assertEqual(hashlib.sha256((HERE / file).read_bytes()).hexdigest(), digest, file)

    def test_only_loopback_reads_and_simulation(self):
        with self.assertRaises(ValueError):
            agave.rpc("sendTransaction", "")


if __name__ == "__main__":
    unittest.main()
