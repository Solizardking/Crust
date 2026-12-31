"""M29 durable keeper qualification tests: corruption, crash, multi-process lock,
provider disagreement, malformed RPC metadata, pending-aware balance, and migration floor.
Offline only: disposable fixture keys, no network, no live keeper.
"""
import base64
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import keeper
from fees import Fees, BudgetError
from migration_review import review, GENESIS, WALLET, OBSERVED_DAY, LOWER_BOUND
from test_migration_review import fixtures

HERE = Path(__file__).resolve().parent


class M29Qualification(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        quiet = mock.patch.object(keeper.time, "sleep")
        quiet.start()
        self.addCleanup(quiet.stop)

    def test_corrupted_sqlite_journal_is_refused_and_not_deleted(self):
        path = self.root / "corrupt.sqlite3"
        f = Fees(path, "devnet:test", 100_000, initialize=True)
        f.reserve("sig1", 5_000)
        f.close()
        raw = bytearray(path.read_bytes())
        # Corrupt the header magic and first B-tree page
        for i in range(min(64, len(raw))):
            raw[i] ^= 0xFF
        path.write_bytes(bytes(raw))
        before_bytes = path.read_bytes()
        with self.assertRaises(BudgetError):
            Fees(path, "devnet:test", 100_000)
        self.assertTrue(path.exists())
        self.assertEqual(path.read_bytes(), before_bytes)

    @unittest.skipIf(os.geteuid() == 0, "root writes to a read-only folder too")
    def test_unavailable_readonly_storage_refuses_cleanly(self):
        ro = self.root / "readonly"
        ro.mkdir()
        os.chmod(ro, stat.S_IRUSR | stat.S_IXUSR)
        self.addCleanup(lambda: os.chmod(ro, 0o700))
        with self.assertRaises((BudgetError, sqlite3.OperationalError, OSError)):
            Fees(ro / "fees.sqlite3", "devnet:test", 100_000, initialize=True)

    def test_already_initialized_journal_refuses_carry_in(self):
        path = self.root / "existing.sqlite3"
        f = Fees(path, "devnet:test", 100_000, initialize=True, carry_in=10_000, carry_day=Fees.today())
        f.close()
        with self.assertRaises(BudgetError):
            Fees(path, "devnet:test", 100_000, initialize=True, carry_in=20_000, carry_day=Fees.today())
        reopened = Fees(path, "devnet:test", 100_000)
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.totals(), (10_000, 0))

    def test_abrupt_subprocess_termination_preserves_pending_reservations(self):
        path = self.root / "crash.sqlite3"
        script = (
            "import os, sys\n"
            f"sys.path.insert(0, {str(HERE)!r})\n"
            "from fees import Fees\n"
            f"f = Fees({str(path)!r}, 'devnet:crash', 400_000_000, initialize=True)\n"
            "f.reserve_batch([('sig_a', 5_000), ('sig_b', 7_500)], 50_000_000, 5_000_000)\n"
            "os._exit(137)\n"
        )
        proc = subprocess.run([sys.executable, "-c", script], check=False)
        self.assertEqual(proc.returncode, 137)
        recovered = Fees(path, "devnet:crash", 400_000_000)
        self.addCleanup(recovered.close)
        self.assertEqual(recovered.totals(), (0, 12_500))
        self.assertEqual(recovered.pending(), ["sig_a", "sig_b"])

    def test_multiprocess_same_volume_writer_lock_isolation(self):
        holder = (
            "import sys, time\n"
            f"sys.path.insert(0, {str(HERE)!r})\n"
            "import keeper\n"
            f"fd = keeper.acquire_writer_lock(keeper.Path({str(self.root)!r}))\n"
            "print('LOCKED', flush=True)\n"
            "time.sleep(3)\n"
        )
        contender = (
            "import sys\n"
            f"sys.path.insert(0, {str(HERE)!r})\n"
            "import keeper\n"
            "from fees import BudgetError\n"
            "try:\n"
            f"    keeper.acquire_writer_lock(keeper.Path({str(self.root)!r}))\n"
            "    sys.exit(0)\n"
            "except BudgetError:\n"
            "    sys.exit(42)\n"
        )
        p1 = subprocess.Popen([sys.executable, "-c", holder], stdout=subprocess.PIPE, text=True)
        try:
            line = p1.stdout.readline().strip()
            self.assertEqual(line, "LOCKED")
            p2 = subprocess.run([sys.executable, "-c", contender], check=False)
            self.assertEqual(p2.returncode, 42)
        finally:
            p1.terminate()
            p1.wait(timeout=5)
            if p1.stdout:
                p1.stdout.close()
        p3 = subprocess.run([sys.executable, "-c", contender], check=False)
        self.assertEqual(p3.returncode, 0)

    def _make_operator(self, rpc_handler, balance=10**9):
        key = keeper.wallet(self.root)
        jdir = tempfile.TemporaryDirectory(dir=self.root)
        self.addCleanup(jdir.cleanup)
        fees = Fees(Path(jdir.name) / "fees.sqlite3", str(key.pubkey()), keeper.MOST_A_DAY, initialize=True)
        self.addCleanup(fees.close)

        class MockLink(keeper.Link):
            def rpc(self, method, *params):
                return rpc_handler(self, method, *params)

        op = keeper.Operator(MockLink(key), json.loads((HERE / "market.json").read_text()), fees)
        op.desk.priced_at = lambda: 10**6
        op.would_pass = lambda: None
        return op, key

    def test_malformed_and_wrong_payer_get_transaction_retains_reservation(self):
        cases = [
            {"transaction": None, "meta": {"fee": 5000}, "blockTime": int(keeper.time.time())},
            {"transaction": {"signatures": []}, "meta": {"fee": 5000}, "blockTime": int(keeper.time.time())},
            {
                "transaction": {
                    "signatures": ["sig_bad_payer"],
                    "message": {"accountKeys": ["11111111111111111111111111111111"]},
                },
                "meta": {"fee": 5000},
                "blockTime": int(keeper.time.time()),
            },
        ]
        for idx, payload in enumerate(cases):
            sig = "sig_bad_payer" if idx == 2 else f"sig_case_{idx}"
            def handler(_self, method, *params, _payload=payload):
                if method == "getSignatureStatuses":
                    return {"value": [{"confirmationStatus": "finalized", "err": None}]}
                if method == "getTransaction":
                    return _payload
                raise AssertionError(f"unexpected {method}")
            op, _ = self._make_operator(handler)
            op.fees.reserve(sig, 5_000)
            with self.assertRaises(BudgetError):
                op.reconcile()
            self.assertEqual(op.fees.totals(), (0, 5_000))

    def test_provider_disagreement_stale_then_finalized_no_double_charge(self):
        calls = {"status": 0}
        now_ts = int(keeper.time.time())
        def handler(link_self, method, *params):
            if method == "getSignatureStatuses":
                calls["status"] += 1
                if calls["status"] == 1:
                    return {"value": [{"confirmationStatus": "confirmed", "err": None}, None]}
                return {
                    "value": [
                        {"confirmationStatus": "finalized", "err": None},
                        {"confirmationStatus": "finalized", "err": {"InstructionError": [2, {"Custom": 22}]}},
                    ]
                }
            if method == "getTransaction":
                sig = params[0]
                fee = 5_000 if sig == "sig_ok" else 6_200
                err = None if sig == "sig_ok" else {"InstructionError": [2, {"Custom": 22}]}
                return {
                    "transaction": {
                        "signatures": [sig],
                        "message": {"accountKeys": [{"pubkey": str(link_self.payer.pubkey()), "signer": True}]},
                    },
                    "meta": {"fee": fee, "err": err},
                    "blockTime": now_ts,
                }
            raise AssertionError(f"unexpected {method}")

        op, _ = self._make_operator(handler)
        op.fees.reserve_batch([("sig_ok", 10_000), ("sig_fail", 10_000)], 50_000_000, 5_000_000)
        op.reconcile()
        self.assertEqual(op.fees.totals(), (0, 20_000))
        op.reconcile()
        self.assertEqual(op.fees.totals(), (11_200, 0))
        # Re-reconciling must be a no-op with zero double-charge
        op.reconcile()
        self.assertEqual(op.fees.totals(), (11_200, 0))

    def test_round_balance_precheck_accounts_for_pending_reservations(self):
        seen_methods = []
        def handler(_self, method, *params):
            seen_methods.append(method)
            if method == "getSignatureStatuses":
                return {"value": [None]}
            if method == "getBalance":
                return {"value": keeper.FLOOR + 100_000}
            if method == "getSlot":
                return 10**6
            raise AssertionError(f"should not call {method} when unreserved balance is below floor")

        op, _ = self._make_operator(handler)
        op.fees.reserve("pending_big", 90_000)
        # Remaining unreserved above FLOOR is 10_000, which is < 7 * 5_000 = 35_000
        res = op.round()
        self.assertEqual(res[2], "the wallet needs test SOL")
        self.assertNotIn("getLatestBlockhash", seen_methods)
        self.assertNotIn("getFeeForMessage", seen_methods)

    def test_migration_review_min_floor(self):
        a, b, legacy = fixtures()
        with self.assertRaises(ValueError):
            review(a, b, legacy, OBSERVED_DAY, min_floor=LOWER_BOUND - 1)
        with self.assertRaises(ValueError):
            review(a, b, legacy, OBSERVED_DAY, min_floor=20_790_000)
        for cap in (a, b):
            cap["transactions"][1]["fee"] = 12_215_000
        out = review(a, b, legacy, OBSERVED_DAY, min_floor=20_790_000)
        self.assertEqual(out["candidate_carry_in_lamports"], 20_790_000)
        self.assertEqual(out["observed_lower_bound_lamports"], 20_790_000)
        self.assertFalse(out["migration_authorized"])


if __name__ == "__main__":
    unittest.main()
