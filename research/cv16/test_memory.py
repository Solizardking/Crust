"""Checks of memory faults. They need no Agave: the receipt holds one hash over results that Agave 4.5.2 agreed with."""
import json
from pathlib import Path
import unittest
from unittest import mock

from research.cv14.m1.bank import Unsupported
from research.cv16 import fault_reference as faults, memory_reference as reference, sbpf, syscalls

RECEIPT = json.loads((Path(__file__).parent / "memory-receipt.json").read_text(encoding="utf-8"))
*FIXTURES, STOPPED = reference.fixtures()


def results(fixtures):
    genesis, elfs, blocks, expected = fixtures
    return faults.summary(blocks, expected, faults.local(genesis, elfs, blocks, expected)[1])


def small():
    """The fixtures without the accounts of 10 MiB, for the altered rules that do not need them."""
    genesis, elfs, blocks, expected = FIXTURES
    return genesis, elfs, [[row for row in block if not row[0].startswith("a large account")] for block in blocks], expected


def copy(source):
    """The names of a module made from this source. It raises the usual Fault, which the bank knows."""
    space = {"__name__": "copy"}
    exec(source, space)
    space["Fault"] = syscalls.Fault
    return space


class Memory(unittest.TestCase):
    def test_an_unaltered_copy_changes_nothing(self):
        """So that the tests below notice the altered rule, and not the way they put it in place."""
        fixtures = small()
        usual = results(fixtures)["facts_sha256"]
        for module, names in ((sbpf, ("run", "program_input", "AccountData")), (syscalls, ("RUN", "Machine"))):
            space = copy(Path(module.__file__).read_text(encoding="utf-8"))
            with mock.patch.multiple(module, **{n: space[n] for n in names}):
                self.assertEqual(results(fixtures)["facts_sha256"], usual)

    def test_the_receipt_is_current(self):
        self.assertEqual(results(FIXTURES), {k: RECEIPT[k] for k in ("transactions", "failed", "facts_sha256", "cases")})
        self.assertEqual(STOPPED, RECEIPT["unsupported_here"])

    def notice(self, module, changes, names):
        source = Path(module.__file__).read_text(encoding="utf-8")
        for old, new, fixtures, usual in changes:
            self.assertEqual(source.count(old), 1, old)
            space = copy(source.replace(old, new))
            with self.subTest(new), mock.patch.multiple(module, **{n: space[n] for n in names}):
                try:
                    facts = results(fixtures)["facts_sha256"]
                except (AssertionError, Unsupported, ValueError, IndexError):
                    continue
                self.assertNotEqual(facts, usual)

    def test_each_wrong_rule_of_memory_is_noticed(self):
        fixtures = small()
        usual = results(fixtures)["facts_sha256"]
        self.notice(sbpf, [(old, new, fixtures, usual) for old, new in (
            ('"ReadonlyDataModified" if not writable else', '"ReadonlyDataModified" if False else'),
            ('"ReadonlyDataModified" if not writable else "ExternalAccountDataModified" if a.owner != program_id else ""',
             '"ExternalAccountDataModified" if a.owner != program_id else "ReadonlyDataModified" if not writable else ""'),
            ('memory.error if store else "AccountDataTooSmall"', 'memory.error'), ('"InvalidRealloc" if not memory.error', '"AccountDataTooSmall" if not memory.error'),
            ("<= at < start + length + SPARE and", "<= at < start + length and"), ("and at + size <= start + length + SPARE:", "and True:"),
            ("if store and owner and at", "if owner and at"), ("min(length + SPARE, LONGEST)", "min(at + size - start, LONGEST)"),
            ("                    del memory[length:]\n", "                    pass\n"), ("SPARE = 10_240", "SPARE = 10_232"),
            ("HEAP_SIZE, LONGEST = 32 * 1024,", "HEAP_SIZE, LONGEST = 32 * 1024 - 8,"), ("FRAME, DEPTH = 4096, 64", "FRAME, DEPTH = 4096, 65"),
            ("head += bytes(-(start + len(head)) % 8) + struct", "head += struct"), ("places.append(start + len(head))", "places.append(start)"),
            ("fault.units = limit - machine.left", "fault.units = None"), ('"heap"], [CONSTANTS', 'None], [CONSTANTS'))], ("run", "program_input", "AccountData"))

    def test_the_largest_account_is_noticed(self):
        genesis, elfs, blocks, expected = FIXTURES
        rows = [row for block in blocks for row in block if row[0].startswith("a large account")]
        self.assertEqual(len(rows), 2)
        fixtures = genesis, elfs, [[], rows], expected
        self.notice(sbpf, [("10 * 1024 * 1024 ", "10 * 1024 * 1024 + 1 ", fixtures, results(fixtures)["facts_sha256"]),
                           ("10 * 1024 * 1024 ", "10 * 1024 * 1024 - 1 ", fixtures, results(fixtures)["facts_sha256"])], ("run", "program_input", "AccountData"))

    def test_each_wrong_rule_of_a_failing_syscall_is_noticed(self):
        fixtures = small()
        usual = results(fixtures)["facts_sha256"]
        self.notice(syscalls, [(old, new, fixtures, usual) for old, new in (
            ("PIECES, LONGEST = 20_000,", "PIECES, LONGEST = 20_001,"), ("            self.left = 0\n", ""),
            ("    m.place(to, size, store=True)           # first: it decides the error if both ranges are wrong\n", ""),
            ("        found = self.find(at, size, store)\n        if at % aligned:\n            raise Fault(FAILED, f\"an address that is not a multiple of {aligned}\")\n",
             "        if at % aligned:\n            raise Fault(FAILED, \"altered\")\n        found = self.find(at, size, store)\n"),
            ("        raise Fault(FAILED, \"too many pieces\")\n    m.pay(HASH)\n", "        m.pay(HASH)\n        raise Fault(FAILED, \"too many pieces\")\n    m.pay(HASH)\n"))],
            ("RUN", "Machine"))


if __name__ == "__main__":
    unittest.main()
