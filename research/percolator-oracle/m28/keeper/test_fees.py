"""The keeper's fee book without a network: python -m unittest research/percolator-oracle/m28/keeper/test_fees.py"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import keeper                                                                                                       # noqa: E402
from fees import GRACE, BudgetError, Fees                                                                           # noqa: E402

FEE = keeper.FEE


def noon(day):
    return int(datetime.fromisoformat(day + "T12:00:00+00:00").timestamp())


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder, self.path = Path(folder.name), Path(folder.name) / "fees.sqlite3"
        today = mock.patch.object(Fees, "today", return_value="2026-12-30")
        self.today = today.start()
        self.addCleanup(today.stop)

    def open(self, **more):
        fees = Fees(self.path, "a wallet", 100, **more)
        self.addCleanup(fees.close)
        return fees


class Book(Case):
    def test_a_restart_keeps_reservations_and_the_limit(self):
        self.open(new=True).reserve(["a"], 80, 10)
        again = self.open()
        self.assertEqual(again.totals(), (0, 80))
        with self.assertRaises(BudgetError):
            again.reserve(["b"], 21, 10)
        with self.assertRaises(BudgetError):
            again.reserve(["a"], 5, 10)                                      # never the same transaction twice
        again.reserve(["b"], 20, 10)
        self.assertEqual(again.totals(), (0, 100))

    def test_all_or_none(self):
        fees = self.open(new=True)
        with self.assertRaises(BudgetError):
            fees.reserve(["a", "b", "c"], 34, 10)
        fees.reserve(["a"], 1, 10)
        with self.assertRaises(BudgetError):
            fees.reserve(["b", "a"], 1, 10)
        self.assertEqual(fees.pending(), [("a", 10)])

    def test_a_fee_counts_on_the_day_of_its_block_and_only_once(self):
        fees = self.open(new=True)
        fees.reserve(["old", "late"], 40, 10)
        self.today.return_value = "2026-12-31"
        self.assertEqual(fees.totals(), (0, 80))                             # open ones count on every day
        for _ in range(2):
            self.assertTrue(fees.settle("old", 30, True, 5, noon("2026-12-30")))
            self.assertTrue(fees.settle("late", 40, False, 6, noon("2026-12-31")))
        self.assertEqual((fees.totals("2026-12-30"), fees.totals()), ((30, 0), (40, 0)))
        self.assertEqual({k: fees.report()[k] for k in ("landed", "failed")}, {"landed": 1, "failed": 0})

    def test_a_block_of_tomorrow_or_bad_numbers_leave_the_reservation(self):
        fees = self.open(new=True)
        fees.reserve(["a"], 90, 10)
        self.assertFalse(fees.settle("a", 5, False, 1, noon("2026-12-31")))
        for fee, slot, when in ((None, 1, 1), (-1, 1, 1), (1, None, 1), (1, 1, None), (True, 1, 1)):
            with self.assertRaises(BudgetError):
                fees.settle("a", fee, False, slot, when)
        with self.assertRaises(BudgetError):
            fees.settle("unknown", 5, False, 1, 1)
        self.assertEqual(fees.totals(), (0, 90))

    def test_a_fee_above_its_reservation_stops_for_good(self):
        fees = self.open(new=True)
        fees.reserve(["a"], 10, 10)
        with self.assertRaises(BudgetError):
            fees.settle("a", 11, False, 1, noon("2026-12-30"))
        again = self.open()
        self.assertEqual(again.totals(), (11, 0))
        with self.assertRaises(BudgetError):
            again.reserve(["b"], 1, 10)

    def test_only_what_can_never_land_is_released(self):
        fees = self.open(new=True)
        fees.reserve(["a"], 10, 1000)
        self.assertFalse(fees.absent("a", 1000 + GRACE))                     # too early to count as a look
        self.assertFalse(fees.absent("a", 1001 + GRACE))
        self.assertFalse(fees.absent("a", 1000 + 2 * GRACE))
        fees.seen("a")                                                       # a node knows it after all, so the looks begin again
        self.assertFalse(fees.absent("a", 1000 + 3 * GRACE))
        self.assertEqual(fees.totals(), (0, 10))
        self.assertTrue(self.open().absent("a", 1000 + 4 * GRACE))
        self.assertEqual((fees.totals(), fees.report()["released"]), ((0, 0), 1))

    def test_lost_ones_do_not_hide_the_new_ones(self):
        fees = Fees(self.path, "a wallet", 10**6, new=True)
        self.addCleanup(fees.close)
        fees.reserve([f"lost {n}" for n in range(300)], 1, 0)
        for signature, _ in fees.pending():
            fees.absent(signature, 1 + GRACE)
        fees.reserve(["new"], 1, 500)
        self.assertIn(("new", 500), fees.pending())

    def test_the_wallet_has_to_agree(self):
        fees = self.open(new=True, audit_from=50)
        self.assertFalse(fees.audit(1000, 49))
        self.assertTrue(fees.audit(1000, 50))
        fees.reserve(["a", "b"], 5, 10)
        for balance in (1000, 995, 990):                                     # none, one or both of the open ones may have been paid
            self.assertTrue(fees.audit(balance, 51))
        fees.settle("a", 5, False, 1, noon("2026-12-30"))
        self.assertTrue(fees.audit(995 + 7, 52))                             # somebody sent 7
        self.assertEqual(fees.report()["received"], 7)
        with self.assertRaises(BudgetError):
            fees.audit(996, 53)                                              # 1002 less the open 5 is the least
        self.assertIn("lacks 1 lamports", self.open().fault())

    def test_a_first_look_at_paid_but_open_ones_is_no_deposit(self):
        fees = self.open(new=True)
        fees.reserve(["a", "b"], 5, 10)
        self.assertTrue(fees.audit(990, 1))                                  # both are paid, and the book cannot know it yet
        for signature in "ab":
            fees.settle(signature, 5, False, 1, noon("2026-12-30"))
        self.assertTrue(fees.audit(990, 2))
        self.assertEqual(fees.report()["received"], 0)
        self.assertTrue(fees.audit(991, 3))
        self.assertEqual(fees.report()["received"], 1)
        with self.assertRaises(BudgetError):
            fees.audit(990, 4)

    def test_a_wrong_release_is_found_by_the_wallet(self):
        fees = self.open(new=True)
        fees.audit(1000, 1)
        fees.reserve(["a"], 5, 0)
        fees.absent("a", 1 + GRACE)
        fees.absent("a", 1 + 2 * GRACE)
        with self.assertRaises(BudgetError):
            fees.audit(995, 900)

    def test_another_wallet_limit_or_no_book(self):
        with self.assertRaises(BudgetError):
            self.open()
        self.assertFalse(self.path.exists())
        self.open(new=True, carry=90)
        self.assertEqual(self.open().totals(), (90, 0))
        self.assertEqual(self.open(new=True, carry=0).totals(), (90, 0))     # an old book is never made new
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        for wallet, cap in (("another", 100), ("a wallet", 200)):
            with self.assertRaises(BudgetError):
                Fees(self.path, wallet, cap)

    def test_old_rows_go_and_their_sums_stay(self):
        fees = self.open(new=True)
        fees.audit(1000, 1)
        for day in ("2026-12-30", "2026-12-31", "2027-01-05"):
            self.today.return_value = day
            fees.reserve([day], 5, 0)
            fees.settle(day, 5, False, 1, noon(day))
        self.assertEqual(fees.one("COUNT(*) FROM fees")[0], 1)
        self.assertEqual(fees.totals("2026-12-30"), (5, 0))
        self.assertTrue(fees.audit(985, 2))


class Killed(Case):
    def test_whatever_left_is_in_the_book_after_kill_9(self):
        """Another process reserves and only then tells what it "sent". It is killed without a warning, ten times."""
        code = ("import sys; sys.path[:0] = [sys.argv[1]]; from fees import Fees\nf = Fees(sys.argv[2], 'w', 10**9, new=True)\nn = 0\n"
                "while True:\n    names = [f'{sys.argv[3]}-{n}-{k}' for k in range(7)]; f.reserve(names, 5000, 0); print(' '.join(names), flush=True); n += 1\n")
        said = set()
        for attempt in range(10):
            child = subprocess.Popen([sys.executable, "-B", "-c", code, str(HERE), str(self.path), str(attempt)], stdout=subprocess.PIPE, text=True)
            said.update(child.stdout.readline().split())
            time.sleep(.01 * attempt)
            os.kill(child.pid, signal.SIGKILL)
            said.update(name for line in child.stdout.read().splitlines(True) if line.endswith("\n") for name in line.split())
            child.stdout.close()
            child.wait()
        fees = Fees(self.path, "w", 10**9)
        self.addCleanup(fees.close)
        known = {name for name, _ in fees.pending(10**6)}
        self.assertGreaterEqual(len(said), 70)
        self.assertLessEqual(said, known)
        self.assertEqual((len(known) % 7, fees.totals()[1]), (0, 5000 * len(known)))
        self.assertEqual(fees.db.execute("PRAGMA integrity_check").fetchone(), ("ok",))


class Service(Case):
    """The operator with a book, against a server that says what a test wants."""

    def make(self, **answers):
        outer, self.asked, self.sent = self, [], []

        class Fake(keeper.Link):
            def rpc(self, method, *params):
                outer.asked.append(method)
                if method in answers:
                    return answers[method](*params)
                if method == "sendTransaction":
                    outer.sent.append(str(keeper.Transaction.from_bytes(keeper.base64.b64decode(params[0])).signatures[0]))
                    return outer.sent[-1]
                return {"getLatestBlockhash": {"value": {"blockhash": str(keeper.Hash.from_bytes(len(outer.sent).to_bytes(32, "little"))), "lastValidBlockHeight": 100}},
                        "getSignatureStatuses": {"context": {"slot": 10**6}, "value": [{"confirmationStatus": "finalized", "err": {"InstructionError": [2, {"Custom": 22}]}} for _ in params[0]]},
                        "getTransaction": {"slot": 7, "blockTime": noon("2026-12-30"), "transaction": {"signatures": [params[0]]}, "meta": {"fee": FEE, "err": "no"}},
                        "getFeeForMessage": {"value": FEE}, "getEpochInfo": {"absoluteSlot": 1000, "blockHeight": 1000}, "getBalance": {"value": 10**9 - FEE * len(outer.sent)}}[method]
        quiet = mock.patch.object(keeper.time, "sleep")
        quiet.start()
        self.addCleanup(quiet.stop)
        link = Fake(keeper.wallet(self.folder))
        fees = Fees(self.path, "a wallet", keeper.MOST_A_DAY, new=True)
        self.addCleanup(fees.close)
        operator = keeper.Operator(link, json.loads((HERE / "market.json").read_text()), fees)
        operator.quoted = FEE
        return operator

    def test_refused_transactions_are_paid_for(self):
        operator = self.make()
        operator.keep_books()
        self.assertEqual(operator.send([18] * 7), 7)
        self.assertEqual(operator.fees.totals(), (0, 7 * FEE))
        operator.keep_books()
        self.assertEqual((operator.books, operator.fees.totals(), operator.fees.report()["failed"], operator.fees.report()["received"]), ("ok", (7 * FEE, 0), 7, 0))
        self.assertEqual((operator.link.waits, operator.link.timeout), ((2, 5, 10, None), 15))

    def test_no_answer_after_sending_keeps_all_seven(self):
        def lost(raw, _):
            raise OSError("connection lost")
        operator = self.make(sendTransaction=lost)
        with self.assertRaises(OSError):
            operator.send([18] * 7)
        self.assertEqual(operator.fees.totals(), (0, 7 * FEE))

    def test_nothing_leaves_when_the_book_says_no(self):
        operator = self.make()
        operator.fees.cap = 6 * FEE
        with self.assertRaises(BudgetError):
            operator.send([18] * 7)
        self.assertEqual(self.sent, [])

    def test_no_quote_no_transaction(self):
        operator = self.make(getFeeForMessage=lambda *_: {"value": None})
        operator.would_pass = lambda: None
        with self.assertRaises(keeper.Refused):
            operator.round()
        self.assertEqual(self.sent, [])

    def test_a_higher_price_is_reserved(self):
        operator = self.make(getFeeForMessage=lambda *_: {"value": 3 * FEE})
        operator.quote()
        operator.send([1])
        self.assertEqual(operator.fees.totals(), (0, 3 * FEE))

    def test_a_node_that_is_behind_proves_nothing(self):
        slot = [999]
        operator = self.make(getSignatureStatuses=lambda s, _: {"context": {"slot": slot[0]}, "value": [None] * len(s)}, getEpochInfo=lambda _: {"absoluteSlot": 1000, "blockHeight": self.height})
        operator.confirm, self.height = len, 1
        operator.keep_books()                                                # the wallet is known before anything leaves
        operator.send([1])
        for self.height in (1000, 5000):
            operator.keep_books()
        self.assertEqual(operator.fees.totals(), (0, FEE))
        slot[0] = 1000
        self.height = 6000
        operator.keep_books()
        self.height = 7000
        with self.assertRaises(BudgetError):                                 # this server charged for it, so the release was wrong
            operator.keep_books()
        self.assertEqual(operator.fees.report()["released"], 1)
        self.assertIn("the wallet lacks", operator.fees.fault() or "")
        self.assertIn("the fee book has a fault", self.faulty(operator)[2])

    def test_a_transaction_that_shows_up_again_is_not_released(self):
        known = [None, {"confirmationStatus": "confirmed", "err": None}, None]
        operator = self.make(getSignatureStatuses=lambda s, _: {"context": {"slot": 1000}, "value": [known.pop(0)]}, getEpochInfo=lambda _: {"absoluteSlot": 1000, "blockHeight": self.height})
        operator.confirm = len
        operator.send([1])
        for self.height in (1000, 2000, 3000):
            operator.keep_books()
        self.assertEqual((operator.books, operator.fees.totals()), ("ok", (0, FEE)))

    def faulty(self, operator):
        operator.would_pass, before = lambda: None, len(self.sent)
        found = operator.round()
        self.assertEqual(len(self.sent), before)
        return found

    def test_a_busy_server_delays_the_book_and_not_the_market(self):
        def busy(*_):
            how.append((operator.link.waits, operator.link.timeout))
            raise OSError("429")
        how = []
        operator = self.make(getTransaction=busy)
        operator.send([18] * 7)
        operator.keep_books()
        self.assertEqual((operator.books, operator.fees.totals()), ("OSError: 429", (0, 7 * FEE)))
        self.assertEqual((self.asked.count("getTransaction"), how), (1, [((None,), keeper.BOOK_SECONDS)]))      # one short try

    def test_a_wallet_without_a_book_needs_its_owner(self):
        link = self.make().link
        rows = [{"signature": f"{n}", "blockTime": noon("2026-12-30") if n < 1500 else noon("2026-12-29")} for n in range(1700)]
        link.rpc = lambda method, *params: {"blockHeight": 10} if method == "getEpochInfo" else rows[int(params[1].get("before", -1)) + 1:][:1000]
        address, other = str(link.payer.pubkey()), self.folder / "other"
        other.mkdir()
        with mock.patch.dict(os.environ), mock.patch.object(keeper.time, "time", return_value=noon("2026-12-30")):
            os.environ.pop("ADOPT_WALLET", None)
            for wrong in (None, "another"):
                os.environ.update({"ADOPT_WALLET": wrong} if wrong else {})
                with self.assertRaises(SystemExit):
                    keeper.book(other, False, link)
            self.assertEqual(list(other.iterdir()), [])
            os.environ["ADOPT_WALLET"] = address
            fees = keeper.book(other, False, link)
            self.addCleanup(fees.close)
            self.assertEqual((fees.totals(), fees.one("from_height FROM audit")[0]), ((FEE * 1564, 0), 410))
            os.environ.pop("ADOPT_WALLET")
            again = keeper.book(other, False, link)
            self.addCleanup(again.close)
            self.assertEqual(again.totals(), (FEE * 1564, 0))

    def test_a_broken_book_stops_the_service(self):
        self.path.write_bytes(b"not a book" * 100)
        with self.assertRaises(sqlite3.DatabaseError):
            self.open()


if __name__ == "__main__":
    unittest.main()
