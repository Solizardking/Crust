"""The bank for v0 programs against what Agave 4.5.2 answered (old-programs-receipt.json), the Devnet count, and wrong rules that must be noticed.

Set SPL_PROGRAMS to the folder src/programs of the crate solana-program-binaries 4.5.1. Without it the comparison is skipped, and that is not a pass.
"""
import json
from multiprocessing import Pool
import os
from pathlib import Path
import struct
import unittest

from research.cv14.m1.bank import Unsupported
from research.cv16 import fault_reference as faults, syscalls
from research.cv17 import coverage, old_programs, old_programs_reference as ref, sbpf_v0
from research.cv17.message import BUDGET
from research.cv17.syscalls_parity import cv17_syscall_table

HERE = Path(__file__).parent
RECEIPT, COUNT = (json.loads((HERE / name).read_text()) for name in ("old-programs-receipt.json", "coverage-receipt.json"))
SOURCE = Path(old_programs.__file__).read_text()
WRONG = {
    "the restart slot is free": ("m.pay(syscalls.BASE + 8)", "pass"),
    "another price": ("m.pay(syscalls.BASE + 8)", "m.pay(syscalls.BASE)"),
    "any address is fine": ("aligned=8)\n    slot", "aligned=1)\n    slot"),
    "into an account is fine": ("if to >= INPUT:", "if False:"),
    "big-endian": ('slot.to_bytes(8, "little")', 'slot.to_bytes(8, "big")'),
    "shared errors are own errors": ("return ERRORS[upper - 1] if", 'return f"Custom({upper})" if'),
    "shared errors count from 0": ("ERRORS[upper - 1]", "ERRORS[upper % len(ERRORS)]"),
    "an error is a success": ("return units, error(result) or self._keep(frame)", "return units, self._keep(frame)"),
    "what an account became is not kept": ("error(result) or self._keep(frame)", "error(result)"),
}


def facts(scope):
    files = ref.programs(os.environ["SPL_PROGRAMS"])
    _, _, blocks, _, chain, results = ref.local(files, scope["OldProgramBank"])
    return faults.summary(blocks, {}, [(o, d, {k: a for k, a in accounts.items() if k not in chain.bank.programs}, total) for o, d, accounts, total in results])


def wrong_rule(title):
    """Is this wrong rule noticed?"""
    scope = {"__name__": "wrong"}
    exec(compile(SOURCE.replace(*WRONG[title]), "wrong", "exec"), scope)
    try:
        return facts(scope)["facts_sha256"] != RECEIPT["facts_sha256"]
    except (AssertionError, Unsupported):
        return True


@unittest.skipUnless(os.environ.get("SPL_PROGRAMS"), "SPL_PROGRAMS is not set")
class OldPrograms(unittest.TestCase):
    def test_same_as_agave(self):
        mine = facts(vars(old_programs))
        self.assertEqual(mine, {k: RECEIPT[k] for k in mine})
        self.assertEqual((RECEIPT["reference"], RECEIPT["differences"]), ("Agave 4.5.2", 0))

    def test_wrong_rules_are_noticed(self):
        for title, (right, _) in WRONG.items():
            self.assertEqual(SOURCE.count(right), 1, title)
        with Pool(4) as pool:
            self.assertEqual([title for title, noticed in zip(WRONG, pool.map(wrong_rule, WRONG, chunksize=1)) if not noticed], [])

    def test_a_bank_that_was_not_told_the_slot_refuses(self):
        with self.assertRaisesRegex(Unsupported, "a sysvar that this bank does not have"):
            ref.local(ref.programs(os.environ["SPL_PROGRAMS"]), restart=None)


class Rules(unittest.TestCase):
    def test_every_shared_error(self):
        self.assertEqual(len(old_programs.ERRORS), 26)
        for result, name in ((0, None), (7, "Custom(7)"), (1 << 32, "Custom(0)"), (2 << 32, "InvalidArgument"), (26 << 32, "IncorrectAuthority"), (27 << 32, "InvalidError"), ((2 << 32) + 1, "InvalidError")):
            self.assertEqual(old_programs.error(result), name)

    def test_other_tables_stay_as_they_are(self):
        self.assertEqual((len(syscalls.NAMES), len(cv17_syscall_table()), len(old_programs.table())), (44, 23, 24))

    def test_only_two_machine_numbers(self):
        head = lambda machine, version=1, flags=0: struct.pack("<16sHHIQQQI", b"\x7fELF\x02\x01\x01", 3, machine, version, 0, 0, 0, flags) + bytes(16)
        self.assertEqual([sbpf_v0.is_sbpf_v0(head(*h)) for h in ((247,), (263,), (62,), (0,), (263, 2), (263, 1, 1))], [True, True, False, False, False, False])


class Count(unittest.TestCase):
    def test_nothing_was_left_out(self):
        self.assertEqual(COUNT["transactions"], sum(b["transactions"] for b in COUNT["blocks"]))
        self.assertEqual(COUNT["transactions"], COUNT["only_the_accounts_are_missing"] + COUNT["something_else_is_missing"])
        self.assertEqual(COUNT["build_order"][-1]["open_after_it"], COUNT["transactions"])
        self.assertEqual({step["build"] for step in COUNT["build_order"]}, set(COUNT["missing_for"]))
        self.assertTrue(COUNT["run_with_the_right_result"].startswith("NOT RUN"))

    def test_the_programs_of_the_comparison_are_those_of_devnet(self):
        for key in (ref.TOKEN, ref.MEMO):
            self.assertEqual(COUNT["programs"][key]["sha256"], RECEIPT["programs"][key]["sha256"])

    def test_the_order_of_building(self):
        rows = [set(), {"a"}, {"a"}, {"b"}, {"b", "c"}, {"b", "c"}]
        self.assertEqual([(s["build"], s["open_after_it"], s["newly_open"]) for s in coverage.order(rows)], [("a", 3, 2), ("b", 4, 1), ("c", 6, 2)])

    def test_what_one_instruction_lacks(self):
        self.assertEqual(coverage.step(coverage.SYSTEM_PROGRAM, struct.pack("<IQ", 2, 5), {}), set())
        self.assertEqual(coverage.step(coverage.SYSTEM_PROGRAM, struct.pack("<I", 1) + bytes(32), {}), {"System Assign"})
        self.assertEqual(coverage.step(BUDGET, b"", {}), set())
        self.assertEqual(coverage.step("nobody", b"", {}), {"built-in program nobody"})
        self.assertEqual(coverage.base58("11z"), b"\0\0\x39")

    def test_the_page_says_what_the_receipts_say(self):
        page = (HERE / "OLD-PROGRAMS.md").read_text()
        for number in (COUNT["transactions"], COUNT["only_the_accounts_are_missing"], RECEIPT["transactions"], RECEIPT["failed"], RECEIPT["account_comparisons"], len(WRONG)):
            self.assertIn(f"{number:,}", page)
        for step in COUNT["build_order"][:5]:
            self.assertIn(f"| {step['needed_by']} | {step['open_after_it']} |", page)


if __name__ == "__main__":
    unittest.main()
