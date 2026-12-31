"""The move of the keeper to its durable journal. Offline: made-up keys and a made-up chain."""
from datetime import date, timedelta
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import carry_bound
from carry_bound import FEE, GENESIS, WALLET, Unknown
from fees import Fees
import keeper

NOON = 1798718400                                                           # 2026-12-31 12:00 UTC


def ago(days):
    return (date.fromisoformat(Fees.today()) - timedelta(days=days)).isoformat()


class Folding(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "fees.sqlite3"
        self.fees = Fees(self.path, "w", 400_000_000, initialize=True, carry_in=70, carry_day=Fees.today())
        self.addCleanup(lambda: self.fees.close())

    def rows(self, *rows):
        with self.fees.write():
            self.fees.db.executemany("INSERT INTO fees VALUES (?,?,?,?)", rows)

    def test_finished_days_become_one_sum_and_nothing_else_changes(self):
        self.rows(("a", 9, 5, ago(3)), ("b", 9, 6, ago(3)), ("c", 9, 7, ago(2)), ("d", 9, 8, ago(1)), ("e", 9, 9, ago(0)), ("old", 11, None, None))
        days = [ago(n) for n in range(5)]
        before = [self.fees.totals(day) for day in days]
        self.assertEqual(before, [(79, 11), (8, 11), (7, 11), (11, 11), (0, 11)])
        self.assertEqual(self.fees.fold(), 3)
        self.assertEqual([self.fees.totals(day) for day in days], before)
        self.assertEqual(self.fees.pending(), ["old"])
        self.assertEqual(self.fees.db.execute("SELECT signature FROM fees ORDER BY 1").fetchall(), [("d",), ("e",), ("old",)])
        self.assertEqual(self.fees.fold(), 0)

    def test_a_late_fee_joins_the_sum_of_its_day(self):
        self.rows(("a", 9, 5, ago(3)))
        self.fees.fold()
        self.rows(("late", 9, 6, ago(3)))
        self.fees.fold()
        self.assertEqual(self.fees.totals(ago(3)), (11, 0))
        self.assertEqual(self.fees.db.execute("SELECT * FROM folded").fetchall(), [(ago(3), 11, 2)])

    def test_the_file_does_not_grow_for_ever(self):
        sizes = []
        for turn in range(6):
            self.rows(*((f"{turn}-{n}".ljust(88, "x"), 5000, 5000, ago(2)) for n in range(2000)))
            self.fees.fold()
            sizes.append(self.path.stat().st_size)
        self.assertEqual(len(set(sizes[1:])), 1)

    def test_a_round_folds_once_a_day(self):
        operator = keeper.Operator.__new__(keeper.Operator)
        operator.fees, operator.folded, operator.link, operator.desk, operator.fee_cursor = self.fees, None, mock.Mock(), mock.Mock(), 0
        operator.would_pass = lambda: None
        operator.link.balance.return_value = operator.desk.priced_at.return_value = 0
        operator.link.rpc.return_value = 10**9                              # the exit window: the round ends before it sends anything
        with mock.patch.object(self.fees, "fold") as fold:
            operator.round()
            operator.round()
            self.assertEqual(fold.call_count, 1)
            with mock.patch.object(Fees, "today", return_value="2999-01-01"):
                operator.round()
            self.assertEqual(fold.call_count, 2)


class Restart(unittest.TestCase):
    """The host runs the same command again after a crash, with the carry-in still in it."""

    def start(self, folder, amount, day):
        argv = ["keeper.py", "--data", str(folder), "--initial-reserved-today", str(amount), "--initial-reserved-day", day]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(keeper.Link, "rpc", side_effect=ConnectionError("past the journal")), \
                mock.patch.object(keeper, "acquire_writer_lock"), mock.patch.object(sys, "stderr", io.StringIO()) as said:
            try:
                keeper.main()
            except ConnectionError:
                return "starts"
            except SystemExit:
                return said.getvalue()

    def test_only_the_same_carry_in_may_start_again(self):
        with tempfile.TemporaryDirectory() as folder:
            folder, day = Path(folder), ago(2)
            address = keeper.wallet(folder).pubkey()
            with mock.patch.object(Fees, "today", return_value=day):
                Fees(folder / "fees.sqlite3", f"{keeper.GENESIS}:{address}", keeper.MOST_A_DAY, initialize=True, carry_in=5000, carry_day=day).close()
                self.assertEqual(self.start(folder, 5000, day), "starts")
            self.assertEqual(self.start(folder, 5000, day), "starts")       # also two days later
            self.assertIn("UTC day changed", self.start(folder, 5001, day))
            self.assertIn("without a journal", self.start(folder, 5001, Fees.today()))
            self.assertIn("without a journal", self.start(folder, 5000, Fees.today()))
            fees = Fees(folder / "fees.sqlite3", f"{keeper.GENESIS}:{address}", keeper.MOST_A_DAY)
            self.addCleanup(fees.close)
            self.assertEqual(fees.db.execute("SELECT * FROM carry").fetchall(), [(day, 5000)])


class Chain:
    """A provider with a history of (signature, seconds after noon, slot, before, after, fee payer)."""

    def __init__(self, rows, genesis=GENESIS, moves=True, short=False):
        filler = [] if short else [("yesterday", -80_000, 1, 0, 0, WALLET)] + [(f"y{n}", -80_000, 1, 0, 0, WALLET) for n in range(999)]
        self.rows, self.genesis, self.moves, self.height = [*rows, *filler], genesis, moves, 1000

    def __call__(self, method, *params):
        if method == "getGenesisHash":
            return self.genesis
        if method == "getSlot":
            return 500
        if method == "getBlockHeight":
            self.height += 100 * self.moves
            return self.height
        if method == "getSignaturesForAddress":
            names = [r[0] for r in self.rows]
            at = names.index(params[1]["before"]) + 1 if "before" in params[1] else 0
            return [{"signature": r[0], "blockTime": None if r[1] is None else NOON + r[1], "slot": r[2]} for r in self.rows[at:at + 1000]]
        row = next(r for r in self.rows if r[0] == params[0])
        keys = [WALLET] if row[5] == WALLET else [row[5], WALLET]
        balances = [[row[n]] if len(keys) == 1 else [1, row[n]] for n in (3, 4)]
        return {"transaction": {"message": {"accountKeys": keys}}, "meta": {"preBalances": balances[0], "postBalances": balances[1]}}


GOOD = [("spam", 30, 490, 90_000, 90_001, "someone"), ("two", 20, 480, 95_000, 90_000, WALLET), ("one", 10, 470, 100_000, 95_000, WALLET)]


class Bound(unittest.TestCase):
    def ask(self, *chains, clock=lambda: NOON + 60):
        return carry_bound.bound(chains, clock=clock, sleep=lambda _: None)

    def test_two_providers_that_agree(self):
        found = self.ask(Chain(GOOD), Chain(GOOD))
        self.assertEqual((found["signatures"], found["carry_in_lamports"], found["balance_fell_by_lamports"], found["refused_because"]), (3, 3 * FEE, 9_999, []))
        self.assertFalse(found["migration_authorized"])

    def test_every_doubt_is_a_refusal(self):
        for reason, chains in {
            "only one provider": [Chain(GOOD)],
            "same signatures": [Chain(GOOD), Chain(GOOD[1:])],
            "still sends": [Chain([("new", 50, 501, 90_001, 85_001, WALLET), *GOOD])] * 2,
            "fell by more": [Chain([("dear", 40, 495, 90_001, 60_000, WALLET), *GOOD])] * 2,
        }.items():
            with self.subTest(reason):
                self.assertTrue(any(reason in r for r in self.ask(*chains)["refused_because"]))
        with mock.patch.object(carry_bound, "CAP", 3 * FEE - 1):
            self.assertIn("more than the cap of a day", self.ask(Chain(GOOD), Chain(GOOD))["refused_because"])
        times = iter(range(NOON + 43_195, NOON + 50_000, 2))                # midnight comes during the wait
        self.assertIn("the UTC day changed: start again", self.ask(Chain(GOOD), Chain(GOOD), clock=lambda: next(times))["refused_because"])

    def test_a_stranger_after_the_stop_is_no_refusal_but_counts(self):
        found = self.ask(*[Chain([("spam2", 50, 501, 90_001, 90_002, "someone"), *GOOD])] * 2)
        self.assertEqual((found["signatures"], found["refused_because"]), (4, []))

    def test_no_bound_without_the_whole_story(self):
        slow = iter(range(NOON, NOON + 10**6, 400))
        for chain, clock in ((Chain(GOOD, genesis="x"), None), (Chain(GOOD, short=True), None), (Chain([("odd", None, 495, 1, 1, WALLET), *GOOD]), None),
                             (Chain(GOOD, moves=False), lambda: next(slow))):
            with self.assertRaises(Unknown):
                self.ask(chain, chain, clock=clock or (lambda: NOON + 60))

    def test_the_url_is_never_shown(self):
        with mock.patch.object(carry_bound.urllib.request, "urlopen", side_effect=OSError("https://x/?key=hidden")), mock.patch.object(carry_bound.time, "sleep"):
            with self.assertRaises(Unknown) as error:
                carry_bound.provider("https://x/?key=hidden")("getSlot")
        self.assertNotIn("hidden", str(error.exception))


if __name__ == "__main__":
    unittest.main()
