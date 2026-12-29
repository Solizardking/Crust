"""Receipt rules for application returns in the bounded CV-16 bank."""
import unittest

from research.cv14.m1.bank import Unsupported
from research.cv14.m4.replay import CONFIG
from research.cv16 import failure_reference as failures, ordinary_reference as ordinary
from research.cv16.bank import Bank


class ReturnFailures(unittest.TestCase):
    def test_error_return_and_rollback(self):
        _, cases = failures.local(*failures.fixtures())
        self.assertEqual(len(cases), 6)


    def test_other_high_word_returns_still_stop(self):
        genesis, programs, blocks = failures.fixtures()
        transaction = blocks[1][0][1]
        programs[transaction.instructions[0].program_id] = ordinary.assemble([
            (0x18, 0, 0, 0, 2 << 32),
            (0x95, 0, 0, 0, 0),
        ])
        bank = Bank(genesis, CONFIG, programs)
        with self.assertRaises(Unsupported):
            bank.execute(transaction)
        self.assertEqual(bank.accounts, genesis)


if __name__ == "__main__":
    unittest.main()
