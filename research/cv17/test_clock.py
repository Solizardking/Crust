"""Checks of abort, sol_panic_, Clock and Rent. They need no Agave: the receipt holds one hash over results that Agave 4.5.2 agreed with."""
import json
from pathlib import Path
import unittest
from unittest import mock

from research.cv14.m1.bank import Account, Transaction, Unsupported
from research.cv14.m1.replay import SOL, name
from research.cv14.m4 import replay as m4
from research.cv16 import syscalls, sysvars
from research.cv16.bank import Bank
from research.cv17 import clock_reference as reference
from crust_sdk.app import AccountMeta, Instruction

RECEIPT = json.loads((Path(__file__).parent / "clock-receipt.json").read_text(encoding="utf-8"))
FIXTURES = reference.fixtures()
SOURCE = Path(sysvars.__file__).read_text(encoding="utf-8")
CLOCK = {sysvars.CLOCK: sysvars.clock(1, 2, 3, 4, 5)}


def results():
    genesis, elfs, blocks, expected = FIXTURES
    return reference.faults.summary(blocks, expected, reference.local(genesis, elfs, blocks, expected)[1])


class Clock(unittest.TestCase):
    def test_the_receipt_is_current(self):
        self.assertEqual(results(), {k: RECEIPT[k] for k in ("transactions", "failed", "facts_sha256", "cases")})

    def test_each_wrong_rule_is_noticed(self):
        for old, new in (("m.pay(syscalls.BASE + size)", "m.pay(syscalls.BASE)"), ("m.pay(syscalls.BASE + size)", "m.pay(syscalls.BASE + stored)"), ("if to >= INPUT:", "if to > INPUT:"),
                         ("if to >= INPUT:", "if False:"), ("(17, 24)", "(17, 17)"), ("(17, 24)", "(17, 32)"), ('b"\\0"), aligned', 'b"\\1"), aligned'), ("aligned=8", "aligned=4"),
                         ("m.pay(size) ", "pass "), ("    m.read(m.get(1), size)\n    raise", "    return 0\n    raise"),
                         ('syscalls.FAILED, "the program gave up"', 'syscalls.EXCEEDED, "the program gave up"'), ("give(m, CLOCK)", "give(m, RENT)"),
                         ("    m.pay(syscalls.BASE + size)\n    to = m.get(1)\n", "    to = m.get(1)\n")):
            with self.subTest(new):
                self.assertGreaterEqual(SOURCE.count(old), 1)
                space = {"__name__": "altered"}
                with mock.patch.dict(syscalls.RUN):             # the copy puts its own syscalls there
                    exec(SOURCE.replace(old, new), space)
                    try:
                        facts = results()["facts_sha256"]
                    except (AssertionError, Unsupported, ValueError):
                        continue
                self.assertNotEqual(facts, RECEIPT["facts_sha256"])

    def test_the_clock_comes_only_from_the_state_of_the_bank(self):
        """Without it there is no answer, and nobody can name a Clock account in a transaction."""
        elf = reference.file([[*reference.START, *reference.call("sol_get_clock_sysvar", reference.STACK), *reference.FINISH]])
        pid, payer, key = (name(f"cv17 state {n}") for n in range(3))
        accounts = {payer: Account(SOL), key: Account(SOL, bytes(8), pid)}

        def tx(address):
            return Transaction(payer, (Instruction(pid, (AccountMeta(address, False, address == key),), b""),))
        with self.assertRaisesRegex(Unsupported, "sysvar that this bank does not have"):
            Bank(accounts, m4.CONFIG, {pid: elf}).execute(tx(key))
        bank = Bank(accounts, m4.CONFIG, {pid: elf}, CLOCK)
        self.assertIsNone(bank.execute(tx(key)).error)
        for address in sysvars.SIZES:
            with self.assertRaisesRegex(Unsupported, "an account of the runtime"):
                bank.execute(tx(address))

    def test_wrong_sysvars_are_refused(self):
        for wrong in ({sysvars.CLOCK: bytes(39)}, {sysvars.RENT: bytes(24)}, {name("a wallet"): bytes(40)}, {sysvars.RENT: sysvars.rent(m4.CONFIG.rent_per_byte + 1)}):
            with self.subTest(wrong), self.assertRaises(ValueError):
                Bank({}, m4.CONFIG, {}, wrong)
        Bank({}, m4.CONFIG, {}, {sysvars.RENT: sysvars.rent(m4.CONFIG.rent_per_byte // 2, 2.0)})       # the older way to say the same

    def test_a_snapshot_keeps_them_and_an_older_one_stays_the_same(self):
        plain, clocked = Bank({}, m4.CONFIG, {}), Bank({}, m4.CONFIG, {}, CLOCK)
        self.assertNotIn("sysvars", plain.snapshot())
        self.assertNotEqual(plain.digest(), clocked.digest())
        self.assertEqual(Bank.restore(clocked.snapshot()).sysvars, CLOCK)
        self.assertEqual(Bank.restore(plain.snapshot()).digest(), plain.digest())

    def test_these_are_the_four(self):
        names = RECEIPT["system_calls"]
        self.assertEqual([syscalls.RUN[syscalls.identifier(n)].__module__ for n in names], [sysvars.__name__] * 4)
        self.assertTrue(all(syscalls.identifier(n) in syscalls.RUN for n in names))


if __name__ == "__main__":
    unittest.main()
