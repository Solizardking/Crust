"""Offline regression tests: no RPC, wallet or on-chain transactions."""
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fees import Fees, BudgetError


def stamp(day):
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp())


class FeeJournal(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / 'fees.db'
        self.day = patch.object(Fees, 'today', return_value='2026-12-30')
        self.clock = self.day.start()
        self.addCleanup(self.day.stop)

    def open(self, **kw):
        f = Fees(self.path, 'devnet:test', 100, **kw)
        self.addCleanup(f.close)
        return f

    def test_crash_restart_retains_pending_and_budget(self):
        first = self.open(initialize=True)
        self.assertTrue(first.reserve('A', 80))
        second = self.open()
        self.assertEqual(second.totals(), (0, 80))
        with self.assertRaises(BudgetError):
            second.reserve('B', 21)
        self.assertFalse(second.reserve('A', 80))
        self.assertTrue(second.reserve('B', 20))
        self.assertEqual(first.totals(), (0, 100))

    def test_atomic_batch_reservation_and_duplicate_rollback(self):
        first = self.open(initialize=True)
        with self.assertRaises(BudgetError):
            first.reserve_batch([('a', 60), ('b', 60)], 1000, 10)
        self.assertEqual(first.totals(), (0, 0))
        first.reserve_batch([('a', 40), ('b', 20)], 1000, 10)
        second = self.open()
        with self.assertRaises(BudgetError):
            second.reserve_batch([('c', 10), ('b', 10)], 1000, 10)
        self.assertEqual(second.pending(), ['a', 'b'])
        with self.assertRaises(BudgetError):
            second.reserve_batch([('c', 40)], 109, 10)
        self.assertEqual(second.totals(), (0, 60))

    def test_carry_day_explicit_and_midnight_refusal(self):
        with self.assertRaises(BudgetError):
            self.open(initialize=True, carry_in=60, carry_day='2026-12-29')
        f = self.open(initialize=True, carry_in=60, carry_day='2026-12-30')
        self.assertEqual(f.totals(), (60, 0))

    def test_late_confirmation_next_day_and_failed_tx_fee(self):
        first = self.open(initialize=True)
        first.reserve('late', 80)
        self.clock.return_value = '2026-12-31'
        self.assertEqual(first.totals(), (0, 80))
        with self.assertRaises(BudgetError):
            first.reserve('new', 21)
        first.settle('late', 70, stamp('2026-12-31'))
        first.settle('late', 70, stamp('2026-12-31'))
        self.assertEqual(first.totals(), (70, 0))
        first.reserve('new', 30)
        first.settle('new', 30, stamp('2026-12-31'))
        self.assertEqual(first.totals(), (100, 0))

    def test_old_finalized_fee_does_not_charge_twice(self):
        f = self.open(initialize=True)
        f.reserve('old', 75)
        self.clock.return_value = '2026-12-31'
        f.settle('old', 75, stamp('2026-12-30'))
        self.assertEqual(f.totals(), (0, 0))
        self.assertEqual(f.totals('2026-12-30'), (75, 0))

    def test_migration_requires_owner_reconciliation(self):
        with self.assertRaises(BudgetError):
            self.open()
        self.assertFalse(self.path.exists())
        f = self.open(initialize=True, carry_in=90)
        with self.assertRaises(BudgetError):
            f.reserve('x', 11)
        self.assertEqual(self.open().totals(), (90, 0))

    def test_overrun_durable_stop(self):
        f = self.open(initialize=True)
        f.reserve('a', 10)
        with self.assertRaises(BudgetError):
            f.settle('a', 15, stamp('2026-12-30'))
        with self.assertRaises(BudgetError):
            self.open().reserve('b', 1)
        self.assertEqual(f.totals(), (15, 0))

    def test_bad_metadata_retains_reservation(self):
        f = self.open(initialize=True)
        f.reserve('a', 90)
        for fee, t in ((None, 0), (-1, 0), (1, None), (1, stamp('2027-01-01'))):
            with self.assertRaises(BudgetError):
                f.settle('a', fee, t)
        self.assertEqual(f.totals(), (0, 90))

    def test_identity_and_cap_bound(self):
        self.open(initialize=True)
        with self.assertRaises(BudgetError):
            Fees(self.path, 'different', 100)
        with self.assertRaises(BudgetError):
            Fees(self.path, 'devnet:test', 200)


if __name__ == '__main__':
    unittest.main()
