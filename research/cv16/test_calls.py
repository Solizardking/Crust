"""Checks of function calls and the stack. They need no Agave: the receipt holds one hash over results that Agave 4.5.2 agreed with."""
import json
from pathlib import Path
import unittest
from unittest import mock

from research.cv14.m1.bank import Unsupported
from research.cv16 import calls_reference as calls, ordinary_reference as ordinary, sbpf
from research.cv16.test_instructions import start

RECEIPT = json.loads((Path(__file__).parent / "receipt.json").read_text(encoding="utf-8"))["calls"]
SOURCE = Path(sbpf.__file__).read_text(encoding="utf-8")


def answers():
    _, titles, outcomes, states = ordinary.own(list(calls.cases()))
    return len(titles), ordinary.digest(outcomes, states)


class Calls(unittest.TestCase):
    def test_the_receipt_is_current(self):
        self.assertEqual(answers(), (RECEIPT["transactions"], RECEIPT["result_sha256"]))

    def test_each_wrong_rule_is_noticed(self):
        """Each of these changes one rule. None may give the results that Agave agreed with."""
        for old, new in (
                ("reg[10], units, frames = INPUT, STACK + FRAME,", "reg[10], units, frames = INPUT, STACK + 2 * FRAME,"),
                ("frames.append((pc, reg[6:]))", "frames.append((pc, reg[7:]))"),
                ("pc, reg[6:] = frames.pop()", "pc, reg[10] = frames[-1][0], frames.pop()[1][4]"),
                ("pc, reg[6:] = frames.pop()", "pc, reg[6:10] = frames[-1][0], frames.pop()[1][:4]"),
                ("reg[10] += FRAME", "reg[10] += 2 * FRAME"), ("reg[10] += FRAME", "pass"),
                ("len(frames) == DEPTH - 1", "len(frames) == DEPTH - 2"),
                ("target = pc + imm if", "target = pc - 1 + imm if"), ("(get(dst) - CODE)", "(get(src) - CODE)"),
                ("bytearray(FRAME * DEPTH)", "bytearray(b'z' * FRAME * DEPTH)"), ("bytearray(FRAME * DEPTH)", "bytearray(FRAME)"),
                ("elif op in (isa.CALL, isa.CALL_REGISTER):", "elif op in (isa.CALL, isa.CALL_REGISTER):\n            units += 1")):
            self.assertEqual(SOURCE.count(old), 1, old)
            space = {"__name__": "altered"}
            exec(SOURCE.replace(old, new), space)
            with self.subTest(new), mock.patch.object(sbpf, "run", space["run"]):
                try:
                    result = answers()
                except (AssertionError, Unsupported, IndexError, ValueError):
                    continue
                self.assertNotEqual(result[1], RECEIPT["result_sha256"])

    def test_what_is_outside_the_scope_stops(self):
        """Agave fails the first two of these transactions. Here they stop, and are never taken as a success."""
        for title, elf in {"64 nested calls": calls.link(calls.recursive(64)),
                           "a call to outside the code": ordinary.assemble([(0x85, 0, 1, 0, 50), *calls.RETURN]),
                           "a call by register to outside the code": ordinary.assemble([(0xB7, 2, 0, 0, 8), (0x8D, 2, 0, 0, 0), *calls.RETURN]),
                           "a store above the stack": ordinary.assemble([(0xBF, 2, 10, 0, 0), (0x07, 2, 0, 0, 63 * 4096), (0x7A, 2, 0, 0, 5), *calls.RETURN]),
                           "a load below the stack": ordinary.assemble([(0x79, 2, 10, -4097, 0), *calls.RETURN])}.items():
            with self.subTest(title), self.assertRaises(Unsupported), mock.patch.object(ordinary, "assemble", lambda parts: parts):
                start(elf)

    def test_a_run_does_not_keep_its_stack(self):
        store, load = [(0x7A, 10, 0, -8, 5), *calls.RETURN], [(0x79, 0, 10, -8, 0), (0x95, 0, 0, 0, 0)]
        self.assertEqual(start(store)[0], 0)
        self.assertEqual(start(load)[0], 0)


if __name__ == "__main__":
    unittest.main()
