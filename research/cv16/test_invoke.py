"""Checks of calls between programs. They need no Agave: the receipt holds one hash over results that Agave 4.5.2 agreed with."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import unittest
from unittest import mock

from crust_sdk.app import AccountMeta, Instruction
from research.cv14.m1.bank import Account, Transaction, Unsupported
from research.cv14.m1.replay import SOL
from research.cv14.m4 import replay as m4
from research.cv16 import account_reference, bank, invoke, invoke_reference as reference, sbpf, syscalls
from research.cv16.test_memory import results

RECEIPT = json.loads((Path(__file__).parent / "invoke-receipt.json").read_text(encoding="utf-8"))
*FIXTURES, REFUSED = reference.fixtures()
SOURCE = Path(invoke.__file__).read_text(encoding="utf-8")
RULES = [
    # costs and limits
    ("INVOKE, DERIVE, PER_UNIT = 946, 1500, 250", "INVOKE, DERIVE, PER_UNIT = 947, 1500, 250"), ("INVOKE, DERIVE, PER_UNIT = 946, 1500, 250", "INVOKE, DERIVE, PER_UNIT = 946, 1501, 250"),
    ("INVOKE, DERIVE, PER_UNIT = 946, 1500, 250", "INVOKE, DERIVE, PER_UNIT = 946, 1500, 249"), ("SEEDS, SEED, SIGNERS = 16, 32, 16", "SEEDS, SEED, SIGNERS = 15, 32, 16"),
    ("SEEDS, SEED, SIGNERS = 16, 32, 16", "SEEDS, SEED, SIGNERS = 17, 32, 16"), ("SEEDS, SEED, SIGNERS = 16, 32, 16", "SEEDS, SEED, SIGNERS = 16, 31, 16"), ("SEEDS, SEED, SIGNERS = 16, 32, 16", "SEEDS, SEED, SIGNERS = 16, 33, 16"),
    ("SEEDS, SEED, SIGNERS = 16, 32, 16", "SEEDS, SEED, SIGNERS = 16, 32, 15"), ("SEEDS, SEED, SIGNERS = 16, 32, 16", "SEEDS, SEED, SIGNERS = 16, 32, 17"),
    ("ACCOUNTS, DATA = 255, 10_240", "ACCOUNTS, DATA = 254, 10_240"), ("ACCOUNTS, DATA = 255, 10_240", "ACCOUNTS, DATA = 256, 10_240"),
    ("ACCOUNTS, DATA = 255, 10_240", "ACCOUNTS, DATA = 255, 10_239"), ("ACCOUNTS, DATA = 255, 10_240", "ACCOUNTS, DATA = 255, 10_241"),
    ("LEVELS, INSTRUCTIONS = 9, 64", "LEVELS, INSTRUCTIONS = 8, 64"), ("LEVELS, INSTRUCTIONS = 9, 64", "LEVELS, INSTRUCTIONS = 10, 64"),
    ("LEVELS, INSTRUCTIONS = 9, 64", "LEVELS, INSTRUCTIONS = 9, 63"), ("LEVELS, INSTRUCTIONS = 9, 64", "LEVELS, INSTRUCTIONS = 9, 65"),
    ("m.pay(data // PER_UNIT + 34 * accounts // PER_UNIT)", "m.pay((data + 34 * accounts) // PER_UNIT)"), ("    m.pay(count * 80 // PER_UNIT)\n", ""),
    ("            m.pay(len(held.data) // PER_UNIT)\n            continue", "            m.pay(1)\n            continue"), ("        m.pay(now // PER_UNIT)\n", ""),
    # addresses
    ('b"ProgramDerivedAddress"', 'b"ProgramDerivedaddress"'), ("None if on_curve(found) else found", "found"), ("range(255, 0, -1)", "range(255, 1, -1)"), ("range(255, 0, -1)", "range(255, -1, -1)"),
    ("if to <= last < to + 32:", "if to <= last <= to + 32:"), ("if to <= last < to + 32:", "if to < last < to + 32:"), ("        m.pay(DERIVE)\n    return 1", "    return 1"),
    # rights
    ("in writable - caller.writable or", "in set() or"), ("in signers - caller.signers - seeds", "in set()"), ("in signers - caller.signers - seeds", "in signers - caller.signers"),
    ("if ins.program_id not in caller.accounts:", "if False:"), ("if key not in caller.accounts:", "if False:"), ("<= bank.named", "<= {*bank.named, *caller.accounts, ins.program_id}"),
    ("if max(values) > 1:", "if max(values) > 2:"), ("if ins.program_id in REFUSED:", "if False:"),
    ('syscalls.Fault("MaxSeedLengthExceeded", "too many seeds")', 'm.failed("too many seeds")'), ("if address_bytes(key) not in listed:\n            raise syscalls.Fault(\"MissingAccount\"", "if address_bytes(key) not in listed:\n            raise syscalls.Fault(\"InvalidArgument\""),
    # the account list
    ("if at + count * size >= INPUT:", "if at + count * size > INPUT:"), ("expect(m, (key, owner, lamports, data), (start - 80, start - 48, start - 16, start))", "expect(m, (owner, lamports, data), (start - 48, start - 16, start))"),
    ("expect(m, (key, owner, lamports, data), (start - 80, start - 48, start - 16, start))", "expect(m, (key, lamports, data), (start - 80, start - 16, start))"),
    ("expect(m, (key, owner, lamports, data), (start - 80, start - 48, start - 16, start))", "expect(m, (key, owner, data), (start - 80, start - 48, start))"),
    ("expect(m, (key, owner, lamports, data), (start - 80, start - 48, start - 16, start))", "expect(m, (key, owner, lamports), (start - 80, start - 48, start - 16))"),
    ("expect(m, (key, owner), (start - 80, start - 48))", "expect(m, key, start - 80)"), ("expect(m, (key, owner), (start - 80, start - 48))", "expect(m, owner, start - 48)"),
    ('expect(m, int.from_bytes(found[:8], "little"), wanted)', "pass"), ("if now > first + SPARE:", "if False:"), ("if now > first + SPARE:", "if now >= first + SPARE:"),
    # what the callee sees
    ("moved += lamports - before.lamports", "moved += 0"), ("if key in writable or now != len(data) or owner != before.owner:", "if key in writable:"),
    ("if key in writable or now != len(data) or owner != before.owner:", "if key in writable or now != len(data):"), ("if key in writable or now != len(data) or owner != before.owner:", "if now != len(data) or owner != before.owner:"),
    ("bank.change(caller, key, owner, lamports, now)", "bank.change(caller, key, before.owner, lamports, now)"), ("bank.change(caller, key, owner, lamports, now)", "bank.change(caller, key, owner, before.lamports, now)"),
    ("bank.change(caller, key, owner, lamports, now)", "bank.change(caller, key, owner, lamports, len(data))"), ("if above not in (None, caller):", "if False:"), ("if above not in (None, caller):", "if above is not None:"),
    ('raise syscalls.Fault("UnsupportedProgramId"', 'raise syscalls.Fault("MissingAccount"'), ("m.left -= m.left if fault.units is None else fault.units", "m.left -= fault.units or 0"),
    ("    m.left -= units\n    if error:", "    if error:"),
    # what the caller sees
    ("address_bytes(after.owner) + struct", "head[1][-48:-16] + struct"), ('struct.pack("<Q", after.lamports)', "head[1][-16:-8]"), ("if len(after.data) > first + SPARE:", "if False:"),
    ("if len(after.data) > first + SPARE:", "if len(after.data) >= first + SPARE:"), ('                m.write(at, struct.pack("<Q", len(after.data)))\n', ""), ('                head[1][-8:] = struct.pack("<Q", len(after.data))\n', ""),
    ("            data[1][:] = after.data\n", ""), ("            data[1].error = bank.refusal(caller, key)\n", ""), ("            data[2] = None if data[1].error else key\n", ""),
    ("self.height = above.height + 1 if above else 1", "self.height = 1"),
]


def small():
    """The named cases and a part of the random ones, for the altered rules."""
    genesis, elfs, blocks, expected = FIXTURES
    return genesis, elfs, [[row for row in block if row[0] in expected or int(row[0].split()[1]) < 120] for block in blocks], expected


def altered(rule):
    """The hash of all results with one rule changed, or None if a program or a hand-written answer notices it first."""
    old, new = rule
    space = {"__name__": "altered"}
    with mock.patch.dict(syscalls.RUN):             # the copy adds its own syscalls
        exec(SOURCE.replace(old, new), space)
        with mock.patch.multiple(invoke, Frame=space["Frame"], derive=space["derive"]):
            try:
                return results(small())["facts_sha256"]
            except (AssertionError, Unsupported, AttributeError, IndexError, KeyError, TypeError, ValueError):
                return None


class Invoke(unittest.TestCase):
    def test_the_receipt_is_current(self):
        self.assertEqual(results(FIXTURES), {k: RECEIPT[k] for k in ("transactions", "failed", "facts_sha256", "cases")})
        self.assertEqual(REFUSED, RECEIPT["unsupported_here"])

    def test_each_wrong_rule_is_noticed(self):
        for old, _ in RULES:
            self.assertEqual(SOURCE.count(old), 1, old)
        with ProcessPoolExecutor(4) as pool:
            usual, *found = pool.map(altered, [("", ""), *RULES])
        self.assertEqual(usual, results(small())["facts_sha256"])   # an unaltered copy changes nothing
        for (_, new), facts in zip(RULES, found, strict=True):
            with self.subTest(new):
                self.assertNotEqual(facts, usual)

    def test_the_constants_are_the_same_as_in_the_interpreter(self):
        self.assertEqual((invoke.INPUT, invoke.SPARE), (sbpf.INPUT, sbpf.SPARE))

    def test_what_is_outside_the_scope_stops(self):
        case = account_reference.Case("outside")
        case.run([])
        held, files, tx = case.finish()
        pid, metas = tx.instructions[0].program_id, tx.instructions[0].accounts
        for title, extra in (("a sysvar", AccountMeta("SysvarC1ock11111111111111111111111111111111", False, False)), ("the vote program", AccountMeta("Vote111111111111111111111111111111111111111", False, False)),
                             ("a writable program", AccountMeta(pid, False, True)), ("a program that signs", AccountMeta(pid, True, False))):
            with self.subTest(title), self.assertRaises(Unsupported):
                bank.Bank(held, m4.CONFIG, files).execute(Transaction(tx.payer, (Instruction(pid, (*metas, extra), b""),)))
        loader = reference.Case("outside: the upgradeable loader")
        loader.step(loader.metas("x+"), lambda p: p.call(invoke.UPGRADEABLE, loader.metas("x+")))
        held, files, tx = loader.finish()
        with self.assertRaises(Unsupported):
            bank.Bank(held, m4.CONFIG, files).execute(tx)

    def test_programs_never_become_stored_accounts(self):
        case = reference.random_case(1)
        held, files, tx = case.finish()
        first = bank.Bank(held | {case.payer: Account(9 * SOL)}, m4.CONFIG, files)
        first.execute(tx)
        self.assertFalse(first.programs & first.accounts.keys())
        again = bank.Bank.restore(json.loads(json.dumps(first.snapshot())))
        self.assertEqual((again.digest(), again.get(case.a)), (first.digest(), first.get(case.a)))


if __name__ == "__main__":
    unittest.main()
