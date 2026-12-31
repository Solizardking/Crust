"""Isolated keeper entrypoint tests: fake RPC, disposable fixture keys, no network."""
import base64, json, tempfile, unittest
from pathlib import Path
from unittest import mock
import keeper
from fees import Fees
HERE=Path(__file__).resolve().parent.parent
class Keeper(unittest.TestCase):
    """The service that keeps the Devnet market open, without a network."""

    def make(self, folder, lag=0, balance=10**9, passes=lambda sent: None, statuses=None, priced_at=None):
        sent, polls = [], []

        class Fake(keeper.Link):
            slot = 10**6
            blockhash = 0

            def rpc(self, method, *params):
                if method == "sendTransaction":
                    sent.append(params[0])
                    return str(keeper.Transaction.from_bytes(base64.b64decode(params[0])).signatures[0])
                if method == "getSignatureStatuses":
                    if params[1].get("searchTransactionHistory"):
                        return {"value": [{"confirmationStatus": "finalized", "err": None} for _ in params[0]]} if statuses is None else {"value": [None for _ in params[0]]}
                    polls.append(params[0])
                    if statuses is None:
                        return {"value": [{"confirmationStatus": "confirmed", "err": None} for _ in params[0]]}
                    return {"value": statuses(params[0], len(polls))}
                if method == "getTransaction":
                    return {"transaction": {"signatures": [params[0]]}, "meta": {"fee": keeper.FEE}, "blockTime": int(keeper.time.time())}
                if method == "getLatestBlockhash":
                    self.blockhash += 1
                    return {"value": {"blockhash": str(keeper.Hash.from_bytes(self.blockhash.to_bytes(32, "little")))}}
                if method == "getFeeForMessage":
                    return {"value": keeper.FEE}
                return {"getSlot": self.slot, "getLatestBlockhash": {"value": {"blockhash": "1" * 32}}, "getBalance": {"value": balance}}[method]

        key = keeper.wallet(folder)
        journal_folder = tempfile.TemporaryDirectory(dir=folder)
        self.addCleanup(journal_folder.cleanup)
        fees = Fees(Path(journal_folder.name) / "fees.sqlite3", str(key.pubkey()), keeper.MOST_A_DAY, initialize=True)
        self.addCleanup(fees.close)
        operator = keeper.Operator(Fake(key), json.loads((HERE / "keeper/market.json").read_text()), fees)
        operator.desk.priced_at = priced_at if priced_at is not None else (lambda: Fake.slot - (lag if not sent else 0))
        operator.would_pass = lambda: passes(sent)
        return operator, sent, polls

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        quiet = mock.patch.object(keeper.time, "sleep")
        quiet.start()
        self.addCleanup(quiet.stop)

    def test_the_wallet_is_made_once_and_only_its_owner_reads_it(self):
        first = keeper.wallet(self.folder)
        self.assertEqual(first, keeper.wallet(self.folder))
        self.assertEqual((self.folder / "wallet.json").stat().st_mode & 0o777, 0o600)

    def test_a_round_sends_single_cranks_and_a_long_pause_takes_full_ones(self):
        operator, sent, _ = self.make(self.folder)
        self.assertEqual(operator.round(), (None, None, None))
        self.assertEqual((len(sent), len(set(sent)), operator.spent), (7, 7, 35_000))
        operator, sent, _ = self.make(self.folder, lag=4_000)
        operator.round()
        self.assertEqual(len(sent), 8 + 7)

    def test_it_stops_at_the_cap_and_with_an_empty_wallet(self):
        operator, sent, _ = self.make(self.folder)
        operator.fees.db.execute("UPDATE carry SET amount=? WHERE day=?", (keeper.MOST_A_DAY, operator.fees.today()))
        self.assertEqual(operator.round()[2], "spent the most for today")
        self.assertEqual(sent, [])
        self.assertLessEqual(operator.spent, keeper.MOST_A_DAY)
        operator, sent, _ = self.make(self.folder)
        operator.fees.db.execute("UPDATE carry SET amount=? WHERE day=?", (keeper.MOST_A_DAY - keeper.FEE * 3, operator.fees.today()))
        self.assertEqual(operator.round()[2], "spent the most for today")
        self.assertEqual(sent, [])
        self.assertLessEqual(operator.spent, keeper.MOST_A_DAY)
        operator, sent, _ = self.make(self.folder, balance=keeper.FLOOR)
        self.assertEqual(operator.round()[2], "the wallet needs test SOL")
        self.assertEqual(sent, [])

    def test_dropped_transactions_stop_without_breaching_cap(self):
        operator, sent, _ = self.make(
            self.folder,
            lag=4_000,
            passes=lambda s: keeper.positions.STALE,
            statuses=lambda sigs, poll: [None for _ in sigs],
            priced_at=lambda: 10**6 - 4_000,
        )
        self.assertEqual(operator.round()[2], "transactions did not confirm")
        self.assertEqual(len(sent), 8)
        self.assertEqual(operator.spent, 8 * keeper.FEE)
        self.assertLessEqual(operator.spent, keeper.MOST_A_DAY)

    def test_unconfirming_rpc_stops_without_spinning_or_breaching_cap(self):
        operator, sent, polls = self.make(
            self.folder,
            lag=4_000,
            passes=lambda s: keeper.positions.STALE,
            statuses=lambda sigs, poll: [{"confirmationStatus": "processed", "err": None} for _ in sigs],
            priced_at=lambda: 10**6 - 4_000,
        )
        self.assertEqual(operator.round()[2], "transactions did not confirm")
        self.assertEqual(len(sent), 8)
        self.assertEqual(len(polls), keeper.CONFIRM_POLLS)
        self.assertEqual(operator.spent, 8 * keeper.FEE)
        self.assertLessEqual(operator.spent, keeper.MOST_A_DAY)

    def test_matured_exit_window_stops_before_sending(self):
        for lag in (keeper.positions.EXIT_SLOTS, keeper.positions.EXIT_SLOTS + 100):
            operator, sent, polls = self.make(self.folder, lag=lag, passes=lambda s: keeper.positions.STALE)
            self.assertEqual(operator.round()[2], "exit window matured")
            self.assertEqual((sent, polls, operator.spent), ([], [], 0))

    def test_no_progress_and_max_iterations_bound_catch_up_loop(self):
        operator, sent, _ = self.make(
            self.folder,
            lag=4_000,
            passes=lambda s: keeper.positions.STALE,
            priced_at=lambda: 10**6 - 4_000,
        )
        self.assertEqual(operator.round()[2], "no progress")
        self.assertEqual(len(sent), 8)
        self.assertEqual(operator.spent, 8 * keeper.FEE)
        self.assertLessEqual(operator.spent, keeper.MOST_A_DAY)

        slot_val = [10**6 - 40_000]
        def slowly_advance():
            return slot_val[0]
        def advance_on_status(sigs, poll):
            slot_val[0] += 100
            return [{"confirmationStatus": "confirmed", "err": None} for _ in sigs]
        operator, sent, _ = self.make(
            self.folder,
            lag=40_000,
            passes=lambda s: keeper.positions.STALE,
            statuses=advance_on_status,
            priced_at=slowly_advance,
        )
        self.assertEqual(operator.round()[2], "max iterations reached")
        self.assertEqual(len(sent), 8 * keeper.MAX_ITERATIONS)
        self.assertLessEqual(operator.spent, keeper.MOST_A_DAY)

    def test_ambiguous_send_keeps_reservation_across_restart(self):
        operator, sent, _ = self.make(self.folder)
        original = operator.link.rpc
        def uncertain(method, *params):
            if method == "sendTransaction":
                original(method, *params)
                raise OSError("connection lost after submission")
            return original(method, *params)
        operator.link.rpc = uncertain
        with self.assertRaises(OSError):
            operator.send([1])
        self.assertEqual(len(sent), 1)
        self.assertEqual(operator.fees.totals(), (0, keeper.FEE))
        journal = operator.fees.db.execute("PRAGMA database_list").fetchone()[2]
        reopened = Fees(journal, str(operator.link.payer.pubkey()), keeper.MOST_A_DAY)
        self.addCleanup(reopened.close)
        operator.fees = reopened
        self.assertEqual(reopened.totals(), (0, keeper.FEE))
        operator.link.rpc = original
        operator.reconcile()
        self.assertEqual(operator.fees.totals(), (keeper.FEE, 0))
        operator.reconcile()
        self.assertEqual(operator.fees.totals(), (keeper.FEE, 0))

    def test_failed_finalized_transaction_is_charged_but_not_progress(self):
        operator, sent, _ = self.make(self.folder)
        original = operator.link.rpc
        def failed(method, *params):
            if method == "getSignatureStatuses":
                return {"value": [{"confirmationStatus": "finalized", "err": {"InstructionError": [0, "failed"]}} for _ in params[0]]}
            return original(method, *params)
        operator.link.rpc = failed
        self.assertEqual(operator.send([1]), keeper.BatchResult(0, 0, 1, 0))
        self.assertEqual(operator.fees.totals(), (keeper.FEE, 0))

    def test_expected_competing_refusals_finish_polling_and_charge_fees(self):
        operator, sent, polls = self.make(self.folder, lag=60)
        original = operator.link.rpc
        def competing(method, *params):
            if method == "getSignatureStatuses":
                reply = original(method, *params)
                for index, status in enumerate(reply["value"]):
                    if index != 3:
                        status["err"] = {"InstructionError": [2, {"Custom": keeper.positions.NO_PROGRESS}]}
                return reply
            return original(method, *params)
        operator.link.rpc = competing
        self.assertEqual(operator.round(), (None, None, None))
        self.assertEqual(len(sent), 7)
        self.assertEqual(len(polls), 1)
        self.assertEqual(operator.fees.totals(), (7 * keeper.FEE, 0))

    def test_all_expected_refusals_are_not_success_but_are_terminal(self):
        operator, sent, polls = self.make(self.folder)
        original = operator.link.rpc
        def refused(method, *params):
            if method == "getSignatureStatuses":
                reply = original(method, *params)
                for status in reply["value"]:
                    status["err"] = {"InstructionError": [2, {"Custom": keeper.positions.NO_PROGRESS}]}
                return reply
            return original(method, *params)
        operator.link.rpc = refused
        result = operator.send([4] * 7)
        self.assertEqual(result, keeper.BatchResult(0, 7, 0, 0))
        self.assertEqual(len(polls), 1)
        self.assertEqual(operator.spent, 7 * keeper.FEE)
        operator.reconcile()
        self.assertEqual(operator.spent, 7 * keeper.FEE)

    def test_unexpected_refusal_stops_even_while_open(self):
        operator, sent, polls = self.make(self.folder)
        original = operator.link.rpc
        def refused(method, *params):
            if method == "getSignatureStatuses":
                reply = original(method, *params)
                for status in reply["value"]:
                    status["err"] = {"InstructionError": [2, {"Custom": 999}]}
                return reply
            return original(method, *params)
        operator.link.rpc = refused
        self.assertEqual(operator.round()[2], "unexpected transaction failure")
        self.assertEqual(len(sent), 7)
        self.assertEqual(len(polls), 1)
        self.assertEqual(operator.fees.totals(), (7 * keeper.FEE, 0))

    def test_budget_quote_is_exact_and_reservation_precedes_send(self):
        operator, sent, _ = self.make(self.folder)
        original = operator.link.rpc
        quotes = []
        def check(method, *params):
            if method == "getFeeForMessage":
                quotes.append(base64.b64decode(params[0]))
                return {"value": 9000}
            if method == "sendTransaction":
                tx = keeper.Transaction.from_bytes(base64.b64decode(params[0]))
                self.assertEqual(bytes(tx.message), quotes[-1])
                self.assertIn(str(tx.signatures[0]), operator.fees.pending())
                self.assertEqual(operator.fees.totals()[1], 9000)
            return original(method, *params)
        operator.link.rpc = check
        self.assertEqual(operator.send([1]).succeeded, 1)
        self.assertEqual(operator.fees.totals(), (keeper.FEE, 0))

    def test_single_persistent_volume_writer_lock(self):
        import os
        with tempfile.TemporaryDirectory() as folder:
            first = keeper.acquire_writer_lock(Path(folder))
            try:
                with self.assertRaises(keeper.BudgetError):
                    keeper.acquire_writer_lock(Path(folder))
            finally:
                os.close(first)
            second = keeper.acquire_writer_lock(Path(folder))
            os.close(second)

    def test_whole_batch_reserves_exact_quotes_before_first_send(self):
        operator, sent, _ = self.make(self.folder)
        original = operator.link.rpc
        quotes = []
        def check(method, *params):
            if method == "getFeeForMessage":
                quotes.append(base64.b64decode(params[0]))
                return {"value": 9000 + len(quotes)}
            if method == "sendTransaction":
                tx = keeper.Transaction.from_bytes(base64.b64decode(params[0]))
                self.assertEqual(len(quotes), 7)
                self.assertIn(bytes(tx.message), quotes)
                self.assertEqual(len(operator.fees.pending()), 7)
                self.assertEqual(operator.fees.totals()[1], sum(range(9001, 9008)))
            return original(method, *params)
        operator.link.rpc = check
        operator.send([4] * 7)
        self.assertEqual(len(sent), 7)
        self.assertEqual(operator.fees.totals(), (7 * keeper.FEE, 0))

    def test_late_bad_quote_sends_none(self):
        operator, sent, _ = self.make(self.folder)
        original = operator.link.rpc
        count = 0
        def check(method, *params):
            nonlocal count
            if method == "getFeeForMessage":
                count += 1
                return {"value": 5000 if count < 7 else None}
            return original(method, *params)
        operator.link.rpc = check
        with self.assertRaises(keeper.BudgetError):
            operator.send([4] * 7)
        self.assertEqual(sent, [])
        self.assertEqual(operator.fees.totals(), (0, 0))

    def test_reconcile_rotates_past_old_unknowns(self):
        operator, _, _ = self.make(self.folder)
        for sig in ("old1", "old2", "new"):
            operator.fees.reserve(sig, keeper.FEE)
        original = operator.link.rpc
        def selective(method, *params):
            if method == "getSignatureStatuses":
                return {"value": [{"confirmationStatus": "finalized", "err": None} if sig == "new" else None for sig in params[0]]}
            return original(method, *params)
        operator.link.rpc = selective
        operator.reconcile(limit=2)
        self.assertEqual(operator.fees.totals(), (0, 3 * keeper.FEE))
        operator.reconcile(limit=2)
        self.assertEqual(operator.fees.totals(), (keeper.FEE, 2 * keeper.FEE))
        operator.reconcile(limit=2)
        self.assertEqual(operator.fees.totals(), (keeper.FEE, 2 * keeper.FEE))

    def test_missing_fee_quote_refuses_before_sending(self):
        operator, sent, _ = self.make(self.folder)
        original = operator.link.rpc
        operator.link.rpc = lambda method, *args: {"value": None} if method == "getFeeForMessage" else original(method, *args)
        with self.assertRaises(keeper.BudgetError):
            operator.send([1])
        self.assertEqual(sent, [])
        self.assertEqual(operator.fees.totals(), (0, 0))

    def test_it_runs_on_devnet_only(self):
        operator, sent, _ = self.make(self.folder)
        operator.link.rpc = lambda method, *params: "5eykt4UsFv8P8NJdTREpY1vzqKqZKvdpKuc147dw2N9d"
        with self.assertRaises(SystemExit):
            operator.check()


if __name__ == "__main__":
    unittest.main()
