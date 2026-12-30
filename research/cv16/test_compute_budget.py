"""Bounded ordinary compute limit tests; no live runtime or signatures."""
import json
import unittest
from crust_sdk.app import Instruction
from research.cv14.m1.bank import Unsupported
from research.cv14.m4 import replay as m4
from research.cv16.compute_budget import Bank, transaction_limit, COMPUTE_BUDGET
from research.cv16.compute_budget_reference import fixtures, limit, local

class TestComputeBudget(unittest.TestCase):
    def test_limit_scan(self):
        self.assertEqual(transaction_limit([limit(0)]), 0)
        self.assertEqual(transaction_limit([limit(151)]), 151)
        self.assertEqual(transaction_limit([limit(2**32-1)]), 1_400_000)
        self.assertEqual(transaction_limit([limit(9,b"tail")]), 9)
        for ins in (Instruction(COMPUTE_BUDGET, (), b""), Instruction(COMPUTE_BUDGET, (), b"\x03"+bytes(8))):
            with self.assertRaises(Unsupported):
                transaction_limit([ins])
        with self.assertRaises(Unsupported):
            transaction_limit([limit(4),limit(5)])

    def test_ordinary_fixture(self):
        _, _, named = local()
        self.assertEqual(len(named), 6)
        self.assertTrue(all(x["status"] == "processed" for x in named))

    def test_snapshot(self):
        genesis, elfs, _, _ = fixtures()
        bank = Bank(genesis, m4.CONFIG, elfs)
        self.assertEqual(bank.digest(), Bank.restore(json.loads(json.dumps(bank.snapshot()))).digest())

if __name__ == "__main__":
    unittest.main()
